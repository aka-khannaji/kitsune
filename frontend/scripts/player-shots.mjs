// scripts/player-shots.mjs - the player page at phone and desktop widths, in
// both states: the poster before the tap, and the trailer after it.
import puppeteer from "puppeteer-core";
import fs from "node:fs";

const BASE = process.argv[2] || "http://127.0.0.1:8000";
const OUT = process.argv[3] || "/downloads/phase2";
fs.mkdirSync(OUT, { recursive: true });

// deviceScaleFactor stays 1 on purpose. In headless Chrome a cross-origin
// iframe under a scaled mobile emulation gets a layout viewport divided by the
// scale factor, so a 2x capture showed YouTube's player at half size. At 1x the
// iframe lays out at the same CSS size a real phone gives it.
const VIEWPORTS = [
  { name: "320", width: 320, height: 700, dsf: 1, mobile: true },
  { name: "390", width: 390, height: 844, dsf: 1, mobile: true },
  { name: "1440", width: 1440, height: 900, dsf: 1, mobile: false },
];

const browser = await puppeteer.launch({
  executablePath: "/usr/bin/google-chrome",
  headless: "new",
  args: ["--no-sandbox", "--disable-dev-shm-usage", "--autoplay-policy=no-user-gesture-required"],
});

try {
  for (const vp of VIEWPORTS) {
    const page = await browser.newPage();
    await page.setViewport({ width: vp.width, height: vp.height, deviceScaleFactor: vp.dsf, isMobile: vp.mobile, hasTouch: vp.mobile });
    await page.goto(`${BASE}/watch/attack-on-titan`, { waitUntil: "networkidle2" });
    await page.waitForSelector(".player-page__play", { timeout: 10000 });
    await new Promise((r) => setTimeout(r, 400));
    await page.screenshot({ path: `${OUT}/player-${vp.name}.png` });
    await page.click(".player-page__play");
    await new Promise((r) => setTimeout(r, 3500));
    const box = await page.evaluate(() => {
      const frame = document.querySelector(".player-page__frame");
      const stage = document.querySelector(".player-page__stage");
      const chrome = document.querySelector(".player-page__chrome");
      const note = document.querySelector(".player-page__note");
      const rect = (el) => (el ? el.getBoundingClientRect().toJSON() : null);
      return { frame: rect(frame), stage: rect(stage), chrome: rect(chrome), note: rect(note) };
    });
    console.log(vp.name, JSON.stringify(box));
    await page.screenshot({ path: `${OUT}/player-play-${vp.name}.png` });
    await page.close();
  }
} finally {
  await browser.close();
}
