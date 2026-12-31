import { chromium } from 'playwright';
const base = process.env.BASE || 'http://127.0.0.1:8010';
const pages = [
  ['movie-title', '/title/chainsaw-man-the-movie-reze-arc'],
  ['collection', '/collection/attack-on-titan'],
  ['my-list', '/my-list'],
  ['history', '/history'],
  ['player', '/watch/chainsaw-man-the-movie-reze-arc'],
];
const widths = [1440, 390];
const b = await chromium.launch();
const out = [];
for (const [name, path] of pages) {
  for (const w of widths) {
    const p = await b.newPage({ viewport: { width: w, height: w === 390 ? 844 : 900 } });
    await p.goto(base + path, { waitUntil: 'networkidle', timeout: 30000 }).catch(() => {});
    await p.waitForTimeout(600);
    const m = await p.evaluate(() => {
      const R = e => { const r = e.getBoundingClientRect(); return { t: Math.round(r.top + scrollY), h: Math.round(r.height), w: Math.round(r.width) }; };
      const h1 = document.querySelector('main h1');
      const blocks = [...document.querySelectorAll('main h2')].slice(0, 8).map(h => {
        const sec = h.closest('section') || h.parentElement;
        return { t: h.innerText.trim().replace(/\s+/g, ' ').slice(0, 22), fs: getComputedStyle(h).fontSize, sec: R(sec) };
      });
      const first = document.querySelector('.card, .collection-card, article');
      return {
        docH: document.documentElement.scrollHeight,
        h1: h1 ? { txt: h1.innerText.trim().slice(0, 26), fs: getComputedStyle(h1).fontSize, fw: getComputedStyle(h1).fontWeight } : null,
        blocks,
        card: first ? R(first) : null,
        empty: document.body.innerText.match(/Sign in[^.]{0,60}\.|Nothing here|No history|no titles|Watch something/i)?.[0] || null,
      };
    });
    out.push({ name, w, ...m });
    await p.screenshot({ path: `/downloads/par_${name}_${w}.png`, fullPage: false });
    await p.close();
  }
}
console.log(JSON.stringify(out, null, 0));
await b.close();
