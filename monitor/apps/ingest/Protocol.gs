const METRICS = 'cpu load mhz temp ram ramTotal zram zramTotal disk diskTotal uptime rx tx asfMem'.split(' ');
const AGH_METRICS = 'aghRunning aghProtection aghQueries aghBlocked aghPercent aghLatency'.split(' ');
function check_(value) { if (!value) throw Error('invalid'); }
function keys_(o, keys) {
  check_(o && typeof o === 'object' && !Array.isArray(o));
  check_(Object.keys(o).length === keys.length && keys.every(k => Object.hasOwnProperty.call(o,k)));
}
function nullable_(x, test) { return x === null || test(x); }
function array_(max) { return x => Array.isArray(x) && x.length <= max; }
function count_(x) { return Number.isSafeInteger(x) && x >= 0; }
function label_(x) {
  return typeof x === 'string' && x.length <= 512 && !/[\x00-\x1f]/.test(x)
    && !/(?:\b\d{1,3}\.){3}\d{1,3}\b|\b\d{17}\b|(?:[a-f\d]{0,4}:){2,}[a-f\d]{0,4}/i.test(x);
}
function sample_(s, e, now) {
  keys_(s,['device','id','at','metrics','asf']);
  check_(s.device === e.device && s.id === e.id && count_(s.at) && s.at >= now-90000 && s.at <= now+300);
  const optional=['dnsAvailable',...AGH_METRICS].filter(k=>Object.hasOwnProperty.call(s.metrics,k));
  keys_(s.metrics,METRICS.concat(optional));
  AGH_METRICS.filter(k=>optional.includes(k)).forEach(k=>check_(nullable_(s.metrics[k],n=>
    Number.isFinite(n)&&n>=0&&(['aghRunning','aghProtection'].includes(k)?[0,1].includes(n):['aghQueries','aghBlocked'].includes(k)?count_(n):k==='aghPercent'?n<=100:true))));
  if(Object.hasOwnProperty.call(s.metrics,'dnsAvailable'))check_([0,1].includes(s.metrics.dnsAvailable));
  METRICS.forEach(k => check_(nullable_(s.metrics[k], n => Number.isFinite(n) && (k==='temp'||n>=0))));
  keys_(s.asf,['Version','ProcessStartTime','bots']);
  check_(nullable_(s.asf.Version,x=>typeof x==='string' && x.length<=32 && /^\d+(\.\d+){2,3}$/.test(x)));
  check_(nullable_(s.asf.ProcessStartTime,x=>typeof x==='string' && x.length<=64 && /^\d{4}-\d\d-\d\dT[\d:.+Z-]+$/.test(x)));
  check_(nullable_(s.asf.bots,array_(256)));
  (s.asf.bots||[]).forEach(b=>{
    keys_(b,['BotName','IsConnectedAndLoggedOn','NowFarming','Paused','CurrentGamesFarming','GamesToFarm','TimeRemaining','remaining']);
    check_(nullable_(b.BotName,label_) && nullable_(b.TimeRemaining,x=>typeof x==='string' && x.length<=32 && /^[\d.:]+$/.test(x)));
    ['IsConnectedAndLoggedOn','NowFarming','Paused'].forEach(k=>check_(nullable_(b[k],x=>typeof x==='boolean')));
    const cards=new Map();
    ['GamesToFarm','CurrentGamesFarming'].forEach(k=>{
      check_(nullable_(b[k],array_(512)));
      (b[k]||[]).forEach(g=>{
        keys_(g,['AppID','GameName','CardsRemaining','HoursPlayed']);
        check_(count_(g.AppID) && nullable_(g.GameName,label_) && nullable_(g.CardsRemaining,count_)
          && nullable_(g.HoursPlayed,n=>Number.isFinite(n)&&n>=0));
        cards.set(g.AppID,g.CardsRemaining);
      });
    });
    const counts=Array.from(cards.values());
    const remaining=b.GamesToFarm && b.CurrentGamesFarming && counts.every(count_) ?
      counts.reduce((a,n)=>a+n,0) : null;
    check_(b.remaining === (count_(remaining) ? remaining : null));
  });
}
function verify_(e, now, secret) {
  keys_(e,['device','id','ts','sig','payload']);
  check_(typeof e.device==='string' && /^[A-Za-z][\w-]{0,31}$/.test(e.device));
  check_(typeof e.id==='string' && /^[a-f0-9]{32}$/.test(e.id) && count_(e.ts) && Math.abs(now-e.ts)<=300);
  check_(typeof secret==='string' && /^[a-f0-9]{64}$/.test(secret));
  check_(typeof e.sig==='string' && /^[a-f0-9]{64}$/.test(e.sig) && typeof e.payload==='string');
  const mac=Utilities.computeHmacSha256Signature([e.device,e.ts,e.id,e.payload].join('.'),secret);
  let diff=0;
  mac.forEach((v,i)=>{diff |= (v&255)^parseInt(e.sig.slice(2*i,2*i+2),16);});
  check_(diff===0);
  const s=JSON.parse(Utilities.newBlob(Utilities.base64Decode(e.payload)).getDataAsString());
  sample_(s,e,now);
  return s;
}
