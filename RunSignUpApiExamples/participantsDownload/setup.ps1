#Requires -Version 5.1
# Asks for your credentials, and saves them in credentials.json and curl.cfg
# Usage: powershell -ExecutionPolicy Bypass -File setup.ps1
$ErrorActionPreference = 'Stop'
$piped = [Console]::IsInputRedirected # For tests

function Read-Line($Prompt) {
	if (-not $piped) { return Read-Host $Prompt }
	$line = [Console]::In.ReadLine()
	if ($null -eq $line) { throw 'Stopped. Nothing changed.' }
	$line
}

# Ask until there is a value. Only stars show while you paste.
function Read-Secret($Prompt) {
	while ($true) {
		if ($piped) { $value = Read-Line $Prompt }
		else { $value = (New-Object System.Net.NetworkCredential '', (Read-Host $Prompt -AsSecureString)).Password }
		$value = "$value".Trim()
		if ($value -match '[\x00-\x1F]') { Write-Host 'That did not paste. Right-click to paste instead of pressing Ctrl+V.' }
		elseif ($value) { return $value }
	}
}

if ((Test-Path credentials.json) -or (Test-Path curl.cfg)) {
	if ((Read-Line 'Replace your saved credentials? [y/N]') -notmatch '^y') { 'Nothing changed.'; exit 1 }
}

Write-Host 'Copy each value from https://runsignup.com/API/ApiKeys, right-click here to paste it, and press Enter.'
$key = Read-Secret 'API key'
$secret = Read-Secret 'API secret'
$v2 = (Read-Line 'Is this an API v2 key? [y/N]') -match '^y'
$token = Read-Secret 'API caller token'
$password = Read-Secret 'API caller password'

# A legacy key and secret go in the URL. The secret of a v2 key goes in a header.
$params = [ordered]@{}
$headers = [ordered]@{}
if ($v2) {
	$params['rsu_api_key'] = $key
	$headers['X-RSU-API-SECRET'] = $secret
} else {
	$params['api_key'] = $key
	$params['api_secret'] = $secret
}
$params['rsu_api_reg'] = $token
$headers['X-RSU-API-REG-SECRET'] = $password

function Protect-Quotes($Text) { $Text.Replace('\', '\\').Replace('"', '\"') }
$config = @('get', 'silent', 'show-error')
foreach ($name in $params.Keys) { $config += "data-urlencode = `"$name=$(Protect-Quotes $params[$name])`"" }
foreach ($name in $headers.Keys) { $config += "header = `"${name}: $(Protect-Quotes $headers[$name])`"" }

# These methods save UTF-8 without a byte order mark, which curl and JSON readers need
[IO.File]::WriteAllText("$PWD/credentials.json", (ConvertTo-Json ([ordered]@{ params = $params; headers = $headers })) + "`n")
[IO.File]::WriteAllLines("$PWD/curl.cfg", [string[]]$config)
if ($env:OS -ne 'Windows_NT') { chmod 600 credentials.json curl.cfg }
'Saved credentials.json and curl.cfg. Keep them private.'
