"""PowerPulse replanner: recompute remaining demand/supply from at_time_min and emit receipts."""

from typing import Any

from .allocator import allocate_water
from .scheduler import compute_supply_cap_L, schedule_turns


def _subtract_interval(
    windows: list[tuple[float, float]],
    cut_start: float,
    cut_end: float,
) -> list[tuple[float, float]]:
    if cut_end <= cut_start:
        return windows
    out: list[tuple[float, float]] = []
    for ws, we in windows:
        if we <= cut_start or ws >= cut_end:
            out.append((ws, we))
        else:
            if ws < cut_start:
                out.append((ws, cut_start))
            if we > cut_end:
                out.append((cut_end, we))
    return out


def replan_from_event(
    plots_data: list[dict[str, Any]],
    power_windows: list[tuple[int, int]],
    pump_rate_lpm: float,
    stock_L: float,
    event_type: str,
    params: dict[str, Any],
    at_time_min: int,
) -> dict[str, Any]:
    """Replan remaining water and windows after a shortage, power_cut, or pump_derate."""
    at_min = float(at_time_min)

    delivered_before: dict[str, float] = {}
    kept_pieces: dict[str, list[tuple[float, float]]] = {}
    before_L_map: dict[str, float] = {}
    rem_demands: dict[str, float] = {}
    priorities: dict[str, float] = {}

    for p in plots_data:
        pid = p["id"]
        before_L_map[pid] = float(p["litres"])
        priorities[pid] = float(p["priority"])
        kept: list[tuple[float, float]] = []
        deliv_min = 0.0
        for s, e in p.get("slots", []):
            s_f, e_f = float(s), float(e)
            if e_f <= at_min:
                kept.append((s_f, e_f))
                deliv_min += e_f - s_f
            elif s_f < at_min < e_f:
                kept.append((s_f, at_min))
                deliv_min += at_min - s_f
        deliv_l = round(deliv_min * pump_rate_lpm, 2)
        delivered_before[pid] = deliv_l
        kept_pieces[pid] = kept
        rem_demands[pid] = max(0.0, float(p["demand_L"]) - deliv_l)

    total_delivered_before = sum(delivered_before.values())

    rem_windows: list[tuple[float, float]] = []
    for ws, we in power_windows:
        s_f = max(float(ws), at_min)
        e_f = float(we)
        if e_f > s_f:
            rem_windows.append((s_f, e_f))

    rem_rate = float(pump_rate_lpm)
    rem_stock = max(0.0, float(stock_L) - total_delivered_before)
    cause_en = ""
    cause_kn = ""  # needs native review

    if event_type == "shortage":
        raw_pct = float(params.get("pct", 0.30))
        frac = raw_pct / 100.0 if raw_pct > 1.0 else raw_pct
        frac = max(0.0, min(1.0, frac))
        rem_stock = max(0.0, float(stock_L) * (1.0 - frac) - total_delivered_before)
        pct_int = round(frac * 100)
        cause_en = f"water supply fell {pct_int}%"
        cause_kn = f"ನೀರಿನ ಲಭ್ಯತೆ {pct_int}% ಕಡಿಮೆಯಾಗಿದೆ"
    elif event_type == "power_cut":
        cut_start = float(params.get("cut_start_min", at_min))
        cut_end = float(params.get("cut_end_min", at_min + 25.0))
        rem_windows = _subtract_interval(rem_windows, cut_start, cut_end)
        hh = f"{int(cut_end) // 60:02d}:{int(cut_end) % 60:02d}"
        cause_en = f"power cut until {hh}"
        cause_kn = f"{hh} ರವರೆಗೆ ವಿದ್ಯುತ್ ಕಡಿತ"
    elif event_type == "pump_derate":
        factor = float(params.get("factor", 0.70))
        rem_rate = max(10.0, rem_rate * factor)
        pct_int = round((1.0 - factor) * 100)
        cause_en = f"pump output dropped {pct_int}%"
        cause_kn = f"ಪಂಪ್ ಸಾಮರ್ಥ್ಯ {pct_int}% ಕಡಿಮೆಯಾಗಿದೆ"

    rem_windows_int = [(int(round(s)), int(round(e))) for s, e in rem_windows if e > s]
    active_windows_int: list[tuple[int, int]] = []
    for ws, we in power_windows:
        if ws < at_time_min:
            active_windows_int.append((int(ws), int(min(we, at_time_min))))
    active_windows_int.extend(rem_windows_int)

    rem_supply_L = compute_supply_cap_L(rem_windows_int, rem_rate, rem_stock)
    rem_alloc = allocate_water(rem_demands, priorities, rem_supply_L)
    rem_turns = schedule_turns(rem_alloc, priorities, rem_windows_int, rem_rate)

    updated_plots: list[dict[str, Any]] = []
    receipts: list[dict[str, Any]] = []

    for p in plots_data:
        pid = p["id"]
        before_L = before_L_map[pid]
        turn = rem_turns[pid]
        after_L = round(delivered_before[pid] + turn.litres, 1)
        all_slots = kept_pieces[pid] + list(turn.pieces)
        delta_L = round(after_L - before_L, 1)

        new_p = dict(p)
        new_p["litres"] = after_L
        new_p["delivered_before_L"] = delivered_before[pid]
        new_p["slots"] = [[round(a, 1), round(b, 1)] for a, b in all_slots]
        updated_plots.append(new_p)

        if abs(delta_L) >= 100.0:
            receipts.append(
                {
                    "plot": pid,
                    "farmer": p["farmer"],
                    "before_L": round(before_L),
                    "after_L": round(after_L),
                    "delta_L": round(delta_L),
                    "cause": event_type,
                    "text_en": (
                        f"{p['farmer']} ({pid}): Was {round(before_L):,} L, "
                        f"now {round(after_L):,} L, because {cause_en}."
                    ),
                    "text_kn": (
                        f"{p['farmer']} ({pid}): ಮೊದಲು {round(before_L):,} L, "
                        f"ಈಗ {round(after_L):,} L ({cause_kn})."
                    ),
                }
            )

    return {
        "plots": updated_plots,
        "receipts": receipts,
        "delivered_before_total_L": round(total_delivered_before, 1),
        "remaining_supply_L": round(rem_supply_L, 1),
        "remaining_windows": rem_windows_int,
        "active_windows": active_windows_int,
        "effective_pump_rate_lpm": rem_rate,
        "event": {
            "type": event_type,
            "at_time_min": at_time_min,
            "cause_en": cause_en,
            "cause_kn": cause_kn,
        },
    }
