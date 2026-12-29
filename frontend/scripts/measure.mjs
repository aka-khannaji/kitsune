import puppeteer from "puppeteer-core";
const BASE="http://127.0.0.1:8000";
const login = await fetch(`${BASE}/api/auth/login`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({email:"aarav@kitsune.dev",password:"kitsune123"})}).then(r=>r.json());
const b = await puppeteer.launch({executablePath:"/usr/bin/google-chrome",headless:"new",args:["--no-sandbox","--disable-dev-shm-usage"]});
for (const w of [390,1440]) {
  const p = await b.newPage();
  await p.setViewport({width:w,height:900,deviceScaleFactor:1,isMobile:w<800,hasTouch:w<800});
  await p.evaluateOnNewDocument((t)=>window.localStorage.setItem("kitsune.token",t), login.token);
  await p.goto(BASE+"/",{waitUntil:"domcontentloaded",timeout:20000});
  await new Promise(r=>setTimeout(r,5000));
  const m = await p.evaluate(() => {
    const g = (sel) => { const e=document.querySelector(sel); if(!e) return null; const r=e.getBoundingClientRect(); const cs=getComputedStyle(e); return {x:Math.round(r.x),y:Math.round(r.y+scrollY),w:Math.round(r.width),h:Math.round(r.height),fs:cs.fontSize,pad:cs.padding}; };
    const hero = document.querySelector(".hero");
    const hr = hero ? hero.getBoundingClientRect() : null;
    return { heroBottom: hr ? Math.round(hr.bottom+scrollY) : null,
      provHead: g(".provider-row .row__head"), provTile: g(".provider-tile"),
      top10: g(".card--ranked"), collHead: g(".collections-row .row__head"), collTile: g(".collection-tile") };
  });
  console.log(w, JSON.stringify(m));
  await p.close();
}
await b.close();
