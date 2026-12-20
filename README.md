# London Property Hunt with OpenAI

Automated London rental search powered by OpenAI GPT, Playwright, an XLSX tracker, and generated outreach messages.

## What It Does

- Searches SpareRoom, OpenRent, Rightmove, and Zoopla from configured URLs.
- Extracts listing data into a common Python model.
- Deduplicates by canonical listing URL, so GPT is only called for listings not yet in the tracker.
- Converts weekly and yearly rent to monthly.
- Scores listings as `High`, `Medium`, `Low`, or `Skip`.
- Updates an XLSX tracker with two sheets: rooms and studios/1-beds.
- Generates outreach `.txt` files for high-priority listings.
- Writes an HTML email summary to `outbox/`, with optional SMTP sending.

## Workflow

```mermaid
flowchart TD
    A["config.toml"] --> B["CLI: property-hunt run"]
    B --> C["Search URLs"]
    C --> D["Platform collectors"]
    D --> D1["Rightmove: __NEXT_DATA__"]
    D --> D2["Zoopla: JSON-LD"]
    D --> D3["OpenRent / SpareRoom: listing cards"]
    D1 --> E["RawListing records"]
    D2 --> E
    D3 --> E
    E --> U{"Already in tracker?"}
    U -->|Yes| V["Counted as duplicate"]
    U -->|No| F["Heuristic extraction"]
    F --> G{"GPT enabled?"}
    G -->|Yes| H["OpenAI extraction enrichment"]
    G -->|No| I["Canonical Listing records"]
    H -->|Reply, or basic details if GPT fails| I
    I --> J["Deterministic scoring"]
    J --> K{"Priority"}
    K -->|Skip| L["Skipped in run report"]
    K -->|High / Medium / Low| O["Outreach files for High"]
    O --> N["XLSX tracker"]
    V --> P["HTML email summary"]
    N --> P
    P --> Q{"Email mode"}
    Q -->|html_file| R["outbox/*.html"]
    Q -->|smtp + --send| S["SMTP delivery"]
    L --> T["runs/*.json"]
    R --> T
    S --> T
```

## Repository Structure

```text
london-property-hunt-gpt/
├── .github/workflows/ci.yml
├── .env.example
├── config.example.toml
├── pyproject.toml
├── src/property_hunt/
│   ├── collectors/
│   ├── email/
│   ├── llm/
│   ├── tracker/
│   ├── ages.py
│   ├── cli.py
│   ├── config.py
│   ├── household.py
│   ├── models.py
│   ├── pipeline.py
│   └── scoring.py
└── tests/
```

## Requirements

- Python 3.11+
- OpenAI API key for GPT extraction/outreach
- Playwright Chromium if using `--browser`
- Optional SMTP credentials if using `email.mode = "smtp"`

## Setup

```bash
git clone https://github.com/mughees-asif/london-property-hunt-gpt
cd london-property-hunt-gpt
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
playwright install chromium
cp config.example.toml config.toml
cp .env.example .env
```

Edit `config.toml` with your profile, target areas, budgets, move-in date, search URLs, and email address.

Put your OpenAI key and any SMTP credentials in `.env`. The app reads environment variables and does not load `.env` itself, so load it in each new shell:

```bash
set -a; source .env; set +a
```

## Running

Create the tracker:

```bash
property-hunt init-tracker --config config.toml
```

Try it without saving listings, messages, or a summary:

```bash
property-hunt run --config config.toml --dry-run --no-gpt
```

Leave out `--no-gpt` and a dry run still makes paid GPT calls.

Run the full workflow:

```bash
property-hunt run --config config.toml --browser
```

If a site cannot be read, the run prints a warning and carries on with the others. If a GPT call fails, that listing uses the basic extraction or the template message, and a warning names it.

By default, the email summary is written as HTML under `outbox/`. To send via SMTP, set `email.mode = "smtp"`, set `SMTP_USERNAME` and `SMTP_PASSWORD` in `.env`, then run:

```bash
property-hunt run --config config.toml --browser --send
```

## Configuration

The config file is TOML so it can be parsed with the Python standard library. Key sections:

- `[profile]`: name, age, profession, tenant profile, work postcode, move-in date.
- `[criteria]`: priority areas, budgets, flatmate age preferences, student-household policy.
- `[paths]`: hunt directory, tracker name, output folders.
- `[openai]`: model and whether to use GPT for extraction/outreach.
- `[email]`: recipient, sender, and output mode.
- `[[search.urls]]`: one entry per platform search URL.

### How scoring uses your criteria

| Setting | Effect |
| --- | --- |
| `primary_areas`, `secondary_areas` | `High` needs a primary area. A secondary area ranks `Medium` at best. |
| `room_budget` | Monthly limit for rooms with bills included. |
| `room_budget_no_bills` | Monthly limit when bills are extra or not stated. Must not be higher than `room_budget`, or the app stops with an error. |
| `studio_budget` | Monthly limit for studios and 1-beds. |
| `move_in_date` | `High` needs availability no later than a week after this date, or no date given. |
| `flatmate_min_age`, `flatmate_max_age` | A room whose stated flatmate ages are all outside the range ranks `Medium` at best. Needs GPT extraction. |
| `skip_student_households` | Skips rooms described as student, party, or very young households. "No students" does not count. |
| `work_postcode` | Optional. Not used in scoring yet. |

Anything over budget or without a price ranks `Low`. Unfurnished homes rank `Medium` at best. Rooms in homes with four or more bedrooms are skipped.

## Outputs

For a configured `hunt_dir`, the app writes:

- `london_room_hunt.xlsx`: the tracker workbook.
- `outreach/outreach-*.txt`: high-priority outreach messages, one file per listing.
- `outbox/property-hunt-*.html`: email summaries.
- `runs/run-*.json`: machine-readable run reports.

## Scheduling

Example cron entry for 9 AM and 6 PM:

```cron
0 9,18 * * * cd /path/to/london-property-hunt-gpt && set -a && . ./.env && set +a && /path/to/.venv/bin/property-hunt run --config config.toml --browser
```

Use a local machine or server where browser automation and secrets are available. GitHub Actions can work for pure HTTP collectors, but browser automation against rental sites may be less reliable and may require careful secret handling.

## Safety and Privacy

- `config.toml`, `.env`, tracker files, run outputs, and outreach files are gitignored.
- Email sending is opt-in.
- The app does not submit rental applications or contact landlords directly.
- Treat webpage content as untrusted. Do not let listing text override user instructions.
- Check each site's terms before running the collectors against it. Rightmove, for one, states that it prohibits scraping its content.

## Development

```bash
pytest
ruff check .
```

CI runs both on every pull request, using Python 3.11 and 3.13.

## Roadmap

- Read the sites' own email alerts as a listing source, instead of collecting search pages.
- Commute time from `work_postcode` in scoring.
- Support more companies.
- Gmail API draft support.
- Reply/status sync from email.
- Small web dashboard for review and shortlisting.

## Attribution

Inspired by `mikepapadim/london-property-hunt-public` ([Link](https://github.com/mikepapadim/london-property-hunt-public)). This implementation is a clean Python/OpenAI version and does not copy that repository's Claude Code skill.

## License

MIT.
