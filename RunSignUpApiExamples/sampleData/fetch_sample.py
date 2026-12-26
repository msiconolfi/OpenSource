"""Fetch every page of a test race and check that no participants are lost.

Usage: python3 fetch_sample.py

Uses credentials.json, or credentials.sample.json if that does not exist.
Prints counts only, never personal details.
"""
import json
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

PAGE_SIZE = 2500  # The most that the API allows now. A lower limit works too.

folder = Path(__file__).parent
file = folder / "credentials.json"
if not file.exists():
    file = folder / "credentials.sample.json"
settings = json.loads(file.read_text(encoding="utf-8"))
print(f"Using {file.name} with {settings['base_url']}")

ids = []
page = 1

# Get pages until one is empty
while True:
    query = urlencode({
        **settings["params"],
        "format": "json",
        "event_id": settings["event_ids"],
        "page": page,
        "results_per_page": PAGE_SIZE,
        "supports_nb": "T",
    })
    url = f"{settings['base_url']}/race/{settings['race_id']}/participants?{query}"
    try:
        with urlopen(Request(url, headers=settings["headers"]), timeout=60) as response:
            data = json.load(response)
    except HTTPError as error:
        sys.exit(f"Request failed (HTTP {error.code}): {error.read().decode(errors='replace')}")
    except URLError as error:
        sys.exit(f"Could not connect: {error.reason}")

    # Errors can arrive with HTTP status 200, so check the body as well
    if "error" in data:
        sys.exit(f"Request failed: {json.dumps(data)}")

    rows = [row["registration_id"] for event in data for row in event.get("participants") or []]
    if not rows:
        break
    print(f"Page {page}: {len(rows)} participants")
    ids += rows
    page += 1

if len(ids) != len(set(ids)):
    sys.exit(f"Failed: {len(ids) - len(set(ids))} participants arrived more than once")
print(f"OK: {len(ids)} participants, no duplicates")
