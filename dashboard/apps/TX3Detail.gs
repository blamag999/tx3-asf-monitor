function snapshot(device,days){
  hubOwner_();
  if(PropertiesService.getScriptProperties().getProperty('TX3_ENABLED')==='false')throw Error('Module đã tắt');
  if(![1,7,30].includes(days))throw Error('Khoảng thời gian không hợp lệ');
  const db=SpreadsheetApp.openById(PropertiesService.getScriptProperties().getProperty('TX3_SHEET_ID'));
  const h=db.getSheetByName('HISTORY'), daily=db.getSheetByName('DAILY');
  const rows=h.getLastRow()>1?h.getRange(2,2,h.getLastRow()-1,3).getValues():[];
  const archive=daily.getDataRange().getDisplayValues().slice(1);
  const devices=Array.from(new Set(rows.map(r=>r[0]).concat(archive.map(r=>r[1])))).sort();
  device=devices.includes(device)?device:devices[0];
  if(!device)return {devices};
  const now=Date.now()/1000, since=now-days*86400;
  const day=t=>new Date((t+7*3600)*1000).toISOString().slice(0,10);
  const periods=[day(now),day(now).slice(0,7),day(now).slice(0,4)];
  const net=periods.map(key=>({key,rx:null,tx:null,nrx:0,ntx:0}));
  function add(date,k,sum,n){
    if(n)net.filter(p=>date.startsWith(p.key)).forEach(p=>{p[k]=(p[k]??0)+sum;p['n'+k]+=n;});
  }
  const archived=new Set();
  archive.filter(r=>r[1]===device).forEach(r=>{
    archived.add(r[2]);
    const m=JSON.parse(r[3]).metrics;
    for(const k of ['rx','tx'])if(m[k])add(r[2],k,m[k].sum,m[k].n);
  });
  let latest=null,index;
  const points=[];
  rows.forEach(([d,t,raw],i)=>{
    if(d!==device)return;
    const m=JSON.parse(raw), date=day(t);
    if(!archived.has(date))for(const k of ['rx','tx'])if(m[k]!==null)add(date,k,m[k],1);
    if(t>=since)points.push([t,m.cpu,m.temp,typeof m.ram==='number'&&m.ramTotal>0?100*m.ram/m.ramTotal:null]);
    if(!latest||latest.t<t){latest={t,m};index=i+2;}
  });
  if(latest)latest.asf=JSON.parse(h.getRange(index,5).getValue());
  return {adguardEnabled:PropertiesService.getScriptProperties().getProperty('ADGUARD_ENABLED')==='true',devices,device,latest,net,points:points.sort((a,b)=>a[0]-b[0]),since,now};
}
