# Test an integration with sample data

Practice downloading more participants than fit on one page, without touching a real race. The scripts need Python 3.8+ and no extra
packages.

## Try it on your own computer

`fake_api.py` imitates [`GET /race/:race_id/participants`](https://runsignup.com/API/race/:race_id/participants/GET) with
6,000 made-up people in two events. It needs no RunSignup account, and only this computer can reach it.

Start it in one window, and leave it running:

| macOS, Linux | Windows |
| --- | --- |
| `python3 fake_api.py` | `py fake_api.py` |

Then run this in a second window:

| macOS, Linux | Windows |
| --- | --- |
| `python3 fetch_sample.py` | `py fetch_sample.py` |

It gets every page and checks for duplicates:

```text
Using credentials.sample.json with http://localhost:8080/rest
Page 1: 2500 participants
Page 2: 2500 participants
Page 3: 1000 participants
OK: 6000 participants, no duplicates
```

To test your own code, point it at `http://localhost:8080/rest` with race `1`, events `101,102` and the values in
`credentials.sample.json`. They are fake, and work only here. To see how your code handles an error, change one of them:

| Change | Error |
| --- | --- |
| `api_key` or `api_secret` | 6, `Key authentication failed` |
| `rsu_api_reg` or `X-RSU-API-REG-SECRET` | 17, `Invalid API caller credentials` |

The errors arrive with HTTP status 200, as they can from the real API.

## Use a RunSignup test race

RunSignup has a [test site](https://help.runsignup.com/support/solutions/articles/17000065643-getting-started-with-the-api)
at `test.runsignup.com`. To use a race there:

1. Copy `credentials.sample.json` to `credentials.json`. Git ignores the copy.
2. Fill in the API address, your race and event IDs, and your own credentials.
3. Run `fetch_sample.py` again. It prints counts, not personal details.

Keep your credentials to yourself, and use made-up participants in test races. RunSignup's
[API terms](https://runsignup.com/About-Us/APIDeveloper-Contract) require credentials to stay confidential.

## Limits of the fake API

It covers one method, with `format=json`, `event_id`, `page` and `results_per_page`. It ignores other parameters. It follows
the public documentation, so check your integration against RunSignup before relying on it.
