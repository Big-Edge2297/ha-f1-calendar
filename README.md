# **F1 Race Calendar**

<p align="center">

[![Home Assistant Marketplace](https://img.shields.io/badge/Home%20Assistant-Marketplace-41BDF5.svg?style=flat-square)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=Big-Edge2297&repository=ha-f1-calendar&category=integration)
[![GitHub release](https://img.shields.io/github/v/release/Big-Edge2297/ha-f1-calendar?style=flat-square)](https://github.com/Big-Edge2297/ha-f1-calendar/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/Big-Edge2297/ha-f1-calendar/total?style=flat-square&label=downloads)](https://github.com/Big-Edge2297/ha-f1-calendar/releases)
[![Latest release downloads](https://img.shields.io/github/downloads/Big-Edge2297/ha-f1-calendar/latest/total?style=flat-square&label=latest%20release)](https://github.com/Big-Edge2297/ha-f1-calendar/releases/latest)
[![Validate](https://img.shields.io/github/actions/workflow/status/Big-Edge2297/ha-f1-calendar/validate.yml?branch=main&style=flat-square&label=validate)](https://github.com/Big-Edge2297/ha-f1-calendar/actions/workflows/validate.yml)

</p>

<p align="center">
  <img src=".github/assets/banner.png" alt="F1 Race Calendar for Home Assistant" width="100%">
</p>

**F1 Race Calendar** puts every Formula 1 session into a local Home Assistant
calendar: practice, sprint qualifying, sprint, qualifying, the Grand Prix itself
and, if you want, pre-season testing. Start times come from the official race
schedule and show up in your own time zone. You pick which sessions you care about.

## ✨ Features

- 🏁 **One calendar entity** with every session of last, this and next season
- ✅ **Pick your sessions**: practice (FP1–FP3), qualifying, sprint qualifying,
  sprint race, Grand Prix and pre-season testing, in any combination
- 🕒 **Your time zone**: official UTC start times, shown in local time
- 🔁 **Stays up to date**: checks for schedule changes every 6 hours, and the next
  season appears as soon as it's announced
- 🛟 **Two data sources**: if the main schedule source doesn't have a season yet
  or can't be reached, the integration falls back to OpenF1
- 📴 **Works offline**: the schedule is cached, so the calendar survives restarts
  without internet
- 🧩 **Several calendars**: add the integration more than once, for example a
  "Races only" calendar for notifications and an "Everything" calendar for your
  dashboard
- 🤖 **Automation friendly**: calendar triggers, plus attributes such as
  `session_type`, `round` and `circuit`
- 🔒 **No account, no API key**, no extra Python packages

## 📦 Installation

### Marketplace (recommended)

F1 Race Calendar installs through the Home Assistant Marketplace, built into Home Assistant 2026.11 and newer:

[![Open your Home Assistant instance and open a repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=Big-Edge2297&repository=ha-f1-calendar&category=integration)

Or by hand:

1. Go to **Settings → Marketplace**, open the **⋮** menu and choose **Custom repositories**.
2. Add `https://github.com/Big-Edge2297/ha-f1-calendar` with the type **Integration**.
3. Open **F1 Race Calendar** and install it.
4. Set it up as below. Updates need a restart of Home Assistant.

Installed it through HACS before? Nothing to do: when you update to 2026.11, the Marketplace takes over, and the integration stays installed and keeps getting updates.

### Manual

1. Download `f1_calendar.zip` from the [latest release](https://github.com/Big-Edge2297/ha-f1-calendar/releases/latest).
2. Unzip it into `config/custom_components/f1_calendar/`.
3. Restart Home Assistant.

### Removing

1. Go to **Settings → Devices & services → F1 Race Calendar**, open each calendar's three-dot menu and choose **Delete**. This also removes its saved schedule.
2. In **Settings → Marketplace**, open **F1 Race Calendar** and remove it. For a manual install, delete `config/custom_components/f1_calendar/` instead.
3. Restart Home Assistant.

## ⚙️ Setup

[![Open your Home Assistant instance and start setting up F1 Race Calendar.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=f1_calendar)

Or go to **Settings → Devices & services → Add integration** and search for
**F1 Race Calendar**. Give the calendar a name and tick the sessions you want:

| Option | What it adds |
| --- | --- |
| Practice sessions | FP1, FP2 and FP3 (sprint weekends have only FP1) |
| Qualifying | Grand Prix qualifying |
| Sprint qualifying | Sprint qualifying (called Sprint Shootout in 2023) |
| Sprint race | The Saturday sprint |
| Grand Prix | The main race on Sunday |
| Pre-season testing | Each day of the official pre-season tests (from OpenF1, off by default) |

To change your choice later, open the integration and select **Configure**.

## 📅 What the events look like

| Field | Example |
| --- | --- |
| Title | `Chinese Grand Prix – Sprint Qualifying` |
| Location | `Shanghai International Circuit, Shanghai, China` |
| Description | Season, round, session and a link to the race |
| Start | The official start time, in your time zone |
| End | Start plus a typical length (1 h for practice, qualifying and sprint, 45 min for sprint qualifying, 2 h for the race) |

If a start time hasn't been confirmed yet, the session appears as an all-day
event until it is.

The calendar entity (for example `calendar.f1_calendar`) is **on** while a
session is running. It also has these attributes for the current or next
session: `season`, `round`, `race_name`, `session_type`, `session_name`,
`circuit` and `country`.

## 🤖 Automation examples

**Get a notification 30 minutes before every Grand Prix.** Easiest with a
second calendar that only has *Grand Prix* ticked (here named "F1 Races"):

```yaml
automation:
  - alias: "F1: lights out in 30 minutes"
    triggers:
      - trigger: calendar
        event: start
        entity_id: calendar.f1_races
        offset: "-0:30:0"
    actions:
      - action: notify.notify
        data:
          title: "🏁 Lights out in 30 minutes"
          message: >-
            {{ trigger.calendar_event.summary }}
            at {{ trigger.calendar_event.location }}
```

**Dim the living room for any qualifying or race session**, using one calendar
with everything in it:

```yaml
automation:
  - alias: "F1: race mode"
    triggers:
      - trigger: calendar
        event: start
        entity_id: calendar.f1_calendar
    conditions:
      - condition: template
        value_template: >-
          {{ trigger.calendar_event.summary.endswith(('– Qualifying', '– Race')) }}
    actions:
      - action: scene.turn_on
        target:
          entity_id: scene.living_room_race_mode
```

**Show the next session on a dashboard:**

```yaml
type: markdown
content: >-
  {% set cal = 'calendar.f1_calendar' %}
  ### 🏎️ Next up
  **{{ state_attr(cal, 'message') }}**
  {{ as_timestamp(state_attr(cal, 'start_time')) | timestamp_custom('%A %d %B, %H:%M') }}
  {{ state_attr(cal, 'location') }}
```

Or add the built-in **Calendar card** to see the whole season.

## ❓ FAQ

<details>
<summary><b>Where does the data come from?</b></summary>

Mainly from the free [Jolpica F1 API](https://github.com/jolpica/jolpica-f1), the
community-run successor to the Ergast API. It publishes the official session
times from the F1 calendar. The integration asks for this season and the next
every 6 hours, and for last season once.

[OpenF1](https://openf1.org) is used only when it's needed:

- for **pre-season testing**, which Jolpica doesn't have, when you've picked it
- for any season **Jolpica hasn't published yet** or can't deliver, such as next
  season before it's added there

When Jolpica adds a season, the calendar switches over to it automatically, and
the events stay the same instead of appearing twice. Events from OpenF1 say so in
their description, because their times may still change. Both services are free
and need no account.
</details>

<details>
<summary><b>Next season isn't showing yet.</b></summary>

It appears automatically once the season's calendar has been announced and added
to Jolpica or OpenF1. OpenF1 usually has it soon after F1 announces it.
</details>

<details>
<summary><b>A session was moved. When will my calendar update?</b></summary>

Within 6 hours of the change reaching the API. To update right away, open the
integration, select **⋮ → Reload**.
</details>

<details>
<summary><b>Why does an event end at an odd time?</b></summary>

Jolpica only publishes start times, so end times are typical session lengths.
Events from OpenF1 use its end times. Red flags and delays aren't reflected.
</details>

## 🛠️ Development

```bash
python3.14 -m venv .venv && source .venv/bin/activate
pip install -r requirements_test.txt -r requirements_lint.txt
pytest            # tests with coverage
ruff check . && ruff format --check .
```

Each push and pull request runs hassfest, the Marketplace (HACS) validation,
Ruff, the tests and CodeQL. Dependabot keeps GitHub Actions
and test dependencies up to date. See [SECURITY.md](SECURITY.md) to report a
vulnerability.

### Releasing

1. Bump `version` in `custom_components/f1_calendar/manifest.json` and add the
   changes to `CHANGELOG.md`.
2. Create a GitHub release with the tag `vX.Y.Z` (the same version). Use
   [`.github/RELEASE_TEMPLATE.md`](.github/RELEASE_TEMPLATE.md) for the notes.
3. The release workflow checks that the tag matches the manifest and attaches
   `f1_calendar.zip`.

## ⚖️ Disclaimer

This is an unofficial project and isn't associated in any way with the
Formula 1 companies. F1, FORMULA ONE, FORMULA 1, FIA FORMULA ONE WORLD
CHAMPIONSHIP, GRAND PRIX and related marks are trade marks of Formula One
Licensing B.V. Schedule data is provided by the Jolpica F1 project and OpenF1.

## 📄 License

[MIT](LICENSE)
