import puppeteer from "puppeteer-core";
const b = await puppeteer.launch({ executablePath: "/usr/bin/google-chrome", headless: "new", args: ["--no-sandbox","--disable-dev-shm-usage"] });
const p = await b.newPage();
await p.setViewport({ width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
await p.evaluateOnNewDocument(() => {
  window.localStorage.setItem("kitsune.prefs", JSON.stringify({ reduceMotion: true, cardSize: "compact", autoplayTrailer: false }));
});
await p.goto("http://127.0.0.1:8000/tv", { waitUntil: "networkidle2" });
await new Promise((r) => setTimeout(r, 1200));
const state = await p.evaluate(() => ({
  htmlClass: document.documentElement.className,
  cardSize: document.documentElement.dataset.cardSize,
  cardWidth: getComputedStyle(document.querySelector(".card")).width,
  fadedAnimation: getComputedStyle(document.querySelector(".route-fade")).animationName,
}));
console.log(JSON.stringify(state));
await p.screenshot({ path: "/downloads/phase2/settings-compact-390.png" });
await b.close();
