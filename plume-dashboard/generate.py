#!/usr/bin/env python3
"""Plume Dashboard generator.

Reads services.yaml (SOLE source of truth) + bookmarks.yaml and writes
one self-contained index.html. Run:
    python3 generate.py [services.yaml] [bookmarks.yaml] [out.html]
Defaults point at the live dashboard folder snapshot.
"""
import html
import re
import sys

import yaml

HOST = "http://198.23.150.34"
FEATURE_NAMES = ["Chicago Tonight", "CTA Next Trains", "Nike Drops Board"]

DATE_PREFIX = re.compile(r"^(Added|Fixed|Built) [A-Z][a-z]{2} \d{1,2} — ")


def trim_description(desc: str) -> str:
    """First meaningful clause of a YAML description.

    Drops a leading 'Added Nov 18 — '-style bookkeeping prefix, then
    takes the first clause (split on ' — ' or '; '). If that clause is
    very short (<15 chars), the next clause is joined back on. Capped
    at ~90 chars.
    """
    d = DATE_PREFIX.sub("", desc.strip())
    parts = re.split(r" — |; ", d)
    out = parts[0].strip()
    i = 1
    while len(out) < 15 and i < len(parts):
        out = out + " — " + parts[i].strip()
        i += 1
    if len(out) > 90:
        out = out[:87].rstrip() + "…"
    return out


def _initials(words):
    letters = []
    for w in words:
        w = w.strip("—-&+")
        if w:
            letters.append(w[0].upper())
        if len(letters) == 2:
            break
    return "".join(letters)


def base_monogram(name: str) -> str:
    """Initials from the DISTINCTIVE part of the name (spec rule)."""
    if " — " in name:
        distinctive = name.split(" — ", 1)[1]
        words = distinctive.replace("&", " ").split()
        m = _initials(words)
        if len(m) == 1 and words:
            m = words[0][:2].upper()
        return m
    words = name.replace("-", " ").replace("&", " ").split()
    if len(words) == 1:
        return words[0][:2].upper()
    if len(words[0]) == 2 and words[0].isupper():
        return words[0].upper()  # e.g. TV Launcher -> TV, ID Checker -> ID
    return _initials(words)


def monograms_for(names):
    """base_monogram + per-group collision fallback:
    initials -> first two letters -> first + last letter."""
    seen = {}
    out = []
    for name in names:
        m = base_monogram(name)
        if m in seen:
            distinctive = name.split(" — ", 1)[-1]
            words = distinctive.replace("-", " ").replace("&", " ").split()
            first_word = words[0]
            candidates = [
                first_word[:2].upper(),
                (first_word[0] + first_word[-1]).upper(),
                _initials(words),
            ]
            for cand in candidates:
                if cand not in seen:
                    m = cand
                    break
        seen[m] = name
        out.append(m)
    return out


def load_tiles(path):
    with open(path) as f:
        data = yaml.safe_load(f)
    groups = []
    for group in data:
        for gname, tiles in group.items():
            rows = []
            for tile in tiles:
                for tname, meta in tile.items():
                    rows.append(
                        {
                            "name": tname,
                            "href": meta["href"],
                            "desc": (meta.get("description") or "").strip(),
                        }
                    )
            groups.append((gname, rows))
    return groups


def load_bookmarks(path):
    with open(path) as f:
        data = yaml.safe_load(f)
    marks = []
    for group in data:
        for _gname, entries in group.items():
            for entry in entries:
                for bname, meta in entry.items():
                    item = meta[0]
                    marks.append(
                        {"name": bname, "abbr": item["abbr"], "href": item["href"]}
                    )
    return marks


CSS = """
* { box-sizing: border-box; }
:root {
  color-scheme: dark;
  --page: #060608;
  --ink: #fff;
  --ink-2: rgba(235,235,245,.62);
  --ink-3: rgba(235,235,245,.42);
  --accent: #FF2400;
  --accent-soft: rgba(255,36,0,.55);
  --accent-glow: rgba(255,36,0,.16);
  --hairline: rgba(255,255,255,.12);
  --glass-a: rgba(255,255,255,.13);
  --glass-b: rgba(255,255,255,.045);
  --sheen: rgba(255,255,255,.10);
  --rim-hi: rgba(255,255,255,.16);
  --rim-lo: rgba(0,0,0,.42);
  --lift: 0 20px 44px rgba(0,0,0,.46), 0 2px 8px rgba(0,0,0,.30);
  --header-a: rgba(34,34,38,.60);
  --header-b: rgba(16,16,18,.52);
  --header-line: rgba(255,255,255,.10);
  --header-glow: rgba(255,255,255,.07);
  --row-hover: rgba(255,255,255,.055);
  --row-active: rgba(255,255,255,.10);
  --sep: rgba(255,255,255,.07);
  --mono-a: #4A4A50;
  --mono-b: #26262A;
  --mono-ink: #fff;
  --mono-border: rgba(255,255,255,.14);
  --mono-rim: rgba(255,255,255,.28);
  --mono-shadow: 0 1px 2px rgba(0,0,0,.45);
  --track: rgba(255,255,255,.09);
  --fill-a: rgba(255,255,255,.95);
  --fill-b: rgba(255,255,255,.62);
  --fill-glow: rgba(255,255,255,.35);
  --title-shadow: 0 1px 14px rgba(0,0,0,.5);
  --noise: .05;
  --amb-a: rgba(255,60,10,.36);
  --amb-b: rgba(255,110,90,.18);
  --amb-c: rgba(180,60,220,.20);
  --amb-d: rgba(255,140,40,.14);
  --amb-e: rgba(90,80,255,.14);
  --amb-scrim: rgba(6,6,8,.60);
  --px: 0px;
  --py: 0px;
}
html[data-theme="light"] {
  color-scheme: light;
  --page: #F2F2F7;
  --ink: #1C1C1E;
  --ink-2: rgba(60,60,67,.62);
  --ink-3: rgba(60,60,67,.46);
  --accent: #DE1B00;
  --accent-soft: rgba(222,27,0,.45);
  --accent-glow: rgba(222,27,0,.12);
  --hairline: rgba(255,255,255,.85);
  --glass-a: rgba(255,255,255,.88);
  --glass-b: rgba(255,255,255,.62);
  --sheen: rgba(255,255,255,.55);
  --rim-hi: rgba(255,255,255,.95);
  --rim-lo: rgba(0,0,0,.04);
  --lift: 0 16px 36px rgba(60,60,67,.16), 0 1px 3px rgba(60,60,67,.10);
  --header-a: rgba(255,255,255,.74);
  --header-b: rgba(250,250,252,.60);
  --header-line: rgba(60,60,67,.14);
  --header-glow: rgba(255,255,255,.9);
  --row-hover: rgba(120,120,128,.10);
  --row-active: rgba(120,120,128,.18);
  --sep: rgba(60,60,67,.12);
  --mono-a: #FFFFFF;
  --mono-b: #E4E4EA;
  --mono-ink: #1C1C1E;
  --mono-border: rgba(0,0,0,.06);
  --mono-rim: rgba(255,255,255,.95);
  --mono-shadow: none;
  --track: rgba(120,120,128,.18);
  --fill-a: rgba(28,28,30,.82);
  --fill-b: rgba(28,28,30,.55);
  --fill-glow: rgba(28,28,30,.18);
  --title-shadow: none;
  --noise: .03;
  --amb-scrim: rgba(255,255,255,.55);
}
/* Time-of-day palettes: the field behind the glass follows Chicago time. */
html[data-time="night"] {
  --amb-a: rgba(255,40,70,.24);
  --amb-b: rgba(50,60,200,.28);
  --amb-c: rgba(120,50,210,.18);
  --amb-d: rgba(0,120,180,.14);
  --amb-e: rgba(255,60,90,.08);
}
html[data-time="dawn"] {
  --amb-a: rgba(255,110,40,.34);
  --amb-b: rgba(255,80,120,.16);
  --amb-c: rgba(150,80,255,.14);
  --amb-d: rgba(255,170,90,.14);
  --amb-e: rgba(120,90,255,.10);
}
html[data-time="day"] {
  --amb-a: rgba(255,80,30,.18);
  --amb-b: rgba(40,120,255,.26);
  --amb-c: rgba(0,180,220,.14);
  --amb-d: rgba(0,200,150,.12);
  --amb-e: rgba(255,140,60,.10);
}
html[data-time="dusk"] {
  --amb-a: rgba(255,60,10,.36);
  --amb-b: rgba(255,110,90,.18);
  --amb-c: rgba(180,60,220,.20);
  --amb-d: rgba(255,140,40,.14);
  --amb-e: rgba(90,80,255,.14);
}
html[data-time="evening"] {
  --amb-a: rgba(255,40,20,.32);
  --amb-b: rgba(90,80,255,.22);
  --amb-c: rgba(160,50,200,.18);
  --amb-d: rgba(0,170,190,.12);
  --amb-e: rgba(255,90,40,.10);
}
html[data-theme="light"][data-time="night"] {
  --amb-a: rgba(255,50,80,.12);
  --amb-b: rgba(60,70,210,.14);
  --amb-c: rgba(140,70,220,.09);
  --amb-d: rgba(0,150,200,.08);
  --amb-e: rgba(255,60,90,.05);
}
html[data-theme="light"][data-time="dawn"] {
  --amb-a: rgba(255,110,40,.16);
  --amb-b: rgba(255,80,120,.08);
  --amb-c: rgba(150,80,255,.07);
  --amb-d: rgba(255,170,90,.08);
  --amb-e: rgba(120,90,255,.05);
}
html[data-theme="light"][data-time="day"] {
  --amb-a: rgba(255,80,30,.09);
  --amb-b: rgba(40,120,255,.13);
  --amb-c: rgba(0,180,220,.08);
  --amb-d: rgba(0,200,150,.07);
  --amb-e: rgba(255,140,60,.05);
}
html[data-theme="light"][data-time="dusk"] {
  --amb-a: rgba(255,60,10,.17);
  --amb-b: rgba(255,110,90,.09);
  --amb-c: rgba(180,60,220,.10);
  --amb-d: rgba(255,140,40,.08);
  --amb-e: rgba(90,80,255,.07);
}
html[data-theme="light"][data-time="evening"] {
  --amb-a: rgba(255,40,20,.15);
  --amb-b: rgba(90,80,255,.11);
  --amb-c: rgba(160,50,200,.09);
  --amb-d: rgba(0,170,190,.07);
  --amb-e: rgba(255,90,40,.05);
}

html, body { margin: 0; padding: 0; }
body {
  min-height: 100vh; background: var(--page); color: var(--ink);
  font-family: -apple-system, "SF Pro Text", "SF Pro Display", Inter, "Segoe UI", Roboto, sans-serif;
  -webkit-font-smoothing: antialiased;
  -webkit-tap-highlight-color: transparent;
}
a { color: inherit; }

/* Ambient colour field behind the glass — pure CSS, no requests. */
.ambient {
  position: fixed; inset: 0; z-index: -1; overflow: hidden; pointer-events: none;
  background:
    radial-gradient(1200px 780px at 6% -14%, var(--amb-a), transparent 64%),
    radial-gradient(980px 760px at 94% -8%, var(--amb-b), transparent 66%),
    radial-gradient(820px 620px at 100% 46%, var(--amb-c), transparent 66%),
    radial-gradient(1100px 860px at 44% 114%, var(--amb-d), transparent 64%),
    radial-gradient(900px 700px at 0% 78%, var(--amb-e), transparent 66%),
    var(--page);
}
.ambient::before {
  content: ""; position: absolute; inset: 0; opacity: var(--noise);
  background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='120' height='120'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2'/></filter><rect width='120' height='120' filter='url(%23n)' opacity='.6'/></svg>");
  background-size: 120px 120px;
}
.ambient::after {
  content: ""; position: absolute; inset: -12%;
  background:
    radial-gradient(520px 520px at 22% 26%, var(--amb-a), transparent 70%),
    radial-gradient(560px 560px at 78% 32%, var(--amb-b), transparent 70%),
    radial-gradient(620px 620px at 52% 74%, var(--amb-d), transparent 70%);
  transform: translate3d(var(--px), var(--py), 0) scale(1.08);
  transition: transform .35s cubic-bezier(.22,.61,.36,1);
  will-change: transform;
}

/* The glass surface: translucent fill, top rim light, bottom shade, blur. */
.glass, .widget, .feature, .group-card {
  position: relative;
  background:
    linear-gradient(145deg, var(--sheen), rgba(255,255,255,0) 42%),
    linear-gradient(180deg, var(--glass-a), var(--glass-b));
  border: 1px solid var(--hairline);
  box-shadow: inset 0 1px 0 var(--rim-hi), inset 0 -1px 0 var(--rim-lo), var(--lift);
  -webkit-backdrop-filter: blur(22px) saturate(180%);
  backdrop-filter: blur(22px) saturate(180%);
}

header.site {
  position: sticky; top: 0; z-index: 20;
  background: linear-gradient(180deg, var(--header-a), var(--header-b));
  border-bottom: 1px solid var(--header-line);
  box-shadow: inset 0 1px 0 var(--header-glow), 0 14px 34px rgba(0,0,0,.28);
  -webkit-backdrop-filter: blur(26px) saturate(180%);
  backdrop-filter: blur(26px) saturate(180%);
  transition: box-shadow .25s ease;
}
header.site.is-scrolled { box-shadow: inset 0 1px 0 var(--header-glow), 0 22px 48px rgba(0,0,0,.46); }
.hwrap {
  max-width: 1200px; margin: 0 auto;
  padding: 14px max(16px, env(safe-area-inset-right, 0px)) 14px max(16px, env(safe-area-inset-left, 0px));
  display: flex; align-items: flex-end; justify-content: space-between; gap: 16px;
}
.hright { display: flex; align-items: center; gap: 12px; flex: none; }
h1.board { font-size: 28px; font-weight: 700; margin: 0; letter-spacing: -.02em; text-shadow: var(--title-shadow); }
.dateline { color: var(--ink-2); font-size: 15px; margin-top: 2px; }
.clockwrap {
  display: flex; align-items: center; padding: 7px 16px; border-radius: 20px;
  background: linear-gradient(180deg, var(--glass-a), var(--glass-b));
  border: 1px solid var(--hairline);
  box-shadow: inset 0 1px 0 var(--rim-hi), inset 0 -3px 10px var(--rim-lo), 0 12px 30px rgba(0,0,0,.26), 0 0 26px var(--accent-glow);
  -webkit-backdrop-filter: blur(18px) saturate(180%);
  backdrop-filter: blur(18px) saturate(180%);
}
.clock { font-size: 24px; font-weight: 600; font-variant-numeric: tabular-nums; white-space: nowrap; text-shadow: var(--title-shadow); }

.themebtn {
  width: 38px; height: 38px; border-radius: 50%; flex: none; cursor: pointer;
  display: grid; place-items: center; padding: 0; color: var(--ink);
  background: linear-gradient(180deg, var(--glass-a), var(--glass-b));
  border: 1px solid var(--hairline);
  box-shadow: inset 0 1px 0 var(--rim-hi), 0 6px 16px rgba(0,0,0,.22);
  -webkit-backdrop-filter: blur(18px) saturate(180%);
  backdrop-filter: blur(18px) saturate(180%);
  transition: transform .15s ease;
}
.themebtn:active { transform: scale(.94); }
.themebtn svg { width: 18px; height: 18px; }
.themebtn .i-moon { display: none; }
html[data-theme="light"] .themebtn .i-sun { display: none; }
html[data-theme="light"] .themebtn .i-moon { display: block; }

.wrap {
  max-width: 1200px; margin: 0 auto;
  padding: 0 max(16px, env(safe-area-inset-right, 0px)) calc(56px + env(safe-area-inset-bottom, 0px)) max(16px, env(safe-area-inset-left, 0px));
}

.searchbar { padding: 18px 0 2px; }
.searchwrap {
  display: flex; align-items: center; gap: 10px;
  padding: 0 16px; min-height: 48px; border-radius: 999px;
}
.searchwrap .sicon { width: 18px; height: 18px; flex: none; color: var(--ink-3); }
.searchwrap input {
  flex: 1; min-width: 0; padding: 12px 0;
  background: none; border: 0; outline: none;
  color: var(--ink); font: inherit; font-size: 17px;
  -webkit-appearance: none; appearance: none;
}
.searchwrap input::placeholder { color: var(--ink-3); }
.searchwrap input::-webkit-search-cancel-button { -webkit-appearance: none; }
.searchwrap:focus-within {
  border-color: var(--accent-soft);
  box-shadow: inset 0 1px 0 var(--rim-hi), 0 0 0 2px var(--accent-soft), 0 0 30px var(--accent-glow);
}

.bookmarks { display: flex; flex-wrap: wrap; gap: 8px; padding: 14px 0 2px; }
.bookmarks a {
  border-radius: 999px; padding: 8px 14px; font-size: 15px; text-decoration: none;
  display: inline-flex; gap: 8px; align-items: center;
  background: linear-gradient(180deg, var(--glass-a), var(--glass-b));
  border: 1px solid var(--hairline);
  box-shadow: inset 0 1px 0 var(--rim-hi), 0 6px 16px rgba(0,0,0,.20);
  -webkit-backdrop-filter: blur(18px) saturate(180%);
  backdrop-filter: blur(18px) saturate(180%);
  transition: transform .16s ease, background-color .16s ease;
}
.bookmarks a:active { transform: scale(.97); }
.bookmarks .abbr {
  background: rgba(120,120,128,.22); border: 1px solid var(--sep);
  border-radius: 6px; padding: 1px 6px; font-size: 12px; font-weight: 600; color: var(--ink);
}

.widgets { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-top: 18px; }
.widget {
  border-radius: 28px; padding: 20px; min-height: 132px;
  display: block; text-decoration: none; color: inherit;
  transform-style: preserve-3d;
  transition: transform .32s cubic-bezier(.22,.61,.36,1), box-shadow .32s ease;
}
.widget:active, .feature:active { transform: scale(.985); }
.widget::after, .feature::after {
  content: ""; position: absolute; inset: 0; border-radius: inherit; pointer-events: none;
  background: radial-gradient(240px 240px at var(--mx,50%) var(--my,0%), rgba(255,255,255,.20), transparent 68%);
  opacity: 0; transition: opacity .25s ease;
}
@media (hover: hover) {
  .widget:hover, .feature:hover {
    transform: perspective(900px) rotateX(var(--rx,0deg)) rotateY(var(--ry,0deg)) translateY(-3px);
    box-shadow: inset 0 1px 0 var(--rim-hi), inset 0 -1px 0 var(--rim-lo), 0 34px 70px rgba(0,0,0,.50), 0 10px 22px rgba(0,0,0,.34);
  }
  .widget:hover::after, .feature:hover::after { opacity: 1; }
  .widget:active, .feature:active { transform: perspective(900px) scale(.985); }
}
html[data-theme="light"] .widget::after,
html[data-theme="light"] .feature::after {
  background: radial-gradient(240px 240px at var(--mx,50%) var(--my,0%), rgba(255,255,255,.60), transparent 68%);
}
html[data-theme="light"] .widget:hover,
html[data-theme="light"] .feature:hover {
  box-shadow: inset 0 1px 0 var(--rim-hi), 0 30px 60px rgba(60,60,67,.22), 0 6px 16px rgba(60,60,67,.12);
}
.widget .wlabel {
  color: var(--ink-2); font-size: 13px; font-weight: 600;
  letter-spacing: .06em; text-transform: uppercase;
}
.widget.campaign {
  border-color: var(--accent-soft);
  box-shadow: inset 0 1px 0 var(--rim-hi), inset 0 -1px 0 var(--rim-lo), 0 0 0 1px var(--accent-glow), 0 20px 46px var(--accent-glow), var(--lift);
}
.widget.campaign .wlabel { color: var(--accent); }
.daybig { font-size: 46px; font-weight: 800; line-height: 1.05; margin-top: 6px; letter-spacing: -.02em; }
.daybig span { color: var(--accent); text-shadow: 0 0 22px var(--accent-glow); }
.wsub { color: var(--ink); font-size: 17px; margin-top: 4px; }
.tempbig { font-size: 46px; font-weight: 300; line-height: 1.05; margin-top: 6px; letter-spacing: -.02em; }
.cond { color: var(--ink-2); font-size: 16px; margin-top: 4px; }
.widget.server { grid-column: 1 / -1; min-height: 0; }
.srow { display: flex; align-items: center; gap: 12px; margin-top: 12px; }
.srow .slab { width: 64px; color: var(--ink-2); font-size: 14px; flex: none; }
.track {
  flex: 1; height: 8px; border-radius: 999px; overflow: hidden;
  background: var(--track);
  box-shadow: inset 0 1px 2px rgba(0,0,0,.45);
}
.fill {
  height: 100%; width: 0%; border-radius: 999px;
  background: linear-gradient(90deg, var(--fill-a), var(--fill-b));
  box-shadow: 0 0 10px var(--fill-glow);
  transition: width .5s ease;
}
.srow .spct { width: 48px; text-align: right; font-size: 14px; color: var(--ink-2); font-variant-numeric: tabular-nums; flex: none; }

.features { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-top: 14px; }
.feature {
  border-radius: 22px; padding: 20px; display: block; text-decoration: none; color: inherit;
  transform-style: preserve-3d;
  transition: transform .32s cubic-bezier(.22,.61,.36,1), box-shadow .32s ease;
}
.feature .fname { font-size: 20px; font-weight: 600; display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.feature .fdesc { color: var(--ink-2); font-size: 15px; margin-top: 6px; line-height: 1.35; }
.chev { color: var(--ink-3); font-size: 22px; font-weight: 400; flex: none; }

h2.group {
  color: var(--ink-3); font-size: 13px; font-weight: 600;
  letter-spacing: .06em; text-transform: uppercase;
  margin: 30px 4px 8px;
}
.group-card { border-radius: 24px; overflow: hidden; -webkit-backdrop-filter: blur(16px) saturate(170%); backdrop-filter: blur(16px) saturate(170%); }
a.row {
  display: flex; align-items: center; gap: 12px;
  padding: 10px 16px; min-height: 56px; text-decoration: none; color: inherit;
  transition: background-color .15s ease;
}
a.row:hover { background: var(--row-hover); }
a.row:active { background: var(--row-active); }
a.row + a.row { border-top: 1px solid var(--sep); }
.mono {
  width: 46px; height: 46px; border-radius: 13px; flex: none;
  display: grid; place-items: center; font-size: 16px; font-weight: 600; color: var(--mono-ink);
  background: linear-gradient(160deg, var(--mono-a), var(--mono-b));
  border: 1px solid var(--mono-border);
  box-shadow: inset 0 1px 0 var(--mono-rim), inset 0 -1px 0 rgba(0,0,0,.18), 0 4px 10px rgba(0,0,0,.20);
  text-shadow: var(--mono-shadow);
}
.mono.accent {
  background: linear-gradient(160deg, #FF6A4A, #D51C00);
  border-color: rgba(255,150,120,.55);
  color: #fff;
  box-shadow: inset 0 1px 0 rgba(255,255,255,.50), inset 0 -1px 0 rgba(90,0,0,.40), 0 4px 14px rgba(255,36,0,.35);
  text-shadow: 0 1px 2px rgba(0,0,0,.45);
}
.row .txt { min-width: 0; flex: 1; }
.row .tname { font-size: 17px; color: var(--ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.row .tdesc { font-size: 14px; color: var(--ink-2); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; margin-top: 1px; }
.noresults { display: none; color: var(--ink-2); font-size: 16px; text-align: center; padding: 32px 0 8px; }
footer.foot { color: var(--ink-3); font-size: 13px; text-align: center; margin-top: 36px; }

@media (max-width: 760px) {
  .ambient {
    background:
      radial-gradient(130% 85% at 50% 28%, var(--amb-scrim), transparent 74%),
      radial-gradient(500px 400px at -14% -14%, var(--amb-a), transparent 64%),
      radial-gradient(460px 400px at 114% -12%, var(--amb-b), transparent 66%),
      radial-gradient(640px 540px at 40% 114%, var(--amb-d), transparent 66%),
      var(--page);
  }
  .widgets { grid-template-columns: 1fr; }
  .features { grid-template-columns: 1fr; }
  .hwrap { align-items: center; gap: 10px; }
  .hwrap > div:first-child { min-width: 0; overflow: hidden; }
  h1.board { font-size: 20px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .dateline { font-size: 14px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .hright { gap: 8px; }
  .clock { font-size: 16px; }
  .clockwrap { padding: 4px 10px; border-radius: 14px; }
  .widget, .feature, .group-card { border-radius: 22px; }
  .mono { width: 42px; height: 42px; border-radius: 12px; }
}
@media (max-width: 360px) {
  h1.board { font-size: 18px; }
  .clock { font-size: 15px; }
  .dateline { font-size: 13px; }
  .themebtn { width: 32px; height: 32px; }
}
@media (max-width: 420px) {
  .daybig, .tempbig { font-size: 40px; }
  .widget { padding: 18px; min-height: 120px; }
}

@supports not ((backdrop-filter: blur(2px)) or (-webkit-backdrop-filter: blur(2px))) {
  .ambient { display: none; }
  .glass, .searchwrap, .widget, .feature, .group-card, .bookmarks a, header.site, .themebtn {
    background: var(--page);
  }
}
@media (prefers-reduced-transparency: reduce) {
  .ambient { display: none; }
  .glass, .searchwrap, .widget, .feature, .group-card, .bookmarks a, header.site, .themebtn {
    -webkit-backdrop-filter: none; backdrop-filter: none;
    background: var(--page);
  }
}
@media (prefers-reduced-motion: reduce) {
  a.row, .widget, .feature, .bookmarks a, .themebtn { transition: none; }
  .widget:active, .feature:active, .bookmarks a:active, .themebtn:active { transform: none; }
}
"""

JS = """
(function () {
  var TZ = "America/Chicago";
  function tickClock() {
    var now = new Date();
    var t = new Intl.DateTimeFormat("en-US", {
      timeZone: TZ, hour: "2-digit", minute: "2-digit", hour12: true
    }).format(now);
    var d = new Intl.DateTimeFormat("en-US", {
      timeZone: TZ, weekday: "long", month: "long", day: "numeric"
    }).format(now);
    document.getElementById("clock").textContent = t;
    document.getElementById("dateline").textContent = d;
  }
  function dayCount() {
    var parts = new Intl.DateTimeFormat("en-CA", {
      timeZone: TZ, year: "numeric", month: "2-digit", day: "2-digit"
    }).formatToParts(new Date());
    var y, m, dd;
    for (var i = 0; i < parts.length; i++) {
      if (parts[i].type === "year") y = +parts[i].value;
      if (parts[i].type === "month") m = +parts[i].value;
      if (parts[i].type === "day") dd = +parts[i].value;
    }
    var today = Date.UTC(y, m - 1, dd);
    var day0 = Date.UTC(2026, 7, 30); // Aug 30, 2026 = Day 0
    return Math.round((today - day0) / 86400000);
  }
  var root = document.documentElement;
  var themeBtn = document.getElementById("themeToggle");
  var themeMeta = document.getElementById("themeColor");
  function applyTheme(t) {
    var light = t === "light";
    if (light) root.dataset.theme = "light";
    else root.dataset.theme = "dark";
    themeBtn.setAttribute("aria-pressed", light ? "true" : "false");
    themeBtn.setAttribute("aria-label", light ? "Switch to dark appearance" : "Switch to light appearance");
    if (themeMeta) themeMeta.setAttribute("content", light ? "#F2F2F7" : "#060608");
    try { localStorage.setItem("plume-theme", light ? "light" : "dark"); } catch (e) {}
  }
  applyTheme(root.dataset.theme === "light" ? "light" : "dark");
  themeBtn.addEventListener("click", function () {
    applyTheme(root.dataset.theme === "light" ? "dark" : "light");
  });

  // Time-of-day field: the ambient palette follows Chicago time.
  function phaseFor(h) {
    if (h < 5) return "night";
    if (h < 8) return "dawn";
    if (h < 16) return "day";
    if (h < 20) return "dusk";
    if (h < 22) return "evening";
    return "night";
  }
  function applyPhase() {
    var parts = new Intl.DateTimeFormat("en-US", {
      timeZone: TZ, hour: "numeric", hour12: false
    }).formatToParts(new Date());
    var h = 0;
    for (var i = 0; i < parts.length; i++) {
      if (parts[i].type === "hour") h = +parts[i].value % 24;
    }
    root.dataset.time = phaseFor(h);
  }
  applyPhase();
  setInterval(applyPhase, 60000);

  var calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var fine = window.matchMedia("(hover: hover) and (pointer: fine)").matches;

  // Pointer parallax on the ambient field.
  if (!calm && fine) {
    var px = 0, py = 0, queued = false;
    window.addEventListener("pointermove", function (e) {
      px = (e.clientX / window.innerWidth - .5) * -26;
      py = (e.clientY / window.innerHeight - .5) * -18;
      if (!queued) {
        queued = true;
        requestAnimationFrame(function () {
          queued = false;
          root.style.setProperty("--px", px.toFixed(1) + "px");
          root.style.setProperty("--py", py.toFixed(1) + "px");
        });
      }
    }, { passive: true });
  }

  // 3D tilt + moving specular on the hero cards.
  if (!calm && fine) {
    document.querySelectorAll(".widget, .feature").forEach(function (card) {
      card.addEventListener("pointermove", function (e) {
        var r = card.getBoundingClientRect();
        var x = (e.clientX - r.left) / r.width;
        var y = (e.clientY - r.top) / r.height;
        card.style.setProperty("--ry", ((x - .5) * 7).toFixed(2) + "deg");
        card.style.setProperty("--rx", ((y - .5) * -7).toFixed(2) + "deg");
        card.style.setProperty("--mx", (x * 100).toFixed(1) + "%");
        card.style.setProperty("--my", (y * 100).toFixed(1) + "%");
      });
      card.addEventListener("pointerleave", function () {
        card.style.setProperty("--rx", "0deg");
        card.style.setProperty("--ry", "0deg");
      });
    });
  }

  // Header gains depth once the page moves.
  var header = document.querySelector("header.site");
  function onScroll() { header.classList.toggle("is-scrolled", window.scrollY > 8); }
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  document.getElementById("dayN").textContent = dayCount();
  tickClock();
  setInterval(tickClock, 20000);

  // Weather — Chicago via Open-Meteo (no key). Fails quiet.
  var codes = {
    0: "Clear", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Fog", 51: "Drizzle", 53: "Drizzle", 55: "Drizzle",
    56: "Freezing drizzle", 57: "Freezing drizzle",
    61: "Rain", 63: "Rain", 65: "Rain", 66: "Freezing rain", 67: "Freezing rain",
    71: "Snow", 73: "Snow", 75: "Snow", 77: "Snow",
    80: "Rain showers", 81: "Rain showers", 82: "Rain showers",
    85: "Snow showers", 86: "Snow showers",
    95: "Thunderstorm", 96: "Thunderstorm", 99: "Thunderstorm"
  };
  fetch("https://api.open-meteo.com/v1/forecast?latitude=41.8781&longitude=-87.6298&current=temperature_2m,weather_code&temperature_unit=fahrenheit")
    .then(function (r) { return r.json(); })
    .then(function (j) {
      var c = j && j.current;
      if (!c) return;
      document.getElementById("wtemp").textContent = Math.round(c.temperature_2m) + "°F";
      document.getElementById("wcond").textContent = codes[c.weather_code] || "—";
    })
    .catch(function () { /* stay quiet: Chicago + — */ });

  // Server — stats.json next to this page. Hide when absent or stale.
  fetch("stats.json")
    .then(function (r) { if (!r.ok) throw new Error("no stats"); return r.json(); })
    .then(function (s) {
      var nowS = Math.floor(Date.now() / 1000);
      if (!s || typeof s.ts !== "number" || nowS - s.ts > 180) throw new Error("stale");
      var map = [["cpu", s.cpu_pct], ["mem", s.mem_pct], ["disk", s.disk_pct]];
      for (var i = 0; i < map.length; i++) {
        var pct = Math.max(0, Math.min(100, Math.round(map[i][1])));
        document.getElementById("bar-" + map[i][0]).style.width = pct + "%";
        document.getElementById("pct-" + map[i][0]).textContent = pct + "%";
      }
      document.getElementById("serverWidget").style.display = "block";
    })
    .catch(function () {
      document.getElementById("serverWidget").style.display = "none";
    });

  // Search — filter tile rows by name + description.
  var input = document.getElementById("search");
  var sections = document.querySelectorAll("section.group");
  var noRes = document.getElementById("noresults");
  input.addEventListener("input", function () {
    var q = input.value.trim().toLowerCase();
    var anyVisible = false;
    sections.forEach(function (sec) {
      var vis = 0;
      sec.querySelectorAll("a.row").forEach(function (row) {
        var hit = !q || row.getAttribute("data-search").indexOf(q) !== -1;
        row.style.display = hit ? "flex" : "none";
        if (hit) vis++;
      });
      sec.style.display = vis ? "block" : "none";
      if (vis) anyVisible = true;
    });
    noRes.style.display = anyVisible ? "none" : "block";
  });
})();
"""


def build_html(groups, bookmarks):
    esc = html.escape
    by_name = {}
    for _g, rows in groups:
        for r in rows:
            by_name[r["name"]] = r

    features = []
    for name in FEATURE_NAMES:
        r = by_name[name]
        features.append(
            '<a class="feature" href="{href}"><div class="fname">{name}'
            '<span class="chev">›</span></div><div class="fdesc">{desc}</div></a>'.format(
                href=esc(r["href"], quote=True),
                name=esc(r["name"]),
                desc=esc(trim_description(r["desc"])),
            )
        )

    marks = []
    for b in bookmarks:
        marks.append(
            '<a href="{href}"><span class="abbr">{abbr}</span>{name}</a>'.format(
                href=esc(b["href"], quote=True), abbr=esc(b["abbr"]), name=esc(b["name"])
            )
        )

    sections = []
    total = 0
    for gname, rows in groups:
        monos = monograms_for([r["name"] for r in rows])
        accent_cls = " accent" if gname == "Command" else ""
        row_html = []
        for r, mono in zip(rows, monos):
            total += 1
            search_blob = (r["name"] + " " + r["desc"]).lower()
            row_html.append(
                '<a class="row" href="{href}" title="{full}" data-search="{search}">'
                '<span class="mono{accent}">{mono}</span>'
                '<span class="txt"><span class="tname">{name}</span>'
                '<span class="tdesc" style="display:block">{desc}</span></span>'
                '<span class="chev">›</span></a>'.format(
                    href=esc(r["href"], quote=True),
                    full=esc(r["desc"], quote=True),
                    search=esc(search_blob, quote=True),
                    accent=accent_cls,
                    mono=esc(mono),
                    name=esc(r["name"]),
                    desc=esc(trim_description(r["desc"])),
                )
            )
        sections.append(
            '<section class="group"><h2 class="group">{g}</h2>'
            '<div class="group-card">{rows}</div></section>'.format(
                g=esc(gname), rows="".join(row_html)
            )
        )

    page = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#060608" id="themeColor">
<title>Plume Dashboard</title>
<script>
(function () {
  try {
    var t = localStorage.getItem("plume-theme");
    if (t === "light" || t === "dark") document.documentElement.dataset.theme = t;
  } catch (e) {}
})();
</script>
<style>%%CSS%%</style>
</head>
<body>
<div class="ambient" aria-hidden="true"></div>
<header class="site">
  <div class="hwrap">
    <div>
      <h1 class="board">Plume Dashboard</h1>
      <div class="dateline" id="dateline">Chicago</div>
    </div>
    <div class="hright">
      <div class="clockwrap"><div class="clock" id="clock">--:--</div></div>
      <button class="themebtn" id="themeToggle" type="button" aria-label="Switch to light appearance" aria-pressed="false">
        <svg class="i-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.6v2.2M12 19.2v2.2M4.6 4.6l1.6 1.6M17.8 17.8l1.6 1.6M2.6 12h2.2M19.2 12h2.2M4.6 19.4l1.6-1.6M17.8 6.2l1.6-1.6"/></svg>
        <svg class="i-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20.4 14.2A8.4 8.4 0 0 1 9.8 3.6a8.6 8.6 0 1 0 10.6 10.6Z"/></svg>
      </button>
    </div>
  </div>
</header>
<div class="wrap">
  <div class="searchbar"><div class="searchwrap glass">
    <svg class="sicon" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="8.6" cy="8.6" r="5.6"/><path d="M12.8 12.8 17 17"/></svg>
    <input id="search" type="search" placeholder="Search links" autocomplete="off" aria-label="Search links">
  </div></div>
  <nav class="bookmarks">%%BOOKMARKS%%</nav>

  <div class="widgets">
    <a class="widget campaign" href="http://198.23.150.34/campaign/">
      <div class="wlabel">Justice for Justin Hayes</div>
      <div class="daybig">DAY <span id="dayN">–</span></div>
      <div class="wsub">Who is investigating?</div>
    </a>
    <a class="widget" href="http://198.23.150.34/tonight/">
      <div class="wlabel">Chicago</div>
      <div class="tempbig" id="wtemp">—</div>
      <div class="cond" id="wcond">Weather</div>
    </a>
    <div class="widget server" id="serverWidget" style="display:none">
      <div class="wlabel">forge2 Server</div>
      <div class="srow"><span class="slab">CPU</span><span class="track"><span class="fill" id="bar-cpu" style="display:block"></span></span><span class="spct" id="pct-cpu">—</span></div>
      <div class="srow"><span class="slab">Memory</span><span class="track"><span class="fill" id="bar-mem" style="display:block"></span></span><span class="spct" id="pct-mem">—</span></div>
      <div class="srow"><span class="slab">Disk</span><span class="track"><span class="fill" id="bar-disk" style="display:block"></span></span><span class="spct" id="pct-disk">—</span></div>
    </div>
  </div>
  <div class="features">%%FEATURES%%</div>

  <div class="noresults" id="noresults">No results</div>
  %%SECTIONS%%
  <footer class="foot">Plume Dashboard — %%TOTAL%% links</footer>
</div>
<script>%%JS%%</script>
</body>
</html>
"""
    page = (
        page.replace("%%CSS%%", CSS)
        .replace("%%JS%%", JS)
        .replace("%%BOOKMARKS%%", "".join(marks))
        .replace("%%FEATURES%%", "".join(features))
        .replace("%%SECTIONS%%", "".join(sections))
        .replace("%%TOTAL%%", str(total))
    )
    return page, total


def main():
    base = "/tmp/dash-live/forge2-dashboard/dashboard"
    services = sys.argv[1] if len(sys.argv) > 1 else base + "/services.yaml"
    bookmarks_p = sys.argv[2] if len(sys.argv) > 2 else base + "/bookmarks.yaml"
    out = (
        sys.argv[3]
        if len(sys.argv) > 3
        else "/home/hatch/workspace/builds/custom-dashboard/out/index.html"
    )
    groups = load_tiles(services)
    bookmarks = load_bookmarks(bookmarks_p)
    page, total = build_html(groups, bookmarks)
    with open(out, "w") as f:
        f.write(page)
    print(f"wrote {out}: {total} tiles, {len(groups)} groups, {len(bookmarks)} bookmarks")


if __name__ == "__main__":
    main()
