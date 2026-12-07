#!/usr/bin/env python3
"""Analyse battery_log.csv exported from the iOS Diagnostics screen.

Estimates additional daily drain (percentage points/day) for ParkTrace-ON vs ParkTrace-OFF periods
logged on the SAME device. Only discharging segments (state=1 unplugged) without Low Power Mode are used.

usage: analyze_battery.py on.csv off.csv
"""
import csv
import statistics
import sys


def drain_pp_per_day(path: str) -> tuple[float | None, int]:
    rows = [r for r in csv.DictReader(open(path)) if r["state"] == "1" and r["low_power"] == "0"]
    rates = []
    for a, b in zip(rows, rows[1:], strict=False):
        dt_h = (int(b["ts"]) - int(a["ts"])) / 3600
        dl = (float(a["level"]) - float(b["level"])) * 100
        if 0.25 <= dt_h <= 12 and dl >= 0:
            rates.append(dl / dt_h * 24)
    return (statistics.median(rates) if rates else None), len(rates)


if __name__ == "__main__":
    on, n_on = drain_pp_per_day(sys.argv[1])
    off, n_off = drain_pp_per_day(sys.argv[2])
    print(f"ON  median drain: {on} pp/day (segments={n_on})")
    print(f"OFF median drain: {off} pp/day (segments={n_off})")
    if on is not None and off is not None:
        print(f"Estimated additional drain: {on - off:.2f} pp/day (target <= 3). "
              "Confounders: usage, signal, temperature — see docs/EVALUATION_PLAN.md §Battery.")
