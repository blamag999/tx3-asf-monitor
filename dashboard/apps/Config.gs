function hubOwner_() {
  const expected = PropertiesService.getScriptProperties().getProperty('OWNER_EMAIL');
  const actual = Session.getActiveUser().getEmail();
  if (!expected || !actual || actual.toLowerCase() !== expected.trim().toLowerCase()) {
    throw new Error('Truy cập bị từ chối: OWNER_EMAIL hoặc tài khoản Google không hợp lệ.');
  }
}

const HUB_MODULES = [
{id:'tx3',name:'TX3 Mini',interval:60000,read:()=>snapshot(null,1)},
{id:'cr8806',name:'Router CR8806',interval:300000,read:()=>hubCr8806Detail_(PropertiesService.getScriptProperties().getProperty('CR8806_SHEET_ID'))}
];
function doGet(){hubOwner_();return HtmlService.createHtmlOutputFromFile('Hub').setTitle('Personal Hub').addMetaTag('viewport','width=device-width,initial-scale=1');}
function hubModules(){hubOwner_();return HUB_MODULES.filter(m=>PropertiesService.getScriptProperties().getProperty(m.id.toUpperCase()+'_ENABLED')!=='false').map(({id,name,interval})=>({id,name,interval}));}
function hubData(id){hubOwner_();const m=HUB_MODULES.find(x=>x.id===id);if(!m||PropertiesService.getScriptProperties().getProperty(id.toUpperCase()+'_ENABLED')==='false')throw Error('Module không khả dụng');return m.read();}
