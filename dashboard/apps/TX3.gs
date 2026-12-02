/** TX3 read-only adapter. Do not call the legacy snapshot(), which requires its own script config. */
function hubReadTx3_(sheetId) {
  const ss = SpreadsheetApp.openById(sheetId);
  const history = ss.getSheetByName('HISTORY');
  if (!history) throw new Error('Thiếu sheet HISTORY');
  const count = history.getLastRow() - 1;
  if (count < 1) return { updatedAt: null, metrics: {}, details: { note: 'Chưa có mẫu' } };
  // HISTORY columns: A=id B=device C=epoch_sec D=metrics_json E=asf_json.
  // Reverse scan only the most recent 500 samples; avoids loading the whole history.
  const start = Math.max(2, history.getLastRow() - 499);
  const rows = history.getRange(start, 2, history.getLastRow() - start + 1, 4).getValues();
  let last = null;
  rows.forEach(r => {
    const t = Number(r[1]);
    if (!Number.isFinite(t) || t <= 0 || last && t <= last.t) return;
    try {
      const m = JSON.parse(r[2] || '{}');
      const asf = JSON.parse(r[3] || '{}');
      last = { t, device: String(r[0]), m, asf };
    } catch (_) { /* Ignore malformed rows; leave collector data untouched. */ }
  });
  if (!last) return { updatedAt: null, metrics: {}, details: { note: 'Không tìm thấy mẫu hợp lệ' } };
  const n = v => typeof v === 'number' && Number.isFinite(v) ? v : null;
  const bots = Array.isArray(last.asf.bots) ? last.asf.bots : [];
  return {
    updatedAt: last.t * 1000,
    metrics: { cpu: n(last.m.cpu), ram: n(last.m.ram) !== null && n(last.m.ramTotal) > 0 ? Math.round(10000 * last.m.ram / last.m.ramTotal) / 100 : null, temp: n(last.m.temp) },
    details: { device: last.device, bots: bots.length, asfVersion: last.asf.Version || null,
      botList: bots.map(b => ({ name: b.BotName || '', remaining: n(b.remaining) })) }
  };
}
