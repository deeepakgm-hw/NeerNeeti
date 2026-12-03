"""Two-stage Google OR-Tools GLOP allocator for fair water distribution."""

import math
from ortools.linear_solver import pywraplp


def allocate_water(
    demands_L: dict[str, float],
    priorities: dict[str, float],
    supply_L: float,
    min_allocations_L: dict[str, float] | None = None,
) -> dict[str, float]:
    """Allocate water using two-stage GLOP LP and round to 100 L increments.

    Stage 1: maximise z in [0, 1] s.t. x_i >= z * u_i * d_i, sum(x_i) <= S.
    Stage 2: fix z' = 0.8 * z*, maximise sum(P_i * x_i) s.t. x_i >= z' * u_i * d_i.
    """
    plot_ids = sorted(demands_L.keys())
    if not plot_ids or supply_L <= 0.0:
        return {pid: 0.0 for pid in plot_ids}

    total_demand = sum(max(0.0, demands_L[pid]) for pid in plot_ids)
    if total_demand <= 0.0:
        return {pid: 0.0 for pid in plot_ids}

    # Compute feasible lifeline floors (never exceed demand or total supply)
    floors: dict[str, float] = {
        pid: min(max(0.0, demands_L[pid]), max(0.0, (min_allocations_L or {}).get(pid, 0.0)))
        for pid in plot_ids
    }
    floor_sum = sum(floors.values())
    if floor_sum > supply_L and floor_sum > 0.0:
        scale = supply_L / floor_sum
        floors = {pid: floors[pid] * scale for pid in plot_ids}

    max_p = max(priorities.get(pid, 0.0) for pid in plot_ids)
    u = {
        pid: (priorities.get(pid, 0.0) / max_p if max_p > 0.0 else 1.0)
        for pid in plot_ids
    }

    # Stage 1: proportional fairness floor
    solver1 = pywraplp.Solver.CreateSolver("GLOP")
    if solver1 is None:
        raise RuntimeError("Failed to create OR-Tools GLOP solver")

    z_var = solver1.NumVar(0.0, 1.0, "z")
    x1 = {
        pid: solver1.NumVar(floors[pid], max(0.0, demands_L[pid]), f"x_{pid}")
        for pid in plot_ids
    }
    solver1.Add(sum(x1[pid] for pid in plot_ids) <= supply_L)
    for pid in plot_ids:
        d_i = max(0.0, demands_L[pid])
        solver1.Add(x1[pid] - z_var * (u[pid] * d_i) >= 0.0)

    solver1.Maximize(z_var)
    status1 = solver1.Solve()
    z_star = z_var.solution_value() if status1 == pywraplp.Solver.OPTIMAL else 0.0

    # Stage 2: priority-weighted maximisation above 0.8 * z_star floor
    z_prime = 0.8 * z_star
    solver2 = pywraplp.Solver.CreateSolver("GLOP")
    if solver2 is None:
        raise RuntimeError("Failed to create OR-Tools GLOP solver")

    x2 = {}
    for pid in plot_ids:
        d_i = max(0.0, demands_L[pid])
        lb = min(d_i, max(floors[pid], z_prime * u[pid] * d_i))
        x2[pid] = solver2.NumVar(lb, d_i, f"x_{pid}")

    solver2.Add(sum(x2[pid] for pid in plot_ids) <= supply_L)
    objective = solver2.Objective()
    for pid in plot_ids:
        objective.SetCoefficient(x2[pid], max(0.0, priorities.get(pid, 0.0)))
    objective.SetMaximization()

    status2 = solver2.Solve()
    raw_alloc = {
        pid: (x2[pid].solution_value() if status2 == pywraplp.Solver.OPTIMAL else 0.0)
        for pid in plot_ids
    }

    return _round_to_100l(raw_alloc, demands_L, priorities, supply_L)


def _round_to_100l(
    raw_alloc: dict[str, float],
    demands_L: dict[str, float],
    priorities: dict[str, float],
    supply_L: float,
) -> dict[str, float]:
    """Round allocations to nearest 100 L without exceeding demand or supply."""
    max_supply_100 = math.floor(max(0.0, supply_L) / 100.0) * 100.0
    rounded: dict[str, float] = {}
    max_demand_100: dict[str, float] = {}

    for pid, val in raw_alloc.items():
        d_i = max(0.0, demands_L[pid])
        cap = math.floor(d_i / 100.0) * 100.0
        max_demand_100[pid] = cap
        r_val = round(max(0.0, val) / 100.0) * 100.0
        rounded[pid] = float(min(r_val, cap))

    total = sum(rounded.values())

    # Trim excess 100 L from lowest-priority plots first
    low_to_high = sorted(
        rounded.keys(),
        key=lambda pid: (priorities.get(pid, 0.0), pid),
    )
    while total > max_supply_100 + 1e-6:
        trimmed = False
        for pid in low_to_high:
            if rounded[pid] >= 100.0:
                rounded[pid] -= 100.0
                total -= 100.0
                trimmed = True
                break
        if not trimmed:
            break

    # Top up remaining 100 L chunks to highest-priority plots if demand allows
    high_to_low = sorted(
        rounded.keys(),
        key=lambda pid: (-priorities.get(pid, 0.0), pid),
    )
    while total + 100.0 <= max_supply_100 + 1e-6:
        added = False
        for pid in high_to_low:
            if rounded[pid] + 100.0 <= max_demand_100[pid] + 1e-6:
                rounded[pid] += 100.0
                total += 100.0
                added = True
                break
        if not added:
            break

    return rounded
