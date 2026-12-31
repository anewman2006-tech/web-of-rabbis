# Web of Rabbis

An interactive web of rabbis and biblical figures — who taught whom, family
lines, succession in office, and their books — from Adam HaRishon to today's
roshei yeshiva. Search in English or Hebrew, explore the graph in Web or Tree
mode, and open any person to see their teachers, students, family, books, and
notes. Arrows always point teacher → student, parent → child, and
predecessor → successor.

## How it works

- **The Google Sheet is the database.** People, Books, Links, and Schools tabs hold
  everything. Schools are nodes (pilot: Yeshivat HaKotel); person→school
  `affiliated with` rows in Links carry role/years/group/as-of in the note
  and never count as teacher links or connection-finder steps. The sheet itself is never public; only a snapshot of it ships
  with the site.
- **This repo is the website.** A static site: `index.html` (page + graph
  code), `d3.min.js`, and `data.json` (the sheet snapshot). No server, no
  build step, nothing to maintain.
- **`scripts/sync_from_sheet.py`** turns the sheet into `data.json` and
  validates it (counts, duplicate IDs, orphan links, link types).

```
index.html                  the page (design, graph, search, person panel)
data.json                   sheet snapshot the page loads
d3.min.js                   graph library (vendored, no CDN dependency)
scripts/sync_from_sheet.py  sheet -> data.json, with validation
```

## Preview locally

```bash
cd web-of-rabbis   # this folder
python3 -m http.server 8000
# open http://localhost:8000
```

(Opening `index.html` as a file won't work — the page fetches `data.json`,
which browsers only allow over http.)

## Put it on GitHub (one time)

1. Create a free account at github.com if you don't have one.
2. Create a new repository, e.g. `web-of-rabbis`. Public or private both
   work with the hosts below; public lets others suggest corrections.
   Don't initialize it with a README — this folder already has one.
3. Push this folder:

```bash
cd web-of-rabbis
git remote add origin https://github.com/<your-username>/web-of-rabbis.git
git branch -M main
git push -u origin main
```

## Deploy (pick one, both free)

### Cloudflare Pages

1. Sign up at cloudflare.com, open **Workers & Pages → Create → Pages →
   Connect to Git**, and pick the `web-of-rabbis` repo.
2. Build settings: **Framework preset: None**, **Build command: (empty)**,
   **Build output directory: `/`** (the repo root).
3. Deploy. You get a `web-of-rabbis.pages.dev` address. Every push to
   `main` redeploys automatically.

### Netlify

1. Sign up at netlify.com, **Add new site → Import an existing project**,
   pick the repo.
2. Build command: **(empty)**. Publish directory: **`.`** (repo root).
3. Deploy. You get a `*.netlify.app` address; pushes to `main` redeploy.

## Custom domain (optional, ~$12/year)

1. Buy a domain (e.g. `webofrabbis.com`) at Cloudflare Registrar, Porkbun,
   or Namecheap.
2. Cloudflare Pages: project → **Custom domains → Set up a domain**.
   Netlify: site → **Domain management → Add a domain**.
3. Follow the DNS instructions shown; HTTPS is automatic and free.

## Updating the site

**New data (rabbis, books, links):** edit the Google Sheet, then sync and
push — the host redeploys on push.

```bash
python3 scripts/sync_from_sheet.py            # live sheet via Muse connector CLI
# or, from a local export / public CSV, see the script's --help
git add data.json && git commit -m "Sync data from sheet" && git push
```

The sync prints people/books/links counts and refuses to write `data.json`
if validation fails (duplicate IDs, orphan links, unknown link types), so a
bad sheet edit can't silently break the site.

**New features:** describe the idea, change `index.html` (Muse does this),
preview locally, commit, push. Git keeps every version, so anything can be
rolled back.

**Later automation:** a scheduled GitHub Action can run the sync on a timer
(using the public-CSV route with a link-shared sheet, or a Google service
account) and commit `data.json`, so sheet edits reach the site on their own.

## Accuracy note

Dates and relationships are sourced where possible. Biblical-era dates
follow traditional chronology and are labeled as such in the notes.
Succession in office is shown separately from teaching — succeeding someone
does not mean studying under them. Corrections are welcome.

## Roadmap ideas

- **Contributions form** — a "suggest a correction/addition" form that lands
  in a review sheet; nothing public ever edits the real database directly.
- **Analytics** — free, privacy-light counts (e.g. Cloudflare Web Analytics
  or Plausible) to see visitor numbers and most-searched rabbis.
- **Per-rabbi pages for search engines** — generate a static page per person
  (`/rabbi/rashi/`) from `data.json` at deploy time so Google can index
  individuals, while the graph stays the front door.
- **Path finder** — "how is X connected to Y?" with labeled steps.
- **Timeline view** — people laid out by era/century.

## The app (PWA) — updating all users

Our Mesorah is an installable Progressive Web App: one codebase, no app-store
review. Users install from the browser (menu → Install app; on iPhone:
Share → Add to Home Screen) and get a home-screen icon, full-screen blue
splash, and offline use after the first visit.

**To update every user:** edit the Google Sheet and/or site, then:

1. `python3 scripts/sync_from_sheet.py` (sheet → data.json/notes.json)
2. Hebrew notes: `notes-he.json` ships alongside `notes.json` and is shown
   in עברית mode (English fallback if a Hebrew note is missing). Standing
   rule (Aaron, 2026-12-17): whenever a new rabbi/book is added or a note
   changes, also store its Hebrew translation in
   `~/workspace/web-of-rabbis/research/hebrew-notes/notes-he.json` AND copy
   it to this folder's `notes-he.json` in the same change/deploy.
3. `python3 scripts/stamp_version.py` (bumps version.json + service-worker version)
4. Deploy to BOTH Cloudflare targets (front door + API backend/fallback):
   - Pages project `ourmesorah` — https://ourmesorah.pages.dev (the public
     address since 2026-12-31):
     `python3 ~/workspace/custom-connectors/custom.cloudflare/bin/pages_deploy.py ~/workspace/web-of-rabbis/website`
     Its generated `_worker.js` proxies `/api/*` to the `app` worker.
   - Worker `app` — https://app.ourmesorah.workers.dev (suggestion-inbox
     backend + fallback):
     `python3 ~/workspace/custom-connectors/custom.cloudflare/bin/cloudflare_deploy.py app ~/workspace/web-of-rabbis/website`
   The old `web-of-rabbis` and `our-mesorah` workers are legacy/redirect
   only — do not deploy the site to them. When `ourmesorah.eu.org` is
   approved, add it alongside.

Installed apps check `version.json` on open/refocus/hourly and show a gentle
"A new version is available — Refresh" toast; the service worker also
stale-while-revalidates data, so new counts appear on next open. Nobody needs
to reinstall or visit an app store.

Later, if app-store presence is wanted, wrap this same site with Capacitor
(one wrapper per store) — the PWA remains the single source that updates all.

## Visitor suggestions (inbox, no GitHub for visitors)

The menu has one Add option (combined 2026-12-31) with subsections — a link / a person / a note — reusing the existing forms and submission types (`link` / `person` / `add-note`); Send feedback is separate. Each form has one Send button. Send feedback (renamed from Report mistake 2026-12-31) has subsections — mistake / website / idea / other — stored as type `feedback` + `subsection`; the rabbi field is optional so site/format problems can be reported without a person. The worker still accepts the old `report` type from cached clients. Sending
POSTs to the worker's `/api/suggest`, which stores the submission in the
Cloudflare KV namespace `our-mesorah-suggestions` (binding `SUGGESTIONS` in
`worker.js`). Visitors need no account and never leave the site; they just
see "Sent — thank you, we'll check it". Spam basics: honeypot field,
16 KB body / 8 KB text limits, validation, 20 submissions/hour/IP.

Muse (not visitors) reads the inbox with the authenticated helper
(secret stays in the Cloudflare connector folder, never in this repo):

```bash
python3 ~/workspace/custom-connectors/custom.cloudflare/bin/suggestions_inbox.py list
python3 ~/workspace/custom-connectors/custom.cloudflare/bin/suggestions_inbox.py processed <id>... --outcome "entered sheet"
```

KV is eventually consistent: a submission can take ~a minute to appear in
`list`. The 2-hour suggestions cron should, each run:

1. `suggestions_inbox.py list` for unprocessed submissions (also check legacy
   GitHub issues as a fallback only — new submissions no longer go there).
2. For each: confirm what the submitter wrote against reliable sources and
   add information they missed so the entry goes in complete.
3. Verified → enter it into the Google Sheet (unique IDs, documented links
   only, no women, Main marks untouched), sync, store the new/changed
   note's Hebrew translation in research/hebrew-notes/notes-he.json and
   copy it to the shipped notes-he.json, stamp version, push, deploy
   ONLY `our-mesorah`, verify live, then mark processed with the outcome.
4. Cannot confirm → do not add or discard; forward it to Aaron in the
   Our Mesorah chat with what was submitted and checked, and wait for his
   confirmation. Leave it unprocessed until he answers.
5. Clearly disproven → mark processed with outcome recording why.
