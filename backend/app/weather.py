"""Open-Meteo weather client for Davangere with JSON cache and bundled sample fallback."""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

import httpx

from .engine.seed_village import DAVANGERE_LAT, DAVANGERE_LON

SAMPLE_WEATHER_PATH = Path(__file__).with_name("sample_weather.json")
CACHE_WEATHER_PATH = Path(__file__).with_name("weather_cache.json")

OPEN_METEO_URL = (
    f"https://api.open-meteo.com/v1/forecast"
    f"?latitude={DAVANGERE_LAT}&longitude={DAVANGERE_LON}"
    f"&daily=et0_fao_evapotranspiration,precipitation_sum"
    f"&timezone=Asia%2FKolkata&forecast_days=3"
)


def _summarize(payload: dict[str, Any], source: str, fetched_at: str) -> dict[str, Any]:
    daily = payload.get("daily", {})
    et0_list = daily.get("et0_fao_evapotranspiration") or [5.2]
    rain_list = daily.get("precipitation_sum") or [0.0, 0.0]
    et0_today = float(et0_list[0]) if len(et0_list) > 0 and et0_list[0] is not None else 5.2
    rain_48h = float(sum(x for x in rain_list[:2] if x is not None))
    return {
        "source": source,
        "fetched_at": fetched_at,
        "latitude": payload.get("latitude", DAVANGERE_LAT),
        "longitude": payload.get("longitude", DAVANGERE_LON),
        "et0_today_mm": round(et0_today, 2),
        "rain_next_48h_mm": round(rain_48h, 2),
        "daily": daily,
    }


def get_weather(allow_network: bool = True) -> dict[str, Any]:
    """Fetch Open-Meteo daily ET0 and rain, caching to JSON and falling back to cache/sample."""
    now_iso = datetime.now(timezone.utc).isoformat()

    if allow_network:
        try:
            with httpx.Client(timeout=4.0) as client:
                resp = client.get(OPEN_METEO_URL)
                resp.raise_for_status()
                data = resp.json()
            if "daily" in data:
                cached_doc = {"fetched_at": now_iso, "payload": data}
                CACHE_WEATHER_PATH.write_text(json.dumps(cached_doc, indent=2), encoding="utf-8")
                return _summarize(data, source="live", fetched_at=now_iso)
        except Exception:
            pass

    if CACHE_WEATHER_PATH.exists():
        try:
            cached = json.loads(CACHE_WEATHER_PATH.read_text(encoding="utf-8"))
            return _summarize(
                cached["payload"],
                source="cache",
                fetched_at=cached.get("fetched_at", now_iso),
            )
        except Exception:
            pass

    sample = json.loads(SAMPLE_WEATHER_PATH.read_text(encoding="utf-8"))
    return _summarize(sample, source="sample", fetched_at=now_iso)
