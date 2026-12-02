// Vietnam uses UTC+07:00 throughout the year.
function db_(){return SpreadsheetApp.openById(PropertiesService.getScriptProperties().getProperty('SHEET_ID'));}
function rows_(sheet){return sheet.getLastRow()>1 ? sheet.getRange(2,1,sheet.getLastRow()-1,sheet.getLastColumn()).getValues() : [];}
function day_(at){return new Date((at+7*3600)*1000).toISOString().slice(0,10);}
function locked_(fn){
  const lock=LockService.getScriptLock();
  lock.waitLock(20000);
  try{return fn();}finally{try{SpreadsheetApp.flush();}finally{lock.releaseLock();}}
}
function setup(){
  locked_(()=>{
    const db=db_();
    const headers={HISTORY:['key','device','at','metrics','asf'],DAILY:['key','device','day','summary'],
      SETTINGS:['device','email','tempMax','staleMinutes'],EVENTS:['time','device','condition','state']};
    for(const [name,head] of Object.entries(headers)){
      const sh=db.getSheetByName(name)||db.insertSheet(name);
      if(!sh.getLastRow())sh.appendRow(head);
    }
    db.getSheetByName('DAILY').getRange('C:C').setNumberFormat('@');
    for(const [handler,minutes] of [['maintenance',60],['alerts',5]]){
      if(!ScriptApp.getProjectTriggers().some(t=>t.getHandlerFunction()===handler)){
        const t=ScriptApp.newTrigger(handler).timeBased();
        (minutes===60?t.everyHours(1):t.everyMinutes(minutes)).create();
      }
    }
  });
}
function doPost(event){
  let reply={ok:false};
  try{
    check_(event.postData.contents.length<100000);
    const e=JSON.parse(event.postData.contents);
    const s=verify_(e,Math.floor(Date.now()/1000),PropertiesService.getScriptProperties().getProperty('KEY_'+e.device));
    const asf=JSON.stringify(s.asf);
    check_(asf.length<=49000);
    locked_(()=>{
      const sh=db_().getSheetByName('HISTORY'), key=s.device+'/'+s.id;
      const hit=sh.getRange('A:A').createTextFinder(key).matchEntireCell(true).matchCase(true).findNext();
      if(!hit)sh.appendRow([key,s.device,s.at,JSON.stringify(s.metrics),asf]);
      else {
        const row=sh.getRange(hit.getRow(),3,1,3).getValues()[0];
        check_(row[0]===s.at && row[1]===JSON.stringify(s.metrics) && row[2]===asf);
      }
    });
    reply={ok:true,id:s.id};
  }catch(_){}
  return ContentService.createTextOutput(JSON.stringify(reply)).setMimeType(ContentService.MimeType.JSON);
}
function maintenance(){
  locked_(()=>{
    const db=db_(), hist=db.getSheetByName('HISTORY'), daily=db.getSheetByName('DAILY');
    const cutoff=day_(Date.now()/1000-30*86400);
    if(hist.getLastRow()<2)return;
    const meta=hist.getRange(2,2,hist.getLastRow()-1,2).getValues();
    const days=meta.map(r=>day_(r[1]));
    const oldest=days.reduce((a,d)=>d<a?d:a,cutoff);
    if(oldest>=cutoff)return;
    const groups=new Map(), indexes=[];
    meta.forEach(([device],i)=>{
      if(days[i]!==oldest)return;
      indexes.push(i+2);
      if(!groups.has(device))groups.set(device,[]);
      groups.get(device).push(i+2);
    });
    // Store complete day before deleting. Persist the deletion phase across interruptions.
    const prop=PropertiesService.getScriptProperties(), marker='archived_'+oldest;
    if(!prop.getProperty(marker)){
      const start=indexes[0], end=indexes[indexes.length-1];
      const values=hist.getRange(start,4,end-start+1,1).getValues();
      for(const [device,ids] of groups){
        const summary={samples:ids.length,metrics:{}};
        ids.forEach(i=>{
          const m=JSON.parse(values[i-start][0]);
          METRICS.forEach(k=>{
            if(m[k]===null || m[k]===undefined)return;
            const a=summary.metrics[k]||(summary.metrics[k]={sum:0,n:0,min:m[k],max:m[k]});
            a.sum+=m[k]; a.n++; a.min=Math.min(a.min,m[k]); a.max=Math.max(a.max,m[k]);
          });
        });
        const key=device+'/'+oldest;
        const hit=daily.getRange('A:A').createTextFinder(key).matchEntireCell(true).matchCase(true).findNext();
        daily.getRange(hit?hit.getRow():daily.getLastRow()+1,1,1,4).setValues([[key,device,oldest,JSON.stringify(summary)]]);
      }
      SpreadsheetApp.flush();
      prop.setProperty(marker,'1');
    }
    for(let j=indexes.length-1;j>=0;){
      const last=indexes[j];
      let first=last;
      while(j>0 && indexes[j-1]===first-1){first--;j--;}
      hist.deleteRows(first,last-first+1);j--;
    }
    SpreadsheetApp.flush();
    prop.deleteProperty(marker);
  });
}
function alerts(){
  locked_(()=>{
    const db=db_(), hist=db.getSheetByName('HISTORY'), ev=db.getSheetByName('EVENTS');
    const latest=new Map();
    if(hist.getLastRow()>1)hist.getRange(2,2,hist.getLastRow()-1,2).getValues().forEach(([d,t],i)=>{
      if(!latest.has(d)||latest.get(d).t<t)latest.set(d,{t,row:i+2});
    });
    const states=new Map();
    rows_(ev).forEach(([,d,k,v])=>states.set(d+'/'+k,v));
    rows_(db.getSheetByName('SETTINGS')).forEach(([d,email,temp,minutes])=>{
      if(!email)return;
      const last=latest.get(d);
      const conditions={};
      if(minutes>0)conditions['Mất dữ liệu']=!last||Date.now()/1000-last.t>minutes*60;
      if(last){
        const [m,a]=hist.getRange(last.row,4,1,2).getValues()[0].map(x=>JSON.parse(x));
        if(temp!=='' && m.temp!==null)conditions['Nhiệt độ cao']=m.temp>=Number(temp);
        conditions['ASF IPC']=a.Version===null||a.bots===null;
        if(PropertiesService.getScriptProperties().getProperty('HOME_DNS_ALERT_'+d)==='true' && [0,1].includes(m.dnsAvailable))conditions['AdGuard DNS TCP']=m.dnsAvailable===0;
      }
      Object.entries(conditions).forEach(([k,bad])=>{
        const state=bad?'Cảnh báo':'Phục hồi', key=d+'/'+k;
        if((states.get(key)||'Phục hồi')===state)return;
        MailApp.sendEmail(String(email),'TX3 · '+d+' · '+state,k);
        ev.appendRow([new Date(),d,k,state]);states.set(key,state);
      });
    });
  });
}
