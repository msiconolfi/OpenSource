#Requires -Version 7
# Usage: ./to-csv.ps1
# Converts participants.json to participants.csv
$ErrorActionPreference = 'Stop'

# Nested values get a column each, such as user.address.city
function Add-Values($Element, [string]$Path, $Row) {
	switch ($Element.ValueKind) {
		'Object' { foreach ($item in $Element.EnumerateObject()) { Add-Values $item.Value ($Path ? "$Path.$($item.Name)" : $item.Name) $Row } }
		'Array' { $i = 0; foreach ($item in $Element.EnumerateArray()) { Add-Values $item "$Path.$i" $Row; $i++ } }
		'String' { $Row[$Path] = $Element.GetString() }
		'Null' { $Row[$Path] = '' }
		default { $Row[$Path] = $Element.GetRawText() }
	}
}
function Join-Line($Values) { ($Values | ForEach-Object { '"' + "$_".Replace('"', '""') + '"' }) -join ',' }

$json = [System.Text.Json.JsonDocument]::Parse([IO.File]::ReadAllText("$PWD/participants.json"))
$columns = [System.Collections.Specialized.OrderedDictionary]::new()
$rows = foreach ($participant in $json.RootElement.EnumerateArray()) {
	$row = [System.Collections.Generic.Dictionary[string, string]]::new()
	Add-Values $participant '' $row
	foreach ($key in $row.Keys) { $columns[$key] = $true }
	$row
}
$lines = @(Join-Line $columns.Keys) + @(foreach ($row in $rows) { Join-Line ($columns.Keys | ForEach-Object { $row.ContainsKey($_) ? $row[$_] : '' }) })

# The byte order mark ($true) tells Excel that the file is UTF-8
[IO.File]::WriteAllLines("$PWD/participants.csv", [string[]]$lines, [Text.UTF8Encoding]::new($true))
"Saved $(@($rows).Count) rows to participants.csv"
