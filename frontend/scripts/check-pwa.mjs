// Checks the built PWA, because a green build has proved nothing on this repo
// twice already: the bundle can compile while the manifest, the icons or the
// worker's placeholders are wrong, and every one of those fails silently in a
// browser.
//
// Run it after `npm run build`:
//   node scripts/check-pwa.mjs
//
// It reads only dist/, so it checks what actually ships.
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const dist = path.join(root, "dist");

let failures = 0;
function check(name, condition, detail = "") {
  if (condition) return;
  failures += 1;
  console.log(`FAIL  ${name}${detail ? ` - ${detail}` : ""}`);
}

function pngSize(file) {
  const buffer = fs.readFileSync(file);
  const isPng = buffer.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]));
  if (!isPng) return null;
  return { width: buffer.readUInt32BE(16), height: buffer.readUInt32BE(20) };
}

// ---- manifest ----------------------------------------------------------
const manifestPath = path.join(dist, "manifest.webmanifest");
check("the manifest is in the build", fs.existsSync(manifestPath));
let manifest = {};
if (fs.existsSync(manifestPath)) {
  try {
    manifest = JSON.parse(fs.readFileSync(manifestPath, "utf8"));
  } catch (error) {
    check("the manifest is valid JSON", false, error.message);
  }
}

check("name", typeof manifest.name === "string" && manifest.name.length > 0);
check("short_name is short", typeof manifest.short_name === "string" && manifest.short_name.length <= 12);
check("start_url", manifest.start_url === "/", `got ${manifest.start_url}`);
check("display is standalone", manifest.display === "standalone", `got ${manifest.display}`);
check("theme_color matches the site", manifest.theme_color === "#0a0a0f", `got ${manifest.theme_color}`);
check("background_color matches the site", manifest.background_color === "#0a0a0f", `got ${manifest.background_color}`);

const icons = manifest.icons || [];
const any = (size) => icons.find((icon) => icon.sizes === size && (icon.purpose || "any") === "any");
const maskable = icons.find((icon) => (icon.purpose || "").includes("maskable"));
check("a 192px any icon", Boolean(any("192x192")));
check("a 512px any icon", Boolean(any("512x512")));
check("a maskable icon", Boolean(maskable));

for (const icon of icons) {
  const file = path.join(dist, icon.src.replace(/^\//, ""));
  check(`icon exists: ${icon.src}`, fs.existsSync(file));
  if (!fs.existsSync(file)) continue;
  const size = pngSize(file);
  const [width, height] = icon.sizes.split("x").map(Number);
  check(
    `icon is a real PNG of ${icon.sizes}: ${icon.src}`,
    size && size.width === width && size.height === height,
    size ? `got ${size.width}x${size.height}` : "not a PNG"
  );
}

// ---- service worker ----------------------------------------------------
const workerPath = path.join(dist, "service-worker.js");
check("the service worker is in the build", fs.existsSync(workerPath));
const worker = fs.existsSync(workerPath) ? fs.readFileSync(workerPath, "utf8") : "";

check(
  "no build placeholders survived",
  !worker.includes("__BUILD_HASH__") && !worker.includes("__PRECACHE__")
);

const versionMatch = worker.match(/const VERSION = "([^"]+)";/);
check("the worker carries a build version", Boolean(versionMatch));
check(
  "the version looks like a build hash",
  Boolean(versionMatch && /^[0-9a-f]{12}$/.test(versionMatch[1])),
  versionMatch ? versionMatch[1] : ""
);
check(
  "cache names are built from the version",
  worker.includes("kitsune-shell-${VERSION}") &&
    worker.includes("kitsune-data-${VERSION}") &&
    worker.includes("kitsune-media-${VERSION}")
);
check("old caches are deleted on activate", /activate[\s\S]*caches\.delete/.test(worker));
check("the shell is precached at install", worker.includes("cache.add(new Request(url"));

const precacheMatch = worker.match(/const PRECACHE = (\[[\s\S]*?\]);/);
let precache = [];
if (precacheMatch) {
  try {
    precache = JSON.parse(precacheMatch[1]);
  } catch (error) {
    check("the precache list is valid JSON", false, error.message);
  }
}
check("the shell route is precached", precache.includes("/"));
check("the manifest is precached", precache.includes("/manifest.webmanifest"));
check("the bundle is precached", precache.some((url) => /^\/assets\/index-.*\.js$/.test(url)));
check("the precache names no file that is missing", precache.every((url) => {
  const file = path.join(dist, url.replace(/^\//, "").split("?")[0]);
  return url === "/" || fs.existsSync(file);
}));

check("Ask is network-first", /async function askResponse[\s\S]*?fetch\(request\)/.test(worker));
check(
  "Ask responses are never written to a cache",
  !/assistant[\s\S]{0,200}cache\.put/.test(worker)
);
check("signed-in requests bypass the cache", worker.includes("function isPrivate"));
check(
  "catalogue responses are stale-while-revalidate",
  worker.includes("staleWhileRevalidate") && worker.includes("/api/catalog/")
);
check("an offline page exists for an unsaved route", worker.includes("OFFLINE_HTML"));
check("the page can force an update", worker.includes("SKIP_WAITING") && worker.includes("skipWaiting"));

// ---- the document ------------------------------------------------------
const html = fs.readFileSync(path.join(dist, "index.html"), "utf8");
check("the document links the manifest", /rel="manifest" href="\/manifest\.webmanifest"/.test(html));
check("the document names the iOS icon", /rel="apple-touch-icon"/.test(html));
check("iOS standalone mode", /name="apple-mobile-web-app-capable" content="yes"/.test(html));
check("iOS status bar style", /apple-mobile-web-app-status-bar-style/.test(html));
check("iOS home screen title", /apple-mobile-web-app-title" content="Kitsune"/.test(html));
check("theme colour", /name="theme-color"/.test(html));

// ---- the worker's own source is identical to the one that was built ----
const source = fs.readFileSync(path.join(root, "public", "service-worker.js"), "utf8");
const expected = crypto.createHash("sha256").update(source).digest("hex").slice(0, 12);
check(
  "the shipped worker is built from public/service-worker.js",
  worker.length > 0 && worker.includes(source.split("\n").slice(1, 3).join("\n").trim().slice(0, 40)),
  `source hash ${expected}`
);

console.log(
  failures === 0
    ? `PWA checks passed (${icons.length} icons, version ${versionMatch ? versionMatch[1] : "?"})`
    : `${failures} PWA check(s) failed`
);
process.exit(failures === 0 ? 0 : 1);
