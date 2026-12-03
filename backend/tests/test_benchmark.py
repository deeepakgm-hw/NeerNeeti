"""Tests for the 30-day seeded benchmark simulation."""

from pathlib import Path
from app.engine.benchmark import run_benchmark


def test_benchmark_determinism(tmp_path: Path) -> None:
    out1 = tmp_path / "b1.json"
    out2 = tmp_path / "b2.json"
    r1 = run_benchmark(days=30, seed=42, output_path=out1)
    r2 = run_benchmark(days=30, seed=42, output_path=out2)

    assert r1 == r2
    assert out1.exists()
    assert r1["label"] == "Simulation, not a field result"
    assert set(r1["scenarios"].keys()) == {"normal", "shortage", "power_cut"}

    for sc in ("normal", "shortage", "power_cut"):
        for pol in ("fixed_rotation", "neerneeti"):
            m = r1["scenarios"][sc][pol]
            assert set(m.keys()) == {
                "critical_unmet_L",
                "fairness_gap",
                "stress_plot_days",
                "water_beyond_need_L",
            }
