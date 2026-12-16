// Run from control-panel with jsdom 24 on NODE_PATH. All HTTP responses are fixtures.
const {JSDOM}=require("jsdom"), fs=require("fs"), assert=require("assert");
const dom=new JSDOM(fs.readFileSync("static/index.html","utf8"),{url:"https://example.org",runScripts:"dangerously",pretendToBeVisual:true});
const w=dom.window,d=w.document, errors=[],calls=[];
w.addEventListener('error',e=>errors.push(e.message));
let cfg={schema:1,complete:false,modes:{asf:"on",adguard:"on",tailscale:"on",router:"on",nas:"off",backup:"on",monitor:"on",optimization:"on",vnstat:"on"},network:{ip:"192.168.31.159",prefix:24,mac:"",ssh_port:22,web_port:80,https:false,wol_port:9,router:"",tail_ip:""}};
Object.assign(w,{structuredClone,scrollTo:()=>{},matchMedia:()=>({matches:false}),fetch:async(path,opts={})=>{
 calls.push(path);
 if(opts.method==="POST"&&path==="/api/modules")cfg=JSON.parse(opts.body);
 const data={"/api/session":{csrf:"secret",username:"user"},"/api/modules":{config:cfg,available:Object.keys(cfg.modes)},"/api/resources":{cpu:{cores:{}},ram:{},thermal:[],zram:[],addresses:[],services:{},activity:{},home_server:{}},"/api/nas":{reachable:false,wake_ready:true}}[path]||{};
 return {ok:true,status:200,json:async()=>data}
}});
for(const name of ["dashboard","modules","admin"]){let tag=d.createElement("script");tag.textContent=fs.readFileSync("static/"+name+".js","utf8");d.body.append(tag)}
const wait=()=>new Promise(r=>setTimeout(r,35)),q=s=>d.querySelector(s);
(async()=>{await wait();assert(!q("#module-manager").hidden);
for(const mode of ["on","off"]){
 let sel=[...d.querySelectorAll("#module-manager label")].find(e=>e.textContent.includes("OMV NAS")).querySelector("select");
 sel.value=mode;sel.dispatchEvent(new w.Event("change"));q("#module-manager button").click();await wait();
 assert.equal(q("#nas-card").hidden,mode==="off");assert.equal(!!q('[data-page="nas"]'),mode==="on");
 if(mode==="on"){for(const id of ["nas","asf","adguard","router","tailscale","modules"]){q('[data-page="'+id+'"]').click();await wait();assert(!q("#page-header").hidden)}}
}
assert(!errors.length);assert(calls.includes("/api/nas"));console.log("PASS")})().catch(e=>{console.error(e);process.exitCode=1}).finally(()=>{console.log(errors,calls);w.close()})
