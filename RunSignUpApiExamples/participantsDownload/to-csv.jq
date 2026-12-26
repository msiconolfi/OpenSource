# Usage: jq -r -f to-csv.jq participants.json > participants.csv
# Nested values get a column each, such as user.address.city
[.[] | [paths(type != "object" and type != "array") as $path
	| {key: ($path | map(tostring) | join(".")), value: getpath($path)}] | from_entries] as $rows
| (reduce ($rows[] | keys_unsorted[]) as $key ({}; .[$key] = true) | keys_unsorted) as $columns
| "\uFEFF" + ($columns | @csv), # The byte order mark tells Excel that this is UTF-8
	($rows[] | [.[$columns[]]] | @csv)
