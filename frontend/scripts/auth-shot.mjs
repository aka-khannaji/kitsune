import puppeteer from "puppeteer-core";
const b = await puppeteer.launch({executablePath:"/usr/bin/google-chrome",headless:"new",args:["--no-sandbox","--disable-dev-shm-usage"]});
const p = await b.newPage();
await p.setViewport({width:390,height:844,deviceScaleFactor:1,isMobile:true,hasTouch:true});
await p.goto("http://127.0.0.1:8000/",{waitUntil:"domcontentloaded",timeout:20000});
await new Promise(r=>setTimeout(r,3000));
// open the sign-in dialog from the header avatar button
const opened = await p.evaluate(()=>{
  const btn = [...document.querySelectorAll("button,a")].find(e=>/sign in/i.test(e.textContent||"") || /account/i.test(e.getAttribute("aria-label")||""));
  if (btn) { btn.click(); return btn.textContent.trim().slice(0,20) || "clicked"; }
  return "none";
});
await new Promise(r=>setTimeout(r,1500));
await p.screenshot({path:"/workspace/pix6/auth-390.png"});
console.log("opened:", opened);
await b.close();
