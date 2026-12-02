"use strict";

const adminCopy = {
  vi: {
    updates:"Cập nhật", updatesNote:"Kiểm tra bản phát hành đã ký trên GitHub.",
    check:"Kiểm tra", apply:"Cài bản mới", installedVersion:"Đang dùng", latestVersion:"Bản mới nhất",
    releasePage:"GitHub Releases", noRelease:"Chưa tìm thấy bản phát hành đã ký.",
    keyRequired:"Cần cài khóa xác minh trên TX3 để bật cập nhật.",
    queued:"Đã lên lịch. Panel có thể khởi động lại và yêu cầu đăng nhập.",
    htop:"Xem tiến trình, CPU và RAM trong terminal.",
    tree:"Xem cây thư mục trong terminal.",
    ncdu:"Tìm thư mục chiếm nhiều dung lượng.",
    systemNote:"Đặt tên máy, múi giờ và đồng bộ giờ.", servicesNote:"Bật/tắt ASF và lịch Monitor.",
    softwareNote:"Công cụ tùy chọn. Xem thay đổi trước khi cài.",
    backupNote:"Kiểm tra hoặc chạy sao lưu ngoài lịch.", maintenanceNote:"Theo dõi lỗi và dung lượng journal.",
    storageDetails:"Thiết bị lưu trữ", interfaces:"Interface", unknown:"Chưa rõ", success:"Thành công", failure:"Thất bại",
    title:"Cài đặt", system:"Hệ thống", services:"Dịch vụ", network:"Mạng và Tailscale",
    storage:"Lưu trữ và phần cứng", software:"Phần mềm", backup:"Sao lưu", maintenance:"Bảo trì",
    hostname:"Tên máy", timezone:"Múi giờ (ví dụ Asia/Ho_Chi_Minh)", save:"Lưu",
    ntpOn:"Bật NTP", ntpOff:"Tắt NTP", enabled:"Tự khởi động", allUnits:"Toàn bộ dịch vụ phát hiện được",
    start:"Bắt đầu", stop:"Dừng", restart:"Khởi động lại", enable:"Bật tự khởi động", disable:"Tắt tự khởi động",
    install:"Cài", remove:"Gỡ", plan:"Xem thay đổi", absent:"Chưa cài", noChanges:"Không có thay đổi.",
    refused:"Kế hoạch vượt giới hạn cho phép.", runBackup:"Tạo bản sao lưu", sync:"Đồng bộ", verify:"Xác minh",
    archiveList:"Danh sách bản sao", journal:"Dung lượng journal", clean:"Dọn journal lưu trữ quá 30 ngày", failed:"Unit lỗi",
    working:"Đang thực hiện…", done:"Đã hoàn tất.", error:"Thao tác thất bại. Kiểm tra trạng thái trên TX3.",
    confirm:"Xác nhận thao tác: ", busy:"Đang có thao tác khác. Thử lại sau.", monitor:"Lịch Monitor",
    readOnly:"Thông tin chỉ đọc", available:"Chưa có dữ liệu", refresh:"Làm mới"
  },
  en: {
    updates:"Updates", updatesNote:"Check for signed GitHub releases.",
    check:"Check", apply:"Install update", installedVersion:"Installed", latestVersion:"Latest",
    releasePage:"GitHub Releases", noRelease:"No signed release found.",
    keyRequired:"Install the verification key on TX3 to enable updates.",
    queued:"Scheduled. The panel may restart and ask you to sign in.",
    htop:"Inspect processes, CPU and RAM in a terminal.",
    tree:"Display a directory tree in a terminal.",
    ncdu:"Find directories that use the most space.",
    systemNote:"Set the hostname, time zone and time synchronization.", servicesNote:"Manage ASF and the Monitor timer.",
    softwareNote:"Optional tools. Review changes before installing.",
    backupNote:"Verify or run backups outside the schedule.", maintenanceNote:"Check failed units and journal usage.",
    storageDetails:"Storage devices", interfaces:"Interfaces", unknown:"Unknown", success:"Success", failure:"Failed",
    title:"Settings", system:"System", services:"Services", network:"Network and Tailscale",
    storage:"Storage and hardware", software:"Software", backup:"Backup", maintenance:"Maintenance",
    hostname:"Hostname", timezone:"Time zone (e.g. Asia/Ho_Chi_Minh)", save:"Save",
    ntpOn:"Enable NTP", ntpOff:"Disable NTP", enabled:"Autostart", allUnits:"All detected units",
    start:"Start", stop:"Stop", restart:"Restart", enable:"Enable", disable:"Disable",
    install:"Install", remove:"Remove", plan:"Review changes", absent:"Not installed", noChanges:"No changes.",
    refused:"The plan exceeds the allowed changes.", runBackup:"Create backup", sync:"Sync", verify:"Verify",
    archiveList:"List archives", journal:"Journal disk usage", clean:"Remove archived journal files older than 30 days", failed:"Failed units",
    working:"Working…", done:"Completed.", error:"The action failed. Check the host for details.",
    confirm:"Confirm action: ", busy:"Another action is running. Try again later.", monitor:"Monitor schedule",
    readOnly:"Read-only information", available:"Unavailable", refresh:"Refresh"
  }
};

let admin = null;
let adminOpen = false;
let adminBusy = false;
let inventoryPending = false;
let updateState = null;
const outcomes = new Map();
const tr = key => adminCopy[language][key];

function node(tag, value) {
  const element = document.createElement(tag);
  if (value) element.textContent = value;
  return element;
}

function actionButton(label, handler) {
  const control = node("button", label);
  control.type = "button";
  control.addEventListener("click", handler);
  return control;
}

function actionGroup(...buttons) {
  const group = node("div");
  group.className = "actions";
  group.append(...buttons);
  return group;
}

function logText(lines) {
  return node("pre", lines.length ? lines.join("\n") : tr("available"));
}

function controlForm(key, value, handler) {
  const form = node("form");
  const label = node("label", tr(key));
  const input = node("input");
  input.id = "admin-" + key;
  input.value = value || "";
  input.required = true;
  label.htmlFor = input.id;
  form.append(label, input, node("button", tr("save")));
  form.addEventListener("submit", event => {
    event.preventDefault();
    handler(input.value.trim());
  });
  return form;
}

function actionArea(action) {
  if (action === "service") return "services";
  if (action.startsWith("backup")) return "backup";
  if (action.startsWith("package")) return "software";
  if (action.startsWith("journal")) return "maintenance";
  if (action.startsWith("update")) return "updates";
  return "system";
}

function badge(text, tone) {
  const item = node("span", text);
  item.className = "badge " + tone;
  return item;
}

function stateBadge(state) {
  const tone = state === "active" ? "good" : state === "failed" ? "bad" :
    ["activating", "deactivating"].includes(state) ? "warn" : "neutral";
  return badge(t(state) || state || tr("unknown"), tone);
}

function renderResult(area, result) {
  const target = el("result-" + area);
  target.hidden = !result;
  if (!result) {
    target.replaceChildren();
    return;
  }
  const {label, tone, text} = result;
  const status = tone === "good" ? tr("success") : tone === "bad" ? tr("failure") : tr("working");
  target.replaceChildren(actionGroup(badge(status, tone), node("strong", label)), node("pre", text));
}

function report(area, label, tone, text) {
  const result = {label, tone, text};
  outcomes.set(area, result);
  renderResult(area, result);
}

async function runAction(action, args, label, confirmAction = false, afterPlan = null) {
  const area = actionArea(action);
  if (adminBusy) return report(area, label, "warn", tr("busy"));
  if (confirmAction && !window.confirm(tr("confirm") + label)) return;
  if (!csrf) return;
  const session = csrf;
  const payload = {action};
  if (args) payload.args = args;
  if (confirmAction) payload.confirm = true;
  adminBusy = true;
  report(area, label, "warn", tr("working"));
  try {
    const response = await fetch("/api/jobs", {
      method:"POST", headers:{"Content-Type":"application/json", "X-CSRF-Token":session},
      body:JSON.stringify(payload)
    });
    if (response.status === 401) return setSession(null);
    if (response.status === 409) return report(area, label, "warn", tr("busy"));
    if (!response.ok) throw new Error();
    const {id} = await response.json();
    while (csrf === session) {
      await new Promise(resolve => setTimeout(resolve, 1000));
      const state = await fetch("/api/jobs/" + id);
      if (state.status === 401) return setSession(null);
      if (!state.ok) throw new Error();
      const result = await state.json();
      if (result.state === "running") continue;
      if (result.state !== "succeeded") throw new Error();
      if (result.local && result.cloud) {
        report(area, label, "good", "Local\n" + (result.local.join("\n") || "—") +
               "\nCloud\n" + (result.cloud.join("\n") || "—"));
      } else if (result.changes) {
        report(area, label, result.allowed ? "good" : "bad", (result.allowed ? "" : tr("refused") + "\n") +
               (result.changes.join("\n") || tr("noChanges")));
      } else if (action === "update-install") {
        report(area, label, "warn", tr("queued"));
      } else {
        report(area, label, "good", result.usage ? tr("journal") + " " + result.usage : tr("done"));
      }
      await loadAdmin();
      return afterPlan && result.allowed ? result.changes : null;
    }
  } catch {
    if (csrf === session) report(area, label, "bad", tr("error"));
  } finally {
    adminBusy = false;
  }
}

function renderUpdates() {
  const releaseLink = node("a", tr("releasePage"));
  releaseLink.href = "https://github.com/blamag999/tx3-asf-monitor/releases";
  releaseLink.target = "_blank";
  releaseLink.rel = "noopener noreferrer";
  const actions = actionGroup(actionButton(tr("check"), checkUpdates), releaseLink);
  const contents = [];
  if (updateState) {
    contents.push(actionGroup(node("span", tr("installedVersion")), badge(updateState.installed, "neutral")));
    if (updateState.latest) {
      contents.push(actionGroup(node("span", tr("latestVersion")),
        badge(updateState.latest, updateState.available ? "warn" : "good")));
    }
    if (updateState.last) {
      const tone = {running:"warn", installed:"good", failed:"bad"}[updateState.last.state];
      const label = {running:"working", installed:"success", failed:"failure"}[updateState.last.state];
      contents.push(actionGroup(badge(tr(label), tone), node("strong", updateState.last.tag)));
    }
    if (!updateState.enabled) contents.push(node("p", tr("keyRequired")));
    if (updateState.available && updateState.enabled) {
      actions.append(actionButton(tr("apply"), () => runAction("update-install",
        {tag:updateState.latest}, tr("apply") + " " + updateState.latest, true)));
    }
  }
  el("admin-updates").replaceChildren(...contents, actions);
}

async function checkUpdates() {
  if (!csrf) return;
  report("updates", tr("check"), "warn", tr("working"));
  try {
    const response = await fetch("/api/updates");
    if (response.status === 401) return setSession(null);
    if (!response.ok) throw new Error();
    updateState = await response.json();
    renderUpdates();
    report("updates", tr("check"), updateState.latest ? "good" : "warn",
      updateState.latest ? updateState.latest : tr("noRelease"));
  } catch {
    report("updates", tr("check"), "bad", tr("error"));
  }
}

function renderAdmin() {
  el("settings-tab").textContent = tr("title");
  el("settings-title").textContent = tr("title");
  el("reload-admin").textContent = tr("refresh");
  document.querySelectorAll("[data-admin]").forEach(heading => {
    heading.textContent = tr(heading.dataset.admin);
  });
  for (const [area, result] of outcomes) renderResult(area, result);
  renderUpdates();
  if (!admin) return;
  el("overview-tailscale").replaceChildren(actionGroup(node("strong", "Tailscale"), stateBadge(admin.tailscale)));
  el("overview-links").replaceChildren(logText(admin.links));
  el("overview-storage").replaceChildren(logText(admin.storage));
  el("overview-hardware").replaceChildren(logText(admin.hardware.map(item =>
    item.policy + " · " + item.governor + " · " + item.mhz + " MHz")));
  el("admin-system").replaceChildren(
    controlForm("hostname", current?.hostname, value => runAction("hostname", {value}, tr("hostname"), true)),
    controlForm("timezone", admin.time.Timezone, value => runAction("timezone", {value}, tr("timezone"), true)),
    logText(Object.entries(admin.time).map(([key, value]) => key + " " + value)),
    actionGroup(...[true, false].map(value => {
      const label = tr(value ? "ntpOn" : "ntpOff");
      return actionButton(label, () => runAction("ntp", {value}, label, true));
    }))
  );
  const services = admin.units.filter(entry => entry.managed).map(({unit, enabled, active}) => {
    const group = node("div");
    group.className = "admin-item";
    group.append(actionGroup(node("strong", unit), stateBadge(active),
      badge(enabled, enabled === "enabled" ? "good" : "neutral")));
    const operations = unit.endsWith(".timer") ? ["start","stop","enable","disable"] :
      ["start","stop","restart","enable","disable"];
    group.append(actionGroup(...operations.map(operation =>
      actionButton(tr(operation), () => runAction("service", {unit, operation}, tr(operation) + " " + unit, true)))));
    return group;
  });
  const units = node("details");
  units.append(node("summary", tr("allUnits")),
    logText(admin.units.map(entry => entry.unit + " · " + (entry.active || "—") + " · " + entry.enabled)));
  el("admin-services").replaceChildren(...services, node("h3", tr("monitor")), logText(admin.monitor), units);
  el("admin-software").replaceChildren(...Object.entries(admin.packages).map(([pkg, version]) => {
    const group = node("div");
    const operation = version ? "remove" : "install";
    group.className = "admin-item";
    group.append(actionGroup(node("strong", pkg), badge(version || tr("absent"), version ? "good" : "neutral")),
      Object.assign(node("p", tr(pkg)), {className:"card-note"}),
      actionGroup(
        actionButton(tr("plan"), () => runAction("package-plan", {package:pkg, operation}, tr("plan"))),
        actionButton(tr(operation), async () => {
          const changes = await runAction("package-plan", {package:pkg, operation}, tr("plan"), false, true);
          if (changes?.length) {
            await runAction("package-" + operation, {package:pkg},
              tr(operation) + " " + pkg + "\n" + changes.join("\n"), true);
          }
        })
      ));
    return group;
  }));
  el("admin-backup").replaceChildren(logText(admin.backup), actionGroup(
    actionButton(tr("runBackup"), () => runAction("backup", null, tr("runBackup"), true)),
    actionButton(tr("sync"), () => runAction("backup-sync", null, tr("sync"), true)),
    actionButton(tr("verify"), () => runAction("backup-verify", null, tr("verify"))),
    actionButton(tr("archiveList"), () => runAction("backup-inventory", null, tr("archiveList")))
  ));
  el("admin-maintenance").replaceChildren(node("h3", tr("failed")), logText(admin.failed), actionGroup(
    actionButton(tr("journal"), () => runAction("journal-usage", null, tr("journal"))),
    actionButton(tr("clean"), () => runAction("journal-clean", null, tr("clean"), true))
  ));
}

async function loadAdmin() {
  if (!csrf || inventoryPending) return;
  inventoryPending = true;
  try {
    const response = await fetch("/api/admin");
    if (response.status === 401) return setSession(null);
    if (!response.ok) throw new Error();
    admin = await response.json();
    el("inventory-feedback").hidden = true;
    if (csrf) renderAdmin();
  } catch {
    el("inventory-feedback").textContent = tr("error");
    el("inventory-feedback").hidden = false;
  } finally {
    inventoryPending = false;
  }
}

function switchSection(settings) {
  adminOpen = settings;
  el("dashboard").hidden = !csrf || adminOpen;
  el("settings").hidden = !csrf || !adminOpen;
  el("settings-tab").setAttribute("aria-pressed", String(adminOpen));
  el("overview-tab").setAttribute("aria-pressed", String(!adminOpen));
  if (csrf && (adminOpen || !admin)) loadAdmin();
}

el("settings-tab").addEventListener("click", () => switchSection(true));
el("overview-tab").addEventListener("click", () => switchSection(false));
el("reload-admin").addEventListener("click", loadAdmin);
el("refresh").addEventListener("click", loadAdmin);
document.addEventListener("panel-language", renderAdmin);
document.addEventListener("panel-session", () => {
  el("sections").hidden = !csrf;
  if (!csrf) {
    admin = null;
    updateState = null;
    for (const area of outcomes.keys()) renderResult(area, null);
    outcomes.clear();
  }
  switchSection(false);
});
renderAdmin();
