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
assert.deepEqual(targets,['top','tx3','timerlock','cr8806']);
const offsets=targets.map(id=>html.indexOf('id="page-'+id+'"'));
assert.ok(offsets[0]>=0 && offsets[0]<offsets[1] && offsets[1]<offsets[2] && offsets[2]<offsets[3]);
new vm.Script(html.split('<script>')[1].split('</script>')[0]);
const elements={};
const ui=vm.createContext({
  $:id=>elements[id]??={style:{},value:'',replaceChildren(){}},
  Option:class {},chart(){},state:{},esc:s=>String(s).replaceAll('<','&lt;')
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
assert.match(elements['matrix-head'].innerHTML,/Poco X3.*Lenovo Pad/);
assert.match(elements['timer-usage-body'].innerHTML,/8 phút 45 giây/);
elements['timer-device'].value=stats('2026').devices[1];
ui.renderTimer(stats('2026'));
assert.doesNotMatch(elements['timer-usage-body'].innerHTML,/8 phút 45 giây/);
console.log('Daily, monthly and yearly totals across 522 runs and two devices passed');

assert.ok(!JSON.stringify(stats('2026')).includes('1'.repeat(24)));
assert.match(elements['timer-usage-body'].innerHTML,/9 giây/);
assert.match(elements['matrix-head'].innerHTML,/Lenovo Pad/);
const trend=(range,anchor)=>ctx.hubData('timerlock',{aggregate:true,period:'2026',range,anchor});
const week=trend('7','2027-01-01');
assert.equal(week.axis.length,7);
assert.equal(week.trends[0].apps[0][1][5],5000);
assert.equal(week.trends[0].apps[0][1][6],2000);
assert.equal(trend('30','2026-12-31').axis.length,30);
assert.equal(trend('month','2028-02-01').axis.length,29);
assert.equal(trend('year','2026-12-30').trends[0].apps[0][1][11],525000);
assert.throws(()=>trend('invalid','2026-12-31'));
const items=[{device:'a',apps:Array.from({length:7},(_,i)=>['App '+i,[60000*(i+1)]])},
  {device:'b',apps:[['App 0',[600000]]]}];
const all=ui.usageSeries(items,['day'],'');
assert.equal(all.apps.length,6);
assert.equal(all.apps[0][0],'App 0');
assert.equal(all.apps[5][1][0],5);
const filtered=ui.usageSeries(items,['day'],'a');
assert.equal(filtered.apps[0][0],'App 6');
assert.equal(filtered.apps[5][1][0],3);
assert.equal(filtered.devices.length,2);
console.log('Trend buckets, filters, top five and remainder passed');
const now=new Date(), day=new Date(now.getTime()+7*3600000).toISOString().slice(0,10);
for(const id of ['a','b']){
  archive.push([now,'3'.repeat(24),'android','1',id.repeat(32),'1',60000,'[["App",60000]]','20',5,'','Tablet']);
}
const quick=ctx.hubData('timerlock',{range:'7',anchor:day,history:true,period:day,aggregate:true});
const tablet=quick.trends.find(t=>quick.names[t.device]==='Tablet');
assert.equal(tablet.minutes,5);
assert.equal(tablet.runs,2);
assert.equal(tablet.week[6],120000);
assert.equal(quick.history.filter(r=>r.device===tablet.device).length,2);
console.log('Restored runs count one grant and retain both usage entries');

const registry={getLastRow:()=>3,getRange:()=>({getValues:()=>[
  ['1'.repeat(24),'Tablet A'],['4'.repeat(24),'Desktop B']]})};
ctx.SpreadsheetApp.openById=()=>({getSheetByName:name=>({Usage:usageSheet,Devices:registry})[name]});
const named=stats('2026');
assert.equal(named.names[named.totals[0].device],'Tablet A');
assert.ok(Object.values(named.names).includes('Desktop B'));
assert.ok(!JSON.stringify(named).includes('4'.repeat(24)));
console.log('Registry overrides historical names and lists offline devices');

const breakdown=ui.appBreakdown(items);
assert.equal(breakdown.labels.length,7);
assert.equal(breakdown.labels[0],'App 0');
assert.equal(breakdown.series[0][1][0],1);
assert.equal(breakdown.series[1][1][0],10);
assert.equal(breakdown.series[1][1][1],null);
assert.equal(ui.appColor('YouTube Kids'),ui.appColor('YouTube'));
assert.notEqual(ui.appColor('Chrome'),ui.appColor('Brave'));
assert.ok(!ui.appLabel('<img>').includes('<img>'));
console.log('Horizontal per-device totals and brand colors passed');
vm.runInContext(html.slice(html.indexOf('const chartPalettes='),html.indexOf('function chart(id,')),ui);
for(const light of [true,false]){
  for(let i=0;i<10;i++){
    const color=ui.chartColor('devicechart',i,'',light);
    assert.equal(ui.chartColor('appbars',i,'',light),color);
    assert.equal(ui.chartColor('timerweek',i,'',light),color);
  }
  const seen=new Set();
  for(const id of ['wanweek','trafficchart','txchart','crchart','devicechart']){
    const palette=vm.runInContext('chartPalettes.'+id,ui)[light?0:1];
    palette.forEach((_,i)=>{
      const color=ui.chartColor(id,i,'',light);
      assert.ok(!seen.has(color));
      seen.add(color);
      const rgb=color.match(/[0-9a-f]{2}/gi).map(v=>parseInt(v,16)/255);
      const lum=rgb.map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4)
        .reduce((s,v,i)=>s+v*[.2126,.7152,.0722][i],0);
      assert.ok((light?1.05/(lum+.05):(lum+.05)/.064)>=3,color);
    });
  }
  assert.equal(ui.chartColor('appchart',0,'YouTube',light),ui.appColor('YouTube'));
}
console.log('Unique palettes and panel contrast passed');

const ranked=ui.appBreakdown([{device:'a',apps:Array.from({length:10},(_,i)=>['App '+i,[60000*(i+1)]])}]);
assert.equal(ranked.labels.length,7);
assert.equal(ranked.labels[0],'App 9');
assert.equal(ranked.labels[6],'App 3');
assert.ok(html.indexOf('id="devicechart"')<html.indexOf('id="appbars"') && html.indexOf('id="appbars"')<html.indexOf('id="appchart"'));
