/** CR8806 read-only adapter: no calls to legacy migration, prune or doGet. */
function hubReadCr8806_(sheetId) {
  const ss = SpreadsheetApp.openById(sheetId);
  const raw = ss.getSheetByName('RawSamples');
  if (!raw) throw new Error('Thiếu sheet RawSamples');
  const end = raw.getLastRow();
  if (end < 2) return { updatedAt: null, metrics: {}, details: { note: 'Chưa có mẫu' } };
  // Schema V4: timestamp=C, cpu=I, ram_pct=J, temp_c=K, uptime=L, clients=M, ping=R.
  // Read the most recent 100 rows to tolerate out-of-order samples and compacted records.
  const start = Math.max(2, end - 99);
  const rows = raw.getRange(start, 1, end - start + 1, 19).getValues();
  let latest = null;
  rows.forEach(r => {
    const ts = Number(r[2]);
    if (!Number.isFinite(ts) || ts <= 0 || latest && ts <= latest.ts) return;
    if (Number(r[14]) === 1) return; // compacted summary is not a live hardware sample.
    latest = { ts, row: r };
  });
  if (!latest) return { updatedAt: null, metrics: {}, details: { note: 'Không có mẫu phần cứng gần đây' } };
  const n = v => v === '' || v === null || v === undefined || !Number.isFinite(Number(v)) ? null : Number(v);
  const r = latest.row;
  return {
    updatedAt: latest.ts * 1000,
    metrics: { cpu: n(r[8]), ram: n(r[9]), temp: n(r[10]), ping: n(r[17]), clients: n(r[12]) },
    details: { uptime: n(r[11]), wanSpeed: r[16] === 'down' ? 'down' : n(r[16]),
      iface: String(r[5] || '') }
  };
}
