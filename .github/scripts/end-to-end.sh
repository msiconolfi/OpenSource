#!/usr/bin/env bash
# Start the fake API, then download its 6,000 made-up people and convert them to CSV with each language.
# Usage: end-to-end.sh FULL_CHECKOUT PR5_CHECKOUT PR6_CHECKOUT
set -euo pipefail
examples=RunSignUpApiExamples
sample=$PWD/$1/$examples/sampleData
work=$(mktemp -d)
cp -R "$2/$examples/participantsDownload/"* "$work"
cp -R "$3/$examples/participantsToCsv/"* "$work"

if [ "${OS:-}" = Windows_NT ]; then shell="powershell -ExecutionPolicy Bypass"; else shell=pwsh; fi
python=$(command -v python > /dev/null && echo python || echo python3)

"$python" "$sample/fake_api.py" 8080 > "$work/api.log" 2>&1 &
api=$!
trap 'kill $api' EXIT
for _ in $(seq 30); do curl -s -o "$work/ready" http://127.0.0.1:8080/ && break; sleep 1; done
"$python" "$sample/fetch_sample.py"

# Point copies of the examples at the fake API, with its fake credentials
cd "$work"
cp "$sample/credentials.sample.json" credentials.json
for file in participants.mjs participants.py participants.php participants.ps1; do
  sed 's#https://api.runsignup.com#http://127.0.0.1:8080#' "$file" > new && mv new "$file"
done
sed -e 's/YOUR_API_KEY/fake-key/' -e 's/YOUR_API_SECRET/fake-secret/' \
  -e 's/YOUR_CALLER_TOKEN/1.fake-token/' -e 's/YOUR_CALLER_PASSWORD/fake-password/' curl.sample.cfg > curl.cfg

run() { # Name, download command, convert command
  rm -f participants.json participants.csv
  echo "== $1"
  $2 1 101,102
  $3
  "$python" -c '
import csv
rows = list(csv.DictReader(open("participants.csv", encoding="utf-8-sig", newline="")))
ids = {row["registration_id"] for row in rows}
assert len(rows) == len(ids) == 6000, (len(rows), len(ids))
print("OK: 6000 different people in the CSV")'
}
run "Node.js" "node participants.mjs" "node to-csv.mjs"
run "Python" "$python participants.py" "$python to_csv.py"
run "PowerShell" "$shell -File participants.ps1" "$shell -File to-csv.ps1"
run "PHP, then Python" "php participants.php" "$python to_csv.py"
