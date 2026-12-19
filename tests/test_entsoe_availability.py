"""Tests of the ENTSO-E availability reconstruction, on synthetic XML shaped like the real files.

The field names and namespaces copy the owner's January 2019 / December 2022 sample. No real
data is used: values are invented so that every expected number can be checked by hand.
"""

import io
import json
import zipfile
from datetime import UTC, datetime, timedelta

import pandas as pd
import pytest

from src.adequacy import entsoe_availability as ea
from src.adequacy.inputs import load_availability

OUTAGE_NS = "urn:iec62325.351:tc57wg16:451-6:outagedocument:3:0"
UNITS_NS = "urn:iec62325.351:tc57wg16:451-6:generationloaddocument:3:0"
T0 = datetime(2019, 1, 10, 0, 0, tzinfo=UTC)


def stamp(t: datetime) -> str:
    return t.strftime("%Y-%m-%dT%H:%MZ")


def outage_xml(
    event="EV1",
    revision=1,
    doc_type="A80",
    status=None,
    unit="PU1",
    unit_name="UNIT 1",
    psr="B14",
    gen="GU1",
    gen_name="UNIT 1 G",
    nominal=1000.0,
    start=T0,
    end=T0 + timedelta(hours=2),
    points=((1, 0.0),),
    resolution="PT1M",
    curve="A03",
    reason=("B18", ""),
) -> bytes:
    """One Unavailability_MarketDocument with one TimeSeries and one Available_Period."""
    status_xml = f"<docStatus><value>{status}</value></docStatus>" if status else ""
    resource = (
        f"<production_RegisteredResource.pSRType.powerSystemResources.mRID>{gen}"
        "</production_RegisteredResource.pSRType.powerSystemResources.mRID>"
        f"<production_RegisteredResource.pSRType.powerSystemResources.name>{gen_name}"
        "</production_RegisteredResource.pSRType.powerSystemResources.name>"
        if gen
        else ""
    )
    psr_xml = (
        f"<production_RegisteredResource.pSRType.psrType>{psr}"
        "</production_RegisteredResource.pSRType.psrType>"
        if psr
        else ""
    )
    point_xml = "".join(
        f"<Point><position>{p}</position><quantity>{q}</quantity></Point>" for p, q in points
    )
    reason_xml = (
        f"<Reason><code>{reason[0]}</code><text>{reason[1]}</text></Reason>" if reason else ""
    )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Unavailability_MarketDocument xmlns="{OUTAGE_NS}">
  <mRID>{event}</mRID><revisionNumber>{revision}</revisionNumber><type>{doc_type}</type>
  {status_xml}
  <TimeSeries>
    <mRID>1</mRID><businessType>A53</businessType>
    <quantity_Measure_Unit.name>MAW</quantity_Measure_Unit.name><curveType>{curve}</curveType>
    <production_RegisteredResource.mRID>{unit}</production_RegisteredResource.mRID>
    <production_RegisteredResource.name>{unit_name}</production_RegisteredResource.name>
    {psr_xml}
    {resource}
    <production_RegisteredResource.pSRType.powerSystemResources.nominalP>{nominal}</production_RegisteredResource.pSRType.powerSystemResources.nominalP>
    <Available_Period>
      <timeInterval><start>{stamp(start)}</start><end>{stamp(end)}</end></timeInterval>
      <resolution>{resolution}</resolution>{point_xml}
    </Available_Period>
  </TimeSeries>
  {reason_xml}
</Unavailability_MarketDocument>""".encode()


def units_xml(rows) -> bytes:
    """A71 document; rows are (mrid, name, psr, [(period_start_utc, capacity), ...])."""
    series = []
    for mrid, name, psr, periods in rows:
        period_xml = "".join(
            f"<Period><timeInterval><start>{s}</start><end>x</end></timeInterval>"
            f"<resolution>P1Y</resolution><Point><position>1</position>"
            f"<quantity>{q}</quantity></Point></Period>"
            for s, q in periods
        )
        series.append(
            f"<TimeSeries><registeredResource.mRID>{mrid}</registeredResource.mRID>"
            f"<registeredResource.name>{name}</registeredResource.name>"
            f"<MktPSRType><psrType>{psr}</psrType></MktPSRType>{period_xml}</TimeSeries>"
        )
    return (
        f'<GL_MarketDocument xmlns="{UNITS_NS}"><type>A71</type>'
        f"{''.join(series)}</GL_MarketDocument>"
    ).encode()


def unit(capacity=1000.0, psr="B14", mrid="PU1", name="UNIT 1"):
    return {mrid: ea.Unit(mrid, name, psr, capacity)}


def run(units, documents, hours=4, **kwargs):
    records = [r for d in documents for r in ea.parse_outage_document(d)]
    kept, _ = ea.latest_revisions(records)
    return ea.reconstruct(units, kept, T0, T0 + timedelta(hours=hours), **kwargs)


# ------------------------------------------------------------------------ installed units


def test_installed_units_take_the_period_starting_on_1_january_paris():
    xml = units_xml(
        [
            ("U1", "CATTENOM 3", "B14", [("2017-12-31T23:00Z", 1300), ("2018-12-31T23:00Z", 1310)]),
            ("U2", "CLOSED", "B05", [("2017-12-31T23:00Z", 600)]),  # no 2019 value: not listed
        ]
    )
    units = ea.parse_installed_units(xml, 2019)
    assert list(units) == ["U1"]
    assert units["U1"].capacity_mw == pytest.approx(1310)
    assert units["U1"].psr == "B14"


def test_installed_units_reject_two_values_for_one_year():
    xml = units_xml([("U1", "X", "B14", [("2018-12-31T23:00Z", 1), ("2018-12-31T23:00Z", 2)])])
    with pytest.raises(ValueError, match="two capacities"):
        ea.parse_installed_units(xml, 2019)


def test_year_start_is_paris_midnight():
    assert ea.year_start_utc(2022) == datetime(2021, 12, 31, 23, 0, tzinfo=UTC)


# ---------------------------------------------------------------------------- step curves


def test_a03_points_hold_until_the_next_point():
    # The real PROVENCE 4 shape: 0 MW, then a ramp near the end of the period.
    doc = outage_xml(points=((1, 0), (91, 15), (106, 40)), end=T0 + timedelta(hours=2))
    blocks = ea.parse_outage_document(doc)[0].blocks
    assert [(b.start - T0, b.end - T0) for b in blocks] == [
        (timedelta(0), timedelta(minutes=90)),
        (timedelta(minutes=90), timedelta(minutes=105)),
        (timedelta(minutes=105), timedelta(hours=2)),
    ]
    assert [b.available_mw for b in blocks] == pytest.approx([0, 15, 40])


def test_a01_points_hold_one_step_and_hour_resolution_is_read():
    doc = outage_xml(points=((1, 5), (2, 7)), resolution="PT1H", curve="A01")
    blocks = ea.parse_outage_document(doc)[0].blocks
    assert [(b.start - T0, b.end - T0) for b in blocks] == [
        (timedelta(0), timedelta(hours=1)),
        (timedelta(hours=1), timedelta(hours=2)),
    ]


def test_unknown_curve_type_is_rejected():
    with pytest.raises(ValueError, match="curveType"):
        ea.parse_outage_document(outage_xml(curve="A99"))


def test_a77_record_has_no_generation_unit():
    record = ea.parse_outage_document(outage_xml(doc_type="A77", gen=None, nominal=446))[0]
    assert record.generation_unit_id is None
    assert record.nominal_mw == pytest.approx(446)


# ------------------------------------------------------------------------------- cleaning


def records(*docs):
    return [r for d in docs for r in ea.parse_outage_document(d)]


def test_latest_revision_wins_and_page_copies_are_merged():
    old = outage_xml(revision=1, points=((1, 0),))
    new = outage_xml(revision=2, points=((1, 500),))
    kept, audit = ea.latest_revisions(records(old, new, new))  # `new` read twice (page overlap)
    assert [r.revision for r in kept] == [2]
    assert audit["duplicate_copies_merged"] == 1
    assert audit["older_revisions_ignored"] == 1


def test_event_cancelled_in_its_latest_revision_is_dropped_entirely():
    kept, audit = ea.latest_revisions(
        records(outage_xml(revision=1), outage_xml(revision=2, status="A09"))
    )
    assert kept == []
    assert audit["events_dropped_cancelled_or_withdrawn"] == 1


def test_conflicting_copies_of_one_revision_are_not_silently_merged():
    with pytest.raises(ValueError, match="mixed statuses"):
        ea.latest_revisions(records(outage_xml(), outage_xml(status="A13")))


def test_unknown_status_is_rejected():
    with pytest.raises(ValueError, match="unknown docStatus"):
        ea.latest_revisions(records(outage_xml(status="A99")))


# ------------------------------------------------------------- reconstruction, v6 step 3


def test_unit_without_events_is_fully_available():
    frame, _ = run(unit(1000), [], hours=1)
    assert len(frame) == 2
    assert frame["nucleaire"].tolist() == pytest.approx([1000, 1000])


def test_outage_on_whole_minutes_gives_exact_half_hour_means():
    # 0 MW from 00:10 to 01:00: first half-hour = (10*1000 + 20*0) / 30.
    doc = outage_xml(start=T0 + timedelta(minutes=10), end=T0 + timedelta(hours=1))
    frame, _ = run(unit(1000), [doc], hours=2)
    assert frame["nucleaire"].tolist() == pytest.approx([1000 / 3, 0, 1000, 1000])


def test_overlapping_events_take_the_most_restrictive_and_never_exceed_capacity():
    a = outage_xml(event="A", points=((1, 600),), end=T0 + timedelta(hours=1))
    b = outage_xml(
        event="B", points=((1, 300),), start=T0 + timedelta(minutes=30), end=T0 + timedelta(hours=1)
    )
    above = outage_xml(event="C", points=((1, 1500),), start=T0 + timedelta(hours=1))
    frame, _ = run(unit(1000), [a, b, above], hours=2)
    assert frame["nucleaire"].tolist() == pytest.approx([600, 300, 1000, 1000])


def test_production_unit_event_caps_the_unit_like_a_generation_unit_event():
    a77 = outage_xml(doc_type="A77", gen=None, points=((1, 250),))
    frame, _ = run(unit(400, psr="B04"), [a77], hours=1)
    assert frame["gaz"].tolist() == pytest.approx([250, 250])


# ------------------------------------------------ several generation units (Proposed rule)

DK6 = {"PU": ea.Unit("PU", "DK6", "B04", 796.0)}


def dk6_event(gen, nominal, available, event, **kwargs):
    return outage_xml(
        event=event,
        unit="PU",
        unit_name="DK6",
        psr="B04",
        gen=gen,
        gen_name=gen,
        nominal=nominal,
        points=((1, available),),
        **kwargs,
    )


def test_one_tripped_turbine_does_not_take_the_whole_plant_out():
    # v6 step 3 applied to the production unit would give min(796, 0) = 0.
    # Only TG1 has an event, so nothing in the window shows DK6 has four machines: the rule
    # must not depend on how many machines happen to have outages.
    frame, audit = run(DK6, [dk6_event("TG1", 167, 0, "E1")], hours=1)
    assert frame["gaz"].tolist() == pytest.approx([629, 629])
    assert audit["nominal_vs_listed_capacity_mismatches"] == [("DK6", 796.0, 167.0, 1)]


def test_shortfalls_add_across_machines_but_not_within_one_machine():
    docs = [
        dk6_event("TG1", 167, 0, "E1"),  # TG1 short by 167
        dk6_event("TG1", 167, 100, "E2"),  # same machine, smaller shortfall: ignored
        dk6_event("TV1", 231, 131, "E3"),
    ]  # TV1 short by 100
    frame, audit = run(DK6, docs, hours=1)
    assert frame["gaz"].tolist() == pytest.approx([796 - 167 - 100] * 2)
    assert audit["units_split_into_generation_units"] == ["DK6"]


def test_overlapping_reports_on_two_machines_add_only_while_both_are_active():
    # TG1 short by 167 MW over [00:00, 01:00); TV1 short by 100 MW over [00:30, 01:30).
    docs = [
        dk6_event("TG1", 167, 0, "E1", end=T0 + timedelta(hours=1)),
        dk6_event(
            "TV1", 231, 131, "E2", start=T0 + timedelta(minutes=30), end=T0 + timedelta(minutes=90)
        ),
    ]
    frame, _ = run(DK6, docs, hours=2)
    assert frame["gaz"].tolist() == pytest.approx([796 - 167, 796 - 267, 796 - 100, 796])


def test_overlapping_reports_on_one_machine_never_add_up():
    # Two reports for the same turbine, overlapping in [00:30, 01:00): the larger shortfall
    # (167) applies there, not 167 + 67.
    docs = [
        dk6_event("TG1", 167, 0, "E1", end=T0 + timedelta(hours=1)),
        dk6_event(
            "TG1", 167, 100, "E2", start=T0 + timedelta(minutes=30), end=T0 + timedelta(minutes=90)
        ),
    ]
    frame, _ = run(DK6, docs, hours=2)
    assert frame["gaz"].tolist() == pytest.approx([629, 629, 796 - 67, 796])


def test_production_unit_event_still_caps_a_split_unit():
    docs = [
        dk6_event("TG1", 167, 0, "E1"),
        outage_xml(
            event="P",
            doc_type="A77",
            unit="PU",
            unit_name="DK6",
            psr="B04",
            gen=None,
            nominal=796,
            points=((1, 400),),
        ),
    ]
    frame, _ = run(DK6, docs, hours=1)
    assert frame["gaz"].tolist() == pytest.approx([400, 400])


# -------------------------------------------------------------- unit list and technologies


def test_events_of_units_not_in_the_list_are_ignored_and_reported():
    doc = outage_xml(unit="GONE", unit_name="FESSENHEIM 1")
    frame, audit = run(unit(1000), [doc], hours=1)
    assert frame["nucleaire"].tolist() == pytest.approx([1000, 1000])
    assert audit["events_for_units_not_in_list"] == {"FESSENHEIM 1 (B14)": 1}


def test_unmapped_production_types_do_not_enter_any_column():
    units = {**unit(1000), **unit(500, psr="B10", mrid="PS", name="PUMPED")}
    frame, audit = run(units, [], hours=1)
    assert frame[list(ea.TECHNOLOGIES)].sum(axis=1).tolist() == pytest.approx([1000, 1000])
    assert audit["listed_units"]["nucleaire"] == 1


def test_declared_modulation_is_kept_by_default_and_can_be_excluded():
    text = "The planning of this unavailability for modulation supply will be reassessed"
    doc = outage_xml(reason=("A95", text))
    kept_frame, _ = run(unit(1000), [doc], hours=1)
    assert kept_frame["nucleaire"].tolist() == pytest.approx([0, 0])
    dropped_frame, dropped_audit = run(unit(1000), [doc], hours=1, exclude_declared_modulation=True)
    assert dropped_frame["nucleaire"].tolist() == pytest.approx([1000, 1000])
    assert len(dropped_audit["declared_modulation_events_excluded"]) == 1


def test_window_must_be_whole_half_hours():
    with pytest.raises(ValueError, match="half-hours"):
        ea.reconstruct({}, [], T0, T0 + timedelta(minutes=45))


# --------------------------------------------------------------------- units below 100 MW


def test_small_unit_top_up_is_factor_times_the_missing_capacity():
    assert ea.small_unit_top_up(listed_mw=7000, aggregate_mw=12000, factor=0.8) == pytest.approx(
        4000
    )


def test_small_unit_top_up_refuses_a_negative_remainder():
    # December 2022 sample: coal units listed 2350 MW, ENTSO-E per-type coal 1816 MW.
    with pytest.raises(ValueError, match="sources disagree"):
        ea.small_unit_top_up(listed_mw=2350, aggregate_mw=1816, factor=0.8)


@pytest.mark.parametrize("factor", [-0.1, 1.2])
def test_small_unit_factor_must_be_a_fraction(factor):
    with pytest.raises(ValueError, match=r"\[0, 1\]"):
        ea.small_unit_top_up(1, 2, factor)


# ------------------------------------------------------------------------------ end to end


def write_year(root, year=2019):
    """The downloader's layout: installed_per_unit XML, outage ZIPs per dataset and year."""
    (root / "installed_per_unit" / str(year)).mkdir(parents=True)
    (root / "installed_per_unit" / str(year) / f"installed_per_unit_{year}.xml").write_bytes(
        units_xml(
            [
                ("PU1", "UNIT 1", "B14", [("2018-12-31T23:00Z", 1000)]),
                ("PG", "GAS 1", "B04", [("2018-12-31T23:00Z", 400)]),
            ]
        )
    )
    for dataset, docs in {
        "outages_generation": [outage_xml(), outage_xml()],  # two copies of one event
        "outages_production": [
            outage_xml(event="P", doc_type="A77", unit="PG", unit_name="GAS 1", psr="B04", gen=None)
        ],
    }.items():
        folder = root / dataset / str(year)
        folder.mkdir(parents=True)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for i, doc in enumerate(docs):
                archive.writestr(f"doc{i}.xml", doc)
        (folder / f"{dataset}_{year}01.zip").write_bytes(buffer.getvalue())


def test_command_line_writes_a_file_run_py_can_read(tmp_path):
    write_year(tmp_path / "entsoe")
    capacities = tmp_path / "capacities.csv"
    capacities.write_text(
        "year,technology,capacity_mw,source\n2019,gas,600,test\n2019,coal,0,test\n2019,oil,0,test\n"
    )
    code = ea.main(
        [
            "--year",
            "2019",
            "--data-root",
            str(tmp_path / "entsoe"),
            "--out",
            str(tmp_path / "out"),
            "--small-units-capacities",
            str(capacities),
            "--small-units-factor",
            "0.5",
        ]
    )
    assert code == 0
    avail = load_availability(tmp_path / "out" / "availability_2019.csv")
    assert len(avail) == 17520  # every half-hour of the Paris calendar year 2019
    assert avail["ts_utc"].iloc[0] == pd.Timestamp("2018-12-31T23:00Z")
    row = avail.set_index("ts_utc").loc[pd.Timestamp("2019-01-10T00:30Z")]
    assert row["nucleaire"] == pytest.approx(0)  # inside the 2-hour outage
    assert row["gaz"] == pytest.approx(0 + 0.5 * (600 - 400))  # A77 outage + top-up
    audit = json.loads((tmp_path / "out" / "availability_2019_audit.json").read_text())
    assert audit["cleaning"]["duplicate_copies_merged"] == 1
    assert audit["small_units"]["top_up_mw"]["gaz"] == pytest.approx(100)


def test_command_line_reports_missing_downloads(tmp_path, capsys):
    code = ea.main(["--year", "2019", "--data-root", str(tmp_path), "--out", str(tmp_path)])
    assert code == 1
    assert "run the downloader first" in capsys.readouterr().err


def test_command_line_needs_factor_and_capacities_together(tmp_path):
    with pytest.raises(SystemExit):
        ea.main(["--year", "2019", "--small-units-factor", "0.5"])


def test_single_machine_rule_matches_v6_when_nominal_equals_capacity():
    # v6 step 3: min(P_u, min_e avail_e). Same machine, events 600 MW and 300 MW overlapping.
    docs = [outage_xml(event="A", points=((1, 600),)), outage_xml(event="B", points=((1, 300),))]
    frame, audit = run(unit(1000), docs, hours=1)
    assert frame["nucleaire"].tolist() == pytest.approx([300, 300])
    assert audit["nominal_vs_listed_capacity_mismatches"] == []


def test_nominal_that_disagrees_with_the_unit_list_is_reported():
    frame, audit = run(unit(1300), [outage_xml(nominal=1310, points=((1, 1000),))], hours=1)
    # The shortfall is 1310 - 1000 = 310, so 1300 - 310 = 990 (v6 step 3 would give 1000).
    assert frame["nucleaire"].tolist() == pytest.approx([990, 990])
    assert audit["nominal_vs_listed_capacity_mismatches"] == [("UNIT 1", 1300.0, 1310.0, 1)]


# ------------------------------------------------- unresolved discrepancies stay visible


def test_unit_list_changes_flag_what_the_list_cannot_date():
    xml = units_xml(
        [
            ("N", "LANDIVISIAU", "B04", [("2021-12-31T23:00Z", 446)]),  # new in 2022
            ("G", "GONE", "B06", [("2020-12-31T23:00Z", 125)]),  # absent in 2022
            ("C", "CHANGED", "B14", [("2020-12-31T23:00Z", 900), ("2021-12-31T23:00Z", 910)]),
            ("Z", "EMILE HUCHET 6", "B05", [("2020-12-31T23:00Z", 0), ("2021-12-31T23:00Z", 0)]),
            ("H", "HYDRO", "B12", [("2021-12-31T23:00Z", 50)]),  # not mapped
        ]
    )
    changes = ea.unit_list_changes(xml, 2022)
    assert changes["new_in_year"] == [["LANDIVISIAU", "B04", 446.0]]
    assert changes["absent_in_year"] == [["GONE", "B06", 125.0]]
    assert changes["capacity_changed"] == [["CHANGED", "B14", 900.0, 910.0]]
    assert changes["zero_capacity_in_year"] == [["EMILE HUCHET 6", "B05", 0.0]]


def test_capacity_coverage_reports_a_negative_remainder_without_correcting_it():
    units = {
        "A": ea.Unit("A", "CORDEMAIS 4", "B05", 2350.0),
        "B": ea.Unit("B", "GAS", "B04", 7000.0),
    }
    coverage = ea.capacity_coverage(units, {"B05": 1816.0, "B04": 13000.0})
    assert coverage["charbon"]["unlisted_mw"] == pytest.approx(-534)
    assert coverage["charbon"]["status"].startswith("UNRESOLVED")
    assert coverage["gaz"]["unlisted_mw"] == pytest.approx(6000)
    assert coverage["fioul"]["listed_mw"] == pytest.approx(0)


def test_per_type_capacity_is_read_for_the_requested_year():
    xml = units_xml([("1", "", "B05", [("2021-12-31T23:00Z", 1815.81)])])
    assert ea.parse_installed_per_type(xml, 2022) == {"B05": pytest.approx(1815.81)}
    assert ea.parse_installed_per_type(xml, 2019) == {}


def write_manifest(folder, requests):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "manifest.json").write_text(json.dumps({"requests": requests}))


def test_download_coverage_confirms_only_months_whose_paging_ended(tmp_path):
    folder = tmp_path / "outages_generation" / "2019"
    jan, feb = "201812312300", "201901312300"
    write_manifest(
        folder,
        [
            {"periodStart": jan, "outcome": "saved", "file": "x_201901_offset0000.zip"},
            {"periodStart": jan, "outcome": "no data"},
            {"periodStart": feb, "outcome": "saved", "file": "x_201902_offset0000.zip"},
        ],
    )
    (folder / "x_201901_offset0000.zip").write_bytes(b"")
    coverage = ea.download_coverage(folder, 2019)
    assert coverage["pages"]["201901"] == 1
    assert "201901" not in coverage["months_not_confirmed_complete"]
    assert "201902" in coverage["months_not_confirmed_complete"]  # no "no data" ending
    assert coverage["manifest_files_missing_on_disk"] == {"201902": 1}


def test_download_coverage_without_manifest_confirms_nothing(tmp_path):
    coverage = ea.download_coverage(tmp_path, 2019)
    assert coverage["manifest"] == "missing"
    assert len(coverage["months_not_confirmed_complete"]) == 12


def test_events_are_counted_in_each_paris_month_they_touch():
    units = unit(1000)
    doc = outage_xml(
        start=datetime(2019, 1, 31, 20, 0, tzinfo=UTC), end=datetime(2019, 2, 1, 2, 0, tzinfo=UTC)
    )
    record = ea.parse_outage_document(doc)
    counts = ea.events_by_month(
        record, units, datetime(2019, 1, 15, tzinfo=UTC), datetime(2019, 3, 1, tzinfo=UTC)
    )
    assert counts["nucleaire"] == {1: 1, 2: 1}


# ------------------------------------------- nuclear validation stays apart from adequacy


def test_without_a_top_up_run_py_cannot_read_the_output(tmp_path):
    write_year(tmp_path / "entsoe")
    code = ea.main(
        ["--year", "2019", "--data-root", str(tmp_path / "entsoe"), "--out", str(tmp_path / "out")]
    )
    assert code == 0
    assert not (tmp_path / "out" / "availability_2019.csv").exists()
    listed = tmp_path / "out" / "listed_units_availability_2019.csv"
    with pytest.raises(ValueError, match="missing technologies"):
        load_availability(listed)
    table = pd.read_csv(listed)
    assert list(table.columns) == [
        "ts_utc",
        "interval_end_utc",
        "nucleaire",
        "gaz_listed_units",
        "charbon_listed_units",
        "fioul_listed_units",
    ]
    assert table["ts_utc"].iloc[0] == "2018-12-31T23:00:00Z"
    assert table["interval_end_utc"].iloc[0] == "2018-12-31T23:30:00Z"
    audit = json.loads((tmp_path / "out" / "availability_2019_audit.json").read_text())
    assert audit["small_units"] is None
    assert audit["result_status"].startswith("diagnostic")


def test_audit_carries_both_r2_definitions_and_their_coefficients(tmp_path):
    root = tmp_path / "entsoe"
    write_year(root)
    folder = root / "outages_generation" / "2019"
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:  # one more event, declared as modulation
        archive.writestr(
            "m.xml",
            outage_xml(
                event="M",
                start=T0 + timedelta(days=1),
                end=T0 + timedelta(days=2),
                reason=("A95", "for modulation supply"),
            ),
        )
    (folder / "outages_generation_201901_offset0100.zip").write_bytes(buffer.getvalue())
    _, audit = ea.build_year(2019, root)
    hours_in_year = 8760
    assert audit["definition"].startswith("reported operational availability")
    assert audit["reported_availability_coefficient"]["nucleaire"] == pytest.approx(
        1 - (2 + 24) / hours_in_year
    )  # 2 h ordinary outage + 24 h declared modulation
    other = audit["other_r2_variant"]
    assert other["definition"].startswith("reported availability excluding declared modulation")
    assert other["reported_availability_coefficient"]["nucleaire"] == pytest.approx(
        1 - 2 / hours_in_year
    )
    assert "Kd" in audit["kd_comparison_note"]


# ------------------------------------------- incomplete records (2019 data: SPEM pointe)


def incomplete_xml(**kwargs):
    """A record shaped like the 2019 SPEM pointe ones: no type, no unit name, no nominalP."""
    doc = outage_xml(psr=None, **kwargs)
    for tag in (
        b"production_RegisteredResource.name",
        b"production_RegisteredResource.pSRType.powerSystemResources.nominalP",
    ):
        start, end = doc.index(b"<" + tag + b">"), doc.index(b"</" + tag + b">")
        doc = doc[:start] + doc[end + len(tag) + 3 :]
    return doc


def test_incomplete_record_of_an_unlisted_unit_is_ignored_and_counted():
    doc = incomplete_xml(unit="17W100P100P0335E")
    record = ea.parse_outage_document(doc)[0]
    assert (record.psr, record.production_unit_name, record.nominal_mw) == (None, None, None)
    frame, audit = run(unit(1000), [doc], hours=1)
    assert frame["nucleaire"].tolist() == pytest.approx([1000, 1000])
    assert audit["events_for_units_not_in_list"] == {"17W100P100P0335E (type not given)": 1}
    assert audit["incomplete_records"]["unlisted_units"] == {"name": 1, "nominalP": 1, "psrType": 1}


def test_record_without_production_type_takes_the_unit_lists_technology():
    frame, audit = run(unit(1000), [outage_xml(psr=None)], hours=1)
    assert frame["nucleaire"].tolist() == pytest.approx([0, 0])
    assert audit["incomplete_records"]["listed_units"] == {"psrType": 1}
    assert audit["psr_mismatches_unit_vs_event"] == []


def test_listed_generation_unit_without_nominal_power_stops_the_run_by_name():
    with pytest.raises(ValueError, match=r"generation unit GU1 of listed unit UNIT 1 \(PU1\)"):
        run(unit(1000), [incomplete_xml()], hours=1)


def test_unreadable_document_is_named_with_its_file(tmp_path):
    tag = b"production_RegisteredResource.mRID"
    bad = outage_xml().replace(b"<" + tag + b">PU1</" + tag + b">", b"")  # no unit id
    path = tmp_path / "outages_generation_201905_offset0100.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("good.xml", outage_xml())
        archive.writestr("bad.xml", bad)
    with pytest.raises(ValueError, match=r"offset0100\.zip \(document bad\.xml\): missing field"):
        ea.read_outage_file(path)
