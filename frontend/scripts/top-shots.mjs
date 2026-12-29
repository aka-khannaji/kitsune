import puppeteer from "puppeteer-core";
const BASE = process.argv[2] || "http://127.0.0.1:8000";
const OUT = process.argv[3] || "/tmp";
const PAGES = process.argv[4] ? [["home","/"]] : [["home","/"],["movie","/movie"]];
const VPS = [{n:"390",w:390,h:844,dsf:1,m:true},{n:"1440",w:1440,h:900,dsf:1,m:false}];
const login = await fetch(`${BASE}/api/auth/login`, {method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({email:"aarav@kitsune.dev",password:"kitsune123"})}).then(r=>r.json());
const b = await puppeteer.launch({executablePath:"/usr/bin/google-chrome",headless:"new",args:["--no-sandbox","--disable-dev-shm-usage"]});
for (const vp of (process.argv[5] ? VPS.filter(v=>v.n===process.argv[5]) : VPS)) {
  const p = await b.newPage();
  await p.evaluateOnNewDocument((t)=>window.localStorage.setItem("kitsune.token",t), login.token);
  await p.setViewport({width:vp.w,height:vp.h,deviceScaleFactor:vp.dsf,isMobile:vp.m,hasTouch:vp.m});
  for (const [name,path] of PAGES) {
    try { await p.goto(BASE+path,{waitUntil:"domcontentloaded",timeout:15000}); } catch(e){}
    await new Promise(r=>setTimeout(r,7000));
    await p.screenshot({path:`${OUT}/top-${name}-${vp.n}.png`});
    console.log("shot",name,vp.n);
  }
  await p.close();
}
await b.close();
