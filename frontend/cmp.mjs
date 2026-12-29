import puppeteer from "puppeteer-core";
import fs from "node:fs";
const OUT = "/downloads/pixel"; fs.mkdirSync(OUT, { recursive: true });
const b = await puppeteer.launch({ executablePath: "/usr/bin/google-chrome", headless: "new", args: ["--no-sandbox","--disable-dev-shm-usage"] });
for (const w of [390, 1440]) {
  for (const [name, path] of [["home", "/"], ["tv", "/tv"]]) {
    const p = await b.newPage();
    await p.setViewport({ width: w, height: w < 700 ? 844 : 900, deviceScaleFactor: 1, isMobile: w < 700, hasTouch: w < 700 });
    await p.goto("http://127.0.0.1:8000" + path, { waitUntil: "networkidle2" });
    await new Promise((r) => setTimeout(r, 1500));
    await p.screenshot({ path: `${OUT}/${name}-${w}.png` });
    const m = await p.evaluate(() => {
      const h = document.querySelector("header")?.getBoundingClientRect();
      const h2 = document.querySelector(".row__head h2");
      const card = document.querySelector(".card");
      const hero = document.querySelector(".hero")?.getBoundingClientRect();
      return {
        header: h && Math.round(h.height),
        h2Font: h2 && getComputedStyle(h2).fontSize,
        h2Pad: h2 && getComputedStyle(h2.parentElement.parentElement).padding,
        card: card && Math.round(card.getBoundingClientRect().width),
        hero: hero && Math.round(hero.height),
      };
    });
    console.log(name, w, JSON.stringify(m));
    await p.close();
  }
}
await b.close();
