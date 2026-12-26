"""A fake participants API with 6,000 made-up people, for testing without real data.

Usage: python3 fake_api.py [PORT]

Imitates the documented behavior of GET /race/:race_id/participants with
format=json. Accepts only the fake credentials in credentials.sample.json, and
only requests from this computer.
"""
import json
import random
import sys
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

SETTINGS = json.loads(Path(__file__).with_name("credentials.sample.json").read_text(encoding="utf-8"))
EVENTS = {"101": 4500, "102": 1500}  # Event ID: number of participants
MAX_PAGE_SIZE = 2500
FIRST = ["Alex", "Bailey", "Casey", "Devon", "Émile", "Frankie", "Harper", "Jamie", "Morgan", "Zoë"]
LAST = ["Example", "Fake", "Mock", "O'Sample", "Placeholder", "Specimen", "Test", "Testington, Jr."]


def make_participants():
    rng = random.Random(1)  # A fixed seed gives the same people every time
    people, registration_id = {}, 1000
    for event_id, count in EVENTS.items():
        people[event_id] = []
        for _ in range(count):
            registration_id += 1
            people[event_id].append({
                "user": {
                    "user_id": registration_id + 500000,
                    "first_name": rng.choice(FIRST),
                    "last_name": rng.choice(LAST),
                    "email": f"runner{registration_id}@example.com",
                    "address": {"street": "1 Example St", "city": "Sampletown", "state": "NJ",
                                "zipcode": "00000", "country_code": "US"},
                    "dob": str(date(1950, 1, 1) + timedelta(days=rng.randrange(20000))),
                    "gender": rng.choice("MFX"),
                    "phone": f"555-555-01{rng.randrange(100):02d}",
                },
                "registration_id": registration_id,
                "event_id": int(event_id),
                "bib_num": registration_id - 1000 if rng.random() < 0.8 else None,
                "amount_paid": "$25.00",
            })
    return people


PARTICIPANTS = make_participants()


class FakeApi(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        # The real API can also send errors with HTTP status 200
        body = json.dumps(self.respond(url.path, {k: v[0] for k, v in parse_qs(url.query).items()})).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def respond(self, path, query):
        def error(code, message):
            return {"error": {"error_code": code, "error_msg": message}}

        expected = SETTINGS["params"]
        if query.get("rsu_api_reg") != expected["rsu_api_reg"] or any(
            self.headers.get(name) != value for name, value in SETTINGS["headers"].items()
        ):
            return error(17, "Invalid API caller credentials.")
        if any(query.get(name) != expected[name] for name in ("api_key", "api_secret")):
            return error(6, "Key authentication failed")
        if path != f"/rest/race/{SETTINGS['race_id']}/participants":
            return error(1, "Unknown method")
        if query.get("format") != "json":
            return error(10, "Response format not supported for this REST method")
        event_ids = query.get("event_id", "").split(",")
        try:
            page, size = int(query.get("page", 1)), int(query.get("results_per_page", 50))
        except ValueError:
            return error(3, "Invalid parameters")
        if page < 1 or not 1 <= size <= MAX_PAGE_SIZE or any(e not in PARTICIPANTS for e in event_ids):
            return error(3, "Invalid parameters")

        rows = [row for event_id in event_ids for row in PARTICIPANTS[event_id]][(page - 1) * size:page * size]
        return [
            {"event": {"event_id": int(e)}, "participants": [r for r in rows if r["event_id"] == int(e)]}
            for e in event_ids
        ]

    def log_message(self, *args):
        pass  # The default log would show the credentials in the URL


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    print(f"Fake API at http://localhost:{port}/rest with {sum(EVENTS.values())} made-up participants. Ctrl+C stops it.",
          flush=True)
    try:
        ThreadingHTTPServer(("127.0.0.1", port), FakeApi).serve_forever()
    except KeyboardInterrupt:
        pass
