// Read the private sheet written by remote-timer-lock/google/Code.gs.
function hubTimerLock_(query) {
  const props = PropertiesService.getScriptProperties();
  const id = props.getProperty('TIMERLOCK_SHEET_ID');
  const url = (props.getProperty('TIMERLOCK_URL') || '').trim();
  const link = /^https:\/\/[a-z0-9.-]+\.ts\.net(:[0-9]{1,5})?\/?$/i.test(url) ? url : '';
  if (!id) return {link, reports: [], configured: false};
  const book = SpreadsheetApp.openById(id);
  const sheet = book.getSheetByName('Errors');
  const count = sheet ? Math.min(100, sheet.getLastRow() - 1) : 0;
  const rows = count > 0 ? sheet.getRange(2, 1, count, 11).getValues() : [];
  const names = {}, namedAt = {};
  function remember(at,device,name) {
    if (at instanceof Date && /^[a-f0-9]{24}$/.test(device) && typeof name === 'string' &&
        name.trim() && (!names[device] || at.getTime() >= namedAt[device])) {
      names[device] = name.trim().slice(0,64);
      namedAt[device] = at.getTime();
    }
  }
  for (const row of rows) remember(row[0],row[1],row[8]);
  const reports = rows.filter(row => row[5] !== 'network' && row[0] instanceof Date && row[4] instanceof Date &&
      /^[a-f0-9]{24}$/.test(row[1]) && /^[a-f0-9]{32}$/.test(row[7]))
    .map(([received, device, platform, version, at, code, detail, , repeats, context]) => ({
      repeats:Number(repeats)||1, context:String(context||""),
      received: received.getTime(), device, platform, version: String(version),
      at: at.getTime(), code: String(code), detail: Number(detail) || 0
    })).sort((a,b) => b.received - a.received);
  const usage = book.getSheetByName('Usage');
  const period = query && query.period || '';
  if (typeof period !== 'string' || (period && !/^\d{4}(-\d{2}(-\d{2})?)?$/.test(period)))
    throw Error('Kỳ thống kê không hợp lệ');
  const aggregate = !!(query && query.aggregate);
  const runs = [], groups = new Map(), devices = new Set();
  const latest = new Map();
  const last = usage ? usage.getLastRow() : 0;
  const dayOf = at => new Date(at.getTime()+7*3600000).toISOString().slice(0,10);
  const pages = new Set();
  // Locate the latest day independently for each device from the two narrow columns.
  if (!aggregate && last > 1) {
    const index = usage.getRange(2,1,last-1,2).getValues();
    const labels = usage.getRange(2,12,last-1,1).getValues();
    index.forEach(([at,device],i)=>remember(at,device,labels[i][0]));
    for (const [at,device] of index) {
      if (!(at instanceof Date) || !/^[a-f0-9]{24}$/.test(device)) continue;
      devices.add(device);
      const day = dayOf(at);
      if (!latest.has(device) || day > latest.get(device)) latest.set(device,day);
    }
    index.forEach(([at,device],i)=>{
      if (at instanceof Date && dayOf(at)===(period || latest.get(device))) pages.add(Math.floor(i/500));
    });
  }
  // Reduce each page in Apps Script. Never send the full archive to the browser.
  for (let start = 2; start <= last; start += 500) {
    if (!aggregate && !pages.has((start-2)/500)) continue;
    for (const row of usage.getRange(start,1,Math.min(500,last-start+1),12).getValues()) {
      const [at, device, platform, , run, , , json, source, minutes, daily] = row;
      if (!(at instanceof Date) || !/^[a-f0-9]{24}$/.test(device) || !/^[a-f0-9]{32}$/.test(run)) continue;
      devices.add(device);
      remember(at,device,row[11]);
      const date = dayOf(at);
      if (!aggregate) {
        if (date !== (period || latest.get(device))) continue;
        let apps;
        try { apps = JSON.parse(json); } catch (_) { continue; }
        if (!Array.isArray(apps) || !apps.length || !apps.every(pair => Array.isArray(pair) &&
            typeof pair[0] === 'string' && Number.isSafeInteger(pair[1]) && pair[1] > 0)) continue;
        runs.push({at:at.getTime(), device, platform, run, apps, source:String(source), minutes:Number(minutes)});
        continue;
      }
      const days = daily ? JSON.parse(daily) : {[date]:JSON.parse(json)};
      for (const [day,apps] of Object.entries(days)) {
        if (!day.startsWith(period)) continue;
        if (!groups.has(device)) groups.set(device, new Map());
        const group = groups.get(device);
        for (const [name,ms] of apps) {
          if (typeof name !== 'string' || !Number.isSafeInteger(ms) || ms <= 0) continue;
          group.set(name,(group.get(name)||0)+ms);
        }
      }
    }
  }
  runs.sort((a,b)=>b.at-a.at);
  const totals = Array.from(groups, ([device,apps])=>({device,apps:[...apps]}));
  // Stable public keys keep raw device IDs out of browser responses.
  const ids = [...new Set([...devices,...reports.map(r=>r.device)])].sort();
  const keys = new Map(), labels = {}, counts = new Map();
  for (const device of ids) {
    const hash = Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256,device);
    const key = Utilities.base64EncodeWebSafe(hash).slice(0,16);
    keys.set(device,key);
    const name = names[device] && names[device] !== device ? names[device] : 'Thiết bị';
    const order = (counts.get(name)||0)+1;
    counts.set(name,order);
    labels[key] = name + (order>1 || name==='Thiết bị' ? ' '+order : '');
  }
  const publicRows = list => list.map(r=>({...r,device:keys.get(r.device)}));
  const summary = reports.map(r=>({device:keys.get(r.device),critical:
    ['usage_overrun','process_exit','accessibility_disconnect','timer_restore','overlay_attach'].includes(r.code) &&
    Date.now()-r.received < 86400000}));
  return {link,names:labels,summary,reports:query && !query.errors ? [] : publicRows(reports),
    runs:publicRows(runs),totals:publicRows(totals),devices:[...keys.values()],aggregate,period,configured:true};
}
