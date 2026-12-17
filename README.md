# Web of Rabbis

An interactive web of rabbis and biblical figures — who taught whom, family
lines, succession in office, and their books — from Adam HaRishon to today's
roshei yeshiva. Search in English or Hebrew, explore the graph in Web or Tree
mode, and open any person to see their teachers, students, family, books, and
notes. Arrows always point teacher → student, parent → child, and
predecessor → successor.

## How it works

- **The Google Sheet is the database.** People, Books, and Links tabs hold
  everything. The sheet itself is never public; only a snapshot of it ships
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
2. `python3 scripts/stamp_version.py` (bumps version.json + service-worker version)
3. Push to GitHub and deploy ONLY the `our-mesorah` Cloudflare worker
   (https://our-mesorah.anewman2006.workers.dev) with the usual helper.
   The old `web-of-rabbis` link was retired 2026-12-17: that worker is now
   only a redirect to Our Mesorah (preserving path/query; browsers carry the
   `#hash` across), deployed by `scripts/redirect_old_worker.py` — do not
   deploy the site to it again. When `ourmesorah.eu.org` is approved, add
   it alongside `our-mesorah`.

Installed apps check `version.json` on open/refocus/hourly and show a gentle
"A new version is available — Refresh" toast; the service worker also
stale-while-revalidates data, so new counts appear on next open. Nobody needs
to reinstall or visit an app store.

Later, if app-store presence is wanted, wrap this same site with Capacitor
(one wrapper per store) — the PWA remains the single source that updates all.
