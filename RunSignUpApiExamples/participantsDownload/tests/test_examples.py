#!/usr/bin/env python3
"""Run the commands in README.md against a fake API with made-up participants.

Usage: python3 tests/test_examples.py

Needs no RunSignup account. Skips the tools that are not installed, unless the
environment variable REQUIRE_ALL_TOOLS is set. Set TEST_REPORT to a file name to
save a table of the results per language.
"""
import csv
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

SOURCE = Path(__file__).resolve().parent.parent
WINDOWS = os.name == "nt"
API = "https://api.runsignup.com/rest"
MAX_PAGE_SIZE = 2500

# Characters that need encoding in a URL show whether the examples encode them
KEY, SECRET, V2_KEY, V2_SECRET = "test+key", "test&secret", "test-v2-key", "test-v2-secret"
CALLER, PASSWORD = "1.test-token", "test-password"
SECRETS = (SECRET, "test%26secret", V2_SECRET, PASSWORD)

EVENTS = {"456": 6000, "789": 10, "2500": MAX_PAGE_SIZE, "0": 0}


def make_participants(event_id):
    return [{
        "registration_id": int(event_id) * 10000 + n,
        "event_id": int(event_id),
        "bib_num": None if n % 5 == 0 else n,
        "user": {"first_name": "Zoë", "last_name": 'O\'Test, "Jr."', "address": {"city": "Sampletown"}},
        "question_responses": [{"question_id": 1, "response": "Yes"}] if n % 3 == 0 else [],
    } for n in range(EVENTS[event_id])]


PARTICIPANTS = {event_id: make_participants(event_id) for event_id in EVENTS}


class FakeApi(BaseHTTPRequestHandler):
    limit_per_event = False
    limit = MAX_PAGE_SIZE

    def do_GET(self):
        url = urlparse(self.path)
        query = {name: values[0] for name, values in parse_qs(url.query).items()}
        # The real API can also send errors with HTTP status 200
        body = self.respond(url.path, query)
        body = (body if isinstance(body, str) else json.dumps(body, ensure_ascii=False)).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def respond(self, path, query):
        def error(code, message):
            return {"error": {"error_code": code, "error_msg": message}}

        if query.get("rsu_api_reg") != CALLER or self.headers.get("X-RSU-API-REG-SECRET") != PASSWORD:
            return error(17, "Invalid API caller credentials.")
        legacy = (query.get("api_key"), query.get("api_secret")) == (KEY, SECRET)
        v2 = (query.get("rsu_api_key"), self.headers.get("X-RSU-API-SECRET")) == (V2_KEY, V2_SECRET)
        if not legacy and not v2:
            return error(6, "Key authentication failed")
        if path != "/rest/race/123/participants":
            return error(7, "Permission Denied")

        size = min(int(query.get("results_per_page", 50)), self.limit)
        start = (int(query.get("page", 1)) - 1) * size
        event_ids = query["event_id"].split(",")
        if self.limit_per_event:
            rows = [row for event_id in event_ids for row in PARTICIPANTS[event_id][start:start + size]]
        else:
            rows = [row for event_id in event_ids for row in PARTICIPANTS[event_id]][start:start + size]
        if query.get("include_questions") != "T":
            rows = [{name: value for name, value in row.items() if name != "question_responses"} for row in rows]
        if query.get("format") == "csv":
            return "Registration ID\n" + "".join(f"{row['registration_id']}\n" for row in rows)
        return [{
            "event": {"event_id": int(event_id)},
            "participants": [row for row in rows if row["event_id"] == int(event_id)],
        } for event_id in event_ids]

    def log_message(self, *args):
        pass


def readme_commands():
    """Return the commands in the README that are for this system."""
    text = (SOURCE / "README.md").read_text(encoding="utf-8")
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    tools = "copy |curl.exe |" if WINDOWS else "cp |curl |sh |"
    commands = re.findall(rf"`((?:{tools}node |python3 |php |pwsh |powershell |jq )[^`]+)`", text)
    if not WINDOWS:  # The same scripts run in PowerShell 7
        commands = [command.replace("powershell -ExecutionPolicy Bypass", "pwsh") for command in commands]
    else:  # Windows comes with powershell, and the README says to use py
        commands = [command for command in commands if not command.startswith("pwsh ")]
        commands = [re.sub(r"^python3 ", "py ", command) for command in commands]
    return list(dict.fromkeys(commands))


COMMANDS = readme_commands()
SETUP = [c for c in COMMANDS if c.startswith(("cp ", "copy "))]
CURL = [c for c in COMMANDS if re.match(r"curl(\.exe)? -K", c)]
CONVERT = [c for c in COMMANDS if re.search(r"to[-_]csv", c)]
DOWNLOAD = [c for c in COMMANDS if re.search(r"participants\.(mjs|py|php|sh|ps1) ", c)]


def one(question_id, text, answer):
    """A question with one answer, as the API sends it."""
    return {"question_id": question_id, "question_text": text, "response": answer}


def several(question_id, text, *answers):
    """A question that allows several answers, as the API sends it."""
    return {"question_id": question_id, "question_text": text, "responses": list(answers), "response_ids": [1] * len(answers)}


# Language: how to recognize its commands, and how to get its version
LANGUAGES = {
    "curl": (r"^curl", "curl --version"),
    "Shell, with curl and jq": (r"\.sh\b", "jq --version"),
    "Node.js": (r"\.mjs\b", "node --version"),
    "Python": (r"\.py\b", "py --version" if WINDOWS else "python3 --version"),
    "PHP": (r"\.php\b", "php --version"),
    "PowerShell": (r"\.ps1\b", "powershell -Command $PSVersionTable.PSVersion.ToString()" if WINDOWS else "pwsh --version"),
    "jq": (r"\.jq\b", "jq --version"),
}
RESULTS = []  # (command, "passed", "failed" or "skipped")


def write_report(file):
    system = f"macOS {platform.mac_ver()[0]}" if platform.mac_ver()[0] else platform.platform()
    try:
        system = platform.freedesktop_os_release()["PRETTY_NAME"]
    except (AttributeError, OSError):
        pass  # Not Linux
    lines = [f"### {system} ({platform.machine()})", "", "| Language | Version | Passed | Failed | Skipped |",
             "| --- | --- | --- | --- | --- |"]
    for language, (pattern, version) in LANGUAGES.items():
        found = [result for command, result in RESULTS if re.search(pattern, command)]
        if found:
            output = subprocess.run(version, shell=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL).stdout.decode()
            number = re.search(r"\d+(\.\d+)+", output)
            counts = " | ".join(str(found.count(result)) for result in ("passed", "failed", "skipped"))
            lines.append(f"| {language} | {number.group() if number else 'Not installed'} | {counts} |")
    Path(file).write_text("\n".join(lines) + "\n", encoding="utf-8")


class ExamplesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeApi)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}/rest"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        """Copy the examples, point the copy at the fake API, and follow the README's first step."""
        FakeApi.limit_per_event, FakeApi.limit = False, MAX_PAGE_SIZE
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        for file in SOURCE.iterdir():
            if file.is_file() and file.name not in ("curl.cfg", "credentials.json"):
                shutil.copy(file, self.folder)
        for file in self.folder.glob("participants.*"):
            if file.suffix not in (".csv", ".json"):
                self.replace(file.name, {API: self.base_url})
        for name in ("participants.csv", "participants.json"):
            (self.folder / name).unlink(missing_ok=True)
        for command in SETUP:
            self.assertEqual(self.run_command(command).returncode, 0, command)
        for name in ("curl.cfg", "credentials.json"):
            self.replace(name, {"YOUR_API_KEY": KEY, "YOUR_API_SECRET": SECRET,
                                "YOUR_CALLER_TOKEN": CALLER, "YOUR_CALLER_PASSWORD": PASSWORD})

    def replace(self, name, changes):
        file = self.folder / name
        text = file.read_text(encoding="utf-8")
        for old, new in changes.items():
            text = text.replace(old, new)
        file.write_text(text, encoding="utf-8")

    def run_command(self, command):
        needed = [command.split()[0]] + (["curl", "jq"] if command.startswith("sh ") else [])
        for tool in needed:
            # copy is part of the Windows Command Prompt, not a program
            if tool != "copy" and not shutil.which(tool):
                if os.environ.get("REQUIRE_ALL_TOOLS"):
                    self.fail(f"{tool} is not installed")
                self.skipTest(f"{tool} is not installed")
        result = subprocess.run(
            command.replace(API, self.base_url), shell=True, cwd=self.folder, timeout=120,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            env={**os.environ, "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1", "NO_COLOR": "1"},
        )
        result.stdout = result.stdout.decode("utf-8", errors="replace")
        for secret in SECRETS:
            self.assertNotIn(secret, result.stdout, f"{command} printed a secret")
        return result

    def each(self, commands, check):
        """Run check(command) as a subtest per command, each with fresh output files."""
        for command in commands:
            for name in ("participants.csv", "participants.json"):
                (self.folder / name).unlink(missing_ok=True)
            with self.subTest(command):
                result = "failed"
                try:
                    check(command)
                    result = "passed"
                except unittest.SkipTest:
                    result = "skipped"
                    raise
                finally:
                    RESULTS.append((command, result))

    def check_downloads(self, *event_ids):
        for_events = lambda command: re.sub(r'"?\b456\b"?', f'"{",".join(event_ids)}"', command)
        self.each(DOWNLOAD, lambda command: self.check_download(for_events(command), event_ids))

    def check_download(self, command, event_ids):
        result = self.run_command(command)
        self.assertEqual(result.returncode, 0, result.stdout)
        expected = [row for event_id in event_ids for row in PARTICIPANTS[event_id]]
        actual = json.loads((self.folder / "participants.json").read_text(encoding="utf-8"))
        self.assertIn(f"Saved {len(expected)} participants", result.stdout)
        self.assertEqual(len(actual), len(expected))
        by_id = lambda rows: sorted(rows, key=lambda row: row["registration_id"])
        self.assertTrue(by_id(actual) == by_id(expected), "The participants differ from what the API sent")

    def test_readme_has_every_example(self):
        self.assertEqual((len(SETUP), len(CURL), len(DOWNLOAD), len(CONVERT)), (2, 1, 4 if WINDOWS else 5, 4), COMMANDS)

    def test_curl_saves_first_page_as_csv(self):
        def check(command):
            result = self.run_command(command)
            self.assertEqual(result.returncode, 0, result.stdout)
            lines = (self.folder / "participants.csv").read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 1 + MAX_PAGE_SIZE)

        self.each(CURL, check)

    def test_readme_commands_combine_pages(self):
        self.each(DOWNLOAD, lambda command: self.check_download(command, ["456"]))

    def test_several_events(self):
        self.check_downloads("456", "789")

    def test_api_limit_is_lower_than_requested(self):
        FakeApi.limit = 1000
        self.check_downloads("456", "789")

    def test_limit_applies_to_each_event(self):
        FakeApi.limit_per_event = True
        self.check_downloads("456", "2500")

    def test_last_page_is_exactly_full(self):
        self.check_downloads("2500")

    def test_no_participants(self):
        self.check_downloads("0")

    def test_v2_key(self):
        self.replace("credentials.json", {f'"api_key": "{KEY}"': f'"rsu_api_key": "{V2_KEY}"',
                                          f'"api_secret": "{SECRET}",': "",
                                          '"headers": {': f'"headers": {{ "X-RSU-API-SECRET": "{V2_SECRET}",'})
        config = (self.folder / "curl.cfg").read_text(encoding="utf-8")
        config = re.sub(r'(?m)^data-urlencode = "api_.*\n', "", config)
        config = re.sub(r"(?m)^# (data-urlencode|header) =", r"\1 =", config)
        (self.folder / "curl.cfg").write_text(config.replace(KEY, V2_KEY).replace(SECRET, V2_SECRET), encoding="utf-8")
        self.check_downloads("456")

    def run_setup(self, *answers):
        """Run the setup script for this system with these answers. Expect it to never show a secret."""
        command = ("powershell -ExecutionPolicy Bypass -File setup.ps1" if WINDOWS else "sh setup.sh")
        commands = [command] + ([] if WINDOWS or not shutil.which("pwsh") else ["pwsh -File setup.ps1"])
        for command in commands:
            for name in ("credentials.json", "curl.cfg"):
                (self.folder / name).unlink(missing_ok=True)
            with self.subTest(command):
                result = subprocess.run(command, shell=True, cwd=self.folder, timeout=120, input="\n".join(answers).encode() + b"\n",
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                output = result.stdout.decode(errors="replace")
                self.assertEqual(result.returncode, 0, output)
                for secret in (KEY, V2_KEY, *SECRETS):
                    self.assertNotIn(secret, output)
                yield

    def test_setup_with_legacy_key(self):
        for _ in self.run_setup("", f" {KEY} ", SECRET, "n", CALLER, PASSWORD):  # An empty line asks again
            self.check_downloads("789")

    def test_setup_with_v2_key(self):
        for _ in self.run_setup(V2_KEY, V2_SECRET, "y", CALLER, PASSWORD):
            self.check_downloads("789")

    def test_setup_saves_special_characters(self):
        for _ in self.run_setup('a"b\\c', "d&e+f", "", CALLER, PASSWORD):
            saved = json.loads((self.folder / "credentials.json").read_text(encoding="utf-8"))
            self.assertEqual((saved["params"]["api_key"], saved["params"]["api_secret"]), ('a"b\\c', "d&e+f"))
            self.assertIn('api_key=a\\"b\\\\c"', (self.folder / "curl.cfg").read_text(encoding="utf-8"))

    def test_reports_errors(self):
        for name in ("curl.cfg", "credentials.json"):
            self.replace(name, {PASSWORD: "wrong"})

        def check(command):
            result = self.run_command(command)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Invalid API caller credentials", result.stdout)
            self.assertFalse((self.folder / "participants.json").exists())

        self.each(DOWNLOAD, check)

    def test_converts_json_to_csv(self):
        participants = [
            {"id": 1, "bib": None, "paid": True, "fee": 1.5, "user": {"name": 'Zoë "Z", Jr.', "city": "東京"}, "answers": []},
            {"id": 2, "bib": 7, "paid": False, "fee": 0, "user": {"name": "Two\nlines", "city": ""}, "answers": [{"a": "Yes"}, "No"]},
        ]
        expected = [
            ["id", "bib", "paid", "fee", "user.name", "user.city", "answers.0.a", "answers.1"],
            ["1", "", "true", "1.5", 'Zoë "Z", Jr.', "東京", "", ""],
            ["2", "7", "false", "0", "Two\nlines", "", "Yes", "No"],
        ]

        def check(command):
            (self.folder / "participants.json").write_text(json.dumps(participants), encoding="utf-8")
            result = self.run_command(command)
            self.assertEqual(result.returncode, 0, result.stdout)
            data = (self.folder / "participants.csv").read_bytes()
            self.assertTrue(data.startswith(b"\xef\xbb\xbf"), "Excel needs the byte order mark")
            text = data.decode("utf-8-sig").replace("\r\n", "\n")
            self.assertEqual(list(csv.reader(text.splitlines(keepends=True))), expected)

        self.each(CONVERT, check)

    def test_converts_a_large_file(self):
        """Over 4 MB, because some versions of PowerShell limit the size of JSON."""
        def check(command):
            (self.folder / "participants.json").write_text(
                json.dumps([{"id": n, "note": "x" * 1000} for n in range(4500)]), encoding="utf-8")
            result = self.run_command(command)
            self.assertEqual(result.returncode, 0, result.stdout)
            with open(self.folder / "participants.csv", encoding="utf-8-sig", newline="") as file:
                self.assertEqual([row["id"] for row in csv.DictReader(file)], [str(n) for n in range(4500)])

        self.each(CONVERT, check)

    def check_questions(self, people, expected):
        """Convert people with these question_responses, and compare each person's answers by column."""
        participants = [{"id": n, **({} if questions is None else {"question_responses": questions})}
                        for n, questions in enumerate(people)]

        def check(command):
            (self.folder / "participants.json").write_text(json.dumps(participants), encoding="utf-8")
            result = self.run_command(command)
            self.assertEqual(result.returncode, 0, result.stdout)
            text = (self.folder / "participants.csv").read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
            rows = csv.DictReader(text.splitlines(keepends=True))
            prefix = "question_responses."
            actual = [{name[len(prefix):]: value for name, value in row.items() if name.startswith(prefix)} for row in rows]
            self.assertEqual(actual, expected)

        self.each(CONVERT, check)

    def test_question_with_one_answer(self):
        self.check_questions([[one(1, "School", "High")]], [{"Q1 School": "High"}])

    def test_question_with_several_answers(self):
        self.check_questions([[several(1, "Shirts", "S", "M, tall")]], [{"Q1 Shirts": "S; M, tall"}])

    def test_question_with_one_answer_in_a_list(self):
        self.check_questions([[several(2, "Grade", "10th")]], [{"Q2 Grade": "10th"}])

    def test_same_question_as_response_and_responses(self):
        self.check_questions([[one(1, "School", "High")], [several(1, "School", "High", "Middle")]],
                             [{"Q1 School": "High"}, {"Q1 School": "High; Middle"}])

    def test_skipped_question_does_not_shift_the_others(self):
        self.check_questions([[one(1, "School", "High"), several(2, "Grade", "10th"), one(3, "Staff", "No")],
                              [one(1, "School", "None"), one(3, "Staff", "Yes")]],
                             [{"Q1 School": "High", "Q2 Grade": "10th", "Q3 Staff": "No"},
                              {"Q1 School": "None", "Q2 Grade": "", "Q3 Staff": "Yes"}])

    def test_questions_in_a_different_order(self):
        self.check_questions([[one(1, "School", "High"), one(3, "Staff", "No")],
                              [one(3, "Staff", "Yes"), one(1, "School", "None")]],
                             [{"Q1 School": "High", "Q3 Staff": "No"}, {"Q1 School": "None", "Q3 Staff": "Yes"}])

    def test_question_that_only_a_later_person_was_asked(self):
        self.check_questions([[one(1, "School", "None")], [one(1, "School", "High"), one(2, "Grade", "9th")]],
                             [{"Q1 School": "None", "Q2 Grade": ""}, {"Q1 School": "High", "Q2 Grade": "9th"}])

    def test_people_without_questions(self):
        self.check_questions([None, [], [one(1, "School", "High")]],
                             [{"Q1 School": ""}, {"Q1 School": ""}, {"Q1 School": "High"}])

    def test_race_without_questions(self):
        self.check_questions([None, []], [{}, {}])

    def test_six_questions(self):
        self.check_questions([[one(n, f"Question {n}", f"Answer {n}") for n in range(1, 7)]],
                             [{f"Q{n} Question {n}": f"Answer {n}" for n in range(1, 7)}])

    def test_two_questions_with_the_same_text(self):
        self.check_questions([[one(1, "Name", "Ana"), one(2, "Name", "Ben")]], [{"Q1 Name": "Ana", "Q2 Name": "Ben"}])

    def test_special_characters_in_questions_and_answers(self):
        self.check_questions([[one(1, 'School, or "none"?', 'Zoë\'s "best", 東京\nline 2')]],
                             [{'Q1 School, or "none"?': 'Zoë\'s "best", 東京\nline 2'}])

    def test_empty_answers(self):
        self.check_questions([[one(1, "School", ""), one(2, "Grade", None), several(3, "Shirts")]],
                             [{"Q1 School": "", "Q2 Grade": "", "Q3 Shirts": ""}])

    def test_php_header_snippet(self):
        snippet = re.search(r"```php\n(.*?)```", (SOURCE / "README.md").read_text(encoding="utf-8"), re.S).group(1)
        (self.folder / "snippet.php").write_text(
            f"<?php\n$apiKey = '{KEY}'; $apiSecret = '{SECRET}'; $callerToken = '{CALLER}'; $callerPassword = '{PASSWORD}';\n"
            + snippet.replace(API, self.base_url) + "echo count(json_decode($response)[0]->participants);\n", encoding="utf-8")
        # 50 is the default page size
        self.each(["php snippet.php"], lambda command: self.assertEqual(self.run_command(command).stdout.strip(), "50"))


if __name__ == "__main__":
    program = unittest.main(exit=False)
    if os.environ.get("TEST_REPORT"):
        write_report(os.environ["TEST_REPORT"])
    if program.result.wasSuccessful() and not any(result == "passed" for _, result in RESULTS):
        sys.exit("Failed: every test was skipped, so nothing was tested")
    sys.exit(not program.result.wasSuccessful())
