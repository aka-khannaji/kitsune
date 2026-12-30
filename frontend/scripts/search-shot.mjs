import puppeteer from "puppeteer-core";
const BASE="http://127.0.0.1:8000", OUT=process.argv[2]||"/workspace/pix5";
const login = await fetch(`${BASE}/api/auth/login`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({email:"aarav@kitsune.dev",password:"kitsune123"})}).then(r=>r.json());
const b = await puppeteer.launch({executablePath:"/usr/bin/google-chrome",headless:"new",args:["--no-sandbox","--disable-dev-shm-usage"]});
for (const vp of [{n:"320",w:320,h:700,m:true},{n:"390",w:390,h:844,m:true},{n:"1440",w:1440,h:900,m:false}]) {
  const p = await b.newPage();
  await p.setViewport({width:vp.w,height:vp.h,deviceScaleFactor:1,isMobile:vp.m,hasTouch:vp.m});
  await p.evaluateOnNewDocument((t)=>window.localStorage.setItem("kitsune.token",t), login.token);
  for (const [name,path] of [["search-idle","/search"],["search-q","/search?q=titan"]]) {
    await p.goto(BASE+path,{waitUntil:"domcontentloaded",timeout:20000});
    await new Promise(r=>setTimeout(r,4000));
    await p.screenshot({path:`${OUT}/${name}-${vp.n}.png`, fullPage:true});
  }
  console.log("shots", vp.n);
  await p.close();
}
await b.close();
