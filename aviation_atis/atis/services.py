import logging
import requests
from django.conf import settings
from django.utils import timezone
from .models import AtisReport

logger = logging.getLogger("atis")

API_BASE = "https://atisrelay.com/api/atis"

def fetch_atis(airport: str) -> dict:
    if not settings.ATIS_RELAY_API_KEY:
        raise RuntimeError("Missing ATIS_RELAY_API_KEY. Set it in your .env file.")
    response = requests.get(
        API_BASE,
        params={"icao": airport},
        headers={"X-Api-Key": settings.ATIS_RELAY_API_KEY,
                 "User-Agent": "DjangoAviationAtisDashboard/1.0"},
        timeout=settings.POLL_TIMEOUT,
    )
    response.raise_for_status()
    payload = response.json()
    atis = payload.get("atis") or {}
    if not atis:
        raise ValueError(f"No ATIS returned for {airport}")
    return {
        "airport": airport,
        "letter": str(atis.get("atisCode") or atis.get("letter") or ""),
        "text": str(atis.get("dataBody") or ""),
        "source_timestamp": timezone.now(),
    }

def save_if_changed(data: dict):
    airport = data["airport"]
    latest = AtisReport.objects.filter(airport=airport).first()
    if latest and latest.information_letter == data["letter"] and latest.raw_text == data["text"]:
        logger.info("%s: unchanged (Information %s)", airport, data["letter"] or "—")
        return latest, False

    report = AtisReport.objects.create(
        airport=airport,
        information_letter=data["letter"],
        raw_text=data["text"],
        source_timestamp=data["source_timestamp"],
    )
    logger.info("%s: NEW ATIS Information %s: %s",
                airport, data["letter"] or "—", data["text"])
    return report, True

def poll_airport(airport: str):
    try:
        data = fetch_atis(airport)
        report, changed = save_if_changed(data)
        return {"airport": airport, "ok": True, "changed": changed, "report": report}
    except Exception:
        logger.exception("ATIS poll failed for %s", airport)
        return {"airport": airport, "ok": False, "changed": False, "error": "Fetch failed; check server log."}
