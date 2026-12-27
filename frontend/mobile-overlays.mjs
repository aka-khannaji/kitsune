// tools/mobile-overlays.mjs - the screens the first pass did not re-shoot.
import puppeteer from "puppeteer-core";
import fs from "node:fs";

const OUT = "/downloads/live";
const BASE = "https://kitsune-l6v8.onrender.com";
fs.mkdirSync(OUT, { recursive: true });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const browser = await puppeteer.launch({
  executablePath: "/usr/bin/google-chrome",
  headless: "new",
  args: ["--no-sandbox", "--disable-dev-shm-usage"],
});
try {
  const page = await browser.newPage();
  await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true });

  await page.goto(`${BASE}/title/jujutsu-kaisen`, { waitUntil: "networkidle2", timeout: 60000 });
  await sleep(2000);
  const trailerBtn = await page.$(".hero__actions .btn--primary");
  if (trailerBtn) {
    await trailerBtn.click();
    await sleep(2500);
    await page.screenshot({ path: `${OUT}/mobile-trailer.png` });
    await page.keyboard.press("Escape");
    await sleep(600);
  } else {
    console.log("no trailer button found");
  }

  await page.click(".nav__right .btn");
  await sleep(1200);
  await page.screenshot({ path: `${OUT}/mobile-auth.png` });
  await page.keyboard.press("Escape");

  await page.goto(`${BASE}/my-list`, { waitUntil: "networkidle2", timeout: 60000 });
  await sleep(1500);
  await page.screenshot({ path: `${OUT}/mobile-mylist.png` });

  const overflow = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
  console.log("overflow:", overflow);
} finally {
  await browser.close();
}
