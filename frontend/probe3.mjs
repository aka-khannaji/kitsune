import puppeteer from "puppeteer-core";
const b = await puppeteer.launch({ executablePath: "/usr/bin/google-chrome", headless: "new", args: ["--no-sandbox","--disable-dev-shm-usage"] });
const p = await b.newPage();
await p.setViewport({ width: 390, height: 844, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
await p.goto("http://127.0.0.1:8000/watch/attack-on-titan", { waitUntil: "networkidle2" });
await new Promise((r) => setTimeout(r, 1200));
console.log(JSON.stringify(await p.evaluate(() => {
  const el = document.querySelector(".player-page");
  const cs = getComputedStyle(el);
  return {
    rect: el.getBoundingClientRect().toJSON(),
    parent: el.parentElement.tagName,
    width: cs.width, height: cs.height, position: cs.position, inset: cs.inset,
    gridCols: cs.gridTemplateColumns, gridRows: cs.gridTemplateRows,
    stage: document.querySelector(".player-page__stage")?.getBoundingClientRect().toJSON(),
    bodyWidth: document.body.getBoundingClientRect().width,
    htmlOverflow: getComputedStyle(document.documentElement).overflowX,
  };
}), null, 1));
await b.close();
