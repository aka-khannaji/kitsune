// tools/theme-shots.mjs - before/after proof at phone and desktop widths.
// node tools/theme-shots.mjs <outDir> <theme> <width>
import puppeteer from "puppeteer-core";
import fs from "node:fs";

const [out, theme = "leaf", width = "390"] = process.argv.slice(2);
const BASE = "http://127.0.0.1:5173";
fs.mkdirSync(out, { recursive: true });
const w = Number(width);
const mobile = w < 900;

const PAGES = mobile
  ? [["home", "/", 0], ["home-rows", "/", 620], ["title", "/title/jujutsu-kaisen", 0], ["title-watch", "/title/jujutsu-kaisen", 1500], ["search", "/search?free=1", 0]]
  : [["home", "/", 0], ["home-rows", "/", 620], ["title", "/title/jujutsu-kaisen", 0], ["search", "/search?free=1", 0]];

const browser = await puppeteer.launch({
  executablePath: "/usr/bin/google-chrome",
  headless: "new",
  args: ["--no-sandbox", "--disable-dev-shm-usage"],
});
try {
  const page = await browser.newPage();
  await page.setViewport({ width: w, height: mobile ? 844 : 900, deviceScaleFactor: mobile ? 2 : 1, isMobile: mobile, hasTouch: mobile });
  for (const [name, path, scroll] of PAGES) {
    const url = `${BASE}${path}${path.includes("?") ? "&" : "?"}theme=${theme}`;
    await page.goto(url, { waitUntil: "networkidle2" });
    await new Promise((r) => setTimeout(r, 1500));
    if (scroll) {
      await page.evaluate((y) => window.scrollTo(0, y), scroll);
      await new Promise((r) => setTimeout(r, 500));
    }
    await page.screenshot({ path: `${out}/${theme}-${w}-${name}.png` });
  }
  // report the widest element so overflow is measurable, not guessed
  const overflow = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
  console.log(theme, w, "overflow:", overflow);
} finally {
  await browser.close();
}
