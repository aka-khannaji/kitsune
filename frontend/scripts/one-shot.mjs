import puppeteer from "puppeteer-core";
const b = await puppeteer.launch({executablePath:"/usr/bin/google-chrome",headless:"new",args:["--no-sandbox","--disable-dev-shm-usage"]});
const p = await b.newPage();
await p.setViewport({width:390,height:844,deviceScaleFactor:1,isMobile:true,hasTouch:true});
await p.goto("http://127.0.0.1:8000/search?q=zzzzqqq",{waitUntil:"domcontentloaded",timeout:20000});
await new Promise(r=>setTimeout(r,4000));
await p.screenshot({path:"/workspace/pix5/search-empty-390.png", fullPage:true});
console.log("ok");
await b.close();
