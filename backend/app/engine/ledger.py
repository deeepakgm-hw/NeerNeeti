"""FairShare Ledger calculations: received ratio, debt, capped nudge, and priority."""

from dataclasses import dataclass

from .needscore import CRITICAL_THRESHOLD

NON_CRITICAL_PRIORITY_CAP: float = 0.79


@dataclass(frozen=True)
class DeliveryRecord:
    date: str
    plot_id: str
    requested_L: float
    allocated_L: float
    delivered_L: float


def compute_received_ratios(
    plot_ids: list[str],
    deliveries: list[DeliveryRecord],
) -> dict[str, float]:
    """Compute sum(delivered) / sum(requested) per plot over the provided records."""
    req_totals: dict[str, float] = {pid: 0.0 for pid in plot_ids}
    del_totals: dict[str, float] = {pid: 0.0 for pid in plot_ids}

    for rec in deliveries:
        if rec.plot_id in req_totals:
            req_totals[rec.plot_id] += max(0.0, rec.requested_L)
            del_totals[rec.plot_id] += max(0.0, rec.delivered_L)

    ratios: dict[str, float] = {}
    for pid in plot_ids:
        if req_totals[pid] <= 0.0:
            ratios[pid] = 1.0
        else:
            ratios[pid] = del_totals[pid] / req_totals[pid]
    return ratios


def compute_debts_and_nudges(
    ratios: dict[str, float],
    nudge_cap: float = 0.08,
) -> tuple[dict[str, float], dict[str, float]]:
    """Compute debt_i = max(0, mean(ratio) - ratio_i) and nudge_i = min(cap, 0.5 * debt_i)."""
    if not ratios:
        return {}, {}
    mean_ratio = sum(ratios.values()) / len(ratios)
    debts: dict[str, float] = {}
    nudges: dict[str, float] = {}
    for pid, ratio in ratios.items():
        debt = max(0.0, mean_ratio - ratio)
        debts[pid] = debt
        nudges[pid] = min(nudge_cap, 0.5 * debt)
    return debts, nudges


def compute_priority(need_score: float, nudge: float) -> float:
    """Compute P_i = NeedScore_i + nudge_i, capping non-critical plots at 0.79."""
    if need_score >= CRITICAL_THRESHOLD:
        return float(need_score + nudge)
    return float(min(NON_CRITICAL_PRIORITY_CAP, need_score + nudge))


def compute_fairness_gap(ratios: dict[str, float]) -> float:
    """Fairness gap = max(received_ratio) - min(received_ratio)."""
    if not ratios:
        return 0.0
    vals = list(ratios.values())
    return max(vals) - min(vals)
