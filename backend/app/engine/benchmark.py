"""30-day seeded simulation comparing Fixed Rotation, Area Proportional, and NeerNeeti.

Results are from a simulation, not a field trial.
"""

from dataclasses import dataclass
import json
from pathlib import Path
import random
from typing import Any

from .allocator import allocate_water
from .crops import DEFAULT_POWER_WINDOWS, DEFAULT_PUMP_RATE_LPM, DEFAULT_STOCK_L
from .ledger import (
    DeliveryRecord,
    compute_debts_and_nudges,
    compute_fairness_gap,
    compute_priority,
    compute_received_ratios,
)
from .needscore import compute_needscore
from .scheduler import compute_supply_cap_L
from .seed_village import SEED_PLOTS
from .waterbalance import is_stressed, litres_to_net_mm, plot_demand_litres, step_depletion_mm

DEFICIT_EXPLANATION = (
    "Sum over days of each plot's standing deficit. "
    "A deficit that lasts several days is counted each day."
)


@dataclass
class _SimPlotState:
    id: str
    crop_key: str
    soil_key: str
    stage: str
    area_acre: float
    dr_mm: float
    days_since_irrigation: float


def _generate_weather(days: int, seed: int) -> list[tuple[float, float]]:
    """Generate deterministic synthetic (et0_mm, rain_mm) for `days` days."""
    rng = random.Random(seed)
    weather: list[tuple[float, float]] = []
    for _ in range(days):
        et0 = round(rng.uniform(4.0, 6.0), 2)
        rain = round(rng.uniform(6.0, 22.0), 1) if rng.random() < 0.20 else 0.0
        weather.append((et0, rain))
    return weather


def _init_plots() -> list[_SimPlotState]:
    return [
        _SimPlotState(
            id=p.id,
            crop_key=p.crop_key,
            soil_key=p.soil_key,
            stage=p.stage,
            area_acre=p.area_acre,
            dr_mm=p.dr_mm,
            days_since_irrigation=p.days_since_last_irrigation,
        )
        for p in SEED_PLOTS
    ]


def _scenario_supply(scenario: str, day_idx: int) -> float:
    if scenario == "normal":
        return compute_supply_cap_L(DEFAULT_POWER_WINDOWS, DEFAULT_PUMP_RATE_LPM, DEFAULT_STOCK_L)
    if scenario == "shortage":
        return compute_supply_cap_L(
            DEFAULT_POWER_WINDOWS, DEFAULT_PUMP_RATE_LPM, DEFAULT_STOCK_L * 0.70
        )
    if scenario == "power_cut":
        if day_idx % 2 == 1:
            cut_windows = ((360, 480), (1080, 1200))
            return compute_supply_cap_L(cut_windows, DEFAULT_PUMP_RATE_LPM, DEFAULT_STOCK_L)
        return compute_supply_cap_L(DEFAULT_POWER_WINDOWS, DEFAULT_PUMP_RATE_LPM, DEFAULT_STOCK_L)
    raise ValueError(f"Unknown scenario: {scenario}")


def allocate_area_proportional(
    plots: list[_SimPlotState],
    demands: dict[str, float],
    supply_L: float,
) -> dict[str, float]:
    """Split supply by plot area, cap at demand, and water-fill any leftover."""
    applied: dict[str, float] = {p.id: 0.0 for p in plots}
    rem = max(0.0, float(supply_L))
    active = [p for p in plots if demands[p.id] > 1e-6]

    while rem > 1e-6 and active:
        total_area = sum(p.area_acre for p in active)
        if total_area <= 0.0:
            break
        used = 0.0
        next_active: list[_SimPlotState] = []
        for p in active:
            share = rem * (p.area_acre / total_area)
            cap = max(0.0, demands[p.id] - applied[p.id])
            give = min(share, cap)
            applied[p.id] += give
            used += give
            if demands[p.id] - applied[p.id] > 1e-6:
                next_active.append(p)
        rem -= used
        if used <= 1e-9:
            break
        active = next_active

    return applied


def _simulate_policy(
    policy: str,
    scenario: str,
    weather: list[tuple[float, float]],
) -> dict[str, float]:
    plots = _init_plots()
    plot_ids = [p.id for p in plots]
    history: list[DeliveryRecord] = []

    critical_deficit_litre_days = 0.0
    total_deficit_litre_days = 0.0
    critical_demand_sum = 0.0
    critical_useful_sum = 0.0
    total_demand_sum = 0.0
    total_useful_sum = 0.0
    supply_unused_L = 0.0
    stress_plot_days = 0
    water_beyond_need_L = 0.0

    for day_idx, (et0_mm, rain_mm) in enumerate(weather):
        supply_L = _scenario_supply(scenario, day_idx)
        rain_48h = rain_mm + (weather[day_idx + 1][1] if day_idx + 1 < len(weather) else 0.0)

        demands: dict[str, float] = {}
        needs: dict[str, float] = {}
        tiers: dict[str, str] = {}
        for p in plots:
            demands[p.id] = plot_demand_litres(p.dr_mm, p.area_acre)
            nb = compute_needscore(
                dr_mm=p.dr_mm,
                crop_key=p.crop_key,
                soil_key=p.soil_key,
                stage=p.stage,
                et0_mm=et0_mm,
                rain_forecast_next_48h_mm=rain_48h,
                days_since_last_irrigation=p.days_since_irrigation,
            )
            needs[p.id] = nb.score
            tiers[p.id] = nb.tier

        if policy == "fixed_rotation":
            chosen = plots[day_idx % len(plots)]
            applied = {p.id: (supply_L if p.id == chosen.id else 0.0) for p in plots}
        elif policy == "area_proportional":
            applied = allocate_area_proportional(plots, demands, supply_L)
        elif policy == "neerneeti":
            recent = history[-14 * len(plots) :]
            ratios = compute_received_ratios(plot_ids, recent)
            _, nudges = compute_debts_and_nudges(ratios, nudge_cap=0.08)
            priorities = {
                p.id: compute_priority(needs[p.id], nudges[p.id]) for p in plots
            }
            applied = allocate_water(demands, priorities, supply_L)
        else:
            raise ValueError(f"Unknown policy: {policy}")

        total_applied_today = sum(applied.values())
        supply_unused_L += max(0.0, supply_L - total_applied_today)

        for p in plots:
            app_l = applied[p.id]
            dem_l = demands[p.id]
            beyond = max(0.0, app_l - dem_l)
            water_beyond_need_L += beyond
            useful_l = min(app_l, dem_l)

            deficit = max(0.0, dem_l - useful_l)
            total_deficit_litre_days += deficit
            total_demand_sum += dem_l
            total_useful_sum += useful_l

            if tiers[p.id] == "Critical":
                critical_deficit_litre_days += deficit
                critical_demand_sum += dem_l
                critical_useful_sum += useful_l

            history.append(
                DeliveryRecord(
                    date=f"day-{day_idx + 1:02d}",
                    plot_id=p.id,
                    requested_L=dem_l,
                    allocated_L=app_l,
                    delivered_L=useful_l,
                )
            )

            net_mm = litres_to_net_mm(useful_l, p.area_acre)
            p.dr_mm = step_depletion_mm(
                dr_mm=p.dr_mm,
                crop_key=p.crop_key,
                stage=p.stage,
                et0_mm=et0_mm,
                rain_mm=rain_mm,
                irrigation_net_mm=net_mm,
                soil_key=p.soil_key,
            )
            if is_stressed(p.dr_mm, p.crop_key, p.soil_key):
                stress_plot_days += 1
            p.days_since_irrigation = 0.0 if useful_l >= 100.0 else p.days_since_irrigation + 1.0

    final_ratios = compute_received_ratios(plot_ids, history)
    fairness_gap = compute_fairness_gap(final_ratios)

    return {
        "critical_deficit_litre_days": round(critical_deficit_litre_days, 1),
        "total_deficit_litre_days": round(total_deficit_litre_days, 1),
        "critical_need_met_pct": (
            round(100.0 * critical_useful_sum / critical_demand_sum, 1)
            if critical_demand_sum > 0
            else 100.0
        ),
        "total_need_met_pct": (
            round(100.0 * total_useful_sum / total_demand_sum, 1)
            if total_demand_sum > 0
            else 100.0
        ),
        "fairness_gap": round(fairness_gap, 3),
        "stress_plot_days": int(stress_plot_days),
        "water_beyond_need_L": round(water_beyond_need_L, 1),
        "supply_unused_L": round(supply_unused_L, 1),
    }


def run_benchmark(
    days: int = 30,
    seed: int = 42,
    output_path: Path | None = None,
) -> dict[str, Any]:
    """Run the 30-day benchmark across 3 scenarios and optionally write JSON."""
    weather = _generate_weather(days=days, seed=seed)
    scenarios = ("normal", "shortage", "power_cut")

    results: dict[str, Any] = {
        "label": "Simulation, not a field result",
        "deficit_explanation": DEFICIT_EXPLANATION,
        "days": days,
        "seed": seed,
        "scenarios": {},
    }

    for sc in scenarios:
        results["scenarios"][sc] = {
            "neerneeti": _simulate_policy("neerneeti", sc, weather),
            "area_proportional": _simulate_policy("area_proportional", sc, weather),
            "fixed_rotation": _simulate_policy("fixed_rotation", sc, weather),
        }

    if output_path is not None:
        output_path.write_text(json.dumps(results, indent=2), encoding="utf-8")

    return results
