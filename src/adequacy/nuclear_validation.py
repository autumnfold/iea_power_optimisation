"""Exploratory nuclear validation of the reconstructed availability (owner decision, 2026-11-30).

Compares reconstructed nuclear availability with observed éCO2mix nuclear generation,
half-hour by half-hour. It is kept apart from the adequacy results: it computes no scenario,
no Shapley value and no Test B, and it reads only the nuclear column. Adequacy results with
reconstructed availability wait until fossil coverage is defensible.

Run, after ``python -m src.adequacy.entsoe_availability --year Y`` (with and without
--exclude-declared-modulation):

    python -m src.adequacy.nuclear_validation --y2019 FILE --y2022 FILE

Options:
    --y2019 FILE, --y2022 FILE   éCO2mix definitive files (at least one)
    --reconstruction-dir DIR     default results/entsoe_availability
    --out DIR                    default results/nuclear_validation (gitignored)

Writes ``nuclear_validation.json`` and ``nuclear_validation_monthly.csv``. There are no
pass/fail thresholds: they are set after the coverage has been inspected (owner decision,
2026-11-30). Physically, available capacity >= generation in every half-hour; how often and by
how much that fails, and in which months, is what the report shows.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from src.adequacy.checks import availability_vs_generation
from src.adequacy.data import DT_H, load_year

KIND = "exploratory nuclear validation (owner decision 2026-11-30); not an adequacy result"
VARIANTS = {"operational": "", "excluding_declared_modulation": "_no_modulation"}
TOP_VIOLATIONS = 10  # how many of the largest violations are listed, for inspection


def reconstruction_files(folder: Path, year: int, suffix: str) -> tuple[Path, Path] | None:
    """(series CSV, audit JSON) of one reconstruction variant, or None if it was not run."""
    audit = folder / f"availability_{year}{suffix}_audit.json"
    for name in (
        f"listed_units_availability_{year}{suffix}.csv",
        f"availability_{year}{suffix}.csv",
    ):
        if (folder / name).exists() and audit.exists():
            return folder / name, audit
    return None


def load_nuclear(path: Path) -> pd.DataFrame:
    """``ts_utc`` and ``nucleaire`` (MW) from a reconstruction CSV, with its time convention
    checked: each row must cover [ts_utc, ts_utc + 30 min) (R5)."""
    table = pd.read_csv(path)
    table["ts_utc"] = pd.to_datetime(table["ts_utc"], utc=True)
    if "interval_end_utc" in table.columns:
        end = pd.to_datetime(table["interval_end_utc"], utc=True)
        if not (end - table["ts_utc"] == pd.Timedelta("30min")).all():
            raise ValueError(f"{path}: rows are not half-hour intervals starting at ts_utc")
    if table["ts_utc"].duplicated().any():
        raise ValueError(f"{path}: duplicate timestamps")
    return table[["ts_utc", "nucleaire"]]


def compare(df: pd.DataFrame, avail: pd.DataFrame) -> dict:
    """Nuclear availability against generation for one year; ``df`` is a loaded éCO2mix year.

    Rows flagged ``dst_pass_uncertain`` are left out, as in ``availability_vs_generation``.
    """
    report = {"violations": availability_vs_generation(avail, df)}
    kept = df.loc[~df["dst_pass_uncertain"], ["ts_utc", "month", "nucleaire"]]
    merged = kept.merge(avail, on="ts_utc", how="left", suffixes=("_gen", "_avail"))
    missing = merged["nucleaire_avail"].isna()
    merged = merged.loc[~missing]
    margin = merged["nucleaire_avail"] - merged["nucleaire_gen"]  # MW; physically >= 0
    excess = (-margin).clip(lower=0.0)
    report["coverage"] = {
        "eco2mix_half_hours": len(df),
        "excluded_dst_pass_uncertain": int(df["dst_pass_uncertain"].sum()),
        "eco2mix_half_hours_without_availability": int(missing.sum()),
        "compared_half_hours": len(merged),
    }
    report["margin_mw"] = {  # availability minus generation
        "min": float(margin.min()),
        "p01": float(margin.quantile(0.01)),
        "p05": float(margin.quantile(0.05)),
        "median": float(margin.median()),
        "mean": float(margin.mean()),
    }
    # Generated energy over available energy, on the compared half-hours: close to EDF's Ku
    # (utilisation factor) only if availability were technical (see the audit's Kd note).
    report["generation_over_availability"] = float(
        merged["nucleaire_gen"].sum() / merged["nucleaire_avail"].sum()
    )
    monthly = merged.assign(margin=margin, excess=excess, violating=excess > 0).groupby("month")
    report["monthly"] = pd.DataFrame(
        {
            "mean_availability_mw": monthly["nucleaire_avail"].mean(),
            "mean_generation_mw": monthly["nucleaire_gen"].mean(),
            "min_margin_mw": monthly["margin"].min(),
            "violating_half_hours": monthly["violating"].sum().astype(int),
            "violation_energy_mwh": monthly["excess"].sum() * DT_H,
        }
    ).reset_index()
    top = merged.assign(excess=excess).nlargest(TOP_VIOLATIONS, "excess")
    top = top.loc[top["excess"] > 0]
    report["largest_violations"] = [
        {
            "ts_utc": t.isoformat(),
            "availability_mw": float(a),
            "generation_mw": float(g),
            "excess_mw": float(e),
        }
        for t, a, g, e in top[["ts_utc", "nucleaire_avail", "nucleaire_gen", "excess"]].itertuples(
            index=False
        )
    ]
    return report


def audit_summary(audit: dict) -> dict:
    """What the validation needs from a reconstruction audit: definitions and coverage."""
    unconfirmed = {
        d: c["months_not_confirmed_complete"]
        for d, c in audit.get("download_coverage", {}).items()
        if c["months_not_confirmed_complete"]
    }
    return {
        "definition": audit["definition"],
        "reported_availability_coefficient": audit["reported_availability_coefficient"][
            "nucleaire"
        ],
        "nuclear_events_active_by_month": audit["events_active_by_month"]["nucleaire"],
        "download_months_not_confirmed_complete": unconfirmed,
        "kd_comparison_note": audit.get("kd_comparison_note"),
    }


def validate(years: dict[int, Path], folder: Path) -> tuple[dict, pd.DataFrame]:
    """Report and monthly table for every year and every reconstruction variant found."""
    report, tables = {"kind": KIND, "years": {}}, []
    for year, eco2mix in sorted(years.items()):
        df, _ = load_year(eco2mix, year)
        report["years"][year] = {}
        for variant, suffix in VARIANTS.items():
            files = reconstruction_files(folder, year, suffix)
            if files is None:
                report["years"][year][variant] = "not found: run entsoe_availability first"
                continue
            csv_path, audit_path = files
            result = compare(df, load_nuclear(csv_path))
            result["reconstruction"] = audit_summary(json.loads(audit_path.read_text()))
            tables.append(result.pop("monthly").assign(year=year, variant=variant))
            report["years"][year][variant] = result
    if not tables:
        raise FileNotFoundError(f"no reconstruction outputs in {folder}")
    columns = ["year", "variant", "month"]
    monthly = pd.concat(tables, ignore_index=True)
    return report, monthly[columns + [c for c in monthly.columns if c not in columns]]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--y2019", type=Path)
    ap.add_argument("--y2022", type=Path)
    ap.add_argument("--reconstruction-dir", type=Path, default=Path("results/entsoe_availability"))
    ap.add_argument("--out", type=Path, default=Path("results/nuclear_validation"))
    args = ap.parse_args(argv)
    years = {y: p for y, p in ((2019, args.y2019), (2022, args.y2022)) if p is not None}
    if not years:
        ap.error("give at least one of --y2019, --y2022")
    try:
        report, monthly = validate(years, args.reconstruction_dir)
    except (FileNotFoundError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "nuclear_validation.json").write_text(json.dumps(report, indent=2, default=str))
    monthly.to_csv(args.out / "nuclear_validation_monthly.csv", index=False, float_format="%.1f")
    for year, variants in report["years"].items():
        for variant, result in variants.items():
            if isinstance(result, str):
                print(f"{year} {variant}: {result}")
                continue
            v = result["violations"]["nucleaire"]
            print(
                f"{year} {variant}: {v['violating_half_hours']} half-hours with generation "
                f"above availability (largest {v['largest_violation_mw']:.0f} MW); "
                f"coefficient {result['reconstruction']['reported_availability_coefficient']:.3f}"
            )
    print(f"wrote {args.out / 'nuclear_validation.json'} ({KIND})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
