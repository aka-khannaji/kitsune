// scripts/phase2-shots.mjs - Phase 2 screenshots at phone and desktop widths.
//
//   node scripts/phase2-shots.mjs [baseUrl] [outDir]
//
// Signs in as a demo member first, so the signed-in rows (Continue watching,
// Because you watched, /history) are on the page instead of their empty states.
import puppeteer from "puppeteer-core";
import fs from "node:fs";

const BASE = process.argv[2] || "http://127.0.0.1:8000";
const OUT = process.argv[3] || "/downloads/phase2";
fs.mkdirSync(OUT, { recursive: true });

const PAGES = [
  ["movie-hero", "/movie", 0],
  ["movie-shelves", "/movie", 640],
  ["tv-hero", "/tv", 0],
  ["tv-top10", "/tv", 700],
  ["tv-rails", "/tv", 1500],
  ["anime-rails", "/anime", 1200],
  ["history", "/history", 0],
  ["history-more", "/history", 620],
  ["home-continue", "/", 760],
  ["browse-provider", "/browse?provider=crunchyroll", 0],
  ["collections", "/collections", 0],
  ["collections-more", "/collections", 520],
  ["collection", "/collection/attack-on-titan", 0],
  ["collection-more", "/collection/attack-on-titan", 520],
  ["player", "/watch/attack-on-titan", 0],
  ["player-play", "/watch/attack-on-titan", "play"],
  ["player-note", "/watch/your-name", 0],
  ["settings", "/", "settings"],
];

const VIEWPORTS = [
  { name: "320", width: 320, height: 700, dsf: 2, mobile: true },
  { name: "360", width: 360, height: 780, dsf: 2, mobile: true },
  { name: "390", width: 390, height: 844, dsf: 2, mobile: true },
  { name: "1440", width: 1440, height: 900, dsf: 1, mobile: false },
];

const login = await fetch(`${BASE}/api/auth/login`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ email: "aarav@kitsune.dev", password: "kitsune123" }),
}).then((response) => response.json());

if (!login.token) {
  console.error("could not sign in:", login);
  process.exit(1);
}

// Optional third argument: a comma-separated list of widths to shoot, so a long
// run can be split across calls.
const only = (process.argv[4] || "").split(",").filter(Boolean);
const viewports = only.length ? VIEWPORTS.filter((vp) => only.includes(vp.name)) : VIEWPORTS;

const browser = await puppeteer.launch({
  executablePath: "/usr/bin/google-chrome",
  headless: "new",
  args: ["--no-sandbox", "--disable-dev-shm-usage"],
});

try {
  for (const vp of viewports) {
    const page = await browser.newPage();
    await page.setViewport({
      width: vp.width,
      height: vp.height,
      deviceScaleFactor: vp.dsf,
      isMobile: vp.mobile,
      hasTouch: vp.mobile,
    });
    await page.evaluateOnNewDocument((token) => {
      window.localStorage.setItem("kitsune.token", token);
    }, login.token);

    for (const [name, path, scroll] of PAGES) {
      await page.goto(`${BASE}${path}`, { waitUntil: "networkidle2" });
      await page.evaluate(() => document.fonts && document.fonts.ready);
      if (scroll === "settings") {
        // Open the settings modal the way a person would at this width.
        if (vp.width > 720) {
          await page.click('.nav__right button[aria-label="Settings"]');
        } else {
          await page.click('button[aria-label="Open menu"]');
          await page.waitForSelector(".nav__sheet");
          await page.evaluate(() => {
            const item = [...document.querySelectorAll(".nav__sheet button")].find(
              (node) => node.textContent.trim() === "Settings",
            );
            if (item) item.click();
          });
        }
        await page.waitForSelector(".settings");
        await new Promise((resolve) => setTimeout(resolve, 400));
      } else if (scroll === "play") {
        // Press play, so the shot is the player after the tap rather than the
        // poster in front of it.
        await page.waitForSelector(".player-page__play", { timeout: 10000 });
        await page.click(".player-page__play");
        await new Promise((resolve) => setTimeout(resolve, 1800));
      } else if (scroll) {
        await page.evaluate((y) => window.scrollTo(0, y), scroll);
        await new Promise((resolve) => setTimeout(resolve, 450));
      } else {
        await new Promise((resolve) => setTimeout(resolve, 250));
      }
      const file = `${OUT}/${name}-${vp.name}.png`;
      await page.screenshot({ path: file });
      console.log("shot", file);
    }
    await page.close();
  }
} finally {
  await browser.close();
}
