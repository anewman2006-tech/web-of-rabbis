#!/usr/bin/env python3
"""Stamp version.json + bump sw.js VERSION before deploy, so installed
apps detect the update and refresh. Run after sync_from_sheet.py."""
import json, datetime, pathlib, re
root = pathlib.Path(__file__).resolve().parent.parent
data = json.loads((root / 'data.json').read_text())
now = datetime.datetime.now(datetime.timezone.utc)
version = now.strftime('%Y-%m-%d-%H%M%S')
info = {"version": version, "updated": now.isoformat(),
        "people": len(data['people']), "books": len(data['books']),
        "links": len(data['links']), "schools": len(data.get('schools',[])),
        "affiliations": len(data.get('affiliations',[])), "snapshot": data.get('snapshot')}
(root / 'version.json').write_text(json.dumps(info, indent=1))
sw = (root / 'sw.js').read_text()
sw = re.sub(r"const VERSION = '[^']*';", f"const VERSION = '{version}';", sw, count=1)
(root / 'sw.js').write_text(sw)
print('stamped', info)
