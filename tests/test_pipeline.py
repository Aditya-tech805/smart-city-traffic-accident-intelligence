"""Smoke tests mirroring the report's test cases TC-01 .. TC-07 (run: pytest -q)."""
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from traffic_intel import config as C  # noqa: E402
from traffic_intel.analysis import run_all  # noqa: E402

PROCESSED = ROOT / "data" / "processed"
pytestmark = pytest.mark.skipif(not (PROCESSED / "accidents_clean.csv").exists(),
                                reason="run `python run_pipeline.py` first")


@pytest.fixture(scope="module")
def acc():
    return pd.read_csv(PROCESSED / "accidents_clean.csv", parse_dates=["timestamp"])


@pytest.fixture(scope="module")
def results():
    return run_all(write=False)


def test_tc01_row_counts(acc):
    log = json.loads((PROCESSED / "cleaning_log.json").read_text())["accidents"]
    assert log["raw_rows"] == 9842 and log["clean_rows"] == 9600 and len(acc) == 9600
    assert log["dropped_duplicates"] + log["dropped_out_of_bbox"] + log["dropped_invalid_values"] == C.INJECTED_DEFECTS


def test_tc02_no_duplicates_or_nulls(acc):
    key = ["timestamp", "junction_id", "vehicle_type", "severity", "latitude", "longitude"]
    assert not acc.duplicated(subset=key).any()
    assert acc[["severity", "weather", "road_condition", "vehicle_type"]].notna().all().all()


def test_tc03_bounding_box(acc):
    assert acc.latitude.between(C.LAT_MIN, C.LAT_MAX).all() and acc.longitude.between(C.LON_MIN, C.LON_MAX).all()


def test_tc04_annual_and_fatal_totals(acc):
    assert acc.groupby("year").size().to_dict() == C.ACCIDENTS_PER_YEAR
    assert acc[acc.severity == "Fatal"].groupby("year").size().to_dict() == C.FATAL_PER_YEAR
    assert acc.severity.value_counts().to_dict() == {"Minor": C.MINOR_TOTAL, "Serious": C.SERIOUS_TOTAL, "Fatal": 864}


def test_tc05_sensor_gaps_imputed():
    log = json.loads((PROCESSED / "cleaning_log.json").read_text())["traffic"]
    assert log["traffic_rows"] == 24 * 1096 * 24 == 631_296 and log["missing_after"] == 0


def test_tc06_category_totals(acc):
    for col, table in [("weather", C.WEATHER), ("road_condition", C.ROAD), ("vehicle_type", C.VEHICLE)]:
        counts = acc[col].value_counts()
        fatal = acc[acc.severity == "Fatal"][col].value_counts()
        for label, total, n_fatal in table:
            assert counts[label] == total and fatal[label] == n_fatal, (col, label)


def test_tc07_hotspot_metrics(results):
    r = results["tables"]["m2_junction_ranking"]
    s = results["stats"]
    assert r.iloc[0].junction_name == "ISBT Junction" and r.iloc[0].chi == 1.0
    assert s["network_swas"] == 27_456 and s["top10_accident_share_pct"] == 58.6
    assert 0.85 <= s["pearson_r_aadt_vs_accidents"] <= 0.93
    assert r.chi.between(0, 1).all() and (r.accidents_per_million_vehicles > 0).all()


def test_recommendations_have_evidence(results):
    rec = results["tables"]["m7_recommendations"]
    assert len(rec) == 7 and rec.dashboard_evidence.str.len().gt(30).all()
