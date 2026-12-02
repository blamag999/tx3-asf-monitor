"use strict";

const adminCopy = {
  vi: {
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

function report(message) {
  el("admin-feedback").hidden = !message;
  el("admin-feedback").textContent = message || "";
}

async function runAction(action, args, label, confirmAction = false, afterPlan = null) {
  if (adminBusy) return report(tr("busy"));
  if (confirmAction && !window.confirm(tr("confirm") + label)) return;
  if (!csrf) return;
  const session = csrf;
  const payload = {action};
  if (args) payload.args = args;
  if (confirmAction) payload.confirm = true;
  adminBusy = true;
  report(tr("working"));
  try {
    const response = await fetch("/api/jobs", {
      method:"POST", headers:{"Content-Type":"application/json", "X-CSRF-Token":session},
      body:JSON.stringify(payload)
    });
    if (response.status === 401) return setSession(null);
    if (response.status === 409) return report(tr("busy"));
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
        report("Local\n" + (result.local.join("\n") || "—") +
               "\nCloud\n" + (result.cloud.join("\n") || "—"));
      } else if (result.changes) {
        report((result.allowed ? "" : tr("refused") + "\n") +
               (result.changes.join("\n") || tr("noChanges")));
      } else {
        report(result.usage ? tr("journal") + " " + result.usage : tr("done"));
      }
      await loadAdmin();
      return afterPlan && result.allowed ? result.changes : null;
    }
  } catch {
    report(tr("error"));
  } finally {
    adminBusy = false;
  }
}

function renderAdmin() {
  el("settings-tab").textContent = tr("title");
  el("settings-title").textContent = tr("title");
  el("reload-admin").textContent = tr("refresh");
  document.querySelectorAll("[data-admin]").forEach(heading => {
    heading.textContent = tr(heading.dataset.admin);
  });
  if (!admin) return;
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
    group.append(node("p", unit + " · " + (t(active) || active || "—") + " · " + enabled));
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
  el("admin-network").replaceChildren(node("p", tr("readOnly")),
    logText(["Tailscale: " + (admin.tailscale || "—"), ...admin.links]));
  el("admin-storage").replaceChildren(node("p", tr("readOnly")),
    logText(admin.storage), logText(admin.hardware.map(item => item.policy + " · " + item.governor + " · " + item.mhz + " MHz")));
  el("admin-software").replaceChildren(...Object.entries(admin.packages).map(([pkg, version]) => {
    const group = node("div");
    const operation = version ? "remove" : "install";
    group.append(node("p", pkg + " · " + (version || tr("absent"))),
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
    if (csrf) renderAdmin();
  } catch {
    report(tr("error"));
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
  if (csrf && adminOpen) loadAdmin();
}

el("settings-tab").addEventListener("click", () => switchSection(true));
el("overview-tab").addEventListener("click", () => switchSection(false));
el("reload-admin").addEventListener("click", loadAdmin);
document.addEventListener("panel-language", renderAdmin);
document.addEventListener("panel-session", () => {
  el("sections").hidden = !csrf;
  if (!csrf) {
    admin = null;
    report(null);
  }
  switchSection(false);
});
renderAdmin();
