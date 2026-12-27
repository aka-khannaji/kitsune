// tools/shots.mjs
// Drives the real app in Chrome and saves the screenshots used in the README.
// Run with: node tools/shots.mjs   (needs the API on :8000 and Vite on :5173)
// needs: npm i puppeteer-core (in frontend/), Chrome at /usr/bin/google-chrome
import puppeteer from "puppeteer-core";
import fs from "node:fs";

const OUT = "/downloads/kitsune";
const BASE = "http://127.0.0.1:5173";
const API = "http://127.0.0.1:8000";
fs.mkdirSync(OUT, { recursive: true });

async function tokenFor(email) {
  const res = await fetch(`${API}/api/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password: "kitsune123" }),
  });
  const data = await res.json();
  return data.token;
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function withUser(browser, token) {
  const context = await browser.createBrowserContext();
  const page = await context.newPage();
  await page.setViewport({ width: 1440, height: 900, deviceScaleFactor: 1 });
  await page.evaluateOnNewDocument((value) => {
    window.localStorage.setItem("kitsune.token", value);
  }, token);
  return { context, page };
}

async function settle(page, ms = 1200) {
  await sleep(ms);
  await page.evaluate(async () => {
    await document.fonts.ready;
  });
}

const browser = await puppeteer.launch({
  executablePath: "/usr/bin/google-chrome",
  headless: "new",
  args: ["--no-sandbox", "--disable-dev-shm-usage", "--force-device-scale-factor=1"],
});

try {
  const aarav = await tokenFor("aarav@kitsune.dev");
  const meera = await tokenFor("meera@kitsune.dev");

  const one = await withUser(browser, aarav);
  await one.page.goto(`${BASE}/`, { waitUntil: "networkidle2" });
  await settle(one.page, 2200);
  await one.page.screenshot({ path: `${OUT}/01-home-hero.png` });

  await one.page.evaluate(() => window.scrollTo({ top: 620, behavior: "instant" }));
  await settle(one.page, 1200);
  await one.page.screenshot({ path: `${OUT}/02-home-rows.png` });

  await one.page.evaluate(() => window.scrollTo({ top: 1500, behavior: "instant" }));
  await settle(one.page, 1200);
  await one.page.screenshot({ path: `${OUT}/03-home-ranked.png` });

  // pick a title with a rich provider list
  const slug = await one.page.evaluate(async () => {
    const res = await fetch("/api/catalog/search?q=jujutsu");
    const items = await res.json();
    return items[0] ? items[0].slug : "vinland-saga";
  });
  await one.page.goto(`${BASE}/title/${slug}`, { waitUntil: "networkidle2" });
  await settle(one.page, 2000);
  await one.page.screenshot({ path: `${OUT}/04-title-hero.png` });

  await one.page.evaluate(() => {
    const el = document.querySelector("#watch");
    if (el) el.scrollIntoView({ block: "center" });
  });
  await settle(one.page, 1200);
  await one.page.screenshot({ path: `${OUT}/05-where-to-watch.png` });

  await one.page.evaluate(() => {
    const el = document.querySelector(".thread");
    if (el) el.scrollIntoView({ block: "start" });
    window.scrollBy(0, -90);
  });
  await settle(one.page, 900);

  // second browser, second account: post a comment and watch it land live
  const two = await withUser(browser, meera);
  await two.page.goto(`${BASE}/title/${slug}`, { waitUntil: "networkidle2" });
  await settle(two.page, 1800);
  await two.page.click(".comment-form textarea");
  const text = `Rewatched the Shibuya arc last night - the crowd animation still holds up. ${new Date().toLocaleTimeString("en-IN")}`;
  await two.page.type(".comment-form textarea", text, { delay: 6 });
  await two.page.screenshot({ path: `${OUT}/06-comment-typing.png` });
  await two.page.click(".comment-form button[type=submit]");
  await settle(two.page, 1200);
  await two.page.screenshot({ path: `${OUT}/07-comment-posted.png` });

  // back on aarav's tab, with no reload at all
  await settle(one.page, 1500);
  await one.page.screenshot({ path: `${OUT}/08-live-update-other-tab.png` });

  // trailer overlay
  await one.page.goto(`${BASE}/title/${slug}`, { waitUntil: "networkidle2" });
  await settle(one.page, 1500);
  await one.page.click(".hero__actions button.btn--primary");
  await settle(one.page, 3500);
  await one.page.screenshot({ path: `${OUT}/11-trailer.png` });
  await one.page.keyboard.press("Escape");
  await settle(one.page, 400);

  await one.page.goto(`${BASE}/search?q=vinland`, { waitUntil: "networkidle2" });
  await settle(one.page, 1500);
  await one.page.screenshot({ path: `${OUT}/09-search.png` });

  await one.page.goto(`${BASE}/my-list`, { waitUntil: "networkidle2" });
  await settle(one.page, 1500);
  await one.page.screenshot({ path: `${OUT}/10-my-list.png` });

  console.log("saved", fs.readdirSync(OUT).join(", "));
} finally {
  await browser.close();
}
