import { chromium } from 'playwright';
const base = 'http://127.0.0.1:8000';
const b = await chromium.launch();
const jobs = [
  ['/', 1440, 900, 850, 'ours_rows_1440'],
  ['/', 390, 844, 760, 'ours_rows_390'],
];
for (const [path, w, h, scroll, name] of jobs) {
  const p = await b.newPage({ viewport: { width: w, height: h } });
  await p.goto(base + path, { waitUntil: 'networkidle', timeout: 30000 });
  await p.evaluate(y => window.scrollTo(0, y), scroll);
  await p.waitForTimeout(600);
  await p.screenshot({ path: `/downloads/${name}.png` });
  // measure row rhythm for the record
  const m = await p.evaluate(() => {
    const rows = [...document.querySelectorAll('.row')].slice(0, 4).map(r => {
      const rr = r.getBoundingClientRect();
      const h = r.querySelector('h2');
      const card = r.querySelector('.card');
      return { head: h ? h.innerText.trim().slice(0, 18) : '', block: Math.round(rr.height), card: card ? Math.round(card.getBoundingClientRect().height) : null };
    });
    const tile = document.querySelector('.provider-tile');
    return { rows, tile: tile ? { w: Math.round(tile.getBoundingClientRect().width), h: Math.round(tile.getBoundingClientRect().height) } : null };
  });
  console.log(name, JSON.stringify(m));
  await p.close();
}
await b.close();
