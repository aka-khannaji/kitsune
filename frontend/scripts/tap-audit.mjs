import puppeteer from "puppeteer-core";
const BASE="http://127.0.0.1:8000";
const login = await fetch(`${BASE}/api/auth/login`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({email:"aarav@kitsune.dev",password:"kitsune123"})}).then(r=>r.json());
const b = await puppeteer.launch({executablePath:"/usr/bin/google-chrome",headless:"new",args:["--no-sandbox","--disable-dev-shm-usage"]});
const p = await b.newPage();
await p.setViewport({width:390,height:844,deviceScaleFactor:1,isMobile:true,hasTouch:true});
await p.evaluateOnNewDocument((t)=>window.localStorage.setItem("kitsune.token",t), login.token);
const pages = ["/", "/movie", "/title/attack-on-titan", "/search", "/history", "/collections", "/my-list"];
const rows = [];
for (const path of pages) {
  await p.goto(BASE+path,{waitUntil:"domcontentloaded",timeout:20000});
  await new Promise(r=>setTimeout(r,2500));
  const found = await p.evaluate(() => {
    const out = [];
    const els = [...document.querySelectorAll("button, a, input, select, [role=button]")];
    for (const e of els) {
      const r = e.getBoundingClientRect();
      if (r.width === 0 || r.height === 0) continue;
      if (r.top < 0 || r.top > 3000) continue;
      if (r.height >= 40 && r.width >= 40) continue;
      out.push({
        tag: e.tagName.toLowerCase(),
        cls: (e.className || "").toString().slice(0, 40),
        label: (e.textContent || e.getAttribute("aria-label") || "").trim().slice(0, 22),
        w: Math.round(r.width), h: Math.round(r.height),
      });
    }
    return out;
  });
  found.forEach(f => rows.push({ path, ...f }));
}
const seen = new Map();
for (const r of rows) {
  const key = `${r.tag}.${r.cls}|${r.w}x${r.h}`;
  if (!seen.has(key)) seen.set(key, { ...r, count: 0, paths: new Set() });
  const v = seen.get(key); v.count++; v.paths.add(r.path);
}
const list = [...seen.values()].sort((a,b)=> a.w*a.h - b.w*b.h).slice(0, 20);
console.log(JSON.stringify(list.map(v=>({tag:v.tag, cls:v.cls, label:v.label, size:`${v.w}x${v.h}`, count:v.count, paths:[...v.paths]})), null, 1));
await b.close();
