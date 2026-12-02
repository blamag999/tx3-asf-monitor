"use strict";

const translations = {
  vi: {
    login: "Đăng nhập", logout: "Đăng xuất", password: "Khóa Control Panel",
    overview: "Dashboard", light: "Giao diện sáng", dark: "Giao diện tối", skip: "Đến nội dung", refresh: "Làm mới", memory: "Bộ nhớ",
    storage: "Lưu trữ", root: "Phân vùng gốc", system: "Thiết bị", uptime: "Thời gian hoạt động",
    temperature: "Nhiệt độ", network: "Mạng", services: "Dịch vụ", unavailable: "Chưa có dữ liệu",
    cores: "lõi", core: "Lõi", used: "đã dùng", available: "còn trống", updated: "Cập nhật",
    day: "ngày", active: "Đang chạy", inactive: "Đã dừng", failed: "Lỗi",
    activating: "Đang khởi động", deactivating: "Đang dừng",
    invalid: "Khóa đăng nhập không đúng.", retry: "Đợi một giây rồi thử lại.",
    connection: "Không đọc được dữ liệu. Kiểm tra kết nối và thử lại.",
    expired: "Phiên đã hết hạn. Vui lòng đăng nhập lại.",
    passwordChanged: "Đã đổi mật khẩu. Đăng nhập lại bằng mật khẩu mới."
  },
  en: {
    login: "Sign in", logout: "Sign out", password: "Control Panel password",
    overview: "Dashboard", light: "Light appearance", dark: "Dark appearance", skip: "Skip to content", refresh: "Refresh", memory: "Memory",
    storage: "Storage", root: "Root filesystem", system: "Device", uptime: "Uptime",
    temperature: "Temperature", network: "Network", services: "Services", unavailable: "Unavailable",
    cores: "cores", core: "Core", used: "used", available: "available", updated: "Updated",
    day: "d", active: "Running", inactive: "Stopped", failed: "Failed",
    activating: "Starting", deactivating: "Stopping",
    invalid: "The sign-in password is incorrect.", retry: "Wait a second and retry.",
    connection: "Could not read data. Check the connection and try again.",
    expired: "Session expired. Sign in again.",
    passwordChanged: "Password changed. Sign in with your new password."
  }
};

const serviceNames = {"asf.service": "ASF", "tx3-asf-monitor.timer": "Monitor", "tx3-backup.timer": "Backup"};
const el = id => document.getElementById(id);
let language = sessionStorage.getItem("tx3-language") === "en" ? "en" : "vi";
let csrf = null;
let current = null;
let updated = null;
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

function render() {
  if (!current) return;
  const {cpu, ram, swap, zram, thermal, disk, emmc, addresses, services, uptime, hostname} = current;
  el("hostname").textContent = hostname;
  el("updated").textContent = t("updated") + " " + updated.toLocaleTimeString(language);
  el("cpu-value").textContent = percent(cpu.percent);
  el("cores").textContent = cpu.count ? cpu.count + " " + t("cores") : "—";
  rows("cpu-cores", Object.entries(cpu.cores).map(([name, value]) => [t("core") + " " + name.slice(3), percent(value)]));
  meter("ram", ram);
  meter("disk", disk);
  el("swap").textContent = swap ? bytes(swap.used) + " / " + bytes(swap.total) : "—";
  el("zram").textContent = zram.length ? bytes(zram.reduce((sum, device) => sum + device.memory, 0)) : "—";
  rows("emmc", [...emmc.map(device => ["eMMC " + device.name, bytes(device.bytes)]),
                [t("available"), bytes(disk.free)]]);
  const minutes = uptime === null ? null : Math.floor(uptime / 60);
  el("uptime").textContent = minutes === null ? "—" :
    Math.floor(minutes / 1440) + " " + t("day") + " " + Math.floor(minutes % 1440 / 60) + "h " + minutes % 60 + "m";
  rows("thermal", thermal.map(zone => [zone.label, zone.celsius.toLocaleString(language) + " °C"]));
  rows("addresses", addresses.map(link => [link.interface, link.address + "/" + link.prefix]));
  rows("services", Object.entries(services).map(([unit, state]) =>
    [serviceNames[unit], t(state) || state || t("unavailable"),
      state === "active" ? "good" : state === "failed" ? "bad" :
        ["activating", "deactivating"].includes(state) ? "warn" : "neutral"]));
}

function showNotice(key) {
  notice = key;
  el("notice").textContent = key ? t(key) : "";
  el("notice").hidden = !key;
  el("notice").classList.toggle("success", key === "passwordChanged");
}

function applyTheme() {
  document.documentElement.dataset.theme = theme;
  const control = el("theme-toggle");
  control.dataset.text = theme === "dark" ? "light" : "dark";
  control.textContent = t(control.dataset.text);
}

function applyLanguage() {
  document.documentElement.lang = language;
  const alternative = language === "vi" ? "English" : "Tiếng Việt";
  el("language").textContent = language === "vi" ? "EN" : "VI";
  el("language").setAttribute("aria-label", alternative);
  document.querySelectorAll("[data-text]").forEach(node => { node.textContent = t(node.dataset.text); });
  showNotice(notice);
  render();
  document.dispatchEvent(new Event("panel-language"));
}

function setSession(token) {
  csrf = token;
  el("dashboard").hidden = !csrf;
  el("logout").hidden = !csrf;
  el("login").hidden = !!csrf;
  if (!csrf) current = null;
  document.dispatchEvent(new Event("panel-session"));
}

async function refresh() {
  if (!csrf || loading) return;
  loading = true;
  el("refresh").disabled = true;
  try {
    const response = await fetch("/api/resources");
    if (response.status === 401) {
      setSession(null);
      showNotice("expired");
    } else if (response.ok && csrf) {
      current = await response.json();
      updated = new Date();
      render();
      showNotice(null);
    } else {
      showNotice("connection");
    }
  } catch {
    showNotice("connection");
  } finally {
    loading = false;
    el("refresh").disabled = false;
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
el("refresh").addEventListener("click", refresh);
el("login-form").addEventListener("submit", async event => {
  event.preventDefault();
  const button = event.currentTarget.querySelector("button");
  button.disabled = true;
  try {
    const response = await fetch("/api/login", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({password: el("password").value})
    });
    el("password").value = "";
    if (!response.ok) {
      showNotice(response.status === 401 ? "invalid" : response.status === 429 ? "retry" : "connection");
      return;
    }
    setSession((await response.json()).csrf);
    showNotice(null);
    await refresh();
  } catch {
    showNotice("connection");
  } finally {
    button.disabled = false;
  }
});
el("logout").addEventListener("click", async () => {
  try {
    const response = await fetch("/api/logout", {method: "POST", headers: {"X-CSRF-Token": csrf}});
    if (!response.ok && response.status !== 401) throw new Error();
    setSession(null);
    showNotice(null);
  } catch {
    showNotice("connection");
  }
});
document.addEventListener("visibilitychange", () => { if (!document.hidden) refresh(); });
setInterval(() => { if (!document.hidden) refresh(); }, 5000);

applyTheme();
applyLanguage();
fetch("/api/session").then(async response => {
  if (response.ok) {
    setSession((await response.json()).csrf);
    await refresh();
  }
}).catch(() => showNotice("connection"));
