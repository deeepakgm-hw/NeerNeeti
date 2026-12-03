"""Sequential pump window scheduler for allocated turns."""

from dataclasses import dataclass

from .crops import DEFAULT_PUMP_RATE_LPM


@dataclass(frozen=True)
class ScheduledTurn:
    plot_id: str
    litres: float
    pieces: tuple[tuple[float, float], ...]  # (start_min, end_min)

    @property
    def total_minutes(self) -> float:
        return sum(end - start for start, end in self.pieces)


def compute_supply_cap_L(
    power_windows: list[tuple[int, int]] | tuple[tuple[int, int], ...],
    pump_rate_lpm: float = DEFAULT_PUMP_RATE_LPM,
    water_stock_L: float = 108_000.0,
) -> float:
    """Daily water available S = min(water_stock_L, sum(window_minutes) * pump_lpm)."""
    total_window_min = sum(max(0, end - start) for start, end in power_windows)
    return float(min(water_stock_L, total_window_min * pump_rate_lpm))


def schedule_turns(
    allocations_L: dict[str, float],
    priorities: dict[str, float],
    power_windows: list[tuple[int, int]] | tuple[tuple[int, int], ...],
    pump_rate_lpm: float = DEFAULT_PUMP_RATE_LPM,
) -> dict[str, ScheduledTurn]:
    """Order plots by priority descending and fit turns into power windows."""
    ordered_ids = sorted(
        allocations_L.keys(),
        key=lambda pid: (-priorities.get(pid, 0.0), pid),
    )
    windows = [(float(s), float(e)) for s, e in power_windows if e > s]

    result: dict[str, ScheduledTurn] = {}
    win_idx = 0
    cursor = windows[0][0] if windows else 0.0

    for pid in ordered_ids:
        litres = float(allocations_L.get(pid, 0.0))
        if litres <= 0.0 or pump_rate_lpm <= 0.0 or win_idx >= len(windows):
            result[pid] = ScheduledTurn(plot_id=pid, litres=0.0, pieces=())
            continue

        rem_min = litres / pump_rate_lpm
        pieces: list[tuple[float, float]] = []

        while rem_min > 1e-6 and win_idx < len(windows):
            w_start, w_end = windows[win_idx]
            if cursor < w_start:
                cursor = w_start
            avail = w_end - cursor
            if avail <= 1e-6:
                win_idx += 1
                if win_idx < len(windows):
                    cursor = windows[win_idx][0]
                continue

            take = min(rem_min, avail)
            pieces.append((round(cursor, 4), round(cursor + take, 4)))
            cursor += take
            rem_min -= take

            if cursor >= w_end - 1e-6:
                win_idx += 1
                if win_idx < len(windows):
                    cursor = windows[win_idx][0]

        actual_litres = (
            round(litres, 1)
            if rem_min <= 1e-6
            else round(sum(e - s for s, e in pieces) * pump_rate_lpm, 1)
        )
        result[pid] = ScheduledTurn(
            plot_id=pid,
            litres=actual_litres,
            pieces=tuple(pieces),
        )

    return result
