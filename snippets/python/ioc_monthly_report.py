#!/usr/bin/env python3
"""Write one Markdown indicator report per organization you can access.

Usage: python3 ioc_monthly_report.py iocs.yaml reports/
cron:  0 6 1 * *  cd /opt/lc-reports && python3 ioc_monthly_report.py iocs.yaml reports/
"""
import os
import re
import sys
from datetime import datetime, timedelta, timezone

import yaml
from limacharlie.client import Client
from limacharlie.sdk.insight import Insight
from limacharlie.sdk.organization import Organization

iocs = yaml.safe_load(open(sys.argv[1]))
out_dir = sys.argv[2]
os.makedirs(out_dir, exist_ok=True)
now = datetime.now(timezone.utc)
month = now.strftime("%Y-%m")
recent_after = (now - timedelta(days=30)).timestamp()
total = sum(len(v) for v in iocs.values())

accessible = Organization(Client()).list_accessible_orgs()
for oid in accessible["orgs"]:
    name = accessible["names"].get(oid, oid)
    try:
        result = Insight(Organization(Client(oid=oid))).batch_search(iocs, info="locations", limit=100)
    except Exception as e:
        print(f"skipped {name}: {e}".splitlines()[0])
        continue
    for ioc_type, message in result.pop("errors", {}).items():
        print(f"{name}: {ioc_type} not searched: {message}")

    rows = []
    for ioc_type, values in result.items():
        for value, found in values.items():
            sensors = [loc for loc in found.get("locations", []) if "sid" in loc]
            if not sensors:
                continue
            hosts = ", ".join(sorted({loc.get("hostname") or loc["sid"] for loc in sensors}))
            last = max(loc["last_ts"] for loc in sensors)
            rows.append(f'| {ioc_type} | `{value}` | {len(sensors)} | {hosts} | '
                        f'{datetime.fromtimestamp(last, timezone.utc):%Y-%m-%d} | '
                        f'{"yes" if last >= recent_after else "no"} |')

    lines = [f"# Indicator exposure report: {name}", "", f"Period: {month}. Indicators checked: {total}.", ""]
    if rows:
        lines += [f"**{len(rows)} of {total} indicators were observed in this environment.**", "",
                  "| Type | Indicator | Sensors | Hosts | Last seen | Seen in the last 30 days |",
                  "|---|---|---|---|---|---|", *rows]
    else:
        lines += [f"None of the {total} indicators were observed in this environment."]
    slug = re.sub(r"[^A-Za-z0-9]+", "-", name).strip("-").lower()
    open(os.path.join(out_dir, f"{slug}-{month}.md"), "w").write("\n".join(lines) + "\n")
