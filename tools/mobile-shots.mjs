// tools/mobile-shots.mjs - screenshots at phone and desktop widths.
// node tools/mobile-shots.mjs <outDir> [baseUrl]
import puppeteer from "puppeteer-core";
import fs from "node:fs";

const OUT = process.argv[2] || "/downloads/shots";
const BASE = process.argv[3] || "http://127.0.0.1:5173";
fs.mkdirSync(OUT, { recursive: true });

const PAGES = [
  ["home", "/", 0],
  ["home-rows", "/", 620],
  ["title", "/title/jujutsu-kaisen", 0],
  ["title-body", "/title/jujutsu-kaisen", 700],
  ["title-watch", "/title/jujutsu-kaisen", 1500],
  ["search", "/search?q=vinland", 0],
  ["my-list", "/my-list", 0],
];

const VIEWPORTS = [
  { name: "390", width: 390, height: 844, dsf: 2, mobile: true },
  { name: "768", width: 768, height: 1024, dsf: 2, mobile: true },
  { name: "1440", width: 1440, height: 900, dsf: 1, mobile: false },
];

const browser = await puppeteer.launch({
  executablePath: "/usr/bin/google-chrome",
  headless: "new",
  args: ["--no-sandbox", "--disable-dev-shm-usage"],
});

try {
  for (const vp of VIEWPORTS) {
    const page = await browser.newPage();
    await page.setViewport({
      width: vp.width,
      height: vp.height,
      deviceScaleFactor: vp.dsf,
      isMobile: vp.mobile,
      hasTouch: vp.mobile,
    });
    await page.evaluateOnNewDocument(() => {
      window.localStorage.setItem("kitsune.token", "");
    });
    for (const [name, path, scroll] of PAGES) {
      await page.goto(BASE + path, { waitUntil: "networkidle2" });
      await new Promise((r) => setTimeout(r, 1400));
      if (scroll) {
        await page.evaluate((y) => window.scrollTo(0, y), scroll);
        await new Promise((r) => setTimeout(r, 500));
      }
      await page.screenshot({ path: `${OUT}/${vp.name}-${name}.png` });
    }
    await page.close();
  }
  console.log("saved to", OUT, fs.readdirSync(OUT).length, "files");
} finally {
  await browser.close();
}
