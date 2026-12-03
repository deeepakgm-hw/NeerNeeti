"""Tests for the 30-day seeded benchmark simulation."""

from pathlib import Path
from app.engine.benchmark import _SimPlotState, allocate_area_proportional, run_benchmark


def test_benchmark_determinism_and_metrics(tmp_path: Path) -> None:
    out1 = tmp_path / "b1.json"
    out2 = tmp_path / "b2.json"
    r1 = run_benchmark(days=30, seed=42, output_path=out1)
    r2 = run_benchmark(days=30, seed=42, output_path=out2)

    assert r1 == r2
    assert out1.exists()
    assert r1["label"] == "Simulation, not a field result"
    assert "deficit_explanation" in r1
    assert set(r1["scenarios"].keys()) == {"normal", "shortage", "power_cut"}

    expected_keys = {
        "critical_deficit_litre_days",
        "total_deficit_litre_days",
        "critical_need_met_pct",
        "total_need_met_pct",
        "fairness_gap",
        "stress_plot_days",
        "water_beyond_need_L",
        "supply_unused_L",
    }

    for sc in ("normal", "shortage", "power_cut"):
        assert set(r1["scenarios"][sc].keys()) == {
            "neerneeti",
            "area_proportional",
            "fixed_rotation",
        }
        for pol in ("neerneeti", "area_proportional", "fixed_rotation"):
            m = r1["scenarios"][sc][pol]
            assert set(m.keys()) == expected_keys
            assert 0.0 <= m["critical_need_met_pct"] <= 100.0
            assert 0.0 <= m["total_need_met_pct"] <= 100.0
            assert m["supply_unused_L"] >= 0.0


def test_area_proportional_bounds() -> None:
    plots = [
        _SimPlotState("A", "paddy", "red_loam", "mid", 1.0, 8.0, 3.0),
        _SimPlotState("B", "tomato", "red_loam", "mid", 0.8, 12.0, 2.0),
        _SimPlotState("F", "areca", "black_clay", "mid", 1.2, 20.0, 4.0),
    ]
    demands = {"A": 10_000.0, "B": 40_000.0, "F": 60_000.0}
    for supply in (0.0, 30_000.0, 80_000.0, 150_000.0):
        alloc = allocate_area_proportional(plots, demands, supply)
        assert sum(alloc.values()) <= supply + 1e-6
        for pid, val in alloc.items():
            assert 0.0 <= val <= demands[pid] + 1e-6
