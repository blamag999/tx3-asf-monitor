/**
 * Personal Hub — single Google Apps Script project. No module may define doGet/doPost.
 * Set OWNER_EMAIL, TX3_SHEET_ID, CR8806_SHEET_ID in Script Properties.
 * Future module: add its sheet ID, add a reader function and register here.
 */
const HUB_MODULES = Object.freeze([
  { id: 'tx3', name: 'TX3 Mini', property: 'TX3_SHEET_ID', reader: hubReadTx3_, template: 'TX3Detail', staleSeconds: 900 },
  { id: 'cr8806', name: 'Router CR8806', property: 'CR8806_SHEET_ID', reader: hubReadCr8806_, template: 'CR8806Detail', detail: hubCr8806Detail_, staleSeconds: 2700 }
]);

function hubOwner_() {
  const expected = PropertiesService.getScriptProperties().getProperty('OWNER_EMAIL');
  const actual = Session.getActiveUser().getEmail();
  if (!expected || !actual || actual.toLowerCase() !== expected.trim().toLowerCase()) {
    throw new Error('Truy cập bị từ chối: OWNER_EMAIL hoặc tài khoản Google không hợp lệ.');
  }
}

function doGet(e) {
  hubOwner_();
  const id = String(e && e.parameter && e.parameter.module || '');
  const item = HUB_MODULES.find(m => m.id === id);
  const props = PropertiesService.getScriptProperties();
  const enabled = m => props.getProperty(m.id.toUpperCase() + '_ENABLED') !== 'false';
  const template = HtmlService.createTemplateFromFile(item && enabled(item) ? item.template : 'Hub');
  template.hubNav = hubNav_(id);
  if (item && enabled(item) && item.detail) {
    try {
      template.initialData = JSON.stringify(item.detail(props.getProperty(item.property)))
        .replace(/[<>&\u2028\u2029]/g, c => '\\u' + c.charCodeAt(0).toString(16).padStart(4, '0'));
    } catch (_) {
      const fallback = HtmlService.createTemplateFromFile('Hub');
      fallback.hubNav = hubNav_('') + '<p role="alert">Không đọc được trang chi tiết. Kiểm tra cấu hình và schema nguồn dữ liệu.</p>';
      return fallback.evaluate().setTitle('Personal Hub').addMetaTag('viewport','width=device-width, initial-scale=1');
    }
  }
  return template.evaluate().setTitle(item ? item.name + ' · Personal Hub' : 'Personal Hub')
    .addMetaTag('viewport','width=device-width, initial-scale=1');
}

function hubNav_(id) {
  const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const url = ScriptApp.getService().getUrl();
  const props = PropertiesService.getScriptProperties();
  return '<nav aria-label="Personal Hub" style="display:flex;flex-wrap:wrap;gap:8px;padding:12px;margin:0 0 12px;border-bottom:1px solid #94a3b8">' +
    [{id:'',name:'Tổng quan'}, ...HUB_MODULES.filter(m=>props.getProperty(m.id.toUpperCase()+'_ENABLED')!=='false')].map(m =>
      '<a target="_top" style="color:inherit;padding:6px 10px;border:1px solid #94a3b8;border-radius:8px;text-decoration:none;'+(m.id===id?'font-weight:bold':'')+'" href="'+esc(url+(m.id?'?module='+encodeURIComponent(m.id):''))+'">'+esc(m.name)+'</a>').join('') +
    '<a target="_top" style="color:inherit;padding:6px 10px" href="'+esc(url+(id?'?module='+encodeURIComponent(id):''))+'">Làm mới trang</a></nav>';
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
    const data = item.reader(sheetId);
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
