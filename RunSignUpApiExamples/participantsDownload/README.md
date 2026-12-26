# Download participants with curl, Node.js or Python

Minimal examples of [`GET /race/:race_id/participants`](https://runsignup.com/API/race/:race_id/participants/GET) for
macOS, Linux and Windows. They need no extra packages, and read credentials from a file, so that secrets stay out of the
command line, your shell history and Git.

## 1. Add your credentials

Copy the sample for the tool you use, then fill in the copy with a text editor. Git ignores the copies.

| | curl | Node.js and Python |
| --- | --- | --- |
| macOS, Linux | `cp curl.sample.cfg curl.cfg && chmod 600 curl.cfg` | `cp credentials.sample.json credentials.json && chmod 600 credentials.json` |
| Windows | `copy curl.sample.cfg curl.cfg` | `copy credentials.sample.json credentials.json` |

`chmod 600` stops other users of the computer from reading the file. On Windows, keep the folder inside your user folder.

Both pairs of credentials come from the [API Keys page](https://runsignup.com/API/ApiKeys):

- **API key and secret** give access to your races.
- **API caller token and password** say who is calling. They are
  [required from January 1, 2027](https://runsignup.com/API/ChangeLog), as is the `api.runsignup.com` host name. The token
  looks like `<id>.<token>`.

For an API v2 key, `curl.sample.cfg` shows the lines to change. In `credentials.json`, replace `api_key` with
`rsu_api_key`, and move the secret from `params` to `headers` as `X-RSU-API-SECRET`.

## 2. Run it

Replace `123` with a race ID and `456` with an event ID. For several events use a list, such as `"456,789"`.

**curl** saves `participants.csv`:

| | |
| --- | --- |
| macOS, Linux | `curl -K curl.cfg -o participants.csv "https://api.runsignup.com/rest/race/123/participants?event_id=456&results_per_page=2500&format=csv"` |
| Windows | `curl.exe -K curl.cfg -o participants.csv "https://api.runsignup.com/rest/race/123/participants?event_id=456&results_per_page=2500&format=csv"` |

**Node.js 18+** and **Python 3.8+** save `participants.json` and print how many participants it holds:

| | Node.js | Python |
| --- | --- | --- |
| macOS, Linux | `node participants.mjs 123 456` | `python3 participants.py 123 456` |
| Windows | `node participants.mjs 123 456` | `py participants.py 123 456` |

## 3. Check the result

Errors can arrive with HTTP status 200. The Node.js and Python examples print them. With curl, open the file to check.

| Error | Meaning |
| --- | --- |
| 6, `Key authentication failed` | The API key or secret is wrong, or a legacy key was sent as a v2 key |
| 7, `Permission Denied` | The key has no access to this race |
| 17, `Invalid API caller credentials` | The caller token or password is wrong |

See the [full list of error codes](https://runsignup.com/API/ErrorCodes).

## Platform differences

- **Windows:** type `curl.exe`. In Windows PowerShell, plain `curl` is an alias for `Invoke-WebRequest`.
- **Windows:** save with `-o`, not `>`, because Windows PowerShell re-encodes redirected output.
- **All:** keep the quotes around the URL, because `&` has a special meaning in every shell.
- **Installing curl:** macOS and Windows 10 (version 1803) or later include it. On Linux, use your package manager.
- **Python on macOS:** if you see `CERTIFICATE_VERIFY_FAILED`, run `Install Certificates.command` from the Python folder in
  Applications.

## Good to know

- A page holds up to 2,500 participants. The Node.js and Python examples get every page. With curl, add `&page=2` and so on.
- CSV leaves out question responses, add-ons and memberships. Use JSON for those, with parameters such as
  `include_questions=T`.
- `supports_nb=T` says that your code can handle the gender value `X`.
- Legacy keys travel in the URL, so do not share the output of `curl -v`, and keep full URLs out of your logs.
- Do not use these credentials in a web page, where visitors could read them.
- Downloads contain personal details. Git ignores them here, but store and share them with care.
