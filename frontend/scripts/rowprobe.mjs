import { chromium } from 'playwright';
const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: 1440, height: 900 } });
await p.goto('http://127.0.0.1:8001/', { waitUntil: 'networkidle' });
const out = await p.evaluate(() => {
  const row = [...document.querySelectorAll('.row')][1];
  const r = row.getBoundingClientRect();
  const head = row.querySelector('.row__head').getBoundingClientRect();
  const track = row.querySelector('.row__track').getBoundingClientRect();
  const card = row.querySelector('.card').getBoundingClientRect();
  const cs = getComputedStyle(row), ts = getComputedStyle(row.querySelector('.row__track'));
  return {
    row: { h: Math.round(r.height), mt: cs.marginTop, mb: cs.marginBottom, pt: cs.paddingTop, pb: cs.paddingBottom },
    head: { h: Math.round(head.height), mt: getComputedStyle(row.querySelector('.row__head')).marginBottom },
    track: { h: Math.round(track.height), pt: ts.paddingTop, pb: ts.paddingBottom, mt: ts.marginTop, mb: ts.marginBottom },
    card: { h: Math.round(card.height), top: Math.round(card.top - r.top) },
    gapHeadToTrack: Math.round(track.top - head.bottom),
  };
});
console.log(JSON.stringify(out, null, 1));
await b.close();
