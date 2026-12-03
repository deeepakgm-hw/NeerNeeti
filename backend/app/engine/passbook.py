"""Pure-Python SHA-256 hash chain for the tamper-evident delivery passbook.

Note: Tamper-evident hash chain only — not tamper-proof, not a blockchain.
"""

import hashlib
import json
from typing import Any

GENESIS_HASH: str = "0" * 64
PASSBOOK_DISCLAIMER: str = (
    "Tamper-evident SHA-256 hash chain — not tamper-proof, not a blockchain."
)


def compute_delivery_hash(
    prev_hash: str,
    date: str,
    plot_id: str,
    requested_L: float,
    allocated_L: float,
    delivered_L: float,
    note: str = "",
) -> str:
    """Compute deterministic SHA-256 hex digest for one delivery record."""
    payload = json.dumps(
        {
            "prev_hash": prev_hash,
            "date": date,
            "plot_id": plot_id,
            "requested_L": round(float(requested_L), 2),
            "allocated_L": round(float(allocated_L), 2),
            "delivered_L": round(float(delivered_L), 2),
            "note": note or "",
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def verify_hash_chain(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Verify sequential SHA-256 hash chain across delivery records ordered by id ASC."""
    expected_prev = GENESIS_HASH
    for idx, rec in enumerate(records):
        rec_prev = rec.get("prev_hash")
        rec_hash = rec.get("entry_hash")
        computed = compute_delivery_hash(
            prev_hash=expected_prev,
            date=str(rec["date"]),
            plot_id=str(rec["plot_id"]),
            requested_L=float(rec["requested_L"]),
            allocated_L=float(rec["allocated_L"]),
            delivered_L=float(rec["delivered_L"]),
            note=str(rec.get("note") or ""),
        )
        if rec_prev != expected_prev or rec_hash != computed:
            return {
                "valid": False,
                "checked_count": idx + 1,
                "total_count": len(records),
                "broken_index": idx,
                "broken_id": rec.get("id"),
                "latest_hash": rec_hash or expected_prev,
                "disclaimer": PASSBOOK_DISCLAIMER,
            }
        expected_prev = computed

    return {
        "valid": True,
        "checked_count": len(records),
        "total_count": len(records),
        "broken_index": None,
        "broken_id": None,
        "latest_hash": expected_prev,
        "disclaimer": PASSBOOK_DISCLAIMER,
    }
