// Exercise the two production scripts with an in-memory HISTORY and Apps Script adapters.
const fs=require('node:fs'), vm=require('node:vm'), crypto=require('node:crypto');
const assert=require('node:assert/strict'),{execFileSync}=require('node:child_process');
const secret='a'.repeat(64), now=Math.floor(Date.now()/1000), rows=[];
const sh={
  appendRow(row){rows.push(row);},
  getRange(a){if(typeof a==='number')return {getValues:()=>[rows[a-2].slice(2)]};
    return {createTextFinder(key){return {matchEntireCell(){return this},matchCase(){return this},
      findNext(){const i=rows.findIndex(r=>r[0]===key);return i<0?null:{getRow:()=>i+2}}}}};}
};
const ctx=vm.createContext({Utilities:{
  computeHmacSha256Signature:(m,k)=>Array.from(crypto.createHmac('sha256',k).update(m).digest()),
  base64Decode:b=>Buffer.from(b,'base64'),newBlob:b=>({getDataAsString:()=>b.toString()})},
  LockService:{getScriptLock:()=>({waitLock(){},releaseLock(){}})},
  SpreadsheetApp:{flush(){},openById:()=>({getSheetByName:()=>sh})},
  PropertiesService:{getScriptProperties:()=>({getProperty:k=>k==='KEY_tx3'?secret:null})},
  ContentService:{MimeType:{JSON:1},createTextOutput:s=>({setMimeType:()=>JSON.parse(s)})}});
for(const name of ['Protocol','Storage'])vm.runInContext(fs.readFileSync('apps/ingest/'+name+'.gs','utf8'),ctx);
const sample={device:'tx3',id:'b'.repeat(32),at:now,metrics:{},asf:{Version:null,ProcessStartTime:null,bots:null}};
for(const k of vm.runInContext('METRICS',ctx))sample.metrics[k]=null;
function sign(s,ts=now){
  return JSON.parse(execFileSync('python3',['-c',
    'import sys,json,collector; s,k,t=json.load(sys.stdin); print(json.dumps(collector.envelope(s,k,t)))'],
    {input:JSON.stringify([s,secret,ts]),encoding:'utf8'}));
}
const post=e=>ctx.doPost({postData:{contents:JSON.stringify(e)}});
const valid=sign(sample);
assert.equal(post({...valid,sig:'0'.repeat(64)}).ok,false);
assert.equal(post(valid).ok,true);
console.log('PASS Python HMAC accepted by Apps Script verifier; modified MAC rejected');
assert.equal(post(valid).ok,true);
assert.equal(rows.length,1);
assert.equal(post(sign(sample,now-301)).ok,false);
assert.equal(post(sign({...sample,metrics:{...sample.metrics,cpu:20}})).ok,false);
console.log('PASS replay, timestamp window, duplicate ID conflict');
for(const invalid of [{...sample,SteamID:'private'},{...sample,metrics:{...sample.metrics,cpu:'0'}},
  {...sample,asf:{...sample.asf,GlobalConfig:{}}}])assert.equal(post(sign(invalid)).ok,false);
assert.equal(rows.length,1);
console.log('PASS ingestion schema and privacy allowlist');

const game={AppID:7,GameName:'Fixture',CardsRemaining:2,HoursPlayed:1};
const bot={BotName:'Fixture',IsConnectedAndLoggedOn:true,NowFarming:false,Paused:false,
  CurrentGamesFarming:[],GamesToFarm:[game],TimeRemaining:'00:10:00',remaining:2};
const ag={aghRunning:1,aghQueries:4,aghBlocked:2,aghPercent:50,aghLatency:1.99};
const extended={...sample,id:'c'.repeat(32),metrics:{...sample.metrics,...ag},
  asf:{...sample.asf,Version:'1.2.3',bots:[bot]}};
assert.equal(post(sign(extended)).ok,true);
for(const change of [
  {asf:{...extended.asf,Version:'1'.repeat(33)+'.2.3'}},
  {asf:{...extended.asf,bots:[{...bot,TimeRemaining:'1'.repeat(33)}]}},
  {asf:{...extended.asf,bots:[{...bot,GamesToFarm:Array(513).fill({...game,GameName:null})}]}},
  {metrics:{...extended.metrics,aghPercent:101}},
])assert.equal(post(sign({...extended,...change})).ok,false);
console.log('PASS optional AdGuard scalars and ASF bounds');
