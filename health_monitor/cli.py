"""Command-line interface: python -m health_monitor.cli <command> [options]"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from .checker import check_endpoint
from .store import ResultStore


def load_config(path: str) -> list[dict]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    endpoints = data["endpoints"] if isinstance(data, dict) else data
    for ep in endpoints:
        if "name" not in ep or "url" not in ep:
            raise ValueError(f"Endpoint missing name/url: {ep!r}")
        if "expected_text" in ep and not isinstance(ep["expected_text"], str):
            raise ValueError(f"expected_text must be a string: {ep!r}")
    return endpoints


def run_once(endpoints: list[dict], store: ResultStore) -> int:
    failures = 0
    for ep in endpoints:
        result = check_endpoint(ep["name"], ep["url"],
                                timeout=ep.get("timeout", 10),
                                expected_status=ep.get("expected_status", 200),
                                expected_text=ep.get("expected_text"))
        store.record(result)
        state = "UP  " if result.ok else "DOWN"
        detail = (f"{result.status_code} in {result.latency_ms} ms" if result.ok
                  else (result.error or f"status {result.status_code}"))
        print(f"[{state}] {result.name:<24} {result.url}  {detail}")
        failures += 0 if result.ok else 1
    return failures


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="API health monitor")
    parser.add_argument("--db", default="health.db", help="SQLite database path")
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="Check all endpoints in a config file")
    p_check.add_argument("--config", default="config.json")
    p_check.add_argument("--interval", type=int, default=0,
                         help="Repeat every N seconds (0 = run once)")
    p_check.add_argument("--runs", type=int, default=1,
                         help="Number of runs when --interval is set")

    sub.add_parser("report", help="Show uptime/latency summary from the database")

    p_export = sub.add_parser("export", help="Export all checks to CSV")
    p_export.add_argument("file")

    args = parser.parse_args(argv)
    store = ResultStore(args.db)
    try:
        if args.command == "check":
            endpoints = load_config(args.config)
            failures = 0
            runs = args.runs if args.interval else 1
            for i in range(runs):
                failures = run_once(endpoints, store)
                if args.interval and i < runs - 1:
                    time.sleep(args.interval)
            return 1 if failures else 0
        if args.command == "report":
            rows = store.summary()
            if not rows:
                print("No checks recorded yet. Run the check command first.")
                return 0
            print(f"{'Endpoint':<24} {'Checks':>6} {'Uptime %':>9} {'Avg ms':>8}  Last checked")
            for r in rows:
                print(f"{r['name']:<24} {r['checks']:>6} {r['uptime_pct']:>9} "
                      f"{r['avg_latency_ms'] or '-':>8}  {r['last_checked'][:19]}")
            return 0
        if args.command == "export":
            print(f"Exported {store.export_csv(args.file)} rows to {args.file}")
            return 0
    finally:
        store.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
