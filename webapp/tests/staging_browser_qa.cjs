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
for(let i=0;i<80;i++){if(await ev('document.readyState==="complete" && !!document.querySelector("#prompt")'))break;await delay(100)}
check(await ev('document.querySelector("#send").disabled'), 'Empty composer disabled');
check(await ev('document.documentElement.scrollWidth<=innerWidth'), 'RTL no overflow');
check(await ev('!document.body.innerText.includes("EADL")&&!document.documentElement.outerHTML.includes("icon-192.png")'), 'No internal review or obsolete icon');
await shot('fa-desktop');
check(await ev('(()=>{const e=document.querySelector("#language");e.value="en";e.dispatchEvent(new Event("change"));return document.documentElement.dir==="ltr"&&document.querySelector("h1").innerText.includes("working")})()'), 'English LTR');
check(await ev('document.documentElement.scrollWidth<=innerWidth'), 'LTR no overflow');await shot('en-desktop');
check(await ev('document.querySelector("[data-example-en]").click();!document.querySelector("#send").disabled'), 'Example input');
check(await ev('document.querySelector("#send").click();document.querySelectorAll("#messages .message").length===2'), 'Local message');
check(await ev('document.querySelector("#new-chat").click();!document.querySelector("#welcome").hidden'), 'New chat');
check(await ev('(()=>{const d=new DataTransfer();d.items.add(new File(["synthetic"],"sample.txt",{type:"text/plain"}));d.items.add(new File([new Uint8Array([137,80,78,71])],"sample.png",{type:"image/png"}));const f=document.querySelector("#file");f.files=d.files;f.dispatchEvent(new Event("change"));return document.querySelectorAll("#attachments .file-chip").length===2&&!document.querySelector("#send").disabled})()'), 'Attach document and image');
check(await ev('document.querySelector("#send").click();document.querySelectorAll("#messages .file-chip").length===2'), 'Send attachments locally');
check(await ev('document.querySelector("#settings").click();document.querySelector("#preferences").open'), 'Settings modal opens');
for(const key of ['dark','graphite','sage','sand','light'])check(await ev('(()=>{const e=document.querySelector("#theme");e.value="'+key+'";e.dispatchEvent(new Event("change"));return document.documentElement.dataset.theme==="'+key+'"})()'), 'Theme '+key);
check(await ev('document.querySelector("#request").click();!document.querySelector("#request-text").hidden'), 'Professional request draft');
check(await ev('document.querySelector("#close-settings").click();!document.querySelector("#preferences").open'), 'Settings closes');
check(await ev('document.querySelector("#details").click();!document.querySelector("#drawer").hidden'), 'Evidence drawer');
await size(390,844,true);await send('Page.reload');await delay(500);
check(await ev('document.documentElement.scrollWidth<=innerWidth'), 'Mobile no overflow');await shot('mobile-fa');
check(await ev('document.querySelector("#menu").click();document.querySelector("#sidebar").classList.contains("open")'), 'Mobile navigation');
check(await ev('document.querySelector("#new-chat").click();!document.querySelector("#sidebar").classList.contains("open")'), 'Mobile nav close');
check(errors.length===0, 'No JavaScript exceptions');check(external.length===0, 'No external HTTP requests');console.log('TOTAL '+passes+' PASS');
}catch(e){console.error(e);process.exitCode=1}finally{if(ws?.readyState===WebSocket.OPEN){try{await send('Browser.close')}catch{}ws.close()}proc.kill()}})();