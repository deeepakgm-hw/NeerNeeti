"""Bhoomi (Land Intelligence) core engine: OCR, extraction, GIS lookup, and HMAC verification."""

import hashlib
import hmac
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Any

from .field_extractor import extract_fields, parse_area_to_acres
from .validators import validate_fields

_PARCELS_PATH = Path(__file__).parent / "seeded_parcels.json"
_PARCELS_INDEX: dict[str, dict[str, Any]] | None = None


def _get_parcels_index() -> dict[str, dict[str, Any]]:
    global _PARCELS_INDEX
    if _PARCELS_INDEX is None:
        if _PARCELS_PATH.exists():
            data = json.loads(_PARCELS_PATH.read_text(encoding="utf-8"))
            _PARCELS_INDEX = {
                str(p["survey_number"]).strip().lower().replace(" ", ""): p for p in data
            }
        else:
            _PARCELS_INDEX = {}
    return _PARCELS_INDEX


def lookup_gis_parcel(survey_number: str) -> dict[str, Any] | None:
    """Look up a cadastral parcel by survey number from seeded GIS data."""
    if not survey_number:
        return None
    key = survey_number.strip().lower().replace(" ", "")
    return _get_parcels_index().get(key)


def _find_tesseract() -> str | None:
    env_cmd = os.environ.get("TESSERACT_CMD", "").strip()
    if env_cmd and os.path.exists(env_cmd):
        return env_cmd
    for candidate in (
        shutil.which("tesseract"),
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ):
        if candidate and os.path.exists(candidate):
            return candidate
    return None


def run_document_ocr(file_bytes: bytes, filename: str, language_hint: str = "eng") -> dict[str, Any]:
    """Run real local OCR via Tesseract (or decode plain UTF-8 text files). Never fakes OCR."""
    ext = Path(filename).suffix.lower()
    if ext == ".txt":
        text = file_bytes.decode("utf-8", errors="replace")
        return {"ok": True, "provider": "plain_text", "raw_text": text, "confidence": 0.95}

    provider = os.environ.get("BHOOMI_OCR_PROVIDER", "tesseract").lower()
    if provider == "none":
        return {"ok": False, "provider": "none", "raw_text": "", "error": "OCR disabled (BHOOMI_OCR_PROVIDER=none)"}

    tess = _find_tesseract()
    if not tess:
        return {"ok": False, "provider": "tesseract_missing", "raw_text": "", "error": "Tesseract binary not found on host"}

    lang_map = {"en": "eng", "kn": "kan+eng", "hi": "hin+eng", "mr": "mar+eng", "ta": "tam+eng", "te": "tel+eng", "bn": "ben+eng"}
    tess_lang = lang_map.get(language_hint, "eng")

    with tempfile.NamedTemporaryFile(suffix=ext or ".png", delete=False) as tmp:
        tmp.write(file_bytes)
        tmp_path = tmp.name

    try:
        proc = subprocess.run(
            [tess, tmp_path, "stdout", "-l", tess_lang],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
        )
        if proc.returncode != 0 and tess_lang != "eng":
            proc = subprocess.run(
                [tess, tmp_path, "stdout", "-l", "eng"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=20,
            )
        if proc.returncode != 0:
            return {"ok": False, "provider": "tesseract", "raw_text": "", "error": proc.stderr.strip() or "Tesseract failed"}
        text = proc.stdout.strip()
        return {"ok": True, "provider": "tesseract", "raw_text": text, "confidence": 0.85 if text else 0.0}
    finally:
        try:
            os.remove(tmp_path)
        except OSError:
            pass


def extract_and_validate_land_record(
    raw_text: str,
    record_id: str,
    language: str = "en",
) -> dict[str, Any]:
    """Run rule-based extraction + GIS area cross-check + consistency validation."""
    ext = extract_fields(raw_text=raw_text, bounding_boxes=[], language=language)
    fields = ext.get("fields", {})
    conf = ext.get("confidence_per_field", {})
    survey_no = fields.get("survey_number") or ""
    gis = lookup_gis_parcel(survey_no)
    gis_acres = gis.get("area_gis") if gis else None
    val = validate_fields(
        fields=fields,
        record_id=record_id,
        confidence_per_field=conf,
        gis_area_acres=gis_acres,
    )
    return {
        "fields": fields,
        "confidence_per_field": conf,
        "extraction_sources": ext.get("extraction_sources", {}),
        "needs_review": ext.get("needs_review", []),
        "area_acres": parse_area_to_acres(fields.get("plot_area") or "") if fields.get("plot_area") else None,
        "gis_parcel": gis,
        "validation": val,
    }


def generate_verification_token(record_id: str) -> str:
    """Generate a deterministic HMAC-SHA256 verification token (first 20 hex chars)."""
    secret = os.environ.get("VERIFICATION_SECRET_KEY", "vasudha-mithra-local-dev-verification-key")
    sig = hmac.new(secret.encode("utf-8"), record_id.strip().lower().encode("utf-8"), hashlib.sha256).hexdigest()
    return sig[:20]


def verify_record_token(record_id: str, token: str) -> bool:
    """Constant-time verification of a record's HMAC token."""
    if not token or not token.strip():
        return False
    return hmac.compare_digest(generate_verification_token(record_id), token.strip().lower())


def compute_audit_hash(prev_hash: str, record_id: str, action: str, payload_json: str, created_at: str) -> str:
    """Compute SHA-256 hash chain entry for land-record audit trail."""
    body = f"{prev_hash}|{record_id}|{action}|{payload_json}|{created_at}"
    return hashlib.sha256(body.encode("utf-8")).hexdigest()
