function hubOwner_() {
  const expected = PropertiesService.getScriptProperties().getProperty('OWNER_EMAIL');
  const actual = Session.getActiveUser().getEmail();
  if (!expected || !actual || actual.toLowerCase() !== expected.trim().toLowerCase()) {
    throw new Error('Truy cập bị từ chối: OWNER_EMAIL hoặc tài khoản Google không hợp lệ.');
  }
}

const HUB_MODULES = [
{id:'timerlock',name:'Timer Lock',interval:120000,read:query=>hubTimerLock_(query)},
{id:'tx3',name:'TX3 Mini',interval:60000,read:()=>snapshot(null,1)},
{id:'cr8806',name:'Router CR8806',interval:300000,read:()=>hubCr8806Detail_(PropertiesService.getScriptProperties().getProperty('CR8806_SHEET_ID'))}
];
function doGet(){hubOwner_();return HtmlService.createHtmlOutputFromFile('Hub').setTitle('Personal Hub').addMetaTag('viewport','width=device-width,initial-scale=1');}
function hubEnabled_(id) {
  const props = PropertiesService.getScriptProperties();
  if (props.getProperty(id.toUpperCase()+'_ENABLED') === 'false') return false;
  return id !== 'timerlock' || !!(props.getProperty('TIMERLOCK_SHEET_ID') || props.getProperty('TIMERLOCK_URL'));
}
function hubModules() {
  hubOwner_();
  return HUB_MODULES.filter(m=>hubEnabled_(m.id)).map(({id,name,interval})=>({id,name,interval}));
}
function hubData(id, query) {
  hubOwner_();
  const m = HUB_MODULES.find(x=>x.id===id);
  if (!m || !hubEnabled_(id)) throw Error('Module không khả dụng');
  return m.read(query);
}
