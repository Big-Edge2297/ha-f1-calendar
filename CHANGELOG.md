# Changelog

## 0.2.0

- New: **Pre-season testing** can be added to the calendar. Pick it during setup
  or under **Configure**. It's off by default, so existing calendars don't change.
- New: **OpenF1 fallback**. When Jolpica F1 hasn't published a season yet (like
  2027 right now) or can't be reached, the schedule comes from OpenF1 instead.
  When Jolpica catches up, the calendar switches back without duplicate events.
- Events from OpenF1 use its real end times and say in their description that
  times may still change.
- Setup now works when only one of the two sources can be reached.
- Diagnostics show which source each season came from.

## 0.1.0

- First release.
- Calendar entity with Formula 1 practice, sprint qualifying, sprint, qualifying
  and Grand Prix sessions for last, this and next season.
- Choose which sessions to show during setup and change them later in the options.
- Schedule cached on disk so the calendar keeps working when the API is down.
- Diagnostics download.
