// hero-fit.mjs - does the hero keep one height on every slide?
//
// The bug this exists for: the hero was min-height only, so a two-line title
// made the hero taller than a one-line title and everything below it - the Ask
// band, the airing block, the dots - moved when the slider advanced.
//
// It drives the real page in Chrome, clicks every slide dot, and measures
// where the content below the hero starts. One number per slide, all of them
// equal, is the only pass. It also checks that nothing overflows the viewport
// sideways and that the actions are not clipped by the hero.
//
// Run it against any URL:
//   node scripts/hero-fit.mjs https://kitsuneai.onrender.com [outDir]
//
// 24 viewport sizes: 8 widths x 3 heights, phone through desktop.
import fs from "node:fs";
import path from "node:path";

import puppeteer from "puppeteer-core";

const BASE = process.argv[2] || "https://kitsuneai.onrender.com";
const OUT = process.argv[3] || "";
// Optional: a CSS file to inject before measuring. It is how a candidate fix is
// tried against the real page without deploying it first.
const CANDIDATE_CSS = process.argv[4] || "";
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

const WIDTHS = [320, 360, 390, 402, 430, 768, 1024, 1440];
const HEIGHTS = [568, 844, 900];
const SIZES = [];
const SHOTS_ONLY = process.env.SHOTS_ONLY === "1";
for (const width of WIDTHS) {
  for (const height of HEIGHTS) {
    if (width >= 1024 && height === 568) continue; // a 1024x568 phone does not exist
    if (!SHOTS_ONLY || height === 844 && (width === 390 || width === 1440)) SIZES.push({ width, height });
  }
}

const browser = await puppeteer.launch({
  executablePath: "/usr/bin/google-chrome",
  headless: "new",
  args: ["--no-sandbox", "--disable-dev-shm-usage"],
});

const rows = [];
let failures = 0;

try {
  for (const size of SIZES) {
    const page = await browser.newPage();
    await page.setViewport({
      width: size.width,
      height: size.height,
      deviceScaleFactor: 1,
      isMobile: size.width < 768,
      hasTouch: size.width < 768,
    });
    await page.goto(`${BASE}/`, { waitUntil: "networkidle2", timeout: 90000 });
    await page.waitForSelector(".hero__title", { timeout: 30000 });
    if (CANDIDATE_CSS) {
      await page.addStyleTag({ path: CANDIDATE_CSS });
      await sleep(400);
    }
    await sleep(600);

    const slides = await page.$$eval(".hero__dots .dot", (dots) => dots.length);
    const perSlide = [];

    for (let index = 0; index < Math.max(1, slides); index += 1) {
      if (slides > 1) {
        await page.click(`.hero__dots .dot:nth-child(${index + 1})`);
        await sleep(250);
      }
      const measured = await page.evaluate(() => {
        const hero = document.querySelector(".hero");
        const ask = document.querySelector(".ask-band");
        const actions = document.querySelector(".hero__actions");
        const dots = document.querySelector(".hero__dots");
        const title = document.querySelector(".hero__title");
        const heroBox = hero.getBoundingClientRect();
        return {
          title: title?.textContent?.trim() || "",
          titleLines: Math.round(title.getBoundingClientRect().height / parseFloat(getComputedStyle(title).lineHeight || "1")),
          heroHeight: Math.round(heroBox.height),
          heroTop: Math.round(heroBox.top + window.scrollY),
          belowHeroTop: ask ? Math.round(ask.getBoundingClientRect().top + window.scrollY) : null,
          actionsBottom: actions ? Math.round(actions.getBoundingClientRect().bottom + window.scrollY) : null,
          dotsTop: dots ? Math.round(dots.getBoundingClientRect().top + window.scrollY) : null,
          contentHeight: Math.round(document.querySelector(".hero__content").getBoundingClientRect().height),
          dotsCollide: (() => {
            if (!dots || !actions) return false;
            const a = actions.getBoundingClientRect();
            const d = dots.getBoundingClientRect();
            return a.left < d.right && d.left < a.right && a.top < d.bottom && d.top < a.bottom;
          })(),
          overflow: document.documentElement.scrollWidth > window.innerWidth,
        };
      });
      perSlide.push(measured);
    }

    const below = [...new Set(perSlide.map((slide) => slide.belowHeroTop))];
    const heroHeights = [...new Set(perSlide.map((slide) => slide.heroHeight))];
    const clipped = perSlide.some((slide) => slide.actionsBottom > slide.heroTop + slide.heroHeight);
    const overlapsDots = perSlide.some((slide) => slide.dotsCollide);
    const overflow = perSlide.some((slide) => slide.overflow);
    const ok = below.length === 1 && !clipped && !overlapsDots && !overflow;
    if (!ok) failures += 1;

    rows.push({
      size: `${size.width}x${size.height}`,
      slides: perSlide.length,
      heroHeights: heroHeights.join("/"),
      maxContent: Math.max(...perSlide.map((slide) => slide.contentHeight)),
      belowHero: below.join("/"),
      titles: perSlide.map((slide) => `${slide.title.slice(0, 18)}(${slide.titleLines}L)`).join(" "),
      clipped,
      overlapsDots,
      overflow,
      ok,
    });

    // Two made-up titles at the sizes that matter: a three-word one and one
    // long enough to want four lines. The hero must not move for either.
    if (size.width === 390 || size.width === 1440) {
      const probe = async (text) => {
        await page.evaluate((value) => {
          const title = document.querySelector(".hero__title");
          title.dataset.original = title.dataset.original || title.textContent;
          title.textContent = value;
        }, text);
        await sleep(200);
        return page.evaluate(() => {
          const hero = document.querySelector(".hero").getBoundingClientRect();
          const ask = document.querySelector(".ask-band").getBoundingClientRect();
          const title = document.querySelector(".hero__title");
          const style = getComputedStyle(title);
          return {
            heroHeight: Math.round(hero.height),
            belowHero: Math.round(ask.top + window.scrollY),
            titleLines: Math.round(title.getBoundingClientRect().height / parseFloat(style.lineHeight || "1")),
          };
        });
      };
      const short = await probe("Death Note");
      const long = await probe(
        "That Time I Got Reincarnated as a Slime Season Three Part Two: The Longest Anime Title In This Catalogue"
      );
      await page.evaluate(() => {
        const title = document.querySelector(".hero__title");
        if (title.dataset.original) title.textContent = title.dataset.original;
      });
      const baseline = perSlide[0].heroHeight;
      const moved = short.belowHero !== long.belowHero || short.heroHeight !== long.heroHeight;
      const clamped = long.titleLines <= 2;
      if (moved || !clamped || short.heroHeight !== baseline) failures += 1;
      console.log(
        `probe ${size.width}px: short ${short.heroHeight}px/${short.belowHero}, long ${long.heroHeight}px/${long.belowHero} ` +
          `(${long.titleLines} lines) ${moved || !clamped ? "FAIL" : "ok"}`
      );
    }

    // Before/after shots: the region just below the hero, on the first two
    // slides, at the sizes the bug was reported at.
    if (OUT && (size.width === 390 || size.width === 1440) && size.height === 844) {
      fs.mkdirSync(OUT, { recursive: true });
      // Clip is in page coordinates, so the same rectangle is cut from every
      // slide: if a slide pushes the page down, the band visibly moves in the
      // picture instead of being normalised away by the scroll position.
      const anchor = Math.max(0, perSlide[0].belowHeroTop);
      for (let index = 0; index < Math.min(2, perSlide.length); index += 1) {
        await page.click(`.hero__dots .dot:nth-child(${index + 1})`);
        await sleep(350);
        const file = path.join(OUT, `below-hero-${size.width}-slide${index + 1}.png`);
        await page.screenshot({
          path: file,
          captureBeyondViewport: true,
          clip: { x: 0, y: anchor, width: size.width, height: 320 },
        });
      }
    }

    await page.close();
  }
} finally {
  await browser.close();
}

console.log("size        slides  hero height  content  below-hero starts at  titles");
for (const row of rows) {
  console.log(
    `${row.size.padEnd(11)} ${String(row.slides).padEnd(6)} ${row.heroHeights.padEnd(12)} ${String(row.maxContent).padEnd(8)} ${row.belowHero.padEnd(21)} ${row.titles}`
  );
  if (!row.ok) {
    console.log(
      `   FAIL ${row.size}: clipped=${row.clipped} overlapsDots=${row.overlapsDots} overflow=${row.overflow}`
    );
  }
}
console.log(
  failures === 0
    ? `\n${rows.length} sizes: the hero holds one height on every slide, nothing clipped, nothing overflowing.`
    : `\n${failures} of ${rows.length} sizes move or clip.`
);
process.exit(failures === 0 ? 0 : 1);
