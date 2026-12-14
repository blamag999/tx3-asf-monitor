const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const read = file => fs.readFileSync(__dirname+'/../apps/'+file,'utf8');
const props = {OWNER_EMAIL:'owner@example.invalid'};
let email = props.OWNER_EMAIL, sheet = null;
const ctx = vm.createContext({
  Date,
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
  assert.deepEqual([start,col,n,width],[2,1,100,8]);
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
elements['timer-device'].value='1'.repeat(24);
ui.renderTimer(data);
assert.equal(elements['timer-body'].innerHTML.split('<tr>').length-1,50);
console.log('Timer Lock module checks passed');
