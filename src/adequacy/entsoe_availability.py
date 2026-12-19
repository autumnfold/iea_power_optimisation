"""Rebuild half-hourly available capacity from ENTSO-E outage records (v6 section 6).

Run, after downloading with ``src.adequacy.entsoe_download``:

    python -m src.adequacy.entsoe_availability --year 2019
    python -m src.adequacy.entsoe_availability --year 2022

Options:
    --data-root DIR                   raw files (default data/entsoe, written by the downloader)
    --out DIR                         output folder (default results/entsoe_availability, gitignored)
    --exclude-declared-modulation     drop outage events whose reason text says "modulation"
    --small-units-capacities FILE     sourced aggregate gas/coal/oil capacities (inputs/capacities.csv)
    --small-units-factor X            assumed availability of units not in the unit list, in [0, 1]

Writes ``availability_<year>_audit.json`` and one half-hourly CSV (MW, columns ts_utc and
interval_end_utc in UTC, then one column per technology):

- without a small-unit top-up, ``listed_units_availability_<year>.csv``, whose fossil columns
  are named ``gaz_listed_units`` etc. It is for nuclear validation and diagnostics only: run.py
  cannot read it, because fossil coverage is incomplete (owner decision, 2026-11-30);
- with a sourced top-up, ``availability_<year>.csv`` in the format
  ``run.py --availability-<year>`` reads.

With --exclude-declared-modulation the names end in ``_no_modulation``. Every output is a
diagnostic until commissioning dates are checked (R3).

What the raw files contain (checked on the owner's January 2019 and December 2022 sample):

- Installed capacity per production unit (document type A71): one TimeSeries per unit and
  yearly Period, with the capacity in MW in its only Point. A request for one year returns
  that year and the previous one, so the Period starting on 1 January (Paris) is selected.
  There are no commissioning or decommissioning dates in the file.
- Outages of generation units (A80) and of production units (A77): one document per event
  revision. ``mRID`` identifies the event and ``revisionNumber`` its version. ``docStatus``
  is absent for an active event, A09 when cancelled, A13 when withdrawn. Each TimeSeries
  names the production unit (``production_RegisteredResource``) and, for A80 only, the
  generation unit inside it (``...powerSystemResources``). The available capacity during
  the event is a step curve (curveType A03, PT1M) in ``Available_Period``.
- A production unit can contain several generation units (for example the DK6 gas plant:
  two gas turbines and two steam turbines). Outages are reported per generation unit,
  capacities per production unit. v6 section 6 step 3 did not foresee this; see
  ``production_unit_availability`` for the Proposed rule.

Time convention: the output row labelled t is the mean available capacity over [t, t + 30 min),
computed from a minute-resolution series. Event times are UTC in the files.

The parsing uses only the standard library. ``xml.etree.ElementTree`` is safe here because the
files come from the ENTSO-E API through our own downloader, not from arbitrary users.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

PARIS = ZoneInfo("Europe/Paris")

# ENTSO-E production types (psrType) kept in the model, and the éCO2mix column each feeds.
TECHNOLOGY_OF_PSR = {"B14": "nucleaire", "B04": "gaz", "B05": "charbon", "B06": "fioul"}
TECHNOLOGIES = ("nucleaire", "gaz", "charbon", "fioul")
# Which inputs/capacities.csv technology holds the aggregate capacity of each fossil column.
CAPACITY_NAME = {"gaz": "gas", "charbon": "coal", "fioul": "oil"}

# docStatus codes (ENTSO-E StandardStatusTypeList). Absent means active.
ACTIVE_STATUSES = {None, "A05"}
DROPPED_STATUSES = {"A09", "A13"}  # cancelled, withdrawn

# Matches an outage whose operator states it is for modulation, an operating choice (v6
# section 6 step 6). Found in December 2022 nuclear records, for example "unavailability for
# modulation supply ... depending on economic conditions".
MODULATION = re.compile(r"\bmodulation\b", re.IGNORECASE)

MINUTE = timedelta(minutes=1)
HALF_HOUR_MINUTES = 30

# What the series measures (R2). Neither variant is technical availability.
DEFINITIONS = {
    False: (
        "reported operational availability: net capacity of the listed units minus every "
        "outage still active after cleaning, including outages declared for modulation (R2)"
    ),
    True: (
        "reported availability excluding declared modulation: as the operational series, "
        "without outages whose reason text says 'modulation' (R2 sensitivity). Undeclared "
        "economic shutdowns and externally caused limits are still subtracted, so this is "
        "not technical availability either"
    ),
}
KD_NOTE = (
    "EDF's Kd counts only technical unavailability. It is closest to the coefficient "
    "excluding declared modulation, which should still sit below Kd where undeclared "
    "economic or external limits were reported as outages, and above it where deratings "
    "below the reporting threshold are missing. Both use energy over installed capacity "
    "for the calendar year."
)
TIME_CONVENTION = (
    "row ts_utc holds the mean over [ts_utc, interval_end_utc), both in UTC, "
    "interval_end_utc = ts_utc + 30 min, from a 1-minute series (R5)"
)


# ------------------------------------------------------------------------------ XML helpers


def _local(tag: str) -> str:
    """Tag name without its namespace: '{urn:...}mRID' -> 'mRID'."""
    return tag.rsplit("}", 1)[-1]


def _children(element, name: str) -> list:
    return [c for c in element if _local(c.tag) == name]


def _text(element, path: str, required: bool = True) -> str | None:
    """Text at a '/'-separated path of local names; None if absent and not required."""
    for part in path.split("/"):
        found = _children(element, part)
        if not found:
            if required:
                raise ValueError(f"missing field {path!r} in <{_local(element.tag)}>")
            return None
        element = found[0]
    return (element.text or "").strip()


def parse_time(text: str) -> datetime:
    """'2022-11-29T10:00Z' (ENTSO-E writes UTC to the minute) -> aware datetime in UTC."""
    for fmt in ("%Y-%m-%dT%H:%MZ", "%Y-%m-%dT%H:%M:%SZ"):
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=UTC)
        except ValueError:
            continue
    raise ValueError(f"unexpected time format {text!r}")


def resolution_minutes(text: str) -> int:
    """'PT1M' -> 1, 'PT15M' -> 15, 'PT1H' -> 60. Other durations are rejected."""
    match = re.fullmatch(r"PT(\d+)([MH])", text)
    if not match:
        raise ValueError(f"unsupported resolution {text!r}")
    return int(match[1]) * (60 if match[2] == "H" else 1)


# ------------------------------------------------------------------------- installed units


@dataclass(frozen=True)
class Unit:
    """A production unit of the per-unit installed-capacity list (A71)."""

    mrid: str
    name: str
    psr: str
    capacity_mw: float


def year_start_utc(year: int) -> datetime:
    """1 January 00:00 in Paris, in UTC (23:00 on 31 December: Paris is UTC+1 in winter)."""
    return datetime(year, 1, 1, tzinfo=PARIS).astimezone(UTC)


def parse_unit_periods(xml_bytes: bytes) -> dict[str, dict[int, Unit]]:
    """Every yearly capacity in an A71 document: {production-unit mRID: {year: Unit}}.

    Each Period must start on 1 January 00:00 in Paris; its Paris year labels the value.
    """
    root = _parse_xml(xml_bytes)
    units: dict[str, dict[int, Unit]] = defaultdict(dict)
    for series in _children(root, "TimeSeries"):
        mrid = _text(series, "registeredResource.mRID")
        for period in _children(series, "Period"):
            start = parse_time(_text(period, "timeInterval/start"))
            year = start.astimezone(PARIS).year
            if start != year_start_utc(year):
                raise ValueError(f"unit {mrid}: period starting {start} is not a Paris year")
            if year in units[mrid]:
                raise ValueError(f"unit {mrid} has two capacities for {year}")
            units[mrid][year] = Unit(
                mrid=mrid,
                name=_text(series, "registeredResource.name"),
                psr=_text(series, "MktPSRType/psrType"),
                capacity_mw=float(_text(period, "Point/quantity")),
            )
    return dict(units)


def parse_installed_units(xml_bytes: bytes, year: int) -> dict[str, Unit]:
    """Units with a capacity for ``year`` in an A71 document, keyed by production-unit mRID.

    A unit without a value for ``year`` is not in the list for that year (for example a unit
    closed the year before).
    """
    return {
        mrid: by_year[year]
        for mrid, by_year in parse_unit_periods(xml_bytes).items()
        if year in by_year
    }


def _describe(unit: Unit) -> list:
    return [unit.name, unit.psr, unit.capacity_mw]


def unit_list_changes(xml_bytes: bytes, year: int) -> dict:
    """What the unit list cannot date (R3): units of the four technologies that appear,
    disappear or change capacity between ``year - 1`` and ``year``, and units listed at 0 MW.

    The list has no commissioning or decommissioning dates, so each listed unit counts for the
    whole year. These are the units for which that rule may be wrong: to investigate (for
    example Landivisiau, new in the 2022 list, dated from 2022-03-31 by RTE).
    """
    periods = parse_unit_periods(xml_bytes)
    kept = {m: v for m, v in periods.items() if any(u.psr in TECHNOLOGY_OF_PSR for u in v.values())}
    has_previous = any(year - 1 in v for v in kept.values())
    return {
        "previous_year_in_file": has_previous,
        "new_in_year": sorted(
            _describe(v[year]) for v in kept.values() if year in v and year - 1 not in v
        )
        if has_previous
        else None,
        "absent_in_year": sorted(
            _describe(v[year - 1]) for v in kept.values() if year - 1 in v and year not in v
        ),
        "capacity_changed": sorted(
            [v[year].name, v[year].psr, v[year - 1].capacity_mw, v[year].capacity_mw]
            for v in kept.values()
            if year in v and year - 1 in v and v[year].capacity_mw != v[year - 1].capacity_mw
        ),
        "zero_capacity_in_year": sorted(
            _describe(v[year]) for v in kept.values() if year in v and v[year].capacity_mw == 0
        ),
    }


def parse_installed_per_type(xml_bytes: bytes, year: int) -> dict[str, float]:
    """Installed capacity per production type (A68) for ``year``: {psrType: MW}."""
    root = _parse_xml(xml_bytes)
    totals: dict[str, float] = {}
    for series in _children(root, "TimeSeries"):
        psr = _text(series, "MktPSRType/psrType")
        for period in _children(series, "Period"):
            if parse_time(_text(period, "timeInterval/start")) == year_start_utc(year):
                if psr in totals:
                    raise ValueError(f"production type {psr} has two capacities for {year}")
                totals[psr] = float(_text(period, "Point/quantity"))
    return totals


def capacity_coverage(units: dict[str, Unit], per_type: dict[str, float] | None) -> dict:
    """How much of ENTSO-E's per-type capacity the per-unit list covers, per technology.

    Reported, never corrected: a list larger than the per-type total (coal in 2022) means the
    two ENTSO-E sources disagree, and that stays an open question.
    """
    coverage = {}
    for psr, tech in TECHNOLOGY_OF_PSR.items():
        listed = math.fsum(u.capacity_mw for u in units.values() if u.psr == psr)
        total = None if per_type is None else per_type.get(psr)
        if total is None:
            status = "no per-type capacity to compare with"
        elif listed > total:
            status = "UNRESOLVED: listed units exceed the per-type total; the sources disagree"
        else:
            status = f"listed units cover {listed / total:.0%} of the per-type total"
        coverage[tech] = {
            "listed_mw": listed,
            "per_type_mw": total,
            "unlisted_mw": None if total is None else total - listed,
            "status": status,
        }
    return coverage


# ------------------------------------------------------------------------- outage records


@dataclass(frozen=True)
class Block:
    """Available capacity ``available_mw`` during [start, end)."""

    start: datetime
    end: datetime
    available_mw: float


@dataclass(frozen=True)
class OutageRecord:
    """One TimeSeries of one revision of one outage event."""

    event_id: str
    revision: int
    doc_type: str  # A80 generation unit, A77 production unit
    status: str | None
    business_type: str  # A53 planned, A54 forced
    psr: str | None  # None if the record gives no production type: the unit list decides
    production_unit_id: str
    production_unit_name: str | None  # absent in some 2019 records
    generation_unit_id: str | None  # None for A77 records
    generation_unit_name: str | None
    nominal_mw: float | None
    blocks: tuple[Block, ...]
    reasons: tuple[tuple[str | None, str], ...] = field(default=())

    @property
    def declared_modulation(self) -> bool:
        return any(MODULATION.search(text) for _, text in self.reasons)


def curve_blocks(period, curve_type: str) -> list[Block]:
    """Step blocks of one Available_Period.

    A03 (variable-sized blocks): the point at position k holds from start + (k - 1) * resolution
    until the next point's start, and the last point until the end of the period.
    A01 (fixed-sized blocks): the point at position k holds for exactly one resolution step.
    """
    start = parse_time(_text(period, "timeInterval/start"))
    end = parse_time(_text(period, "timeInterval/end"))
    step = timedelta(minutes=resolution_minutes(_text(period, "resolution")))
    points = sorted(
        (int(_text(p, "position")), float(_text(p, "quantity"))) for p in _children(period, "Point")
    )
    if not points:
        raise ValueError("Available_Period without points")
    positions = [pos for pos, _ in points]
    if len(set(positions)) != len(positions) or positions[0] < 1:
        raise ValueError(f"invalid point positions {positions}")
    blocks = []
    for i, (pos, quantity) in enumerate(points):
        b0 = start + (pos - 1) * step
        if curve_type == "A03":
            b1 = start + (points[i + 1][0] - 1) * step if i + 1 < len(points) else end
        elif curve_type == "A01":
            b1 = b0 + step
        else:
            raise ValueError(f"unsupported curveType {curve_type!r}")
        if not start <= b0 < b1 <= end:
            raise ValueError(f"block {b0}..{b1} outside its period {start}..{end}")
        blocks.append(Block(b0, b1, quantity))
    return blocks


def parse_outage_document(xml_bytes: bytes) -> list[OutageRecord]:
    """All records (one per TimeSeries) of one Unavailability_MarketDocument."""
    root = _parse_xml(xml_bytes)
    if _local(root.tag) != "Unavailability_MarketDocument":
        raise ValueError(f"not an outage document: <{_local(root.tag)}>")
    doc_type = _text(root, "type")
    if doc_type not in ("A80", "A77"):
        raise ValueError(f"unexpected outage document type {doc_type!r}")
    reasons = tuple(
        (_text(r, "code", required=False), _text(r, "text", required=False) or "")
        for r in _children(root, "Reason")
    )
    prefix = "production_RegisteredResource"
    resource = f"{prefix}.pSRType.powerSystemResources"
    records = []
    for series in _children(root, "TimeSeries"):
        unit = _text(series, "quantity_Measure_Unit.name")
        if unit != "MAW":  # MAW is the ENTSO-E code for megawatt
            raise ValueError(f"unexpected quantity unit {unit!r}")
        curve_type = _text(series, "curveType")
        nominal = _text(series, f"{resource}.nominalP", required=False)
        records.append(
            OutageRecord(
                event_id=_text(root, "mRID"),
                revision=int(_text(root, "revisionNumber")),
                doc_type=doc_type,
                status=_text(root, "docStatus/value", required=False),
                business_type=_text(series, "businessType"),
                # Optional: eight 2019 records (SPEM pointe, a unit not in the 2019 list) give
                # neither type, name nor nominal power. The technology comes from the unit list
                # anyway (step 1); when present, the type is only checked against the list.
                psr=_text(series, f"{prefix}.pSRType.psrType", required=False),
                production_unit_id=_text(series, f"{prefix}.mRID"),
                production_unit_name=_text(series, f"{prefix}.name", required=False),
                generation_unit_id=_text(series, f"{resource}.mRID", required=False),
                generation_unit_name=_text(series, f"{resource}.name", required=False),
                nominal_mw=None if nominal is None else float(nominal),
                blocks=tuple(
                    b
                    for period in _children(series, "Available_Period")
                    for b in curve_blocks(period, curve_type)
                ),
                reasons=reasons,
            )
        )
    return records


def read_outage_file(path: Path) -> list[OutageRecord]:
    """Records of one downloaded file: a ZIP of XML documents, or one XML document.

    A document that cannot be read stops the run with the file and document named, so it can
    be inspected (the data are never edited to make them pass).
    """
    if path.suffix != ".zip":
        try:
            return parse_outage_document(path.read_bytes())
        except ValueError as error:
            raise ValueError(f"{path}: {error}") from error
    records = []
    with zipfile.ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            try:
                records.extend(parse_outage_document(archive.read(name)))
            except ValueError as error:
                raise ValueError(f"{path} (document {name}): {error}") from error
    return records


def _parse_xml(xml_bytes: bytes):
    return ET.fromstring(xml_bytes)


# -------------------------------------------------------------------------- cleaning (step 2)


def latest_revisions(records: list[OutageRecord]) -> tuple[list[OutageRecord], dict]:
    """Keep the latest revision of each event; drop events whose latest revision is cancelled
    or withdrawn (v6 section 6 step 2).

    Monthly downloads are paged with overlapping pages, so the same (event, revision) can be
    read several times. Exact copies are merged; two different contents under the same
    (event, revision) are an error, because we could not tell which one is right.
    """
    by_version: dict[tuple[str, int], tuple[OutageRecord, ...]] = {}
    grouped: dict[tuple[str, int], list[OutageRecord]] = defaultdict(list)
    for record in records:
        if record.status not in ACTIVE_STATUSES | DROPPED_STATUSES:
            raise ValueError(f"event {record.event_id}: unknown docStatus {record.status!r}")
        grouped[(record.event_id, record.revision)].append(record)
    copies = 0
    for key, group in grouped.items():
        # A document with several TimeSeries gives several records; a duplicated page gives
        # the same records again. Deduplicate while keeping the TimeSeries order.
        unique = tuple(dict.fromkeys(group))
        copies += len(group) - len(unique)
        by_version[key] = unique
    latest: dict[str, int] = {}
    for event_id, revision in by_version:
        latest[event_id] = max(revision, latest.get(event_id, revision))
    kept, dropped = [], 0
    for event_id, revision in latest.items():
        version = by_version[(event_id, revision)]
        statuses = {r.status for r in version}
        if len(statuses) != 1:
            raise ValueError(f"event {event_id} revision {revision}: mixed statuses {statuses}")
        if statuses <= DROPPED_STATUSES:
            dropped += 1
            continue
        kept.extend(version)
    audit = {
        "records_read": len(records),
        "duplicate_copies_merged": copies,
        "events": len(latest),
        "events_dropped_cancelled_or_withdrawn": dropped,
        "events_kept": len(latest) - dropped,
        "older_revisions_ignored": len(by_version) - len(latest),
    }
    return kept, audit


# ------------------------------------------------------------------- reconstruction (step 3)


def _minute_slice(block: Block, t0: datetime, n: int) -> slice | None:
    """Indices of the minute grid [t0, t0 + n minutes) covered by ``block``, or None."""
    i0 = (block.start - t0) / MINUTE
    i1 = (block.end - t0) / MINUTE
    if i0 != math.floor(i0) or i1 != math.floor(i1):
        raise ValueError(f"block {block.start}..{block.end} is not on whole minutes")
    i0, i1 = max(0, int(i0)), min(n, int(i1))
    return slice(i0, i1) if i1 > i0 else None


def production_unit_availability(
    unit: Unit, records: list[OutageRecord], t0: datetime, n: int
) -> np.ndarray:
    """Available capacity a_u (MW) of one production unit on the minute grid [t0, t0 + n min).

    **Proposed rule (not yet approved), replacing v6 section 6 step 3 for A80 records.**
    Outages are reported per generation unit g, capacities per production unit u, and the
    files do not say how many generation units a production unit has. v6 step 3 applied to u
    would let one tripped 167 MW gas turbine set the whole 796 MW DK6 plant to zero. So:

    - each generation unit's shortfall is s_g(t) = max over its active events e of
      (P_g - avail_e(t)), floored at 0, where P_g is the event's nominalP. Events on the same
      machine are not additive: the most restrictive one applies, as in v6;
    - shortfalls of different machines add up: a_u(t) = P_u - sum_g s_g(t);
    - a production-unit (A77) event caps a_u(t) at its available capacity, as in v6;
    - the result is clipped to [0, P_u].

    When u is a single generation unit with P_g = P_u (every nuclear unit in the sample), this
    gives the same value as v6 step 3. When P_g differs from P_u it does not; such units are
    listed in the audit.
    """
    p_u = unit.capacity_mw
    shortfall = np.zeros(n)
    generation_units = sorted({r.generation_unit_id for r in records if r.generation_unit_id})
    for g in generation_units:
        s_g = np.zeros(n)
        for record in (r for r in records if r.generation_unit_id == g):
            if record.nominal_mw is None:
                # No safe default: P_g sets the shortfall. Stop, naming the record.
                raise ValueError(
                    f"event {record.event_id}: generation unit {g} of listed unit "
                    f"{unit.name} ({unit.mrid}) has no nominalP"
                )
            for block in record.blocks:
                s = _minute_slice(block, t0, n)
                if s is not None:
                    s_g[s] = np.maximum(s_g[s], max(0.0, record.nominal_mw - block.available_mw))
        shortfall += s_g
    avail = p_u - shortfall
    for record in (r for r in records if r.generation_unit_id is None):
        for block in record.blocks:
            s = _minute_slice(block, t0, n)
            if s is not None:
                avail[s] = np.minimum(avail[s], block.available_mw)
    return np.clip(avail, 0.0, p_u)


def nominal_mismatches(unit: Unit, records: list[OutageRecord]) -> tuple | None:
    """(name, P_u, sum of observed P_g, number of generation units) if they differ by > 1 MW.

    A difference is expected for a split unit when not every machine had an outage in the
    window; for a single generation unit it means the two sources disagree on its capacity.
    """
    nominal = {
        r.generation_unit_id: r.nominal_mw
        for r in records
        if r.generation_unit_id and r.nominal_mw is not None
    }  # a missing one stops later
    if not nominal or abs(sum(nominal.values()) - unit.capacity_mw) <= 1.0:
        return None
    return (unit.name, unit.capacity_mw, sum(nominal.values()), len(nominal))


def half_hour_grid(start: datetime, end: datetime) -> tuple[pd.DatetimeIndex, int]:
    """Half-hour labels of [start, end) and the number of minutes."""
    minutes = (end - start) / MINUTE
    if minutes <= 0 or minutes % HALF_HOUR_MINUTES:
        raise ValueError("the window must be a positive whole number of half-hours")
    labels = pd.date_range(start, end, freq="30min", inclusive="left")
    return labels, int(minutes)


def reconstruct(
    units: dict[str, Unit],
    records: list[OutageRecord],
    start: datetime,
    end: datetime,
    exclude_declared_modulation: bool = False,
) -> tuple[pd.DataFrame, dict]:
    """Half-hourly available capacity per technology of the listed units (step 4).

    ``records`` must already be cleaned (``latest_revisions``). Only units in ``units`` count
    (step 1): an event for a unit not in the list (for example the closed Cordemais 3 oil unit
    in the 2022 sample) is ignored and reported. Units of other production types are ignored.
    """
    labels, n = half_hour_grid(start, end)
    by_unit: dict[str, list[OutageRecord]] = defaultdict(list)
    absent, excluded_modulation = defaultdict(int), []
    psr_mismatch = set()
    incomplete = {"listed_units": defaultdict(int), "unlisted_units": defaultdict(int)}
    for record in records:
        listed = record.production_unit_id in units
        if listed and units[record.production_unit_id].psr not in TECHNOLOGY_OF_PSR:
            continue
        for name, missing in (
            ("psrType", record.psr is None),
            ("name", record.production_unit_name is None),
            ("nominalP", record.nominal_mw is None),
        ):
            if missing:
                incomplete["listed_units" if listed else "unlisted_units"][name] += 1
        if not listed:
            label = record.production_unit_name or record.production_unit_id
            absent[f"{label} ({record.psr or 'type not given'})"] += 1
            continue
        unit = units[record.production_unit_id]
        if record.psr is not None and record.psr != unit.psr:
            psr_mismatch.add((unit.name, unit.psr, record.psr))
        if exclude_declared_modulation and record.declared_modulation:
            excluded_modulation.append(record)
            continue
        by_unit[record.production_unit_id].append(record)

    totals = {tech: np.zeros(n) for tech in TECHNOLOGIES}
    excluded_types: dict[str, float] = defaultdict(float)
    for unit in units.values():
        if unit.psr not in TECHNOLOGY_OF_PSR:
            excluded_types[unit.psr] += unit.capacity_mw  # R4: listed, but in no column
    installed = dict.fromkeys(TECHNOLOGIES, 0.0)
    n_units = dict.fromkeys(TECHNOLOGIES, 0)
    split_units, mismatches = [], []
    for mrid, unit in sorted(units.items()):
        tech = TECHNOLOGY_OF_PSR.get(unit.psr)
        if tech is None:
            continue
        unit_records = by_unit.get(mrid, [])
        if len({r.generation_unit_id for r in unit_records if r.generation_unit_id}) > 1:
            split_units.append(unit.name)
        if (mismatch := nominal_mismatches(unit, unit_records)) is not None:
            mismatches.append(mismatch)
        totals[tech] += production_unit_availability(unit, unit_records, start, n)
        installed[tech] += unit.capacity_mw
        n_units[tech] += 1

    # Mean of the minute series over each half-hour: the energy-equivalent capacity (R5).
    frame = pd.DataFrame({"ts_utc": labels, "interval_end_utc": labels + pd.Timedelta("30min")})
    for tech in TECHNOLOGIES:
        frame[tech] = totals[tech].reshape(-1, HALF_HOUR_MINUTES).mean(axis=1)

    local_month = frame["ts_utc"].dt.tz_convert(PARIS).dt.month
    audit = {
        "definition": DEFINITIONS[exclude_declared_modulation],
        "time_convention": TIME_CONVENTION,
        "window_utc": [start.isoformat(), end.isoformat()],
        "listed_units": n_units,
        "listed_installed_mw": installed,
        "excluded_production_types_mw": dict(sorted(excluded_types.items())),
        "mean_availability_mw": {t: float(frame[t].mean()) for t in TECHNOLOGIES},
        # Mean available capacity over listed capacity, for the window: an energy ratio, like
        # EDF's Kd, but of *reported* availability (see KD_NOTE).
        "reported_availability_coefficient": {
            t: (float(frame[t].mean()) / installed[t] if installed[t] else None)
            for t in TECHNOLOGIES
        },
        "events_active_by_month": events_by_month(
            [r for rs in by_unit.values() for r in rs], units, start, end
        ),
        "monthly_mean_mw": {
            t: {int(m): float(v) for m, v in frame[t].groupby(local_month).mean().items()}
            for t in TECHNOLOGIES
        },
        "events_for_units_not_in_list": dict(sorted(absent.items())),
        "units_split_into_generation_units": sorted(split_units),
        "nominal_vs_listed_capacity_mismatches": sorted(mismatches),
        "psr_mismatches_unit_vs_event": sorted(psr_mismatch),
        # Cleaned records missing a field, for listed units of the four technologies or for
        # unlisted units. A listed generation unit without nominalP stops the run instead.
        "incomplete_records": {k: dict(sorted(v.items())) for k, v in incomplete.items()},
        "declared_modulation_events_excluded": sorted(
            {f"{r.production_unit_name} {r.event_id}" for r in excluded_modulation}
        ),
        "exclude_declared_modulation": exclude_declared_modulation,
    }
    return frame, audit


def events_by_month(
    records: list[OutageRecord], units: dict[str, Unit], start: datetime, end: datetime
) -> dict:
    """Number of outage events active at some point of each Paris month, per technology.

    A coverage check: a month with no events at all for a technology is suspicious (a missing
    download) rather than a month of perfect availability.
    """
    # Bins: [start, first Paris month start after it), ..., [last month start, end).
    inner = [
        m.to_pydatetime()
        for m in pd.date_range(start.astimezone(PARIS), end.astimezone(PARIS), freq="MS")
        if start < m < end
    ]
    bounds = [start, *inner, end]
    labels = [b.astimezone(PARIS).month for b in bounds[:-1]]
    counts = {t: dict.fromkeys(labels, 0) for t in TECHNOLOGIES}
    for record in records:
        tech = TECHNOLOGY_OF_PSR.get(units[record.production_unit_id].psr)
        for i, month in enumerate(labels):
            if any(b.start < bounds[i + 1] and b.end > bounds[i] for b in record.blocks):
                counts[tech][month] += 1
    return counts


def declared_modulation_events(records: list[OutageRecord], units: dict[str, Unit]) -> list[str]:
    """Listed-unit events whose reason text says modulation, as 'unit event-id' strings."""
    return sorted(
        {
            f"{r.production_unit_name} {r.event_id}"
            for r in records
            if r.production_unit_id in units and r.declared_modulation
        }
    )


# --------------------------------------------------------------- units below 100 MW (step 5)


def small_unit_top_up(listed_mw: float, aggregate_mw: float, factor: float) -> float:
    """Constant availability (MW) of the units missing from the per-unit list.

    v6 section 6 step 5: (aggregate installed capacity - sum of listed units) times an
    assumed availability factor, the same in both years. A negative remainder means the two
    capacity sources disagree (the per-unit list holds more than the aggregate); that must be
    resolved in the sourced capacities, not hidden by flooring at zero.
    """
    if not 0.0 <= factor <= 1.0:
        raise ValueError(f"availability factor must be in [0, 1], not {factor}")
    remainder = aggregate_mw - listed_mw
    if remainder < 0:
        raise ValueError(
            f"aggregate capacity {aggregate_mw:.0f} MW is below the listed units' "
            f"{listed_mw:.0f} MW; the capacity sources disagree"
        )
    return factor * remainder


# ------------------------------------------------------------------------------------ CLI


def _files(folder: Path, suffixes: tuple[str, ...]) -> list[Path]:
    return sorted(p for p in folder.glob("*") if p.suffix in suffixes) if folder.is_dir() else []


def download_coverage(folder: Path, year: int) -> dict:
    """Per Paris month of one outage dataset: pages on disk and whether paging finished.

    The downloader asks for pages until the API answers "no data", so a month whose last
    request in the manifest is "no data" was read to the end. A missing month, or one that did
    not end that way, may be incomplete.
    """
    labels = [f"{year}{m:02d}" for m in range(1, 13)]
    pages = {label: len(list(folder.glob(f"*_{label}_offset*"))) for label in labels}
    manifest_path = folder / "manifest.json"
    if not manifest_path.exists():
        return {"manifest": "missing", "pages": pages, "months_not_confirmed_complete": labels}
    last_outcome, missing_files = {}, defaultdict(list)
    for request in json.loads(manifest_path.read_text())["requests"]:
        # periodStart is a UTC stamp; its Paris month is the downloader's label.
        moment = datetime.strptime(request["periodStart"], "%Y%m%d%H%M").replace(tzinfo=UTC)
        label = moment.astimezone(PARIS).strftime("%Y%m")
        last_outcome[label] = request["outcome"]
        if "file" in request and not (folder / request["file"]).exists():
            missing_files[label].append(request["file"])  # listed in the manifest, not on disk
    unconfirmed = [
        label for label in labels if last_outcome.get(label) != "no data" or label in missing_files
    ]
    return {
        "manifest": "read",
        "pages": pages,
        "months_not_confirmed_complete": unconfirmed,
        "manifest_files_missing_on_disk": {k: len(v) for k, v in missing_files.items()},
    }


def build_year(
    year: int,
    data_root: Path,
    exclude_declared_modulation: bool = False,
    capacities: dict | None = None,
    factor: float | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Availability of the Paris calendar year ``year`` from the downloader's folders.

    The frame holds the listed units only, unless a sourced small-unit top-up is applied (then
    ``audit["small_units"]`` is filled). The audit keeps every unresolved discrepancy as found.
    """
    unit_files = _files(data_root / "installed_per_unit" / str(year), (".xml",))
    if len(unit_files) != 1:
        raise FileNotFoundError(
            f"expected one installed_per_unit XML for {year} under {data_root}, "
            f"found {len(unit_files)}; run the downloader first"
        )
    unit_xml = unit_files[0].read_bytes()
    units = parse_installed_units(unit_xml, year)
    type_files = _files(data_root / "installed_per_type" / str(year), (".xml",))
    per_type = parse_installed_per_type(type_files[0].read_bytes(), year) if type_files else None
    records, coverage = [], {}
    for dataset in ("outages_generation", "outages_production"):
        folder = data_root / dataset / str(year)
        paths = _files(folder, (".zip", ".xml"))
        if not paths:
            raise FileNotFoundError(f"no {dataset} files for {year} in {folder}")
        coverage[dataset] = download_coverage(folder, year)
        for path in paths:
            records.extend(read_outage_file(path))
    cleaned, cleaning = latest_revisions(records)
    window = (year_start_utc(year), year_start_utc(year + 1))
    frame, audit = reconstruct(units, cleaned, *window, exclude_declared_modulation)
    # The other R2 variant, for its coefficients only (nuclear validation against Kd).
    _, other = reconstruct(units, cleaned, *window, not exclude_declared_modulation)
    audit = {
        "year": year,
        "result_status": (
            "diagnostic: commissioning and decommissioning dates are not applied "
            "(R3), and fossil columns cover listed units only unless a sourced "
            "small-unit top-up is applied"
        ),
        "cleaning": cleaning,
        "download_coverage": coverage,
        "declared_modulation_events": declared_modulation_events(cleaned, units),
        **audit,
        "other_r2_variant": {
            "definition": other["definition"],
            "reported_availability_coefficient": other["reported_availability_coefficient"],
            "monthly_mean_mw": {"nucleaire": other["monthly_mean_mw"]["nucleaire"]},
        },
        "kd_comparison_note": KD_NOTE,
        # Kept as found, never corrected here (owner decision, 2026-11-30).
        "unresolved": {
            "capacity_coverage": capacity_coverage(units, per_type),
            "unit_list_changes": unit_list_changes(unit_xml, year),
            "commissioning_dates": "not in the unit list; every listed unit counts all year (R3)",
        },
        "small_units": None,
    }
    if factor is not None:
        if capacities is None:
            raise ValueError("a small-unit factor needs the sourced aggregate capacities")
        top_up = {}
        for tech, name in CAPACITY_NAME.items():
            if (year, name) not in capacities:
                raise ValueError(f"no sourced {name} capacity for {year}")
            top_up[tech] = small_unit_top_up(
                audit["listed_installed_mw"][tech], capacities[(year, name)], factor
            )
            frame[tech] += top_up[tech]
        audit["small_units"] = {"factor": factor, "top_up_mw": top_up}
    return frame, audit


def _utc_text(times: pd.Series) -> pd.Series:
    """'2019-01-10T00:30:00Z': the trailing Z states UTC in the file itself (R5)."""
    return times.dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def write_outputs(
    frame: pd.DataFrame, audit: dict, out: Path, year: int, suffix: str
) -> list[Path]:
    """Write the audit and the half-hourly series; returns the paths written.

    Without a small-unit top-up, the fossil columns are renamed ``<tech>_listed_units``: such a
    file is for nuclear validation and diagnostics, and ``run.py`` cannot read it by mistake
    (it needs columns named nucleaire, gaz, charbon, fioul). Only a run with a sourced top-up
    writes ``availability_<year>.csv`` in the run.py format.
    """
    out.mkdir(parents=True, exist_ok=True)
    table = frame.assign(
        ts_utc=_utc_text(frame["ts_utc"]), interval_end_utc=_utc_text(frame["interval_end_utc"])
    )
    written = []
    if audit["small_units"] is None:
        path = out / f"listed_units_availability_{year}{suffix}.csv"
        table.rename(columns={t: f"{t}_listed_units" for t in CAPACITY_NAME}).to_csv(
            path, index=False, float_format="%.3f"
        )
    else:
        path = out / f"availability_{year}{suffix}.csv"
        table.to_csv(path, index=False, float_format="%.3f")
    written.append(path)
    audit_path = out / f"availability_{year}{suffix}_audit.json"
    audit_path.write_text(json.dumps(audit, indent=2, default=str))
    written.append(audit_path)
    return written


def main(argv: list[str] | None = None) -> int:
    from src.adequacy.inputs import load_capacities

    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--data-root", type=Path, default=Path("data/entsoe"))
    ap.add_argument("--out", type=Path, default=Path("results/entsoe_availability"))
    ap.add_argument("--exclude-declared-modulation", action="store_true")
    ap.add_argument("--small-units-capacities", type=Path)
    ap.add_argument("--small-units-factor", type=float)
    args = ap.parse_args(argv)
    if (args.small_units_factor is None) != (args.small_units_capacities is None):
        ap.error("--small-units-factor and --small-units-capacities go together")
    try:
        capacities = (
            load_capacities(args.small_units_capacities) if args.small_units_capacities else None
        )
        frame, audit = build_year(
            args.year,
            args.data_root,
            args.exclude_declared_modulation,
            capacities,
            args.small_units_factor,
        )
    except (FileNotFoundError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    suffix = "_no_modulation" if args.exclude_declared_modulation else ""
    written = write_outputs(frame, audit, args.out, args.year, suffix)
    coefficient = audit["reported_availability_coefficient"]["nucleaire"]
    unconfirmed = {
        d: c["months_not_confirmed_complete"]
        for d, c in audit["download_coverage"].items()
        if c["months_not_confirmed_complete"]
    }
    print(f"wrote {', '.join(str(p) for p in written)}")
    print(f"nuclear reported availability coefficient {coefficient:.3f} ({audit['definition']})")
    print(
        "small-unit top-up: "
        + (
            "applied"
            if audit["small_units"]
            else "NOT applied (fossil columns cover listed units only)"
        )
    )
    if unconfirmed:
        print(f"WARNING: months not confirmed complete in the download: {unconfirmed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
