import { chromium } from 'playwright';
const base = 'http://127.0.0.1:8000';
const shots = [
  ['/', 1440, 900, 'ours_home_1440'],
  ['/', 390, 844, 'ours_home_390'],
  ['/collections', 1440, 900, 'ours_collections_1440'],
  ['/search?q=demon', 1440, 900, 'ours_search_1440'],
  ['/title/attack-on-titan', 390, 844, 'ours_title_390'],
];
const b = await chromium.launch();
for (const [path, w, h, name] of shots) {
  const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
  await p.goto(base + path, { waitUntil: 'networkidle', timeout: 30000 });
  await p.waitForTimeout(700);
  await p.screenshot({ path: `/downloads/${name}.png` });
  console.log(name, 'ok');
  await p.close();
}
await b.close();
