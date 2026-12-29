import puppeteer from "puppeteer-core";
const b = await puppeteer.launch({ executablePath: "/usr/bin/google-chrome", headless: "new", args: ["--no-sandbox","--disable-dev-shm-usage"] });
const p = await b.newPage();
await p.setViewport({ width: 390, height: 844, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
await p.goto("http://127.0.0.1:8000/watch/attack-on-titan", { waitUntil: "networkidle2" });
await new Promise((r) => setTimeout(r, 1500));
const info = await p.evaluate(() => {
  const el = document.querySelector(".player-page");
  if (!el) return { found: false };
  const cs = getComputedStyle(el);
  const r = el.getBoundingClientRect();
  const parent = el.parentElement;
  const pcs = parent ? getComputedStyle(parent) : null;
  return {
    found: true,
    rect: { x: r.x, y: r.y, w: r.width, h: r.height },
    position: cs.position, zIndex: cs.zIndex, display: cs.display,
    gridRows: cs.gridTemplateRows,
    parentClass: parent?.className, parentTransform: pcs?.transform, parentPosition: pcs?.position,
    children: [...el.children].map((c) => ({ cls: c.className, rect: c.getBoundingClientRect().toJSON() })),
  };
});
console.log(JSON.stringify(info, null, 1));
await b.close();
