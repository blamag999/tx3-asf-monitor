// Read the private sheet written by remote-timer-lock/google/Code.gs.
function hubTimerLock_() {
  const props = PropertiesService.getScriptProperties();
  const id = props.getProperty('TIMERLOCK_SHEET_ID');
  const url = (props.getProperty('TIMERLOCK_URL') || '').trim();
  const link = /^https:\/\/[a-z0-9.-]+\.ts\.net(:[0-9]{1,5})?\/?$/i.test(url) ? url : '';
  if (!id) return {link, reports: [], configured: false};
  const book = SpreadsheetApp.openById(id);
  const sheet = book.getSheetByName('Errors');
  const count = sheet ? Math.min(100, sheet.getLastRow() - 1) : 0;
  const rows = count > 0 ? sheet.getRange(2, 1, count, 8).getValues() : [];
  const reports = rows.filter(row => row[0] instanceof Date && row[4] instanceof Date &&
      /^[a-f0-9]{24}$/.test(row[1]) && /^[a-f0-9]{32}$/.test(row[7]))
    .map(([received, device, platform, version, at, code, detail]) => ({
      received: received.getTime(), device, platform, version: String(version),
      at: at.getTime(), code: String(code), detail: Number(detail) || 0
    })).sort((a,b) => b.received - a.received);
  const usage = book.getSheetByName('Usage');
  const size = usage ? Math.min(100, usage.getLastRow() - 1) : 0;
  const runs = [];
  if (size > 0) {
    for (const row of usage.getRange(2, 1, size, 10).getValues()) {
      const [at, device, platform, , run, , , json, source, minutes] = row;
      if (!(at instanceof Date) || !/^[a-f0-9]{24}$/.test(device) || !/^[a-f0-9]{32}$/.test(run)) continue;
      let apps;
      try { apps = JSON.parse(json); } catch (_) { continue; }
      if (!Array.isArray(apps) || !apps.length || !apps.every(item => Array.isArray(item) &&
          typeof item[0] === 'string' && Number.isSafeInteger(item[1]) && item[1] > 0)) continue;
      runs.push({at:at.getTime(), device, platform, run, apps, source:String(source), minutes:Number(minutes)});
    }
  }
  return {link, reports, runs, configured: true};
}
