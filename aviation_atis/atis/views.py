
import re
from datetime import timedelta

import requests

import subprocess
import shutil
import json
import tempfile
import os

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.utils.timezone import localtime
from django.http import FileResponse

from .models import AtisReport
from .services import poll_airport


def dashboard(request):
    airports = list(settings.WATCH_AIRPORTS)

    return render(
        request,
        "atis/dashboard.html",
        {
            "airports": airports,
            "CARTO_API_KEY": getattr(settings, "CARTO_API_KEY", ""),
        },
    )


def reports_api(request):
    airports = list(settings.WATCH_AIRPORTS)

    requested = request.GET.get("airport", "").strip().upper()

    if requested and not re.fullmatch(r"[A-Z]{4}", requested):
        return JsonResponse(
            {"error": "Enter a valid four-letter ICAO airport code."},
            status=400,
        )

    selected = requested or (airports[0] if airports else "KBOI")

    # Fetch airports outside WATCH_AIRPORTS on demand.
    if selected not in airports:
        latest = AtisReport.objects.filter(airport=selected).first()

        if (
            not latest
            or timezone.now() - latest.fetched_at > timedelta(minutes=5)
        ):
            result = poll_airport(selected)

            if not result.get("ok") and not latest:
                return JsonResponse(
                    {
                        "error": (
                            f"Could not fetch ATIS for {selected}. "
                            "Check the airport code or provider availability."
                        )
                    },
                    status=502,
                )

        airports.append(selected)

    latest = AtisReport.objects.filter(airport=selected).first()

    history = (
        AtisReport.objects
        .filter(airport=selected)
        .order_by("-fetched_at")[:10]
    )

    def serialize(report):
        return {
            "airport": report.airport,
            "letter": report.information_letter,
            "text": report.raw_text,
            "fetched_at": localtime(report.fetched_at).isoformat(),
        }

    return JsonResponse(
        {
            "airports": airports,
            "selected": selected,
            "current": serialize(latest) if latest else None,
            "history": [serialize(report) for report in history],
        }
    )


def airport_search_api(request):
    """
    Worldwide airport search.

    Searches by airport name, city, ICAO, or IATA.
    Returns airport coordinates when available.
    """

    query = request.GET.get("q", "").strip()

    if len(query) < 2:
        return JsonResponse({"results": []})

    api_key = getattr(settings, "ATIS_RELAY_API_KEY", "")

    if not api_key:
        return JsonResponse(
            {"error": "ATIS Relay API key is not configured."},
            status=503,
        )

    try:
        response = requests.get(
            "https://atisrelay.com/api/airports",
            params={
                "q": query,
                "limit": 20,
            },
            headers={
                "X-Api-Key": api_key,
                "User-Agent": "DjangoAviationAtisDashboard/1.0",
            },
            timeout=getattr(settings, "POLL_TIMEOUT", 15),
        )

        response.raise_for_status()

        payload = response.json()

        # Handle common API response structures.
        airports = (
            payload.get("airports")
            or payload.get("results")
            or payload.get("data")
            or []
        )

        results = []

        for airport in airports:

            code = (
                airport.get("icao")
                or airport.get("ident")
                or airport.get("icao_code")
                or ""
            ).upper()

            if not re.fullmatch(r"[A-Z]{4}", code):
                continue

            # Coordinate field variations.
            latitude = (
                airport.get("latitude")
                or airport.get("lat")
                or airport.get("latitude_deg")
            )

            longitude = (
                airport.get("longitude")
                or airport.get("lon")
                or airport.get("lng")
                or airport.get("longitude_deg")
            )

            # Coordinates may sometimes be nested.
            coordinates = airport.get("coordinates")

            if isinstance(coordinates, dict):
                latitude = latitude or coordinates.get("latitude") or coordinates.get("lat")
                longitude = longitude or coordinates.get("longitude") or coordinates.get("lon")

            try:
                latitude = float(latitude) if latitude is not None else None
                longitude = float(longitude) if longitude is not None else None
            except (ValueError, TypeError):
                latitude = None
                longitude = None

            # Reject invalid coordinates.
            if latitude is not None:
                if not -90 <= latitude <= 90:
                    latitude = None

            if longitude is not None:
                if not -180 <= longitude <= 180:
                    longitude = None

            results.append(
                {
                    "icao": code,
                    "iata": airport.get("iata") or airport.get("iata_code") or "",
                    "name": airport.get("name") or code,
                    "city": airport.get("city") or airport.get("municipality") or "",
                    "state": airport.get("state_code") or airport.get("state") or "",
                    "country": airport.get("country") or airport.get("country_code") or "",
                    "latitude": latitude,
                    "longitude": longitude,
                }
            )

        return JsonResponse(
            {
                "results": results,
                "query": query,
            }
        )

    except requests.RequestException as exc:
        print(f"Airport search API error: {exc}")

        return JsonResponse(
            {
                "error": (
                    "Airport search service is unavailable. "
                    "Try entering an ICAO code directly."
                )
            },
            status=502,
        )

    except (ValueError, TypeError) as exc:
        print(f"Airport search response error: {exc}")

        return JsonResponse(
            {"error": "Invalid response from airport search provider."},
            status=502,
        )

def ralph_audio_api(request):
    if request.method != "POST":
        return JsonResponse({"error": "POST required."}, status=405)

    temp_dir = None

    try:
        payload = json.loads(request.body.decode("utf-8"))
        text = str(payload.get("text", "")).strip()

        if not text:
            return JsonResponse({"error": "No speech text provided."}, status=400)

        if len(text) > 5000:
            return JsonResponse({"error": "Text is too long."}, status=400)

        temp_dir = tempfile.mkdtemp(prefix="ralph_atis_")

        aiff_path = os.path.join(temp_dir, "speech.aiff")
        audio_path = os.path.join(temp_dir, "speech.wav")

        # Explicitly synthesize using macOS voice Ralph
        subprocess.run(
            ["say", "-v", "Ralph", "-r", "165", "-o", aiff_path, text],
            check=True,
            capture_output=True,
            text=True,
        )

        # Convert native AIFF audio to WAV
        subprocess.run(
            ["afconvert", "-f", "WAVE", "-d", "LEI16", aiff_path, audio_path],
            check=True,
            capture_output=True,
            text=True,
        )

        if not os.path.exists(audio_path) or os.path.getsize(audio_path) == 0:
            shutil.rmtree(temp_dir, ignore_errors=True)
            return JsonResponse(
                {"error": "Audio generation failed."},
                status=500,
            )

        response = FileResponse(
            open(audio_path, "rb"),
            content_type="audio/wav",
            filename="ralph_atis.wav",
        )

        response._resource_closers.append(
            lambda: shutil.rmtree(temp_dir, ignore_errors=True)
        )

        return response

    except Exception as exc:
        if temp_dir:
            shutil.rmtree(temp_dir, ignore_errors=True)

        print(f"Ralph TTS error: {exc}")

        return JsonResponse(
            {"error": f"Ralph audio generation failed: {exc}"},
            status=500,
        )