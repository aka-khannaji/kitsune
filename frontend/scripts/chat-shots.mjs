import { chromium } from 'playwright';
const base = 'http://127.0.0.1:8015';
const b = await chromium.launch();
for (const w of [1440, 390]) {
  const h = w === 390 ? 844 : 900;
  // 1. empty
  let p = await b.newPage({ viewport: { width: w, height: h } });
  await p.goto(base + '/ask', { waitUntil: 'networkidle' });
  await p.waitForTimeout(500);
  await p.screenshot({ path: `/downloads/chat_empty_${w}.png` });
  await p.close();

  // 2. thinking: hold the answer back for a moment so the state is real, not staged
  p = await b.newPage({ viewport: { width: w, height: h } });
  await p.route('**/api/assistant/stream', async route => { await new Promise(r => setTimeout(r, 4000)); route.continue(); });
  await p.goto(base + '/ask?q=' + encodeURIComponent('dark thriller under 25 episodes'), { waitUntil: 'domcontentloaded' });
  await p.waitForTimeout(1200);
  await p.screenshot({ path: `/downloads/chat_thinking_${w}.png` });
  // 3. answer, once the held response lands
  await p.waitForTimeout(5200);
  await p.screenshot({ path: `/downloads/chat_answer_${w}.png`, fullPage: false });
  const info = await p.evaluate(() => ({ cards: document.querySelectorAll('.preview-card').length, sub: document.querySelector('.manga__subtitle')?.innerText.slice(0, 60) }));
  console.log(w, JSON.stringify(info));
  await p.close();
}
await b.close();
