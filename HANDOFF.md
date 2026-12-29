# Handoff — JtgFlix shell rebuild

Written 29 Dec 2026. Branch `ui/jtgflix-shell`, based on main at `208e74c`.

## Where the branch stands

- `7ee9014` — the shell: a `shell.css` layer loaded after `app.css` that re-skins the header, nav pill,
  hero, rows, cards, bottom bar and top-10 numerals; cards switched from portrait posters to the
  catalogue's own 16:9 banner stills with name, year and score printed on the picture.
- `061993b` — the phone header fix: on a phone the header is the fox mark plus two round buttons
  (search, menu); Install / region / sign-in moved into a sheet behind the menu button. The hero's two
  actions stay on one line down to 360, and the title page's three pills wrap instead of clipping.

Local only until this handoff: **not merged to main, not deployed.** Nothing has been pushed to the
live Kitsune URL.

Verified by screenshot at 360 and 390 on home, browse, airing, my list, search, title and ask, plus
1440 on home and browse. Brand, wordmark and artwork are Kitsune's own; the reference's logo, wordmark
and provider tiles are deliberately not used.

## What the audit found

A full audit of https://jtgflix.xyz/ was run on 29 Dec 2026 against the live site in a real browser at
1440x900 and 390x844. It read 18 routes and kept 34 screenshots. The audit document (checklist, per-gap
screenshots, and the list of what could not be verified) was delivered separately to Satyam as a
private page; it is not in this repo.

The reference has 18 routes. Six have no Kitsune equivalent at all:

- `/movie`, `/tv`, `/anime` — three separate rail landings, not one browse page
- `/history` — watch history
- `/collections` and `/collection/:id`
- `/movie/:id?play=1` — an in-site player page

## What Phase 2 should build first

In this order, because 1 to 3 are one shell change and they touch every screen:

1. **Three rail landings.** Movies, Shows and Anime each get their own hero, a provider tile row, a
   Top 10 row and then 15 to 22 themed rails ("In theaters rn", "Certified classics", "In the mood for
   chaos", "Brain off, space on", "Lock in, it's war"). Kitsune today has one `/browse` with a filter
   drawer.
2. **Top 10 row.** Giant rank numeral behind each card — 54px on a phone, 124px on desktop.
3. **Continue Watching and history.** Write a history entry on every play, add a `/history` page, and
   derive a "Because you watched X" rail from it.
4. **Collections.** A `/collections` landing and a `/collection/:id` page with an ordered grid.
5. **Settings modal.** Seven tabs: Appearance (15 languages, theme, episode layout, detail layout,
   toggles), Devices, Playback, Servers, Subtitles, Legal, Febbox.
6. **Title page depth.** Facts panel, IMDb / critics / audience badges, creator line, collection
   banner, season selector, mark-watched.
7. **Search landing.** Suggestion chips, a Trending Today grid, the query as a removable chip.
8. **Export and import JSON** for My List and History.
9. **Mood rails instead of genre rails.**

Kitsune already leads on: Ask (the reference has no AI), comments, accounts, a fuller weekly airing
schedule, and the offline / retry copy.

## What must not be copied

These are product decisions for Satyam, not build steps. Nothing here has been built.

- **The player and its twelve-server strip.** Their video comes from third-party embeds (VidLink,
  Vidup, VidFast and nine more) and the site hosts nothing itself. Linking to unlicensed streams is a
  copyright exposure, and those embeds break without notice.
- **The Febbox tab.** It asks for a pasted cookie to unlock extra streams, which hands a third-party
  session to another service.
- **TMDB title-logo artwork on cards.** We have no such art and no licence for it; cards keep the title
  as text.
- Their logo, wordmark and provider tiles — never ship another company's brand assets.

## Repo rules that still apply

- Every commit authored and committed as `Satyam Khanna <76136314+aka-khannaji@users.noreply.github.com>`.
- Do not push to production or deploy without Satyam's word.
- No cron, pinger or keep-alive on Kitsune, and no change to the Render plan.
- Do not touch Ask's provider chain for perf work, and Google login stays on hold.
- Build passing proves nothing on this repo: render the page at 320, 360, 390 and 1440 and look at it.
