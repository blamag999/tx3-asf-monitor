/**
 * Personal Hub — single Google Apps Script project. No module may define doGet/doPost.
 * Set OWNER_EMAIL, TX3_SHEET_ID, CR8806_SHEET_ID in Script Properties.
 * Future module: add its sheet ID, add a reader function and register here.
 */
const HUB_MODULES = Object.freeze([
  { id: 'tx3', name: 'TX3 Mini', property: 'TX3_SHEET_ID', reader: 'hubReadTx3_', staleSeconds: 900 },
  { id: 'cr8806', name: 'Router CR8806', property: 'CR8806_SHEET_ID', reader: 'hubReadCr8806_', staleSeconds: 2700 }
]);

function hubOwner_() {
  const expected = PropertiesService.getScriptProperties().getProperty('OWNER_EMAIL');
  const actual = Session.getActiveUser().getEmail();
  if (!expected || !actual || actual.toLowerCase() !== expected.trim().toLowerCase()) {
    throw new Error('Truy cập bị từ chối: OWNER_EMAIL hoặc tài khoản Google không hợp lệ.');
  }
}

function doGet() {
  hubOwner_();
  return HtmlService.createHtmlOutputFromFile('Hub')
    .setTitle('Personal Monitoring Hub')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1');
}

function hubRead_(id) {
  hubOwner_();
  const item = HUB_MODULES.find(m => m.id === id);
  if (!item) throw new Error('Module không tồn tại');
  const props = PropertiesService.getScriptProperties();
  if (props.getProperty(item.id.toUpperCase() + '_ENABLED') === 'false') {
    return { id: item.id, name: item.name, enabled: false };
  }
  const sheetId = props.getProperty(item.property);
  if (!sheetId) return { id: item.id, name: item.name, error: 'Chưa cấu hình ' + item.property };
  try {
    const data = ({ tx3: hubReadTx3_, cr8806: hubReadCr8806_ })[item.id](sheetId);
    const age = data.updatedAt ? Math.max(0, Math.round((Date.now() - data.updatedAt) / 1000)) : null;
    return { id: item.id, name: item.name, enabled: true, ...data,
      ageSeconds: age, stale: age === null || age > item.staleSeconds };
  } catch (e) {
    return { id: item.id, name: item.name, error: String(e && e.message || e) };
  }
}

function hubOverview() {
  hubOwner_();
  return HUB_MODULES.map(m => hubRead_(m.id));
}

function hubModule(id) {
  return hubRead_(id);
}
