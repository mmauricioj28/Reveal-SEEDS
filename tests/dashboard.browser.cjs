// Native Chromium smoke checks; no npm packages required. See docs/dashboard/README.md.
const fs = require("node:fs"), path = require("node:path"), http = require("node:http");
const {spawn} = require("node:child_process"), assert = require("node:assert/strict");
const asset = path.resolve(__dirname, "../dashboard");
const data = path.resolve(process.env.DASHBOARD_DATA_DIR || path.join(asset, "data"));
const payload = JSON.parse(fs.readFileSync(path.join(data, "dashboard.json"), "utf8"));
const chromePath = process.env.CHROMIUM_PATH;
assert(chromePath, "Set CHROMIUM_PATH to an installed Chromium executable");
let mode = "real", chrome, socket;
const server = http.createServer((req, res) => {
  if (req.url.startsWith("/data/dashboard.json") && mode === "missing") { res.writeHead(404); res.end(); return; }
  if (req.url.startsWith("/data/dashboard.json") && mode === "broken") { res.end('{"version":1}'); return; }
  const name = req.url.split("?")[0] === "/" ? "index.html" : path.basename(req.url.split("?")[0]);
  if (!["index.html", "dashboard.css", "dashboard.js", "dashboard.json", "activity.csv", "carriers.csv", "calendar.csv"].includes(name)) { res.writeHead(404); res.end(); return; }
  res.setHeader("Content-Type", {html:"text/html; charset=UTF-8",css:"text/css",js:"application/javascript",json:"application/json",csv:"text/csv"}[name.split(".").pop()]);
  res.end(fs.readFileSync(path.join(req.url.startsWith("/data/") ? data : asset, name)));
});
const wait = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  await new Promise(r => server.listen(0, "127.0.0.1", r));
  const site = "http://127.0.0.1:" + server.address().port;
  chrome = spawn(chromePath, ["--remote-debugging-port=0", "--disable-gpu", "about:blank"], {windowsHide:true});
  const dev = await new Promise((resolve,reject) => {
    chrome.stderr.on("data", chunk => { const match = String(chunk).match(/ws:\/\/127\.0\.0\.1:(\d+)\//); if(match) resolve("http://127.0.0.1:"+match[1]); });
    chrome.once("error",reject); chrome.once("exit", code=>reject(Error("Chromium exit "+code)));
  });
  const targets = await (await fetch(dev+"/json/list")).json();
  socket = new WebSocket(targets.find(t=>t.type==="page").webSocketDebuggerUrl);
  await new Promise((r,e)=>{socket.onopen=r;socket.onerror=e;});
  const pending = new Map(); let id=0;
  socket.onmessage = ({data}) => { const x=JSON.parse(data); if(pending.has(x.id)){pending.get(x.id)(x);pending.delete(x.id);} };
  const send=(method,params={})=>new Promise(resolve=>{pending.set(++id,resolve);socket.send(JSON.stringify({id,method,params}));});
  const evaluate=async expression=>{ const x=await send("Runtime.evaluate",{expression,returnByValue:true}); if(x.result.exceptionDetails)throw Error(JSON.stringify(x.result.exceptionDetails));return x.result.result.value; };
  const text=id=>evaluate("document.getElementById("+JSON.stringify(id)+").textContent");
  const choose=(id,value)=>evaluate('(()=>{const e=document.getElementById('+JSON.stringify(id)+');e.value='+JSON.stringify(value)+';e.dispatchEvent(new Event("change",{bubbles:true}));})()');
  const tab=id=>evaluate('document.querySelector(\'[data-view="'+id+'"]\').click()');
  const until=async expression=>{ for(let i=0;i<100;i++){if(await evaluate(expression))return;await wait(60);} throw Error("Timed out: "+expression); };
  const total=(source,state="",first=payload.snapshot.period[0],last=payload.snapshot.period[1])=>payload.activity.filter(r=>r.source===source&&(!state||r.state===state)&&r.year>=first&&r.year<=last).reduce((n,r)=>n+r.matched+r.unmatched+r.unidentified,0).toLocaleString("en-US");
  for(const [label,width,height] of [["desktop",1280,900],["mobile",360,800],["presentation",1920,1080]]) {
    await send("Emulation.setDeviceMetricsOverride",{width,height,deviceScaleFactor:1,mobile:label==="mobile"});
    await send("Page.navigate",{url:site});
    await until('document.querySelector("#explorer")?.hidden === false');
    assert.equal(await text("recordCount"), total("crash"));
    assert(await evaluate('document.documentElement.scrollWidth <= window.innerWidth'));
    assert(await evaluate('document.querySelectorAll("#chart circle").length > 0'));
    if(process.env.QA_SCREENSHOT_DIR) {
      fs.mkdirSync(process.env.QA_SCREENSHOT_DIR,{recursive:true});
      const shot=await send("Page.captureScreenshot",{format:"png"});
      fs.writeFileSync(path.join(process.env.QA_SCREENSHOT_DIR,label+".png"),Buffer.from(shot.result.data,"base64"));
    }
  }
  await choose("state","NJ"); assert.equal(await text("recordCount"),total("crash","NJ"));
  await choose("first","2024"); await choose("last","2024");
  assert.equal(await text("recordCount"),total("crash","NJ",2024,2024));
  await tab("carriers"); assert.match(await text("scope"),/national/i);
  assert.equal(await evaluate('document.querySelector("#region").hidden'),true);
  await choose("dimension","operation"); await choose("category","A");
  assert.equal(await evaluate('document.querySelectorAll(".bar-row").length'),1);
  assert.match(await text("scope"),/Interstate/);
  await choose("source","inspection"); await choose("first","2016"); await choose("last","2016");
  assert.equal(await text("recordCount"),"Unobserved");
  assert.match(await text("chart"),/No observations/);
  await tab("trends"); await choose("first","2023"); await choose("last","2023");
  await choose("grouping","monthly"); assert.match(await text("rows"),/boundary/);
  await choose("grouping","seasonal");
  assert.equal(await evaluate('document.querySelector("#rows tbody tr:nth-child(10) td").textContent'),"Unobserved");
  assert.equal(await evaluate('document.querySelectorAll("#rows tbody th[scope=row]").length'),12);
  assert.match(await evaluate('document.querySelector("#rows caption").textContent'),/Inspection/);
  // Keyboard activation uses the browser input channel rather than invoking the handler.
  await evaluate('document.querySelector("#reset").focus()');
  await send("Input.dispatchKeyEvent",{type:"keyDown",key:"Enter",code:"Enter",text:"\r",unmodifiedText:"\r",windowsVirtualKeyCode:13});
  await send("Input.dispatchKeyEvent",{type:"keyUp",key:"Enter",code:"Enter",windowsVirtualKeyCode:13});
  await until('document.querySelector("#source").value === "crash"');
  assert.equal(await text("recordCount"),total("crash"));
  assert.equal(await evaluate('document.querySelector("#state").value'),"");
  assert.equal(await evaluate('document.querySelector("#grouping").value'),"annual");
  assert.equal(await evaluate('document.querySelector("[data-view=trends]").getAttribute("aria-pressed")'),"true");
  await choose("first","2025"); await choose("last","2020");
  assert.equal(await evaluate('document.querySelector("#first").value'),"2020");
  await evaluate('document.querySelector("#reset").click()');
  assert.match(await evaluate('document.querySelector("#chart circle title").textContent'),/2016/);
  await evaluate('document.querySelector("summary").click();document.querySelector(".table-scroll").focus()');
  assert.equal(await evaluate('document.activeElement.className'),"table-scroll");
  assert.notEqual(await evaluate('getComputedStyle(document.activeElement).outlineStyle'),"none");
  for(const failure of ["missing","broken"]) {
    mode=failure; await send("Page.reload",{ignoreCache:true});
    await until('document.querySelector("#snapshot")?.textContent.includes("could not")');
    assert.equal(await evaluate('document.querySelector("#explorer").hidden'),true);
  }
  const version=await send("Browser.getVersion");
  console.log(JSON.stringify({passed:true,browser:version.result.product,viewports:["1280x900","360x800","1920x1080"],checks:["rendering","overflow","jurisdiction","year range","national carrier scope","operation category","source switching","unobserved inspections","partial month","calendar denominator","accessible table","keyboard reset","invalid range correction","tooltips","keyboard table focus","missing export","malformed export"]},null,2));
})().catch(e=>{console.error(e);process.exitCode=1;}).finally(()=>{socket?.close();chrome?.kill();server.close();});
