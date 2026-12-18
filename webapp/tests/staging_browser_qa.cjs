// Local browser regression for the isolated staging shell; no clinical services.
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const {spawn}=require('node:child_process');
const chrome='C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
const profile=fs.mkdtempSync(path.join(os.tmpdir(),'oligo-staging-ui-'));
const proc=spawn(chrome,['--headless=new','--disable-gpu','--no-first-run','--no-default-browser-check','--remote-debugging-address=127.0.0.1','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'],{stdio:'ignore',windowsHide:true});
const delay=ms=>new Promise(r=>setTimeout(r,ms));let ws,seq=0,pending=new Map(),errors=[],external=[],passes=0;
function check(ok,label){if(!ok)throw Error(label);console.log('PASS '+label);passes++}
function send(method,params={}){const id=++seq;return new Promise((res,rej)=>{const timer=setTimeout(()=>{pending.delete(id);rej(Error('CDP timeout '+method))},10000);pending.set(id,{resolve:v=>{clearTimeout(timer);res(v)},reject:v=>{clearTimeout(timer);rej(v)}});ws.send(JSON.stringify({id,method,params}))})}
async function ev(expression){const r=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error('JS evaluation error');return r.result.value}
async function shot(name){const r=await send('Page.captureScreenshot',{format:'png'});const out=path.join(profile,name+'.png');fs.writeFileSync(out,Buffer.from(r.data,'base64'));console.log('SCREENSHOT '+out)}
(async()=>{try{
let port;for(let i=0;i<100;i++){try{port=Number(fs.readFileSync(path.join(profile,'DevToolsActivePort'),'utf8').split(/\r?\n/)[0]);if(port)break}catch{}await delay(100)}
if(!port)throw Error('Chrome unavailable');const tabs=await(await fetch('http://127.0.0.1:'+port+'/json/list')).json();ws=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl);
await new Promise((res,rej)=>{ws.addEventListener('open',res,{once:true});ws.addEventListener('error',rej,{once:true})});
ws.addEventListener('message',e=>{const m=JSON.parse(e.data);if(m.id){const h=pending.get(m.id);if(h){pending.delete(m.id);m.error?h.reject(Error(JSON.stringify(m.error))):h.resolve(m.result)}}if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails.text);if(m.method==='Network.requestWillBeSent'&&/^https?:/.test(m.params.request.url)&&!m.params.request.url.startsWith('http://127.0.0.1:8769/'))external.push(m.params.request.url)});
await send('Runtime.enable');await send('Page.enable');await send('Network.enable');
const size=async(width,height,mobile)=>send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile});
await size(1440,900,false);await send('Page.navigate',{url:'http://127.0.0.1:8769/'});
for(let i=0;i<80;i++){if(await ev('document.readyState==="complete" && !!document.querySelector("#domains")'))break;await delay(100)}
check(await ev('document.querySelector("#message-input").disabled'), 'Clinical input disabled');
check(await ev('document.documentElement.scrollWidth<=innerWidth'), 'Desktop no horizontal overflow');
check(await ev('(()=>{const a=document.querySelector(".rail").getBoundingClientRect(),b=document.querySelector(".content").getBoundingClientRect(),c=document.querySelector(".inspector").getBoundingClientRect();return a.left>=b.right-1&&b.left>=c.right-1&&a.right<=innerWidth})()'), 'RTL columns not overlapping');
await shot('desktop');
check(await ev('document.querySelector("[data-domain=chemistry]").click();document.querySelector("#selected-domain").textContent==="بیوشیمی بالینی"'), 'Domain selection updates inspector');
check(await ev('document.querySelector("#tab-eadl").click();document.querySelector("#tab-eadl").getAttribute("aria-selected")==="true"'), 'EADL tab');
check(await ev('document.querySelector("#close-inspector").click();document.querySelector("#inspector").hidden'), 'Inspector closes');
check(await ev('document.querySelector("#inspect").click();!document.querySelector("#inspector").hidden'), 'Inspector opens');
for(const key of ['history','favorites','references','eadl','settings','status','workspace'])check(await ev('document.querySelector("[data-page='+key+']").click();document.querySelector("[data-page='+key+']").getAttribute("aria-current")==="page"'), 'Navigation '+key);
check(await ev('document.querySelector("#theme").click();document.documentElement.dataset.theme==="dark"'), 'Dark mode');await shot('dark');
await size(390,844,true);await send('Page.reload');await delay(350);
check(await ev('document.documentElement.scrollWidth<=innerWidth'), 'Mobile no horizontal overflow');
check(await ev('document.querySelector("#inspector").hidden'), 'Mobile inspector initially closed');
check(await ev('document.querySelector("#menu").click();document.querySelector("#rail").classList.contains("open")'), 'Mobile menu opens');
check(await ev('document.querySelector("[data-page=workspace]").click();!document.querySelector("#rail").classList.contains("open")'), 'Mobile menu closes');
check(await ev('document.querySelector("#inspect").click();!document.querySelector("#inspector").hidden&&document.documentElement.scrollWidth<=innerWidth'), 'Mobile details no overflow');
await shot('mobile');check(errors.length===0, 'No JavaScript exceptions');check(external.length===0, 'No external HTTP requests');console.log('TOTAL '+passes+' PASS');
}catch(e){console.error(e);process.exitCode=1}finally{if(ws?.readyState===WebSocket.OPEN){try{await send('Browser.close')}catch{}ws.close()}proc.kill()}})();