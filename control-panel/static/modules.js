"use strict";
let moduleState = null;
const moduleText = (vi,en) => language === "vi" ? vi : en;
const moduleLabels = () => ({
  asf:"ArchiSteamFarm", adguard:"AdGuard Home", tailscale:"Tailscale", nas:"OMV NAS",
  router:"Router", backup:moduleText("Sao lưu & khôi phục","Backup & recovery"),
  monitor:"System Monitor", optimization:moduleText("Tối ưu hệ thống","Optimization"),
  vnstat:"vnStat", modules:moduleText("Quản lý module","Modules")
});
const moduleCards = {asf:".asf-card",adguard:".adguard-card",nas:"#nas-card",router:".cr8806-card",tailscale:".tailscale-card"};
const moduleVisible = id => Boolean(moduleState?.available.includes(id) && moduleState.config.modes[id] === "on");
const unitVisible = unit => moduleVisible({"asf.service":"asf","tx3-asf-monitor.timer":"monitor",
  "tx3-backup.timer":"backup","AdGuardHome.service":"adguard","vnstat.service":"vnstat"}[unit]);
function moduleLayout(page) {
  el("nav-toggle").hidden = !csrf;
  if (matchMedia("(max-width:767px)").matches) document.body.classList.remove("nav-open");
  syncNav();
  const overview = page === "overview";
  const detail = Object.hasOwn(moduleCards,page);
  el("dashboard").hidden = !csrf || !(overview || detail);
  el("settings").hidden = !csrf || !["system","maintenance","backup"].includes(page);
  el("module-manager").hidden = !csrf || page !== "modules";
  el("maintenance-cards").hidden = !["maintenance","backup"].includes(page);
  for (const card of el("maintenance-cards").children)
    card.hidden = ["card-maintenance","card-updates"].includes(card.id) ? page !== "maintenance" : page !== "backup";
  el("admin-wireless").hidden = !moduleVisible("optimization");
  el("card-optimization").hidden = !moduleVisible("optimization");
  el("card-services").hidden = !["asf","monitor","adguard"].some(moduleVisible);
  for (const key of [".overview-summary",".resource-grid",".info-card",".services"])
    document.querySelector("#dashboard "+key).hidden = !overview;
  document.querySelector("#dashboard .services").hidden = !overview || !["asf","monitor","backup","vnstat"].some(moduleVisible);
  for (const [id,selector] of Object.entries(moduleCards))
    document.querySelector(selector).hidden = !moduleVisible(id) || !(overview || page === id);
  el("dashboard").classList.toggle("module-detail",detail);
  el("overview-tailscale").closest("details").hidden = !moduleVisible("tailscale");
  el("module-controls").hidden = !detail;
  if (detail) {
    const controls=el("module-controls");
    controls.replaceChildren();
    if (page==="asf") {
      for (const operation of ["start","stop","restart"]) {
        controls.append(actionButton(tr(operation),()=>runAction("service",
          {unit:"asf.service",operation},tr(operation)+" · ASF",true)));
      }
    }
    controls.append(actionButton(moduleLabels().modules,()=>switchPage("modules")));
  }
  if (moduleState && !moduleState.config.error) {
    const net = moduleState.config.network;
    el("nas-ip").textContent = net.ip;
    const host = net.tail_ip && location.hostname.endsWith(".ts.net") ? net.tail_ip : net.ip;
    el("nas-web").href = (net.https ? "https://" : "http://")+host+":"+net.web_port;
    el("nas-web").textContent = host === net.ip ? "OMV · LAN" : "OMV · Tailscale";
  }
}
function moduleNav() {
  document.querySelectorAll("[data-module-tab]").forEach(btn=>btn.remove());
  const names = moduleLabels();
  for (const id of [...Object.keys(moduleCards),"backup","modules"]) {
    if (id !== "modules" && !moduleVisible(id)) continue;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.dataset.page = id;
    btn.dataset.moduleTab = id;
    btn.textContent = names[id];
    btn.setAttribute("aria-pressed",String(selectedPage===id));
    btn.onclick = () => switchPage(id);
    el("sections").insertBefore(btn,document.querySelector('[data-page="maintenance"]'));
  }
}
async function loadModules(session, first=false) {
  try {
    const data = await readPanel("/api/modules");
    if (csrf !== session) return;
    moduleState = data;
    moduleNav();
    pageLoadedAt.clear();
    const target = first && !data.config.complete ? "modules" : selectedPage;
    switchPage(Object.hasOwn(data.config.modes,target) && !moduleVisible(target) ? "overview" : target);
  } catch {
    if (session === csrf && session) {
      moduleState = {available:[],config:{error:true,modes:{},network:{}}};
      moduleNav(); switchPage("modules"); showNotice("connection");
    }
  }
}
function moduleForm() {
  const destination = el("module-manager");
  destination.replaceChildren();
  const trm = moduleText;
  if (!moduleState || moduleState.config.error) {
    destination.textContent = trm("Không đọc được modules.json. Kiểm tra tệp và tải lại.","Cannot read modules.json. Check the file and reload.");
    return;
  }
  const cfg = structuredClone(moduleState.config);
  const form = document.createElement("form");
  const names = moduleLabels();
  form.append(node("h2",cfg.complete ? names.modules : trm("Thiết lập lần đầu","First-time setup")),
    node("p",trm("Ẩn chỉ thay đổi giao diện. Tắt tích hợp vẫn giữ dịch vụ và dữ liệu trên máy.",
    "Hide changes the UI only. Disabling integration keeps services and data intact.")));
  const fields = node("div"); fields.className = "module-fields";
  for (const id of Object.keys(cfg.modes).sort()) {
    const label = node("label",names[id]);
    const select = node("select");
    const available = moduleState.available.includes(id);
    if (!available) {
      select.add(new Option(trm("Chưa cài","Not installed"),""));
      select.disabled = true;
      label.append(select,node("code","tx3-install.sh install --components "+id));
    } else {
      for (const [key,text] of [["on",trm("Hiện","Show")],["hidden",trm("Ẩn","Hide")],["off",trm("Tắt tích hợp","Disable integration")]])
        select.add(new Option(text,key));
      select.value = cfg.modes[id];
      select.onchange = () => { cfg.modes[id] = select.value; };
      label.append(select);
    }
    fields.append(label);
  }
  form.append(fields);
  const details = node("details");
  details.append(node("summary",trm("Cấu hình NAS và router","NAS and router settings")));
  const group = node("div"); group.className = "module-fields";
  for (const [id,title] of Object.entries({ip:"NAS IPv4",prefix:"Subnet /",mac:"MAC · WOL",wol_port:"UDP · WOL",web_port:"Web UI",https:"HTTPS",ssh_port:"SSH",tail_ip:"Tailscale IPv4",router:"Router IPv4"})) {
    const label = node("label",title), input = node("input");
    const value = cfg.network[id];
    input.type = typeof value === "boolean" ? "checkbox" : typeof value === "number" ? "number" : "text";
    if (input.type === "checkbox") input.checked=value;
    else input.value=value;
    if (input.type === "number") {
      input.min=id==="prefix" ? 16 : 1; input.max=id==="prefix" ? 30 : 65535; input.required=true;
    }
    input.oninput = () => { cfg.network[id] = input.type==="checkbox" ? input.checked :
      input.type==="number" ? input.valueAsNumber : input.value.trim(); };
    label.append(input); group.append(label);
  }
  details.append(group);
  const save = node("button",trm("Lưu cấu hình","Save settings")); save.type="submit"; save.className="primary";
  const message = node("p"); message.setAttribute("role","status");
  form.append(details,save,message);
  form.onsubmit = async event => {
    event.preventDefault();
    const session=csrf;
    save.disabled=true;
    cfg.complete=true;
    try {
      const result=await fetch("/api/modules",{method:"POST",headers:{"Content-Type":"application/json","X-CSRF-Token":session},body:JSON.stringify(cfg)});
      if (!result.ok) throw new Error();
      if (session!==csrf) return;
      current=null; nasReady=null; nasMessage=null;
      moduleState.config=cfg;
      moduleNav(); pageLoadedAt.clear(); switchPage("overview");
    } catch {
      message.textContent=trm("Không lưu được. Kiểm tra IP nội bộ, MAC, cổng và phiên đăng nhập.","Could not save. Check LAN IP, MAC, ports and session.");
    } finally { save.disabled=false; }
  };
  destination.append(form);
}

function syncNav() {
  const mobile = matchMedia("(max-width:767px)").matches;
  const showing = mobile ? document.body.classList.contains("nav-open") : !document.body.classList.contains("nav-closed");
  el("nav-toggle").setAttribute("aria-expanded",String(showing));
}
el("nav-toggle").onclick=()=>{
  document.body.classList.toggle(matchMedia("(max-width:767px)").matches ? "nav-open" : "nav-closed");
  syncNav();
};
window.addEventListener("resize",syncNav);
