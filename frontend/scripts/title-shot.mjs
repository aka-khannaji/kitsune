import puppeteer from "puppeteer-core";
const BASE="http://127.0.0.1:8000", OUT=process.argv[2]||"/workspace/pix3";
const login = await fetch(`${BASE}/api/auth/login`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({email:"aarav@kitsune.dev",password:"kitsune123"})}).then(r=>r.json());
const b = await puppeteer.launch({executablePath:"/usr/bin/google-chrome",headless:"new",args:["--no-sandbox","--disable-dev-shm-usage"]});
for (const vp of [{n:"390",w:390,h:844,m:true},{n:"1440",w:1440,h:900,m:false}]) {
  const p = await b.newPage();
  await p.setViewport({width:vp.w,height:vp.h,deviceScaleFactor:1,isMobile:vp.m,hasTouch:vp.m});
  await p.evaluateOnNewDocument((t)=>window.localStorage.setItem("kitsune.token",t), login.token);
  await p.goto(BASE+"/title/attack-on-titan",{waitUntil:"domcontentloaded",timeout:20000});
  await new Promise(r=>setTimeout(r,5000));
  await p.screenshot({path:`${OUT}/title-${vp.n}.png`, fullPage:true});
  const m = await p.evaluate(()=>{
    const g=(s)=>{const e=document.querySelector(s); if(!e) return null; const r=e.getBoundingClientRect(); const cs=getComputedStyle(e); return {y:Math.round(r.y+scrollY),w:Math.round(r.width),h:Math.round(r.height),fs:cs.fontSize};};
    return {castHead:g(".cast-row h2, .cast h2"), castAvatar:g(".cast-row img, .cast img"), similar:g(".rows--tight .row__head h2")};
  });
  console.log(vp.n, JSON.stringify(m));
  await p.close();
}
await b.close();
