"""Exploratory nuclear validation: availability against generation, kept apart from adequacy."""

import json

import pandas as pd
import pytest

from src.adequacy import nuclear_validation as nv
from src.adequacy.data import load_year


def small_year():
    """Four half-hours: two in January, two in February; the last one's pass is uncertain."""
    ts = pd.to_datetime(
        ["2019-01-10T00:00Z", "2019-01-10T00:30Z", "2019-02-10T00:00Z", "2019-02-10T00:30Z"],
        utc=True,
    )
    df = pd.DataFrame(
        {
            "ts_utc": ts,
            "month": [1, 1, 2, 2],
            "nucleaire": [100.0, 200, 300, 400],
            "gaz": 0.0,
            "charbon": 0.0,
            "fioul": 0.0,
            "dst_pass_uncertain": [False, False, False, True],
        }
    )
    avail = pd.DataFrame({"ts_utc": ts, "nucleaire": [150.0, 150, 300, 0]})
    return df, avail


def test_compare_counts_violations_margins_and_months():
    report = nv.compare(*small_year())
    v = report["violations"]["nucleaire"]
    assert v["violating_half_hours"] == 1
    assert v["violation_energy_mwh"] == pytest.approx(50 * 0.5)
    assert report["coverage"] == {
        "eco2mix_half_hours": 4,
        "excluded_dst_pass_uncertain": 1,
        "eco2mix_half_hours_without_availability": 0,
        "compared_half_hours": 3,
    }
    assert report["margin_mw"]["min"] == pytest.approx(-50)
    assert report["margin_mw"]["median"] == pytest.approx(0)
    monthly = report["monthly"].set_index("month")
    assert monthly.loc[1, "violating_half_hours"] == 1
    assert monthly.loc[1, "min_margin_mw"] == pytest.approx(-50)
    assert monthly.loc[2, "violation_energy_mwh"] == pytest.approx(0)
    assert [x["excess_mw"] for x in report["largest_violations"]] == pytest.approx([50])
    assert report["generation_over_availability"] == pytest.approx(600 / 600)


def test_compare_reports_half_hours_without_availability():
    df, avail = small_year()
    report = nv.compare(df, avail.iloc[1:])
    assert report["coverage"]["eco2mix_half_hours_without_availability"] == 1
    assert report["coverage"]["compared_half_hours"] == 2


def test_rows_must_be_half_hours_starting_at_their_label(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text(
        "ts_utc,interval_end_utc,nucleaire\n2019-01-10T00:00:00Z,2019-01-10T01:00:00Z,1\n"
    )
    with pytest.raises(ValueError, match="half-hour intervals"):
        nv.load_nuclear(path)


def test_command_line_on_an_eco2mix_file(tmp_path, odre_frame, write_csv):
    eco2mix = tmp_path / "eco2mix_2019.csv"
    write_csv(eco2mix, odre_frame(2019, seed=3))
    df, _ = load_year(eco2mix, 2019)
    rows = df.drop_duplicates("ts_utc").reset_index(drop=True)
    avail = rows["nucleaire"] + 10.0
    avail.iloc[100] = rows["nucleaire"].iloc[100] - 500.0  # one violation of 500 MW
    folder = tmp_path / "reconstruction"
    folder.mkdir()
    pd.DataFrame(
        {
            "ts_utc": rows["ts_utc"].dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "interval_end_utc": (rows["ts_utc"] + pd.Timedelta("30min")).dt.strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            ),
            "nucleaire": avail,
            "gaz_listed_units": 0.0,
            "charbon_listed_units": 0.0,
            "fioul_listed_units": 0.0,
        }
    ).to_csv(folder / "listed_units_availability_2019.csv", index=False)
    (folder / "availability_2019_audit.json").write_text(
        json.dumps(
            {
                "definition": "reported operational availability",
                "reported_availability_coefficient": {"nucleaire": 0.9},
                "events_active_by_month": {"nucleaire": {"1": 3}},
                "download_coverage": {"outages_generation": {"months_not_confirmed_complete": []}},
                "kd_comparison_note": "note",
            }
        )
    )
    out = tmp_path / "out"
    assert (
        nv.main(["--y2019", str(eco2mix), "--reconstruction-dir", str(folder), "--out", str(out)])
        == 0
    )
    report = json.loads((out / "nuclear_validation.json").read_text())
    assert report["kind"].startswith("exploratory nuclear validation")
    operational = report["years"]["2019"]["operational"]
    assert operational["violations"]["nucleaire"]["violating_half_hours"] == 1
    assert operational["violations"]["nucleaire"]["largest_violation_mw"] == pytest.approx(500)
    assert operational["coverage"]["eco2mix_half_hours_without_availability"] == 0
    assert operational["reconstruction"]["reported_availability_coefficient"] == pytest.approx(0.9)
    assert report["years"]["2019"]["excluding_declared_modulation"].startswith("not found")
    monthly = pd.read_csv(out / "nuclear_validation_monthly.csv")
    assert len(monthly) == 12
    assert monthly["violating_half_hours"].sum() == 1


def test_command_line_needs_a_year():
    with pytest.raises(SystemExit):
        nv.main([])
