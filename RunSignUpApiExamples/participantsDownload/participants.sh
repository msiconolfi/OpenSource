#!/bin/sh
# Get every page with curl and jq, and combine them into participants.json
# Usage: sh participants.sh RACE_ID EVENT_ID[,EVENT_ID...]
set -eu
if [ $# -ne 2 ]; then
	echo "Usage: sh participants.sh RACE_ID EVENT_ID[,EVENT_ID...]" >&2
	exit 2
fi
page_size=2500 # The most that the API allows
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT

page=1
count=$page_size
# A page with fewer rows than the page size is the last one
while [ "$count" -ge "$page_size" ]; do
	file=$(printf '%s/page-%05d.json' "$dir" "$page")
	curl -K curl.cfg -o "$file" "https://api.runsignup.com/rest/race/$1/participants?event_id=$2&page=$page&results_per_page=$page_size&format=json&supports_nb=T"

	# Errors can arrive with HTTP status 200, so check the body
	if ! jq -e 'type == "array"' "$file" >/dev/null; then
		echo "Request failed: $(cat "$file")" >&2
		exit 1
	fi
	count=$(jq '[.[].participants // [] | length] | add // 0' "$file")
	page=$((page + 1))
done

# Each page is a list with one entry per event. Join the participants of all pages.
jq -s '[.[][].participants // [] | .[]]' "$dir"/page-*.json > participants.json
echo "Saved $(jq length participants.json) participants to participants.json"
