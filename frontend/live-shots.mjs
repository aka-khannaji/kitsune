// tools/live-shots.mjs - proof screenshots from the deployed URL.
import puppeteer from "puppeteer-core";
import fs from "node:fs";

const OUT = "/downloads/live";
const BASE = "https://kitsune-l6v8.onrender.com";
fs.mkdirSync(OUT, { recursive: true });

const browser = await puppeteer.launch({
  executablePath: "/usr/bin/google-chrome",
  headless: "new",
  args: ["--no-sandbox", "--disable-dev-shm-usage"],
});
try {
  const page = await browser.newPage();
  await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  for (const [name, path, scroll] of [
    ["home", "/", 0],
    ["free-row", "/", 620],
    ["title-watch", "/title/jujutsu-kaisen", 1400],
    ["search-free", "/search?free=1", 0],
  ]) {
    await page.goto(BASE + path, { waitUntil: "networkidle2", timeout: 60000 });
    await new Promise((r) => setTimeout(r, 2500));
    if (scroll) {
      await page.evaluate((y) => window.scrollTo(0, y), scroll);
      await new Promise((r) => setTimeout(r, 800));
    }
    await page.screenshot({ path: `${OUT}/${name}.png` });
  }
  const m = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
  console.log("live overflow check:", m);
} finally {
  await browser.close();
}
