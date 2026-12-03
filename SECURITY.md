# Security policy

## Supported versions

Only the latest release gets security fixes.

| Version        | Supported |
| -------------- | --------- |
| Latest release | ✅        |
| Older releases | ❌        |

## Reporting a vulnerability

Please **don't** open a public issue for security problems.

Report it privately through GitHub instead: open the **Security** tab of this
repository and choose **Report a vulnerability**. Include what you found, how to
reproduce it and which version you use.

You can expect a first reply within a week. Once a fix is released, the
advisory is published and you're credited unless you'd rather not be.

## What this integration does

To help you judge its risk:

- It makes outgoing HTTPS requests to `api.jolpi.ca`, and to `api.openf1.org`
  when testing days are picked or a season is missing from Jolpica, to read the
  public Formula 1 schedule. No account, API key or personal data is sent.
- It stores a copy of the schedule in Home Assistant's `.storage` folder so the
  calendar works offline.
- It has no Python dependencies beyond Home Assistant itself.
- Code scanning (CodeQL), dependency review, Dependabot and OpenSSF Scorecard
  run on this repository.
