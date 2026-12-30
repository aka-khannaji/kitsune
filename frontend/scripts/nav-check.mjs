import puppeteer from "puppeteer-core";
const b = await puppeteer.launch({executablePath:"/usr/bin/google-chrome",headless:"new",args:["--no-sandbox","--disable-dev-shm-usage"]});
const p = await b.newPage();
await p.setViewport({width:390,height:844,deviceScaleFactor:1,isMobile:true,hasTouch:true});
await p.goto("http://127.0.0.1:8000/search",{waitUntil:"domcontentloaded",timeout:20000});
await new Promise(r=>setTimeout(r,3500));
const m = await p.evaluate(()=>{
  const nav = document.querySelector(".tabbar, .bottom-nav, nav[class*=tab], .mobile-nav, footer nav") || [...document.querySelectorAll("nav,div")].find(e=>{const cs=getComputedStyle(e); return cs.position==="fixed" && e.getBoundingClientRect().bottom > innerHeight-2 && e.getBoundingClientRect().height>40;});
  const nr = nav ? nav.getBoundingClientRect() : null;
  const main = document.querySelector("main");
  const mr = main ? main.getBoundingClientRect() : null;
  const cs = main ? getComputedStyle(main) : null;
  return {nav: nav ? {cls: nav.className, h: Math.round(nr.height), bottom: Math.round(nr.bottom)} : null,
          mainPadBottom: cs ? cs.paddingBottom : null,
          scrollH: document.documentElement.scrollHeight, vh: innerHeight};
});
console.log(JSON.stringify(m));
// viewport screenshot at the bottom of the page
await p.evaluate(()=>window.scrollTo(0, document.documentElement.scrollHeight));
await new Promise(r=>setTimeout(r,1200));
await p.screenshot({path:"/workspace/pix5/search-bottom-viewport-390.png"});
await b.close();
