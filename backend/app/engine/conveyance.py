"""Illustrative conveyance-loss calculations for Tail-End Shield.

Note: Conveyance-loss rates are illustrative starting assumptions,
not hydraulic engineering or agronomic advice.
"""

CHANNEL_LOSS_PER_100M: float = 0.06  # 6% per 100 m open earthen channel
CHANNEL_MAX_LOSS: float = 0.35
PIPE_LOSS_PER_100M: float = 0.01     # 1% per 100 m piped conveyance
PIPE_MAX_LOSS: float = 0.10


def compute_conveyance_factor(
    distance_m: float,
    conveyance_type: str = "channel",
    enabled: bool = True,
) -> tuple[float, float]:
    """Return (loss_fraction, delivery_factor) for a plot at `distance_m`.

    When Tail-End Shield is disabled, returns (0.0, 1.0).
    """
    if not enabled or distance_m <= 0.0:
        return (0.0, 1.0)

    if conveyance_type == "pipe":
        loss = min(PIPE_MAX_LOSS, (distance_m / 100.0) * PIPE_LOSS_PER_100M)
    else:
        loss = min(CHANNEL_MAX_LOSS, (distance_m / 100.0) * CHANNEL_LOSS_PER_100M)

    loss = max(0.0, min(0.9, loss))
    return (round(loss, 4), round(1.0 - loss, 4))
