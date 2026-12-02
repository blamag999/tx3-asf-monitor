function hubCr8806Detail_(sheetId) {
  const ss = SpreadsheetApp.openById(sheetId);
  const raw = ss.getSheetByName('RawSamples'), daily = ss.getSheetByName('DailySummary'), monthly = ss.getSheetByName('MonthlySummary'), unverified = ss.getSheetByName('UnverifiedSamples');
  if (!raw || !daily || !monthly || !unverified) throw Error('Thiếu bảng CR8806');
  const props = PropertiesService.getScriptProperties();
  const tz = props.getProperty('CR8806_TRAFFIC_TIME_ZONE') || ss.getSpreadsheetTimeZone();
  const sheetDateText_ = (v, f) => v instanceof Date ? Utilities.formatDate(v, ss.getSpreadsheetTimeZone(), f) : String(v == null ? '' : v);
  const baselines = {};
  const metaId = props.getProperty('CR8806_BASELINE_SHEET_ID');
  if (metaId) {
    const meta = ss.getSheets().find(s => String(s.getSheetId()) === metaId);
    if (!meta) throw Error('Không tìm thấy metadata CR8806');
    if (meta.getLastRow()>1) meta.getRange(2,1,meta.getLastRow()-1,6).getValues().forEach(([day,rx,tx,approximate,needsReview,recompute])=>{
      if(recompute!==true) baselines[sheetDateText_(day,'yyyy-MM-dd')]={approximate,needs_review:needsReview};
    });
  } else {
    Object.assign(baselines, JSON.parse(props.getProperty('CR8806_BASELINE_DAYS') || '{}'));
  }
  const nowSec = Math.floor(Date.now() / 1000);

  let latest = null;
  const rawTrend = [];
  let connectionTrend = [];
  const rawLast = raw.getLastRow();
  if (rawLast > 1) {
    const start = Math.max(2, rawLast - 575);
    const rows = raw.getRange(start, 1, rawLast - start + 1, 19).getValues();
    for (let i = 0; i < rows.length; i++) {
      const r = rows[i];
      rawTrend.push({
        boot_id: String(r[1] || ''),
        ts: Number(r[2]) || 0,
        iso: sheetDateText_(r[3], 'yyyy-MM-dd HH:mm:ss'),
        time: sheetDateText_(r[3], 'yyyy-MM-dd HH:mm:ss').slice(11, 16),
        iface: String(r[5] || ''),
        cpu: Number(r[8]) || 0,
        ram: Number(r[9]) || 0,
        temp: parseFloat(r[10]) || 0,
        uptime: Number(r[11]) || 0,
        clients: Number(r[12]) || 0,
        wan_ip: String(r[13] || ''),
        compacted: Number(r[14]) || 0,
        wan_speed: r[16] === 'down' ? 'down' : (Number(r[16]) || null),
        ping_ms: r[17] === '' ? null : Number(r[17]),
        clients_band: String(r[18] || '')
      });
    }
    rawTrend.sort(function(a, b) { return a.ts - b.ts; });
    connectionTrend = rawTrend.filter(function(row) {
      return !row.compacted && row.ts >= nowSec - 86400 && row.ts <= nowSec;
    }).map(function(row) {
      return { ts: row.ts, time: row.time, ping_ms: row.ping_ms, clients_band: row.clients_band };
    });
    if (rawTrend.length > 96) rawTrend.splice(0, rawTrend.length - 96);
    // Pick latest non-compacted row for live hardware KPI if available
    let lastHw = rawTrend[rawTrend.length - 1];
    for (let k = rawTrend.length - 1; k >= 0; k--) {
      if (!rawTrend[k].compacted) { lastHw = rawTrend[k]; break; }
    }
    const newestTs = rawTrend[rawTrend.length - 1].ts;
    const ageMin = Math.max(0, Math.round((nowSec - newestTs) / 60));
    latest = {
      iso: lastHw.iso,
      age_min: ageMin,
      online: ageMin <= 45,
      iface: lastHw.iface,
      cpu: lastHw.cpu,
      ram_pct: lastHw.ram,
      temp_c: String(lastHw.temp),
      uptime: lastHw.uptime,
      clients: lastHw.clients,
      wan_ip: lastHw.wan_ip,
      wan_speed: lastHw.wan_speed,
      ping_ms: lastHw.ping_ms,
      clients_band: lastHw.clients_band
    };
  }

  const dailyList = [];
  const dLast = daily.getLastRow();
  if (dLast > 1) {
    const start = Math.max(2, dLast - 29);
    const rows = daily.getRange(start, 1, dLast - start + 1, 6).getValues();
    for (let i = 0; i < rows.length; i++) {
      const dk = sheetDateText_(rows[i][0], 'yyyy-MM-dd');
      const b = baselines[dk] || null;
      dailyList.push({
        date: dk,
        rx_gb: Number(rows[i][3]) || 0,
        tx_gb: Number(rows[i][4]) || 0,
        total_gb: Number(rows[i][5]) || 0,
        approximate: !!(b && b.approximate),
        needs_review: !!(b && b.needs_review)
      });
    }
    dailyList.sort(function(a, b) { return a.date.localeCompare(b.date); });
  }

  const monthlyList = [];
  const mLast = monthly.getLastRow();
  if (mLast > 1) {
    const start = Math.max(2, mLast - 11);
    const rows = monthly.getRange(start, 1, mLast - start + 1, 6).getValues();
    for (let i = 0; i < rows.length; i++) {
      monthlyList.push({ month: sheetDateText_(rows[i][0], 'yyyy-MM'), rx_gb: Number(rows[i][3]) || 0, tx_gb: Number(rows[i][4]) || 0, total_gb: Number(rows[i][5]) || 0 });
    }
    monthlyList.sort(function(a, b) { return a.month.localeCompare(b.month); });
  }

  const unverifiedCount = Math.max(0, unverified.getLastRow() - 1);
  const today = Utilities.formatDate(new Date(nowSec * 1000), tz, 'yyyy-MM-dd');
  return { latest, rawTrend, dailyList, monthlyList, unverifiedCount, today, connectionTrend };
}
