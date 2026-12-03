"""Unit tests for the pure-Python NeerNeeti engine invariants."""

from app.engine.allocator import allocate_water
from app.engine.crops import DEFAULT_POWER_WINDOWS, DEFAULT_PUMP_RATE_LPM, DEFAULT_STOCK_L
from app.engine.ledger import (
    compute_debts_and_nudges,
    compute_priority,
    compute_received_ratios,
)
from app.engine.needscore import classify_confidence, classify_tier, compute_needscore
from app.engine.scheduler import compute_supply_cap_L, schedule_turns
from app.engine.seed_village import SEED_PLOTS, build_seed_deliveries
from app.engine.waterbalance import plot_demand_litres


def _seed_inputs(et0_mm: float = 5.2, rain_48h: float = 0.0, nudge_cap: float = 0.08):
    deliveries = build_seed_deliveries()
    plot_ids = [p.id for p in SEED_PLOTS]
    ratios = compute_received_ratios(plot_ids, deliveries)
    _, nudges = compute_debts_and_nudges(ratios, nudge_cap=nudge_cap)

    demands: dict[str, float] = {}
    needs: dict[str, float] = {}
    tiers: dict[str, str] = {}
    priorities: dict[str, float] = {}

    for p in SEED_PLOTS:
        nb = compute_needscore(
            dr_mm=p.dr_mm,
            crop_key=p.crop_key,
            soil_key=p.soil_key,
            stage=p.stage,
            et0_mm=et0_mm,
            rain_forecast_next_48h_mm=rain_48h,
            days_since_last_irrigation=p.days_since_last_irrigation,
            input_source=p.input_source,
            reading_age_hours=p.reading_age_hours,
        )
        demands[p.id] = plot_demand_litres(p.dr_mm, p.area_acre)
        needs[p.id] = nb.score
        tiers[p.id] = nb.tier
        priorities[p.id] = compute_priority(nb.score, nudges[p.id])

    return demands, needs, tiers, nudges, priorities


def test_invariant_1_supply_and_demand_bounds() -> None:
    """Sum of allocations never exceeds S, and no plot gets more than its demand."""
    demands, _, _, _, priorities = _seed_inputs()
    for supply in [0.0, 25_000.0, 60_000.0, 108_000.0, 500_000.0]:
        alloc = allocate_water(demands, priorities, supply)
        assert sum(alloc.values()) <= supply + 1e-6
        for pid, lit in alloc.items():
            assert 0.0 <= lit <= demands[pid] + 1e-6


def test_invariant_2_abundant_supply_serves_all_demands() -> None:
    """With supply >= total demand, every plot is fully served (modulo 100 L rounding)."""
    demands = {"A": 20_000.0, "B": 15_000.0, "C": 12_000.0, "D": 8_000.0}
    priorities = {"A": 0.88, "B": 0.72, "C": 0.55, "D": 0.42}
    supply = sum(demands.values()) + 5_000.0
    alloc = allocate_water(demands, priorities, supply)
    for pid, d in demands.items():
        assert alloc[pid] == d


def test_invariant_3_critical_plot_served_at_least_as_fully_as_non_critical() -> None:
    """A Critical plot is served at least as fully (fraction of demand) as any non-critical plot."""
    demands = {"A": 40_000.0, "B": 30_000.0, "C": 25_000.0, "D": 20_000.0}
    needs = {"A": 0.86, "B": 0.75, "C": 0.55, "D": 0.35}
    nudges = {"A": 0.0, "B": 0.08, "C": 0.08, "D": 0.08}
    priorities = {pid: compute_priority(needs[pid], nudges[pid]) for pid in demands}

    for supply in [30_000.0, 60_000.0, 90_000.0]:
        alloc = allocate_water(demands, priorities, supply)
        frac_critical = alloc["A"] / demands["A"]
        for non_crit in ("B", "C", "D"):
            frac_other = alloc[non_crit] / demands[non_crit]
            assert frac_critical + 1e-3 >= frac_other


def test_invariant_4_nudge_never_raises_non_critical_above_079() -> None:
    """A nudge can never raise a non-critical plot's priority above 0.79."""
    for need in [0.0, 0.35, 0.65, 0.75, 0.79, 0.7999]:
        for nudge in [0.0, 0.04, 0.08, 0.15, 0.50]:
            p = compute_priority(need, nudge)
            assert p <= 0.79 + 1e-9

    # Critical plot can exceed 0.79
    assert compute_priority(0.80, 0.08) >= 0.80


def test_invariant_5_determinism() -> None:
    """Allocations are deterministic for the same input."""
    demands, _, _, _, priorities = _seed_inputs()
    alloc1 = allocate_water(demands, priorities, 75_600.0)
    alloc2 = allocate_water(demands, priorities, 75_600.0)
    assert alloc1 == alloc2


def test_invariant_6_scheduler_windows_and_minutes() -> None:
    """Scheduler pieces never fall outside power windows and litres/300 == total minutes."""
    demands, _, _, _, priorities = _seed_inputs()
    supply = compute_supply_cap_L(DEFAULT_POWER_WINDOWS, DEFAULT_PUMP_RATE_LPM, DEFAULT_STOCK_L)
    alloc = allocate_water(demands, priorities, supply)
    turns = schedule_turns(alloc, priorities, DEFAULT_POWER_WINDOWS, DEFAULT_PUMP_RATE_LPM)

    for pid, turn in turns.items():
        assert abs(turn.litres / DEFAULT_PUMP_RATE_LPM - turn.total_minutes) < 1e-4
        for start, end in turn.pieces:
            assert start < end
            in_some_window = any(
                w_start - 1e-6 <= start and end <= w_end + 1e-6
                for w_start, w_end in DEFAULT_POWER_WINDOWS
            )
            assert in_some_window, f"Piece {(start, end)} for {pid} outside windows"


def test_invariant_7_needscore_bounds_tiers_and_confidence() -> None:
    """NeedScore stays in [0, 1], tiers match thresholds, and confidence matches rules."""
    for dr in [0.0, 5.0, 20.0, 100.0]:
        for et0 in [0.0, 5.0, 12.0]:
            for rain in [0.0, 10.0, 50.0]:
                for days in [0.0, 3.5, 20.0]:
                    nb = compute_needscore(
                        dr_mm=dr,
                        crop_key="paddy",
                        soil_key="red_loam",
                        stage="mid",
                        et0_mm=et0,
                        rain_forecast_next_48h_mm=rain,
                        days_since_last_irrigation=days,
                    )
                    assert 0.0 <= nb.score <= 1.0
                    assert nb.tier == classify_tier(nb.score)

    assert classify_tier(0.80) == "Critical"
    assert classify_tier(0.799) == "High"
    assert classify_tier(0.60) == "High"
    assert classify_tier(0.599) == "Medium"
    assert classify_tier(0.40) == "Medium"
    assert classify_tier(0.399) == "Low"

    assert classify_confidence("probe", 5.0) == "High"
    assert classify_confidence("hand_feel", 5.0) == "Medium"
    assert classify_confidence("probe", 24.0) == "Low"
    assert classify_confidence("hand_feel", 30.0) == "Low"
    assert classify_confidence(None, None) == "Low"
