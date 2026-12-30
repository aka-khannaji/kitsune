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

## Phase 2, slice 1 — built 29 Dec 2026

Branch `ui/jtgflix-shell`, on top of `a30d760`. Commits: see `git log` (the three
rail landings, the Top 10 numeral, and watch history).

What landed:

- **Three rail landings** at `/movie`, `/tv`, `/anime` (`frontend/src/pages/RailPage.jsx`).
  Each is the same component with a different shelf list behind it: its own hero, a
  provider row of official streaming services, the Top 10, then themed rails. The
  shelves are declared as data in `backend/app/rails.py` (label, one-line reason, a
  test over a Title) and served by `GET /api/catalog/rail/{kind}`.
- **Top 10** — rank numeral behind each card, 54px on a phone and 124px on desktop,
  and the heading says "Top 6" when the catalogue only holds six.
- **Watch history** — a history row is written when a title page opens and when the
  trailer starts (`POST /api/community/history/{id}`), listed on `/history` grouped by
  day with the progress bar and a remove control, and turned into a "Because you
  watched X" rail. The home page's Continue watching rail reads the same table.
- **Navigation** now leads with the landings: Home, Movies, Shows, Anime, Airing,
  Ask, My list in the header pill; Home, Movies, Shows, Anime, Search on the phone
  bar; Browse (with filters), Airing, Ask, My list, Watch history in the menu sheet.
- **Provider tiles** link to `/browse?provider=<key>`, which is the browse page with
  one more filter on it.

Two things found and fixed on the way:

- the home page kept the signed-out inline payload for a signed-in visitor, so
  Continue watching and My list never appeared on a first load (`useHome` now
  refetches once the member is known);
- the header was transparent at every scroll position, so shelves read through the
  wordmark (it now turns solid once the page scrolls).

Known limit, not a bug: the catalogue holds **6 films**, so the Movies landing has a
Top 6 and one shelf rather than fifteen. The page says so instead of padding itself
with titles that are not films. Filling it is a data job (`tools/fetch_seed.py`),
not a UI one.

Screenshots at 320, 360, 390 and 1440 were taken from the built bundle with
`frontend/scripts/phase2-shots.mjs` (it signs in as a demo member first).

Next in the audit's order: collections, the player page shell, the settings modal,
title-page depth, the search landing.

## Phase 2, slice 2 — collections (built 29 Dec 2026)

- `/collections` — "Watch in order": every franchise the catalogue holds two or
  more titles of, as cards with the count, the year range and what is inside.
- `/collection/:key` — one franchise in release order, numbered grid so the order
  is the layout. The page says the order is release order, because that is what
  the data supports and it is not always the ideal viewing order.

A collection is **derived**, not stored (`backend/app/collections.py`): a
franchise keeps its name and adds a marker — a season, a part, a colon and a
subtitle, "The Movie", "Fan Letter" — so `Naruto: Shippuden` belongs to Naruto and
`Chainsaw Man – The Movie: Reze Arc` belongs to Chainsaw Man. Two rules keep it
honest: a collection needs at least two titles (a one-title "collection" is
padding), and the order is release order (year, season, part) with an unknown
year last. The catalogue gives **11 collections**: Gintama (5), Attack on Titan
(5), Black Clover (3), Bleach (3), and six two-title franchises.

`backend/tests/check_collections.py` pins the naming rules and the ordering.

Next in the audit's order: the player page shell, the settings modal, title-page
depth, the search landing.

## Phase 2, slice 3 — the player page (built 29 Dec 2026)

`/watch/:slug` is a full-bleed player that plays the title's **trailer**, and says
so in three places: the chrome is labelled "Trailer", the action is "Play trailer"
(never "Play"), and a line under it says Kitsune hosts no video and where the show
actually lives. Nothing autoplays: the poster comes first and the trailer starts on
a tap. A title with no trailer gets an honest empty state, not an empty box.

There is **no server strip and no third-party embed** beyond the official YouTube
trailer the title page already had. The twelve embeds and the Febbox tab from the
reference are still decisions for Satyam, and nothing here touches them.

Two things that were needed to make it work, worth knowing:

- the route is rendered into `document.body` through a portal. The route container
  animates a `transform`, and a transformed ancestor becomes the containing block
  for `position: fixed`, which pinned the player to a zero-height box;
- it reads a title through GraphQL, so it is wrapped in `PlayerPageRoute` (Apollo
  provider) and loaded lazily, exactly like the title page. Otherwise Apollo comes
  back into the first download.

The old `TrailerModal` is gone: one trailer surface, and it is a page that can be
linked to. The title page's "Watch trailer" button opens it.

Next in the audit's order: the settings modal, title-page depth, the search landing.

## Phase 2, slice 4 — settings (built 29 Dec 2026)

A settings modal with six tabs, opened from the gear in the header or the phone
menu sheet. The rule it follows: every control does something, and every panel
that cannot do anything says why.

- **Appearance** — reduce motion (turns off the route cross-fade, the card tilt and
  the hero drift), and rail card size (comfortable / compact). It also states that
  Kitsune has one theme, so there is no light-theme switch.
- **Playback** — start the trailer on arrival. Off by default; the player page
  reads it. Says plainly that playback here means the trailer.
- **Streaming** — why there is no server list: nothing is streamed from here, every
  link goes to the provider's own page.
- **Subtitles** — none, because there is no player to apply them to.
- **Devices** — no TV app and no device list; the one action is installing the PWA.
- **Legal** — AniList, JustWatch, YouTube, and that Kitsune is not affiliated.

No **Servers** tab and no **Febbox** tab: those are the third-party streams and the
pasted session cookie, and both remain Satyam's decision. No language switcher
either, because there is nothing behind it.

Preferences live in `frontend/src/settings/prefs.js` (localStorage, applied as a
class and a data attribute on `<html>`), so the CSS can read them without every
component subscribing.

Next: title-page depth, then the search landing.


### Player layout correction (29 Dec, evening)

The playing state looked broken in the screenshots taken at deviceScaleFactor 2:
the embed sat small in a corner. It was the capture, not the page - in headless
Chrome a cross-origin iframe under a scaled mobile emulation gets a layout
viewport divided by the scale factor (390 -> 195), so YouTube laid itself out at
half size. Measured at 1x, the iframe is 390x700 and YouTube's video element is
390 wide inside it.

What did change, and stays: the chrome and the note now have their own grid rows
instead of being overlaid on the stage, so nothing of ours sits over the embed's
own title or controls, and the iframe carries real width/height attributes.
`frontend/scripts/player-shots.mjs` captures at 1x for that reason.

## Pixel pass, first measurements (29 Dec, evening)

The reference was measured in a real browser at 390 and 1440 rather than eyeballed.
Numbers taken from jtgflix.xyz (computed styles, not screenshots):

| thing | reference 390 | reference 1440 | Kitsune now 390 | Kitsune now 1440 |
|---|---|---|---|---|
| header height | 64 | 104 | 64 | 104 |
| row heading | 15.2px, padding 0 16 0 52 | 20px, padding 0 48 0 72 | same | same |
| card width | 148 (83 tall, 16:9) | 280 (158 tall) | 148 | 280 |
| card radius | 12 | 12 | 12 | 12 |
| hero height | 439 | 765 | 480 | 765 |
| page background | rgb(11,14,20) | same | same | same |

Changed to match: header height on a phone, the 52/72px row indent, the 15.2px
heading, the 148px phone card (three across, not two), the hero height, the rank
numeral (solid white, not an outline) and the hero's second action (a round
icon button rather than a text pill).

Still different, on purpose or still to do:

- the reference's hero shows a title **logo image**; we keep the title as text, because
  we have no licensed logo artwork (recorded in this file from the start);
- the reference's provider row is a strip of service **logos**; ours is names in
  text, by decision;
- the hero's "+" (add to list) round button is not wired yet - the next step;
- collections sit mid-page on their home page as a card row; ours is a separate page.

## Title page: what the reference has, measured (29 Dec, late)

Measured in a browser on their title page at 1600 wide (a movie, scroll height 1774):

| block | their spec |
|---|---|
| hero actions | white Play pill, then two 44px round buttons |
| under the buttons | a small link: "Watch in 1080p HD" and a "Back" affordance |
| "Cast" | H2 24px/600, avatars 96x96 round, 24px apart, row starts at the 72px gutter |
| "More in <franchise> Collection" | H2 20px/600, the usual 16:9 card row |
| "Similar titles" | H2 20px/600, 280x158 cards, 8px apart, gutter 72 |

Ours today (frontend/src/pages/TitlePage.jsx, 274 lines): hero with poster, title,
romaji line, genres, score, a synopsis column and a side panel with the member
rating. No cast, no collection row, no similar row. That is the whole of the
"title page depth" gap.

What each missing block needs:

- **Collection row** - buildable now. app/collections.py derives franchises from
  the titles we hold, so a title that belongs to one can say so and link to it.
- **Similar titles** - buildable now from the genres we already store (the same
  signal "Because you watched" uses on home).
- **Cast** - not buildable from our data: the catalogue holds no credits. This
  needs a cast source (TMDB credits or AniList characters) and a decision about
  importing it, the same way the AniList catalogue depth needs one.

## Episode list: what it says, and the optional upgrade (30 Dec)

The title page now lists episodes. The catalogue holds an episode **count** per
title and nothing per episode, so the rows are numbered - "Episode 1", "Episode
2" - and the list says so under itself. No titles, no air dates, nothing
invented. A long show opens with the first 24 rows and one button shows the rest.

**Optional upgrade, not a blocker:** a per-episode import (TMDB has episode
titles, air dates and stills for many shows; AniList gives counts, not episode
lists). That would let each row carry a real title and date. It is a catalogue
data change, so it waits for a decision, the same as the deeper character import.
