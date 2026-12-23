#!/usr/bin/env python3
"""Sync the Web of Rabbis website data.json from the Google Sheet.

The Google Sheet is the database; this script turns it into the static
site's data.json. Three input routes, in order:

1. --input FILE   a local JSON export with header-row arrays:
                  {"people": [[header...], ...], "links": [...], "books": [...]}
                  (this is the shape Muse's sheet export produces)
2. hatch_gws_cli  if the Muse Google Sheets connector CLI is on PATH,
                  the sheet is read live through it.
3. Public CSV     if the sheet is shared as "anyone with the link can view",
                  each tab can be fetched as CSV (see --csv-base). No
                  credentials needed, but the sheet must be link-shared.

Usage:
  python3 scripts/sync_from_sheet.py                 # live via hatch_gws_cli
  python3 scripts/sync_from_sheet.py --input export.json
  python3 scripts/sync_from_sheet.py --csv-base "https://docs.google.com/spreadsheets/d/<ID>/export?format=csv&gid="

Output: data.json next to index.html (override with --out), plus a
validation summary. Exits non-zero if validation fails.
"""
import argparse
import csv
import io
import json
import shutil
import subprocess
import sys
import urllib.request
from collections import Counter
from datetime import date
from pathlib import Path

SHEET_ID = "14hcAcfX1eDauFhT5mMbRjIrY37VTEJ7C7974MsTtYj8"
TABS = {"people": "People!A1:I6000", "links": "Links!A1:E12000", "books": "Books!A1:F6000", "schools": "Schools!A1:I1000"}
# gid of each tab, for the public-CSV route
TAB_GIDS = {"people": "0", "links": "1", "books": "2", "schools": "4"}
LINK_TYPES = {"teacher of", "parent of", "spouse of", "sibling of",
              "wrote", "commentary on", "passed office to", "cousin of",
              "ancestor of", "passed mesorah to", "affiliated with"}


def cell(row, i):
    return row[i].strip() if len(row) > i and row[i] is not None else ""


def from_local_export(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {k: (data.get(k) or [[]])[1:] for k in TABS}  # drop header rows


def from_hatch_cli(sheet_id):
    cli = shutil.which("hatch_gws_cli") or "/opt/hatch/bin/hatch_gws_cli"
    out = {}
    for key, rng in TABS.items():
        params = json.dumps({"spreadsheetId": sheet_id, "range": rng})
        raw = subprocess.check_output(
            [cli, "sheets", "spreadsheets", "values", "get", "--params", params],
            text=True)
        out[key] = json.loads(raw).get("values", [])[1:]
    return out


def from_public_csv(csv_base):
    out = {}
    for key, gid in TAB_GIDS.items():
        with urllib.request.urlopen(csv_base + gid, timeout=60) as r:
            text = r.read().decode("utf-8")
        out[key] = list(csv.reader(io.StringIO(text)))[1:]
    return out


def build(tables, snapshot):
    """Convert sheet rows to the site's slim runtime shape.

    data.json (initial payload, kept small):
      people: [id, hebrew, english, other names, born, died, places, era]
      books:  [id, hebrew title, english title, author id, year]
      links:  [from index, to index, type index] into people+books ids / types
      Link notes and the Main column are not displayed by the site, so they
      are not shipped. Main=yes is still counted for validation.
    notes.json (lazy-loaded after first paint):
      {"p": {person id: notes}, "b": {book id: notes}}
    """
    people = [[cell(r, 0), cell(r, 1), cell(r, 2), cell(r, 3), cell(r, 4),
               cell(r, 5), cell(r, 6), cell(r, 8)]
              for r in tables["people"] if cell(r, 0)]
    books = [[cell(r, 0), cell(r, 1), cell(r, 2), cell(r, 3), cell(r, 4)]
             for r in tables["books"] if cell(r, 0)]
    schools = [[cell(r, 0), cell(r, 1), cell(r, 2), cell(r, 3), cell(r, 4),
                cell(r, 5), cell(r, 6), cell(r, 8)]
               for r in tables.get("schools", []) if cell(r, 0)]
    raw_all_links = [[cell(r, 0), cell(r, 1), cell(r, 2), cell(r, 3), cell(r, 4)]
                     for r in tables["links"] if cell(r, 0) and cell(r, 1)]
    # Affiliation is person -> school with role/years/as-of in the note.
    # It is shipped separately and never enters the person-link graph,
    # so it cannot act as a teacher link or a connection-finder step.
    raw_links = [l[:4] for l in raw_all_links if l[2] != "affiliated with"]
    raw_affiliations = [l for l in raw_all_links if l[2] == "affiliated with"]
    types = sorted({l[2] for l in raw_links})
    index = {row[0]: i for i, row in enumerate(people + books)}
    links = [[index.get(l[0], -1), index.get(l[1], -1), types.index(l[2])]
             for l in raw_links]
    p_index = {row[0]: i for i, row in enumerate(people)}
    s_index = {row[0]: i for i, row in enumerate(schools)}
    def aff_parts(note):
        parts = {}
        for chunk in note.split(";"):
            if "=" in chunk:
                k, v = chunk.split("=", 1); parts[k.strip().lower()] = v.strip()
        return parts
    affiliations = []
    for l in raw_affiliations:
        parts = aff_parts(l[4])
        affiliations.append([p_index.get(l[0], -1), s_index.get(l[1], -1),
                             parts.get("role", ""), parts.get("years", ""),
                             parts.get("group", ""), parts.get("as_of", "")])
    data = {"snapshot": snapshot, "types": types, "people": people,
            "books": books, "links": links, "schools": schools,
            "affiliations": affiliations,
            "_main_yes": sum(1 for l in raw_links if l[3] == "yes"),
            "_raw_links": raw_links, "_raw_affiliations": raw_affiliations}
    notes = {"p": {cell(r, 0): cell(r, 7) for r in tables["people"]
                   if cell(r, 0) and cell(r, 7)},
             "b": {cell(r, 0): cell(r, 5) for r in tables["books"]
                   if cell(r, 0) and cell(r, 5)},
             "s": {cell(r, 0): cell(r, 7) for r in tables.get("schools", [])
                   if cell(r, 0) and cell(r, 7)}}
    return data, notes


def validate(data):
    errors, warnings = [], []
    pids = [p[0] for p in data["people"]]
    bids = [b[0] for b in data["books"]]
    sids = [x[0] for x in data.get("schools", [])]
    for name, ids in (("people", pids), ("books", bids), ("schools", sids)):
        dup = [i for i, n in Counter(ids).items() if n > 1]
        if dup:
            errors.append(f"duplicate {name} IDs: {dup[:10]}")
    known = set(pids) | set(bids)
    orphans = [(l[0], l[1], l[2]) for l in data["_raw_links"]
               if l[0] not in known or l[1] not in known]
    if orphans:
        errors.append(f"orphan link endpoints: {orphans[:10]}")
    aff = data.get("_raw_affiliations", [])
    bad_aff = [(l[0], l[1]) for l in aff if l[0] not in set(pids) or l[1] not in set(sids)]
    if bad_aff:
        errors.append(f"affiliation endpoints not person->school: {bad_aff[:10]}")
    aff_triples = Counter((l[0], l[1], l[4].split("; source=")[0]) for l in aff)  # same person may hold a role in two periods
    dup_aff = [x for x, n in aff_triples.items() if n > 1]
    if dup_aff:
        warnings.append(f"duplicate affiliations: {dup_aff[:10]}")
    bad_types = Counter(l[2] for l in data["_raw_links"] if l[2] not in LINK_TYPES)
    if bad_types:
        errors.append(f"unknown link types: {dict(bad_types)}")
    triples = Counter((l[0], l[1], l[2]) for l in data["_raw_links"])
    dup_links = [t for t, n in triples.items() if n > 1]
    if dup_links:
        warnings.append(f"duplicate link triples: {dup_links[:10]}")
    summary = {
        "people": len(pids), "books": len(bids), "links": len(data["links"]),
        "schools": len(sids), "affiliations": len(data.get("affiliations", [])),
        "link_types": dict(Counter(l[2] for l in data["_raw_links"])),
        "eras": dict(Counter(p[7] or "(blank)" for p in data["people"])),
        "main_yes": data["_main_yes"],
    }
    return summary, errors, warnings


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--input", help="local JSON export (header-row arrays)")
    ap.add_argument("--csv-base", help="public CSV export URL prefix ending in gid=")
    ap.add_argument("--sheet-id", default=SHEET_ID)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "data.json"))
    ap.add_argument("--snapshot", default=date.today().strftime("%d %B %Y"))
    args = ap.parse_args()

    if args.input:
        tables, route = from_local_export(args.input), f"local export {args.input}"
    elif args.csv_base:
        tables, route = from_public_csv(args.csv_base), "public CSV"
    else:
        try:
            tables, route = from_hatch_cli(args.sheet_id), "hatch_gws_cli (live sheet)"
        except Exception as e:  # noqa: BLE001 - report and explain fallback
            print(f"Live sheet read failed ({e}).\n"
                  "Fallbacks: --input <export.json>, or share the sheet as "
                  "'anyone with the link can view' and use --csv-base "
                  f'"https://docs.google.com/spreadsheets/d/{args.sheet_id}'
                  '/export?format=csv&gid="', file=sys.stderr)
            return 1

    data, notes = build(tables, args.snapshot)
    summary, errors, warnings = validate(data)
    print(f"Source: {route}")
    print(f"Snapshot: {args.snapshot}")
    print(f"People: {summary['people']}  Books: {summary['books']}  Links: {summary['links']}  Schools: {summary['schools']}  Affiliations: {summary['affiliations']}")
    print(f"Link types: {summary['link_types']}")
    print(f"Eras: {summary['eras']}")
    print(f"Main=yes marks: {summary['main_yes']}")
    for w in warnings:
        print(f"WARNING: {w}")
    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        print("data.json NOT written.", file=sys.stderr)
        return 1
    payload = {k: v for k, v in data.items() if not k.startswith("_")}
    Path(args.out).write_text(
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8")
    notes_path = Path(args.out).with_name("notes.json")
    notes_path.write_text(
        json.dumps(notes, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8")
    print(f"Wrote {args.out} ({Path(args.out).stat().st_size} bytes)")
    print(f"Wrote {notes_path} ({notes_path.stat().st_size} bytes, lazy-loaded)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
