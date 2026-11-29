# Plume Dashboard — the code

Custom-built replacement for the gethomepage board at http://198.23.150.34:3003/
(built Nov 29, 2026). iOS-feel dark gray, one red accent, live widgets on top,
65 link tiles below.

## Files
- `index.html` — THE PAGE. One self-contained file (inline CSS/JS). This exact
  file is live at /var/www/dashboard/index.html on forge2.
- `generate.py` — the generator. Reads services.yaml + bookmarks.yaml and
  writes index.html. Rerun it whenever a tile changes:
  `python3 generate.py` (paths at the top of the file).
- `services.yaml` / `bookmarks.yaml` — the tile/bookmark data (source of truth,
  same files the old board used).
- `dashboard-stats.sh` — runs on forge2 every minute (cron), writes
  /var/www/dashboard/stats.json for the Server widget.
- `SPEC.md` — the design spec (v1.2) the page was built from, incl. the
  Goldfish review appendix and the nginx wiring notes.

## On the server (forge2)
- Page: /var/www/dashboard/ (nginx serves it on :3003 behind the cc-auth gate;
  block lives in /etc/nginx/sites-enabled/gated-ports)
- Rollback to the old gethomepage board: /root/rollback-dashboard.sh
  (restores the backed-up nginx config + restarts the gethomepage container)
