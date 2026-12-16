#!/usr/bin/env python3
"""Check a list of indicators against every organization you can access.

Usage: python3 ioc_sweep.py iocs.yaml [name-filter]
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import yaml
from limacharlie.client import Client
from limacharlie.sdk.insight import Insight
from limacharlie.sdk.organization import Organization

iocs = yaml.safe_load(open(sys.argv[1]))
name_filter = sys.argv[2] if len(sys.argv) > 2 else None

# Every organization this login can access: {"orgs": [oid, ...], "names": {oid: name}}
accessible = Organization(Client()).list_accessible_orgs(filter_text=name_filter)


def sweep(oid):
    try:
        org = Organization(Client(oid=oid))
        return oid, Insight(org).batch_search(iocs, info="locations", limit=100), None
    except Exception as e:  # for example, no permission in this organization
        return oid, None, str(e)


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


hits, errors = [], []
with ThreadPoolExecutor(max_workers=8) as pool:
    for oid, result, err in pool.map(sweep, accessible["orgs"]):
        org_name = accessible["names"].get(oid, oid)
        if err:
            errors.append({"org": org_name, "oid": oid, "error": err})
            continue
        # Present only when some indicator types failed: {type: message}
        for ioc_type, message in result.pop("errors", {}).items():
            errors.append({"org": org_name, "oid": oid, "error": f"{ioc_type}: {message}"})
        for ioc_type, values in result.items():
            for value, found in values.items():
                for loc in found.get("locations", []):
                    if "sid" not in loc:  # seen in an external log source, not on a sensor
                        continue
                    hits.append({
                        "org": org_name, "oid": oid, "type": ioc_type, "indicator": value,
                        "hostname": loc.get("hostname") or "", "sid": loc["sid"],
                        "first_seen": iso(loc["first_ts"]), "last_seen": iso(loc["last_ts"]),
                    })

for h in sorted(hits, key=lambda h: (h["org"], h["indicator"], h["hostname"])):
    print(f'{h["org"]:<28} {h["type"]:<10} {h["indicator"]:<40} {h["hostname"]:<28} last seen {h["last_seen"]}')
print(f'\n{len(hits)} hits across {len({h["oid"] for h in hits})} of {len(accessible["orgs"])} organizations; '
      f'{len(errors)} errors')
json.dump({"hits": hits, "errors": errors}, open("sweep.json", "w"), indent=2)
