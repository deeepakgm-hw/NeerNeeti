"""Dynamic Sabha quorum calculation for variable-size farmer groups."""


def compute_quorum(participant_count: int) -> int:
    """Return strict majority quorum floor(N / 2) + 1, or 0 when N <= 0."""
    if participant_count <= 0:
        return 0
    return (participant_count // 2) + 1
