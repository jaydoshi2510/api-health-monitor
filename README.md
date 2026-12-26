# API Health Monitor

A Python tool that checks HTTP endpoints from a config file, logs uptime and latency to SQLite, and produces summary reports, a small, dependency-free version of the monitoring application-support teams rely on to catch outages before users do.

## The problem

When an application or API goes down, the support team usually hears about it from users first. Continuous health checks flip that: endpoints are polled on a schedule, every result is logged with its latency, and uptime history makes it possible to answer "how reliable has this service actually been?" with data instead of impressions.

## Features

- **Config-driven checks**, define endpoints, expected status codes, and timeouts in JSON
- **Latency measurement**, every check records response time in milliseconds
- **Clear failure modes**, distinguishes HTTP error responses (500, 503) from connection failures (DNS, timeout, refused)
- **Response-body checks**, optional `expected_text` per endpoint, so a 200 from a maintenance page still counts as down when the real content is missing
- **SQLite history**, all results persisted for trend analysis
- **Uptime reporting**, per-endpoint check count, uptime %, and average latency
- **CSV export**, for spreadsheets or further analysis
- **Repeat mode**, run checks on an interval for continuous monitoring
- **Exit codes**, returns non-zero when any endpoint is down, so it drops into cron/CI cleanly

## Tech

Python 3.10+ standard library only (`urllib`, `sqlite3`, `csv`, `json`). Zero external dependencies.

## Setup

```bash
git clone https://github.com/jaydoshi2510/api-health-monitor.git
cd api-health-monitor
cp config.example.json config.json   # then edit with your endpoints
```

## Usage

Run one round of checks:

```bash
python3 -m health_monitor.cli check --config config.json
```

```
[UP  ] Example site             https://example.com  200 in 750.2 ms
[UP  ] GitHub API               https://api.github.com  200 in 729.2 ms
[UP  ] Python.org               https://www.python.org  200 in 656.5 ms
```

View the uptime/latency summary from recorded history:

```bash
python3 -m health_monitor.cli report
```

```
Endpoint                 Checks  Uptime %   Avg ms  Last checked
Example site                  1     100.0    750.2  2026-12-19T20:05:14
GitHub API                    1     100.0    729.2  2026-12-19T20:05:15
Python.org                    1     100.0    656.5  2026-12-19T20:05:15
```

Export history to CSV, or monitor continuously (every 60s, 10 runs):

```bash
python3 -m health_monitor.cli export health.csv
python3 -m health_monitor.cli check --config config.json --interval 60 --runs 10
```

Example `config.json`:

```json
{
  "endpoints": [
    {"name": "Example site", "url": "https://example.com", "expected_status": 200, "timeout": 10, "expected_text": "Example Domain"},
    {"name": "GitHub API", "url": "https://api.github.com", "expected_status": 200, "timeout": 10}
  ]
}
```

## Tests

```bash
python3 -m unittest discover -s tests -v
```

10 tests using mocked HTTP responses (`unittest.mock`), no network needed, covering healthy endpoints, unexpected status codes, HTTP errors, connection failures, response-body `expected_text` checks, uptime/latency aggregation, CSV export, and config validation.

## Project structure

```
health_monitor/
  checker.py   # single-endpoint HTTP check (injectable opener for tests)
  store.py     # SQLite persistence, summary aggregation, CSV export
  cli.py       # check / report / export commands
config.example.json
tests/
  test_monitor.py
```

## What this demonstrates

- Application-support monitoring concepts: health checks, uptime %, latency tracking
- HTTP fundamentals with `urllib`, including error taxonomy (HTTP vs connection errors)
- Designing for testability (dependency injection) and mocking network calls
- SQL aggregation queries for reporting
- CLI tools that integrate with schedulers via exit codes

## Future improvements

- Alerting on state change (email/webhook when an endpoint goes down or recovers)
- Charts from the SQLite history

## License

MIT
