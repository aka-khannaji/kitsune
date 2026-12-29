import puppeteer from "puppeteer-core";
const b = await puppeteer.launch({ executablePath: "/usr/bin/google-chrome", headless: "new", args: ["--no-sandbox","--disable-dev-shm-usage"] });
const p = await b.newPage();
await p.setViewport({ width: 390, height: 844, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
await p.goto("http://127.0.0.1:8000/watch/attack-on-titan", { waitUntil: "networkidle2" });
await p.waitForSelector(".player-page__play");
await p.click(".player-page__play");
await new Promise((r) => setTimeout(r, 2500));
console.log(JSON.stringify(await p.evaluate(() => {
  const f = document.querySelector(".player-page__frame");
  if (!f) return { frame: false };
  const cs = getComputedStyle(f);
  return {
    rect: f.getBoundingClientRect().toJSON(),
    position: cs.position, width: cs.width, height: cs.height, inset: cs.inset,
    stage: document.querySelector(".player-page__stage").getBoundingClientRect().toJSON(),
    attrW: f.getAttribute("width"), attrH: f.getAttribute("height"),
  };
}), null, 1));
await b.close();
