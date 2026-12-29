import puppeteer from "puppeteer-core";
const BASE="http://127.0.0.1:8000";
const b = await puppeteer.launch({executablePath:"/usr/bin/google-chrome",headless:"new",args:["--no-sandbox","--disable-dev-shm-usage"]});
const p = await b.newPage();
await p.setViewport({width:1440,height:900,deviceScaleFactor:1});
p.on("console",m=>{ if(m.type()==="error") console.log("ERR", m.text().slice(0,200)); });
p.on("response",r=>{ if(r.url().includes("/collections/")) console.log("RESP", r.status(), r.url()); });
await p.goto(BASE+"/title/attack-on-titan",{waitUntil:"domcontentloaded",timeout:20000});
await new Promise(r=>setTimeout(r,6000));
const out = await p.evaluate(()=>({
  heads: [...document.querySelectorAll(".row__head h2")].map(e=>e.textContent.trim()),
  hasMore: document.body.innerText.includes("More in"),
}));
console.log(JSON.stringify(out));
await b.close();
