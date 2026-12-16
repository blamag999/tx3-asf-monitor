"use strict";

const translations = {
  vi: {
    nasWake:"Bật NAS", nasOff:"Tắt NAS", nasOnline:"Online", nasUnknown:"Không kết nối",
    nasConfirm:"Tắt NAS? Hãy đóng game, phim và các tác vụ ghi dữ liệu trước.",
    nasSent:"Đã gửi lệnh; kiểm tra lại trạng thái.", nasFailed:"Không xác nhận được lệnh.",
    nasSetup:"Cần cấu hình MAC WOL hoặc khóa SSH.",
    login: "Đăng nhập", logout: "Đăng xuất", username: "Tên người dùng", password: "Mật khẩu",
    asfCards:"Card còn lại", asfQueue:"Game chờ", asfRemaining:"Ước tính còn lại", asfRuntime:"Thời gian chạy ASF", asfCurrent:"Game đang farm", asfFarming:"Đang farm", asfPaused:"Tạm dừng", asfIdle:"Đang chờ", asfEmpty:"Không có game đang farm",
    telemetrySchedule: "Lịch gửi số liệu TX3", backupSchedule: "Lịch sao lưu",
    overview: "Tổng quan", light: "Giao diện sáng", dark: "Giao diện tối", skip: "Đến nội dung", refresh: "Làm mới", memory: "Bộ nhớ",
    storage: "Lưu trữ", root: "Phân vùng gốc", system: "Thiết bị", uptime: "Thời gian hoạt động",
    details: "Chi tiết", status: "Trạng thái", total: "Tổng", uptimeShort: "Uptime", saved: "Đã lưu", running: "Đang chạy", unknown: "Chưa rõ",
    routerLatency: "Độ trễ", routerQuality: "Chất lượng", tailscalePeers: "Thiết bị ngang hàng",
    online: "Trực tuyến", offline: "Ngoại tuyến", missing: "Chưa cài", error: "Lỗi",
    unconfigured: "Chưa cấu hình", good: "Tốt", hostname: "Tên máy", lastBackup: "Sao lưu gần nhất",
    notUpdated: "Chưa có dữ liệu cập nhật thành công", refreshFailed: "Lần làm mới gần nhất thất bại; đang hiển thị dữ liệu cũ",
    scheduled: "Đã lập lịch", close: "Đóng",
    nextRun: "Lần chạy tới", temperature: "Nhiệt độ", network: "Mạng", services: "Dịch vụ", unavailable: "Chưa có dữ liệu",
    cores: "lõi", core: "Lõi", used: "đã dùng", available: "còn trống", updated: "Cập nhật",
    day: "ngày", active: "Đang chạy", inactive: "Đã dừng", failed: "Lỗi",
    activating: "Đang khởi động", deactivating: "Đang dừng",
    invalid: "Không thể đăng nhập.", retry: "Đợi một giây rồi thử lại.",
    connection: "Không đọc được dữ liệu. Kiểm tra kết nối và thử lại.",
    expired: "Phiên đã hết hạn. Vui lòng đăng nhập lại.",
    openWebUi: "Mở Web UI", dnsQueries: "Tổng truy vấn", dnsBlocked: "Đã chặn",
    dnsLatency: "Độ trễ DNS", protectionOn: "Bảo vệ: Bật", protectionOff: "Bảo vệ: Tắt",
    adguardUnconfigured: "Chưa cấu hình API AdGuard Home trên máy chủ.",
    adguardApiUnavailable: "Không kết nối được API AdGuard Home."
  },
  en: {
    nasWake:"Wake NAS", nasOff:"Shut down NAS", nasOnline:"Online", nasUnknown:"Unreachable",
    nasConfirm:"Shut down NAS? Close games, movies and write operations first.",
    nasSent:"Command sent; check status again.", nasFailed:"Command not acknowledged.",
    nasSetup:"Configure WOL MAC or SSH key.",
    login: "Sign in", logout: "Sign out", username: "Username", password: "Password",
    asfCards:"Cards left", asfQueue:"Queued games", asfRemaining:"Estimated remaining", asfRuntime:"ASF uptime", asfCurrent:"Farming now", asfFarming:"Farming", asfPaused:"Paused", asfIdle:"Idle", asfEmpty:"No games farming",
    telemetrySchedule: "TX3 telemetry schedule", backupSchedule: "Backup schedule",
    overview: "Overview", light: "Light appearance", dark: "Dark appearance", skip: "Skip to content", refresh: "Refresh", memory: "Memory",
    storage: "Storage", root: "Root filesystem", system: "Device", uptime: "Uptime",
    details: "Details", status: "Status", total: "Total", uptimeShort: "Uptime", saved: "Saved", running: "Running", unknown: "Unknown",
    routerLatency: "Latency", routerQuality: "Quality", tailscalePeers: "Peers",
    online: "Online", offline: "Offline", missing: "Missing", error: "Error",
    unconfigured: "Unconfigured", good: "Good", hostname: "Hostname", lastBackup: "Last backup",
    notUpdated: "No successful update yet", refreshFailed: "Latest refresh failed; showing previous data",
    scheduled: "Scheduled", close: "Close",
    nextRun: "Next run", temperature: "Temperature", network: "Network", services: "Services", unavailable: "Unavailable",
    cores: "cores", core: "Core", used: "used", available: "available", updated: "Updated",
    day: "d", active: "Running", inactive: "Stopped", failed: "Failed",
    activating: "Starting", deactivating: "Stopping",
    invalid: "Unable to sign in.", retry: "Wait a second and retry.",
    connection: "Could not read data. Check the connection and try again.",
    expired: "Session expired. Sign in again.",
    openWebUi: "Open Web UI", dnsQueries: "Total queries", dnsBlocked: "Blocked",
    dnsLatency: "DNS latency", protectionOn: "Protection: On", protectionOff: "Protection: Off",
    adguardUnconfigured: "AdGuard Home API is not configured on the server.",
    adguardApiUnavailable: "AdGuard Home API is unreachable."
  }
};

function serviceName(unit) {
  switch (unit) {
    case "asf.service": return "ArchiSteamFarm";
    case "tx3-asf-monitor.timer": return t("telemetrySchedule");
    case "tx3-backup.timer": return t("backupSchedule");
    case "AdGuardHome.service": return "AdGuard Home";
    case "vnstat.service": return "vnStat";
    default: return unit;
  }
}
const el = id => document.getElementById(id);
let language = sessionStorage.getItem("tx3-language") === "en" ? "en" : "vi";
let csrf = null;
let current = null;
let currentUpdatedAt = null;
let latestRefreshFailed = false;
let notice = null;
let loading = false;
let theme = localStorage.getItem("tx3-theme");
if (theme !== "light" && theme !== "dark") {
  theme = matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
}

const t = name => translations[language][name];

function bytes(value) {
  if (!Number.isFinite(value)) return "—";
  const units = ["B", "KiB", "MiB", "GiB", "TiB"];
  const unit = value <= 0 ? 0 : Math.min(units.length - 1, Math.floor(Math.log(value) / Math.log(1024)));
  return new Intl.NumberFormat(language, {maximumFractionDigits: unit ? 1 : 0}).format(value / 1024 ** unit) + " " + units[unit];
}

function percent(value) {
  return Number.isFinite(value) ? new Intl.NumberFormat(language).format(value) + "%" : "—";
}

function rows(id, entries) {
  const elements = entries.map(([label, value, style]) => {
    const row = document.createElement("div");
    row.className = "row";
    const name = document.createElement("span");
    name.textContent = label;
    const amount = document.createElement("strong");
    amount.textContent = value;
    if (style) amount.className = "badge " + style;
    row.append(name, amount);
    return row;
  });
  if (!elements.length) {
    const empty = document.createElement("p");
    empty.className = "muted";
    empty.textContent = t("unavailable");
    elements.push(empty);
  }
  el(id).replaceChildren(...elements);
}

function meter(id, values) {
  el(id + "-meter").value = values?.total ? 100 * values.used / values.total : 0;
  el(id + "-value").textContent = values ? bytes(values.used) : "—";
  el(id + "-detail").textContent = values ? t("used") + " / " + bytes(values.total) : t("unavailable");
}

function timestamp(seconds, weekday = false) {
  if (!Number.isFinite(seconds) || seconds <= 0) return null;
  const date = new Date(seconds * 1000);
  if (!Number.isFinite(date.valueOf())) return null;
  let timeZone = current?.activity?.timezone || "UTC";
  try { new Intl.DateTimeFormat(language, {timeZone}); } catch { timeZone = "UTC"; }
  const time = new Intl.DateTimeFormat(language, {timeZone, hour:"2-digit", minute:"2-digit", hourCycle:"h23"});
  const day = new Intl.DateTimeFormat(language, {timeZone, month:"2-digit", day:"2-digit",
    ...(weekday ? {weekday:"short"} : {})});
  const element = document.createElement("time");
  element.dateTime = date.toISOString();
  const parts = Object.fromEntries(day.formatToParts(date).map(({type, value}) => [type, value]));
  const shortDate = language === "vi" ? parts.day + "/" + parts.month : parts.month + "/" + parts.day;
  const shortWeekday = parts.weekday && language === "vi" ?
    parts.weekday.replace(/^Thứ\s+/iu, "T").replace(/^Chủ nhật$/iu, "CN") : parts.weekday;
  element.textContent = (shortWeekday ? shortWeekday + ", " : "") + shortDate + " · " + time.format(date);
  element.title = new Intl.DateTimeFormat(language, {timeZone, dateStyle:"full", timeStyle:"short"}).format(date)
    + " (" + timeZone + ")";
  return element;
}

function activityRow(name, label, tone, date) {
  const item = document.createElement("div");
  item.className = "row activity-row";
  const title = document.createElement("span");
  title.textContent = name;
  const trail = document.createElement("span");
  trail.className = "activity-meta";
  const status = document.createElement("strong");
  status.className = "badge " + tone;
  status.textContent = label;
  if (name) item.append(title);
  trail.append(status);
  if (date) trail.append(date);
  item.append(trail);
  return item;
}

function renderActivity(services, activity) {
  el("services").replaceChildren(...Object.entries(services).map(([unit, state]) => {
    const date = state === "active" ? timestamp(activity?.schedules?.[unit], true) : null;
    if (date) {
      date.title = t("nextRun") + " · " + date.title;
      date.setAttribute("aria-label", date.title);
    }
    const tone = state === "active" ? "good" : state === "failed" ? "bad" :
      ["activating", "deactivating"].includes(state) ? "warn" : "neutral";
    const row = document.createElement("tr");
    const service = document.createElement("th");
    service.scope = "row";
    service.textContent = serviceName(unit);
    const status = document.createElement("td");
    const label = document.createElement("span");
    label.className = "badge " + tone;
    label.textContent = state === "active" && unit.endsWith(".timer") ? t("scheduled") : t(state) || state || t("unknown");
    status.append(label);
    const schedule = document.createElement("td");
    if (date) schedule.append(date);
    row.append(service, status, schedule);
    return row;
  }));
  const backup = activity?.backup || {state:"unknown"};
  const tone = {saved:"good", failed:"bad", running:"warn"}[backup.state] || "neutral";
  el("overview-backup").replaceChildren(activityRow("", t(backup.state) || t("unknown"), tone, timestamp(backup.at)));
}

function renderAdguard(adguard) {
  const statusEl = el("adguard-status");
  const protectionEl = el("adguard-protection");
  const versionEl = el("adguard-version");
  const noteEl = el("adguard-note");
  const webUiEl = el("adguard-webui");
  if (!adguard) {
    webUiEl.hidden = true;
    statusEl.className = "badge neutral";
    statusEl.textContent = t("unknown");
    protectionEl.hidden = true;
    versionEl.hidden = true;
    noteEl.hidden = true;
    el("adguard-queries").textContent = "—";
    el("adguard-blocked").textContent = "—";
    el("adguard-latency").textContent = "—";
    el("adguard-dns").textContent = "—";
    return;
  }
  const state = adguard.running === true ? "active" : adguard.running === false ? "inactive" : (adguard.service || "unknown");
  const tone = state === "active" ? "good" : state === "failed" ? "bad" :
    ["activating", "deactivating"].includes(state) ? "warn" : "neutral";
  statusEl.className = "badge " + tone;
  statusEl.textContent = t(state) || state || t("unknown");
  if (typeof adguard.protection_enabled === "boolean") {
    protectionEl.hidden = false;
    protectionEl.className = "badge " + (adguard.protection_enabled ? "good" : "warn");
    protectionEl.textContent = t(adguard.protection_enabled ? "protectionOn" : "protectionOff");
  } else {
    protectionEl.hidden = true;
  }
  if (adguard.version) {
    versionEl.hidden = false;
    versionEl.textContent = adguard.version;
  } else {
    versionEl.hidden = true;
  }
  webUiEl.hidden = true;
  try { const url = new URL(adguard.web_url); if (["http:", "https:"].includes(url.protocol) && !url.username && !url.password) { webUiEl.href = url.href; webUiEl.hidden = false; } } catch {}
  el("adguard-dns").textContent = adguard.dns || "—";
  if (!adguard.configured) {
    noteEl.hidden = false;
    noteEl.textContent = t("adguardUnconfigured");
  } else if (!adguard.api_ok) {
    noteEl.hidden = false;
    noteEl.textContent = t("adguardApiUnavailable");
  } else {
    noteEl.hidden = true;
  }
  const fmt = new Intl.NumberFormat(language);
  el("adguard-queries").textContent = Number.isFinite(adguard.queries) ? fmt.format(adguard.queries) : "—";
  if (Number.isFinite(adguard.blocked)) {
    const pct = Number.isFinite(adguard.blocked_percent)
      ? " (" + new Intl.NumberFormat(language, {maximumFractionDigits: 1}).format(adguard.blocked_percent) + "%)"
      : "";
    el("adguard-blocked").textContent = fmt.format(adguard.blocked) + pct;
  } else {
    el("adguard-blocked").textContent = "—";
  }
  el("adguard-latency").textContent = Number.isFinite(adguard.latency_ms)
    ? new Intl.NumberFormat(language, {maximumFractionDigits: 2}).format(adguard.latency_ms) + " ms"
    : "—";
}

function duration(seconds) {
  if (!Number.isFinite(seconds) || seconds < 0) return "—";
  const minutes = Math.floor(seconds / 60);
  return (minutes >= 1440 ? Math.floor(minutes / 1440) + "d " : "") +
    Math.floor(minutes % 1440 / 60) + "h " + minutes % 60 + "m";
}
function farmingSeconds(value) {
  const m = typeof value === "string" && /^(?:(\d+)\.)?(\d+):(\d{2}):(\d{2})(?:\.\d+)?$/.exec(value);
  return m && Number(m[3]) < 60 && Number(m[4]) < 60 ?
    Number(m[1] || 0) * 86400 + Number(m[2]) * 3600 + Number(m[3]) * 60 + Number(m[4]) : null;
}
function renderAsf(data, service) {
  const bots = Array.isArray(data?.bots) ? data.bots : null;
  const valid = bots !== null && service === "active";
  const known = valid && bots.every(b => Number.isInteger(b.remaining));
  const queuesKnown = valid && bots.every(b => Array.isArray(b.GamesToFarm) && Array.isArray(b.CurrentGamesFarming));
  const count = queuesKnown ? bots.reduce((sum, b) => {
    const active = new Set(b.CurrentGamesFarming.map(g => g.AppID));
    return sum + new Set(b.GamesToFarm.filter(g => !active.has(g.AppID)).map(g => g.AppID)).size;
  }, 0) : null;
  const times = valid ? bots.map(b => farmingSeconds(b.TimeRemaining)) : [];
  const eta = times.length && times.every(Number.isFinite) ? Math.max(...times) : null;
  const start = Date.parse(data?.ProcessStartTime || "");
  const status = service !== "active" ? (t(service) || t("unknown")) : !valid ? t("unavailable") :
    bots.some(b => b.NowFarming) ? t("asfFarming") : bots.some(b => b.Paused) ? t("asfPaused") : t("asfIdle");
  el("asf-status").textContent = status;
  el("asf-status").className = "badge " + (valid && bots.some(b => b.NowFarming) ? "good" : service === "failed" ? "bad" : "neutral");
  el("asf-cards").textContent = known ? bots.reduce((sum,b) => sum + b.remaining,0).toLocaleString(language) : "—";
  el("asf-queue").textContent = count === null ? "—" : count.toLocaleString(language);
  const formattedEta = valid ? bots.map(b => b.TimeRemainingFormatted).find(Boolean) : null;
  el("asf-remaining").textContent = formattedEta || duration(eta);
  el("asf-runtime").textContent = service === "active" ? duration((Date.now() - start) / 1000) : "—";
  const games = valid ? bots.flatMap(b => (b.CurrentGamesFarming || []).map(g => [
    g.GameName || String(g.AppID), Number.isInteger(g.CardsRemaining) ? g.CardsRemaining + " card" : "—"
  ])) : [];
  if (games.length) rows("asf-games", games);
  else {
    const empty = document.createElement("p");
    empty.className = "muted";
    empty.textContent = queuesKnown ? t("asfEmpty") : t("unavailable");
    el("asf-games").replaceChildren(empty);
  }
}

const trendSamples = {cpu:[], temperature:[]};
function sampleTrend(key, value) {
  const list = trendSamples[key];
  list.push(Number.isFinite(value) ? value : null);
  if (list.length > 120) list.shift();
  const points = list.map((v,i) => v === null ? null : [i*240/119, 52-Math.max(0,Math.min(100,v))*0.5]);
  const segments = []; let segment = [];
  for (const p of points) { if (p) segment.push(p); else if (segment.length) { segments.push(segment); segment=[]; } }
  if (segment.length) segments.push(segment);
  const line = segments.map(s => s.map((p,i)=>(i?"L":"M")+p.join(" ")).join(" ")).join(" ");
  const area = segments.filter(s=>s.length>1).map(s=>"M"+s[0][0]+" 54 "+s.map(p=>"L"+p.join(" ")).join(" ")+" L"+s.at(-1)[0]+" 54 Z").join(" ");
  el(key+"-trend").querySelector(".trend-line").setAttribute("d",line);
  el(key+"-trend").querySelector(".trend-area").setAttribute("d",area);
}
function renderHomeServer(hs) {
  const cr = hs.cr8806 || {};
  const ts = hs.tailscale || {};
  const crStatus = document.getElementById("cr8806-status");
  if (crStatus) {
    crStatus.textContent = t(cr.state) || "—";
    crStatus.className = "badge " + (cr.state === "online" ? "good" : cr.state === "offline" ? "bad" : "neutral");
  }
  const crQual = document.getElementById("cr8806-quality");
  if (crQual) crQual.textContent = t(cr.state === "online" ? "good" : cr.state) || "—";
  const crLat = document.getElementById("cr8806-latency");
  if (crLat) crLat.textContent = cr.latency_ms != null ? `${cr.latency_ms} ms` : "—";
  const crDns = document.getElementById("cr8806-dns");
  if (crDns) crDns.textContent = cr.dns_ok ? "OK" : "—";
  const crWeb = document.getElementById("cr8806-webui");
  if (crWeb) {
    if (cr.web_url) { crWeb.href = cr.web_url; crWeb.hidden = false; } else { crWeb.hidden = true; }
  }
  const tsStatus = document.getElementById("tailscale-status");
  if (tsStatus) {
    tsStatus.textContent = t(ts.state) || "—";
    tsStatus.className = "badge " + (ts.state === "online" ? "good" : ts.state === "offline" ? "bad" : "neutral");
  }
  const tsIp = document.getElementById("tailscale-card-ip");
  if (tsIp) tsIp.textContent = ts.ip || "—";
  const tsPeers = document.getElementById("tailscale-peers");
  if (tsPeers) tsPeers.textContent = ts.peers_total != null ? `${ts.peers_online ?? 0}/${ts.peers_total}` : "—";
}

function render() {
  if (!current) return;
  const {cpu, ram, swap, zram, thermal, disk, addresses, services, uptime, hostname, activity, adguard} = current;
  el("hostname").textContent = hostname;
  el("cpu-value").textContent = percent(cpu.percent);
  el("cores").textContent = cpu.count ? cpu.count + " " + t("cores") : "—";
  rows("cpu-cores", Object.entries(cpu.cores).map(([name, value]) => [t("core") + " " + name.slice(3), percent(value)]));
  el("disk-value").textContent = bytes(disk?.used);
  el("disk-free").textContent = bytes(disk?.free);
  el("swap").textContent = swap ? bytes(swap.used) + " / " + bytes(swap.total) : "—";
  el("zram").textContent = zram.length ? bytes(zram.reduce((sum, device) => sum + device.memory, 0)) : "—";
  const minutes = Number.isFinite(uptime) ? Math.floor(uptime / 60) : null;
  const days = minutes === null ? 0 : Math.floor(minutes / 1440);
  el("uptime").textContent = minutes === null ? "—" :
    (days ? days + "d " : "") + Math.floor(minutes % 1440 / 60) + "h " + minutes % 60 + "m";
  const primary = addresses.find(link => !link.interface.startsWith("tailscale") && !link.address.includes(":"))
    || addresses[0];
  el("network-primary").textContent = primary?.address || "—";
  const temperature = thermal.find(zone => /cpu|soc/i.test(zone.label)) || thermal[0];
  el("temperature-value").textContent = temperature ? temperature.celsius.toLocaleString(language) + " °C" : "—";
  rows("thermal", thermal.map(zone => [zone.label, zone.celsius.toLocaleString(language) + " °C"]));
  const tail = addresses.filter(link => link.interface.startsWith("tailscale"));
  el("tailscale-ip").textContent = (tail.find(link => !link.address.includes(":")) || tail[0])?.address || "—";
  renderActivity(Object.fromEntries(Object.entries(services).filter(([unit]) => unitVisible(unit))), activity);
  const backup = activity?.backup;
  rows("system-summary", [[t("hostname"),hostname || "—"],["IP LAN",primary?.address || "—"],...(moduleVisible("tailscale") ? [["Tailscale",el("tailscale-ip").textContent]] : []),...(moduleVisible("backup") ? [[t("lastBackup"),backup ? (t(backup.state)||t("unknown"))+" · "+(timestamp(backup.at)?.textContent||"—") : "—"]] : [])]);
  if (moduleVisible("adguard")) renderAdguard(adguard);
  renderHomeServer(current.home_server || {});
  if (moduleVisible("asf")) renderAsf(current.asf, services["asf.service"]);
  el("cpu-meter").value = Number.isFinite(cpu.percent) ? cpu.percent : 0;
  el("ram-summary-meter").value = ram?.total ? 100 * ram.used / ram.total : 0;
  el("ram-summary").textContent = ram?.total ? bytes(ram.used) + " / " + bytes(ram.total) : "—";
  el("ram-value").textContent = ram?.total ? percent(Math.round(100 * ram.used / ram.total)) : "—";
  el("disk-meter").value = disk?.total ? 100 * disk.used / disk.total : 0;
  el("disk-summary").textContent = disk?.total ? bytes(disk.used) + " / " + bytes(disk.total) : "—";
  el("disk-value").textContent = disk?.total ? percent(Math.round(100 * disk.used / disk.total)) : "—";
}

function renderFreshness() {
  const label = el("dashboard-updated");
  if (!currentUpdatedAt) {
    label.textContent = t("notUpdated");
    return;
  }
  const time = new Intl.DateTimeFormat(language, {hour: "2-digit", minute: "2-digit", second: "2-digit"}).format(currentUpdatedAt);
  label.textContent = t("updated") + " " + time + (latestRefreshFailed ? " · " + t("refreshFailed") : "");
}

function showNotice(key) {
  const noticeNode = el("notice");
  (csrf ? el("main") : el("login-feedback")).appendChild(noticeNode);
  notice = key;
  el("notice-text").textContent = key ? t(key) : "";
  el("notice-close").hidden = true;
  el("notice").hidden = !key;
}

function applyTheme() {
  document.documentElement.dataset.theme = theme;
  const control = el("theme-toggle");
  const label = t(theme === "dark" ? "light" : "dark");
  const icon = control.querySelector(".theme-icon");
  if (icon) {
    icon.innerHTML = theme === "dark"
      ? '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>'
      : '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>';
  }
  control.setAttribute("aria-label", label);
  control.title = label;
}

function applyLanguage() {
  document.documentElement.lang = language;
  const alternative = language === "vi" ? "English" : "Tiếng Việt";
  el("language").textContent = language === "vi" ? "EN" : "VI";
  el("language").setAttribute("aria-label", alternative);
  document.querySelectorAll("[data-text]").forEach(node => { node.textContent = t(node.dataset.text); });
  document.querySelectorAll("[data-aria]").forEach(node => node.setAttribute("aria-label", t(node.dataset.aria)));
  document.querySelectorAll("[data-tooltip]").forEach(node => { node.title = t(node.dataset.tooltip); });
  applyTheme();
  showNotice(notice);
  render();
  renderFreshness();
  document.dispatchEvent(new Event("panel-language"));
}

function setSession(session) {
  csrf = session?.csrf || null;
  el("session-user").textContent = session?.username || "";
  el("session-user").hidden = !csrf;
  el("dashboard").hidden = !csrf;
  el("logout").hidden = !csrf;
  el("login").hidden = !!csrf;
  if (!csrf) { current = null; for (const key of Object.keys(trendSamples)) { trendSamples[key].length = 0; sampleTrend(key, null); trendSamples[key].length = 0; } }
  document.dispatchEvent(new Event("panel-session"));
}

let nasBusy = false;
let nasReady = null;
let nasMessage = null;
function renderNas() {
  el("nas-state").textContent = nasReady ? t(nasReady.reachable ? "nasOnline" : "nasUnknown") : "—";
  el("nas-state").className = "badge " + (nasReady?.reachable ? "good" : "neutral");
  el("nas-wake").disabled = nasBusy || !nasReady?.wake_ready || nasReady.reachable;
  el("nas-off").disabled = nasBusy || !nasReady?.shutdown_ready || !nasReady.reachable;
  el("nas-note").textContent = nasMessage ? t(nasMessage) :
    nasReady && (!nasReady.wake_ready || !nasReady.shutdown_ready) ? t("nasSetup") : "";
}
async function refreshNas(session) {
  try {
    const response = await fetch("/api/nas", {signal: AbortSignal.timeout(5000)});
    const data = response.ok ? await response.json() : null;
    if (csrf === session) { nasReady = data; renderNas(); }
  } catch { if (csrf === session) { nasReady = null; renderNas(); } }
}
async function nasCommand(action) {
  if (!csrf || nasBusy || (action === "shutdown" && !window.confirm(t("nasConfirm")))) return;
  const session = csrf;
  nasBusy = true;
  nasMessage = null;
  renderNas();
  try {
    const response = await fetch("/api/nas", {method:"POST",
      headers:{"Content-Type":"application/json","X-CSRF-Token":session},
      body:JSON.stringify({action,confirmed:true}), signal:AbortSignal.timeout(12000)});
    if (csrf === session) nasMessage = response.ok ? "nasSent" : "nasFailed";
  } catch { if (csrf === session) nasMessage = "nasFailed"; }
  finally {
    nasBusy = false;
    if (csrf === session) { await refreshNas(session); renderNas(); }
  }
}
el("nas-wake").addEventListener("click", () => nasCommand("wake"));
el("nas-off").addEventListener("click", () => nasCommand("shutdown"));
document.addEventListener("panel-language", renderNas);
document.addEventListener("panel-session", () => { nasReady = null; nasMessage = null; renderNas(); });

async function refresh() {
  if (!moduleState || !csrf || loading || document.hidden || el("dashboard").hidden) return;
  loading = true;
  const session = csrf;
  try {
    const response = await fetch("/api/resources", {signal: AbortSignal.timeout(15000)});
    if (csrf !== session) return;
    if (response.status === 401) {
      setSession(null);
      showNotice("expired");
    } else if (response.ok && csrf) {
      const data = await response.json();
      if (csrf !== session) return;
      current = data;
      currentUpdatedAt = new Date();
      latestRefreshFailed = false;
      sampleTrend("cpu", current.cpu?.percent);
      sampleTrend("temperature", (current.thermal?.find(z=>/cpu|soc/i.test(z.label)) || current.thermal?.[0])?.celsius);
      render();
      renderFreshness();
      showNotice(null);
      if (moduleVisible("nas") && ["overview","nas"].includes(selectedPage)) await refreshNas(session);
    } else {
      latestRefreshFailed = true;
      renderFreshness();
      showNotice("connection");
    }
  } catch {
    if (csrf === session) {
      latestRefreshFailed = true;
      renderFreshness();
      showNotice("connection");
    }
  } finally {
    loading = false;
  }
}

el("theme-toggle").addEventListener("click", () => {
  theme = theme === "dark" ? "light" : "dark";
  localStorage.setItem("tx3-theme", theme);
  applyTheme();
});
el("language").addEventListener("click", () => {
  language = language === "vi" ? "en" : "vi";
  sessionStorage.setItem("tx3-language", language);
  applyLanguage();
});
el("login-form").addEventListener("submit", async event => {
  event.preventDefault();
  const button = event.currentTarget.querySelector("button");
  button.disabled = true;
  try {
    const response = await fetch("/api/login", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({username: el("username").value, password: el("password").value})
    });
    if (!response.ok) {
      showNotice(response.status === 401 ? "invalid" : response.status === 429 ? "retry" : "connection");
      return;
    }
    setSession(await response.json());
    showNotice(null);
    await refresh();
  } catch {
    showNotice("connection");
  } finally {
    el("password").value = "";
    button.disabled = false;
  }
});
let refreshTimer = null;
function startPolling() {
  if (refreshTimer) return;
  refreshTimer = setInterval(() => {
    if (document.visibilityState !== "hidden" && csrf && !el("dashboard").hidden) refresh();
  }, 5000);
}
function stopPolling() {
  if (refreshTimer) { clearInterval(refreshTimer); refreshTimer = null; }
}
el("logout").addEventListener("click", async () => {
  try {
    const response = await fetch("/api/logout", {method: "POST", headers: {"X-CSRF-Token": csrf}});
    if (!response.ok && response.status !== 401) throw new Error();
    stopPolling();
    setSession(null);
    showNotice(null);
  } catch {
    showNotice("connection");
  }
});
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "hidden") {
    stopPolling();
  } else if (csrf) {
    refresh();
    startPolling();
  }
});
startPolling();

applyTheme();
applyLanguage();
fetch("/api/session").then(async response => {
  if (response.ok) {
    setSession(await response.json());
    await refresh();
  }
}).catch(() => showNotice("connection"));
