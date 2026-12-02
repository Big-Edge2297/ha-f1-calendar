<p align="center">
  <img src=".github/assets/banner.png" alt="F1 Race Calendar for Home Assistant" width="100%">
</p>

<p align="center">
  <a href="https://github.com/Big-Edge2297/ha-f1-calendar/releases"><img src="https://img.shields.io/github/v/release/Big-Edge2297/ha-f1-calendar?style=for-the-badge&color=e8231d" alt="Release"></a>
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=Big-Edge2297&repository=ha-f1-calendar&category=integration"><img src="https://img.shields.io/badge/Marketplace-Custom-41BDF5?style=for-the-badge&logo=homeassistantcommunitystore&logoColor=white" alt="Marketplace / HACS"></a>
  <img src="https://img.shields.io/badge/Home%20Assistant-2026.3%2B-41BDF5?style=for-the-badge&logo=homeassistant&logoColor=white" alt="Home Assistant 2026.3+">
  <a href="https://github.com/Big-Edge2297/ha-f1-calendar/releases"><img src="https://img.shields.io/github/downloads/Big-Edge2297/ha-f1-calendar/total?style=for-the-badge&color=15151e" alt="Downloads"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/Big-Edge2297/ha-f1-calendar?style=for-the-badge&color=15151e" alt="License"></a>
</p>

<p align="center">
  <a href="https://github.com/Big-Edge2297/ha-f1-calendar/actions/workflows/validate.yml"><img src="https://img.shields.io/github/actions/workflow/status/Big-Edge2297/ha-f1-calendar/validate.yml?branch=main&label=hassfest%20%26%20HACS&logo=githubactions&logoColor=white" alt="Validate"></a>
  <a href="https://github.com/Big-Edge2297/ha-f1-calendar/actions/workflows/tests.yml"><img src="https://img.shields.io/github/actions/workflow/status/Big-Edge2297/ha-f1-calendar/tests.yml?branch=main&label=tests&logo=pytest&logoColor=white" alt="Tests"></a>
  <a href="https://github.com/Big-Edge2297/ha-f1-calendar/actions/workflows/lint.yml"><img src="https://img.shields.io/github/actions/workflow/status/Big-Edge2297/ha-f1-calendar/lint.yml?branch=main&label=ruff&logo=ruff&logoColor=white" alt="Lint"></a>
  <a href="https://github.com/Big-Edge2297/ha-f1-calendar/actions/workflows/codeql.yml"><img src="https://img.shields.io/github/actions/workflow/status/Big-Edge2297/ha-f1-calendar/codeql.yml?branch=main&label=CodeQL&logo=github" alt="CodeQL"></a>
  <a href="https://scorecard.dev/viewer/?uri=github.com/Big-Edge2297/ha-f1-calendar"><img src="https://api.scorecard.dev/projects/github.com/Big-Edge2297/ha-f1-calendar/badge" alt="OpenSSF Scorecard"></a>
  <img src="https://img.shields.io/badge/python-3.14-3776AB?logo=python&logoColor=white" alt="Python 3.14">
  <img src="https://img.shields.io/badge/dependabot-enabled-025E8C?logo=dependabot&logoColor=white" alt="Dependabot">
</p>

---

**F1 Race Calendar** puts every Formula 1 session into a local Home Assistant
calendar: practice, sprint qualifying, sprint, qualifying and the Grand Prix
itself. Start times come from the official race schedule and show up in your own
time zone. You pick which sessions you care about.

## ✨ Features

- 🏁 **One calendar entity** with every session of last, this and next season
- ✅ **Pick your sessions**: practice (FP1–FP3), qualifying, sprint qualifying,
  sprint race, Grand Prix, in any combination
- 🕒 **Your time zone**: official UTC start times, shown in local time
- 🔁 **Stays up to date**: checks for schedule changes every 6 hours, and the next
  season appears as soon as it's announced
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

Home Assistant 2026.11 and later has the Marketplace (formerly HACS) built in.

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Big-Edge2297&repository=ha-f1-calendar&category=integration)

Or by hand:

1. Go to **Settings → Marketplace**.
2. Open the **⋮** menu → **Custom repositories**.
3. Add `https://github.com/Big-Edge2297/ha-f1-calendar` with the type
   **Integration**.
4. Find **F1 Race Calendar** and select **Download**.

On Home Assistant 2026.10 or older, do the same in HACS, then restart Home
Assistant.

### Manual

1. Download `f1_calendar.zip` from the
   [latest release](https://github.com/Big-Edge2297/ha-f1-calendar/releases/latest).
2. Unzip it into `config/custom_components/f1_calendar/`.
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

From the free [Jolpica F1 API](https://github.com/jolpica/jolpica-f1), the
community-run successor to the Ergast API. It publishes the official session
times from the F1 calendar. The integration asks for this season and the next
every 6 hours, and for last season once.
</details>

<details>
<summary><b>Next season isn't showing yet.</b></summary>

It appears automatically once the season's calendar has been announced and added
to the API, usually in the autumn before.
</details>

<details>
<summary><b>A session was moved. When will my calendar update?</b></summary>

Within 6 hours of the change reaching the API. To update right away, open the
integration, select **⋮ → Reload**.
</details>

<details>
<summary><b>Why does an event end at an odd time?</b></summary>

The schedule only publishes start times, so end times are typical session
lengths. Red flags and delays aren't reflected.
</details>

## 🛠️ Development

```bash
python3.14 -m venv .venv && source .venv/bin/activate
pip install -r requirements_test.txt -r requirements_lint.txt
pytest            # tests with coverage
ruff check . && ruff format --check .
```

Each push and pull request runs hassfest, the Marketplace (HACS) validation,
Ruff, the tests, CodeQL and dependency review. Dependabot keeps GitHub Actions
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
Licensing B.V. Schedule data is provided by the Jolpica F1 project.

## 📄 License

[MIT](LICENSE)
