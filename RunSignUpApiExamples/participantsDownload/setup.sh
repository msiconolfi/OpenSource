#!/bin/sh
# Asks for your credentials, and saves them in credentials.json and curl.cfg
# Usage: sh setup.sh
set -eu
umask 077 # Only you can read the files

for file in credentials.json curl.cfg; do
	if [ -e "$file" ]; then
		printf '%s already exists. Replace your saved credentials? [y/N] ' "$file"
		read -r answer
		case $answer in [Yy]*) break ;; *) echo 'Nothing changed.'; exit 1 ;; esac
	fi
done

# Ask until there is a value. Nothing shows while you paste.
ask() {
	value=
	while [ -z "$value" ]; do
		printf '%s: ' "$1"
		if [ -t 0 ]; then stty -echo; fi
		read -r value || { echo; echo 'Stopped. Nothing changed.' >&2; exit 1; }
		if [ -t 0 ]; then stty echo; fi
		echo
		value=$(printf '%s' "$value" | tr -d '[:space:][:cntrl:]' | sed 's/[\\"]/\\&/g')
	done
}
if [ -t 0 ]; then trap 'stty echo' EXIT; trap 'exit 1' INT TERM; fi

echo 'Paste each value from https://runsignup.com/API/ApiKeys and press Enter. The values stay hidden.'
ask 'API key'; key=$value
ask 'API secret'; secret=$value
printf 'Is this an API v2 key? [y/N] '
read -r v2
ask 'API caller token'; token=$value
ask 'API caller password'; password=$value

# A legacy key and secret go in the URL. The secret of a v2 key goes in a header.
case $v2 in
	[Yy]*)
		params="\"rsu_api_key\": \"$key\""
		headers="\"X-RSU-API-SECRET\": \"$secret\",
    "
		config="data-urlencode = \"rsu_api_key=$key\"
header = \"X-RSU-API-SECRET: $secret\"" ;;
	*)
		params="\"api_key\": \"$key\",
    \"api_secret\": \"$secret\""
		headers=
		config="data-urlencode = \"api_key=$key\"
data-urlencode = \"api_secret=$secret\"" ;;
esac

rm -f credentials.json curl.cfg # So that the new files get the right permissions
printf '%s\n' "{
  \"params\": {
    $params,
    \"rsu_api_reg\": \"$token\"
  },
  \"headers\": {
    $headers\"X-RSU-API-REG-SECRET\": \"$password\"
  }
}" > credentials.json
printf '%s\n' "get
silent
show-error
$config
data-urlencode = \"rsu_api_reg=$token\"
header = \"X-RSU-API-REG-SECRET: $password\"" > curl.cfg
echo 'Saved credentials.json and curl.cfg. Keep them private.'
