const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const read = file => fs.readFileSync(__dirname+'/../apps/'+file,'utf8');
const props = {OWNER_EMAIL:'owner@example.invalid'};
let email = props.OWNER_EMAIL, sheet = null;
const ctx = vm.createContext({
  Date, Utilities:{DigestAlgorithm:{SHA_256:'sha256'},computeDigest:(alg,s)=>require('crypto').createHash(alg).update(s).digest(),base64EncodeWebSafe:b=>b.toString('base64url')},
  Session:{getActiveUser:()=>({getEmail:()=>email})},
  PropertiesService:{getScriptProperties:()=>({getProperty:key=>props[key]})},
  SpreadsheetApp:{openById:()=>({getSheetByName:name=>name==='Errors'?sheet:null})}
});
vm.runInContext(read('Config.gs')+'\n'+read('TimerLock.gs'),ctx);
const enabled = () => ctx.hubModules().some(m=>m.id==='timerlock');
assert.equal(enabled(),false);
props.TIMERLOCK_URL='javascript:alert(1)';
assert.equal(ctx.hubData('timerlock').link,'');
props.TIMERLOCK_URL='https://example.test.ts.net:8443';
assert.equal(ctx.hubData('timerlock').link,props.TIMERLOCK_URL);
props.TIMERLOCK_SHEET_ID='test';
assert.equal(enabled(),true);
assert.equal(ctx.hubData('timerlock').reports.length,0);
sheet={getLastRow:()=>120,getRange:(start,col,n,width)=>{
  assert.deepEqual([start,col,n,width],[2,1,100,11]);
  return {getValues:()=>Array.from({length:n},(_,i)=>[new Date(i),String(i%2).repeat(24),
    'android','<img>',new Date(i),'process_exit',6,'a'.repeat(32)])};
}};
const data=ctx.hubData('timerlock');
assert.equal(data.reports.length,100);
assert.equal(data.reports[0].received,99);
props.TIMERLOCK_ENABLED='false';
assert.equal(enabled(),false);
assert.throws(()=>ctx.hubData('timerlock'));
delete props.TIMERLOCK_ENABLED;
email='';
assert.throws(()=>ctx.hubData('timerlock'));
assert.throws(()=>ctx.hubModules());
const html=read('Hub.html');
const targets=[...html.matchAll(/<button [^>]*data-target="([^"]+)"/g)].map(m=>m[1]);
assert.deepEqual(targets,['top','timerlock','history']);
const offsets=targets.map(id=>html.indexOf('id="'+id+'"'));
assert.ok(offsets[0]>=0 && offsets[0]<offsets[1] && offsets[1]<offsets[2]);
new vm.Script(html.split('<script>')[1].split('</script>')[0]);
const elements={};
const ui=vm.createContext({
  $:id=>elements[id]??={value:'',replaceChildren(){}},
  Option:class {},state:{},esc:s=>String(s).replaceAll('<','&lt;')
});
vm.runInContext(html.slice(html.indexOf('const timerLabels'),html.indexOf('function render(id,d)')),ui);
ui.renderTimer(data);
assert.ok(!elements['timer-body'].innerHTML.includes('<img>'));
assert.match(elements['timer-body'].innerHTML,/Không phản hồi/);
elements['timer-device'].value=data.devices[1];
ui.renderTimer(data);
assert.equal(elements['timer-body'].innerHTML.split('<tr>').length-1,50);
console.log('Timer Lock module checks passed');
email = props.OWNER_EMAIL;
const usageSheet = {getLastRow:()=>3,getRange:()=>({getValues:()=>[
  [new Date(5000),'2'.repeat(24),'android','1','c'.repeat(32),'12',300000,'[["<img>",120000],["B",180000]]','7',5],
  [new Date(4000),'2'.repeat(24),'android','1','d'.repeat(32),'11',600000,'[["B",600000]]','6',10]
]})};
ctx.SpreadsheetApp.openById=()=>({getSheetByName:name=>name==='Usage'?usageSheet:null});
const usageData=ctx.hubData('timerlock');
assert.equal(usageData.runs.length,2);
elements['timer-device'].value='';
ui.renderTimer(usageData);
assert.match(elements['timer-usage-summary'].textContent,/5 phút 0 giây/);
assert.ok(!elements['timer-usage-body'].innerHTML.includes('<img>'));
elements['timer-run'].value=usageData.devices[0]+'/'+'d'.repeat(32);
ui.renderTimer(usageData);
assert.match(elements['timer-usage-summary'].textContent,/10 phút 0 giây/);
console.log('Separate usage sessions passed');
const archive = Array.from({length:520},(_,i)=>[
  new Date('2026-12-02T10:00:00Z'),'1'.repeat(24),'android','1',i.toString(16).padStart(32,'0'),
  '1',1000,'[["A",1000]]','5',5]);
archive.push([new Date('2026-12-31T17:00:01Z'),'1'.repeat(24),'android','1','e'.repeat(32),
  '5',7000,'[["A",7000]]','6',5,'{"2026-12-31":[["A",5000]],"2027-01-01":[["A",2000]]}']);
archive.push([new Date('2026-12-31T12:00:00Z'),'2'.repeat(24),'windows','1','f'.repeat(32),
  '7',9000,'[["A",9000]]','8',5]);
archive[520][11]='Poco X3';
archive[521][11]='Lenovo Pad';
usageSheet.getLastRow=()=>archive.length+1;
usageSheet.getRange=(row,col,n)=>({getValues:()=>archive.slice(row-2,row-2+n).map(r=>r.slice(col-1))});
const stats=period=>ctx.hubData('timerlock',{period,aggregate:true});
assert.equal(stats('2026-12-31').totals[0].apps[0][1],5000);
assert.equal(stats('2026-12').totals[0].apps[0][1],525000);
assert.equal(stats('2026').totals[1].apps[0][1],9000);
assert.equal(stats('2027').totals[0].apps[0][1],2000);
assert.equal(ctx.hubData('timerlock',{period:'2026-12-02'}).names[stats('2026').devices[0]],'Poco X3');
assert.equal(stats('2025').totals.length,0);
assert.equal(ctx.hubData('timerlock',{period:'2026-12-02'}).runs.length,520);
assert.equal(ctx.hubData('timerlock').runs.length,2);
assert.throws(()=>stats('garbage'));
elements['timer-device'].value='';
ui.renderTimer(stats('2026'));
assert.match(elements['timer-usage-body'].innerHTML,/Poco X3.*Lenovo Pad/);
assert.match(elements['timer-usage-body'].innerHTML,/8 phút 45 giây/);
elements['timer-device'].value=stats('2026').devices[1];
ui.renderTimer(stats('2026'));
assert.doesNotMatch(elements['timer-usage-body'].innerHTML,/8 phút 45 giây/);
console.log('Daily, monthly and yearly totals across 522 runs and two devices passed');

assert.ok(!JSON.stringify(stats('2026')).includes('1'.repeat(24)));
assert.match(elements['timer-usage-body'].innerHTML,/100%/);
assert.match(elements['timer-usage-body'].innerHTML,/Lenovo Pad/);
