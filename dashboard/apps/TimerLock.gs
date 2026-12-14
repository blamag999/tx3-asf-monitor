// Read the private sheet written by remote-timer-lock/google/Code.gs.
function hubTimerLock_() {
  const props = PropertiesService.getScriptProperties();
  const id = props.getProperty('TIMERLOCK_SHEET_ID');
  const url = (props.getProperty('TIMERLOCK_URL') || '').trim();
  const link = /^https:\/\/[a-z0-9.-]+\.ts\.net(:[0-9]{1,5})?\/?$/i.test(url) ? url : '';
  if (!id) return {link, reports: [], configured: false};
  const sheet = SpreadsheetApp.openById(id).getSheetByName('Errors');
  const count = sheet ? Math.min(100, sheet.getLastRow() - 1) : 0;
  const rows = count > 0 ? sheet.getRange(2, 1, count, 8).getValues() : [];
  const reports = rows.filter(row => row[0] instanceof Date && row[4] instanceof Date &&
      /^[a-f0-9]{24}$/.test(row[1]) && /^[a-f0-9]{32}$/.test(row[7]))
    .map(([received, device, platform, version, at, code, detail]) => ({
      received: received.getTime(), device, platform, version: String(version),
      at: at.getTime(), code: String(code), detail: Number(detail) || 0
    })).sort((a,b) => b.received - a.received);
  return {link, reports, configured: true};
}
