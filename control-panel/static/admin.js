"use strict";

const adminCopy = {
  vi: { maintenanceGroup:"Bảo trì & Sao lưu",
    rollback:"Quay lại", updates:"Cập nhật", rollbackVersion:"Bản có thể quay lại",
    check:"Kiểm tra GitHub", apply:"Cài bản mới", installedVersion:"Phiên bản đang dùng",
    latestVersion:"Bản ổn định mới nhất trên GitHub", releasePage:"Trang phát hành GitHub",
    unchecked:"Bấm Kiểm tra GitHub để tìm bản cập nhật.",
    newer:"Có bản ổn định mới để cài.", upToDate:"Bạn đang dùng bản ổn định mới nhất.",
    ahead:"Bản đang dùng mới hơn bản ổn định trên GitHub.", checking:"Đang kiểm tra GitHub…",
    noRelease:"GitHub chưa có bản ổn định có gói và chữ ký phù hợp.",
    checkFailed:"Không kết nối được với GitHub. Hãy thử lại.",
    localFailed:"Không đọc được thông tin phiên bản trên TX3. Hãy thử lại.",
    lastUpdate:"Thao tác phiên bản gần nhất",
    keyRequired:"Cần cài khóa xác minh trên TX3 để bật cập nhật.",
    queued:"Đã lên lịch. Panel có thể khởi động lại và yêu cầu đăng nhập.",
    updateScheduled:"Đã lên lịch", updateInstalling:"Đang cài đặt…", updateInstalled:"Đã cài đặt", updateFailed:"Cài đặt thất bại",
    systemNote:"Đặt tên máy, múi giờ và đồng bộ giờ.", servicesNote:"Bật/tắt ASF và lịch Monitor.",
    backupNote:"Kiểm tra hoặc chạy sao lưu ngoài lịch.", maintenanceNote:"Dọn file tạm, cache, journal và xem nhật ký lệnh.",
    storageDetails:"Thiết bị lưu trữ", interfaces:"Interface", unknown:"Chưa rõ", success:"Thành công", failure:"Thất bại",
    changePassword:"Đổi mật khẩu", passwordNote:"Ít nhất 8 ký tự. Mọi phiên sẽ đăng xuất sau khi đổi.",
    currentPassword:"Khóa hoặc mật khẩu hiện tại", newPassword:"Mật khẩu mới", confirmPassword:"Nhập lại mật khẩu mới",
    differentPassword:"Hai mật khẩu mới không khớp.", invalidPassword:"Dùng mật khẩu khác, tối thiểu 8 ký tự.",
    incorrectPassword:"Khóa hoặc mật khẩu hiện tại không đúng.",
    title:"Cài đặt", system:"Hệ thống", services:"Dịch vụ", network:"Mạng và Tailscale",
    storage:"Lưu trữ và phần cứng", backup:"Sao lưu", maintenance:"Bảo trì",
    hostname:"Tên máy", timezone:"Múi giờ (ví dụ Asia/Ho_Chi_Minh)", save:"Lưu",
    ntp:"Đồng bộ giờ tự động", running:"Đang chạy", on:"Bật", off:"Tắt", more:"Thao tác khác", failedNone:"Không có unit lỗi", enabled:"Tự khởi động", allUnits:"Toàn bộ dịch vụ phát hiện được",
    start:"Bắt đầu", stop:"Dừng", restart:"Khởi động lại", enable:"Bật tự khởi động", disable:"Tắt tự khởi động",
    runBackup:"Tạo bản sao lưu", sync:"Đồng bộ", verify:"Xác minh",
    autoMaintenance:"Bảo trì tự động (04:00)", nextRun:"Lần chạy kế tiếp", lastRun:"Lần chạy gần nhất",
    tempUsage:"File tạm / cache", journal:"Journal", reclaimable:"Có thể giải phóng",
    checkMaint:"Kiểm tra", cleanNow:"Dọn ngay", cleanConfirm:"Dọn dẹp file tạm, cache và journal theo chính sách bảo trì",
    commandLogs:"Nhật ký lệnh", errorsOnly:"Chỉ hiện lỗi", copyLogs:"Sao chép", downloadLogs:"Tải xuống", copied:"Đã sao chép.",
    failed:"Unit lỗi",
    archiveList:"Danh sách bản sao", backupRecovery:"Sao lưu & phục hồi", rclone_unconfigured:"Chưa cấu hình", rclone_verified:"Đã xác minh", rclone_failed:"Kiểm tra quyền Drive và OAuth", recoveryGuide:"Hướng dẫn phục hồi", cloudUnknown:"Chưa có kết quả xác minh", latestArchive:"Snapshot đã xác minh gần nhất", baseline:"Baseline", baselineMissing:"Thiếu baseline", journal:"Dung lượng journal", clean:"Dọn dẹp", cleanConfirm:"Dọn journal lưu trữ quá 30 ngày", failed:"Unit lỗi",
    working:"Đang thực hiện…", done:"Đã hoàn tất.", error:"Thao tác thất bại. Kiểm tra trạng thái trên TX3.",
    confirm:"Xác nhận thao tác: ", busy:"Đang có thao tác khác. Thử lại sau.", monitor:"Lịch Monitor",
    rcloneConfig:"Cấu hình Rclone", rcloneQuickRecovery:"Tạo nhanh [tx3recovery]", rcloneNew:"+ Tạo remote mới", rcloneEdit:"Tùy chỉnh", rcloneDelete:"Xóa", rcloneTestShort:"Kiểm tra", cancel:"Đóng", rcloneSave:"Lưu remote", rcloneTest:"Kiểm tra kết nối", rcloneRemoteName:"Tên remote", rcloneFolderId:"Root Folder ID (Drive)", rcloneTarget:"Remote đích (Crypt)", rcloneToken:"Token JSON (để trống nếu giữ nguyên)", rcloneCloneFrom:"Dùng chung OAuth từ",
    backupPassTitle:"Mật khẩu gói sao lưu", backupPassLabel:"Mật khẩu mới (8–256 ký tự)", backupPassConfirm:"Nhập lại mật khẩu", backupPassMismatch:"Mật khẩu nhập lại không khớp.", backupPassSave:"Đặt mật khẩu",
    readOnly:"Thông tin chỉ đọc", available:"Chưa có dữ liệu", refresh:"Làm mới"
  },
  en: { maintenanceGroup:"Maintenance & Backup",
    rollback:"Rollback", updates:"Updates", rollbackVersion:"Rollback version",
    check:"Check GitHub", apply:"Install update", installedVersion:"Installed version",
    latestVersion:"Latest stable on GitHub", releasePage:"GitHub releases",
    unchecked:"Select Check GitHub to look for updates.",
    newer:"A new stable version is available.", upToDate:"You are on the latest stable version.",
    ahead:"Your installed version is newer than GitHub’s stable release.", checking:"Checking GitHub…",
    noRelease:"GitHub has no stable release with the required package and signature.",
    checkFailed:"Could not check GitHub. Try again.",
    localFailed:"Could not read the installed version on TX3. Try again.",
    lastUpdate:"Last version action",
    keyRequired:"Install the verification key on TX3 to enable updates.",
    queued:"Scheduled. The panel may restart and ask you to sign in.",
    updateScheduled:"Scheduled", updateInstalling:"Installing…", updateInstalled:"Installed", updateFailed:"Failed",
    systemNote:"Set the hostname, time zone and time synchronization.", servicesNote:"Manage ASF and the Monitor timer.",
    backupNote:"Verify or run backups outside the schedule.", maintenanceNote:"Clean temp files, cache, journal and view command logs.",
    storageDetails:"Storage devices", interfaces:"Interfaces", unknown:"Unknown", success:"Success", failure:"Failed",
    changePassword:"Change password", passwordNote:"Use at least 8 characters. Changing it signs out all sessions.",
    currentPassword:"Current access key or password", newPassword:"New password", confirmPassword:"Repeat new password",
    differentPassword:"The new passwords do not match.", invalidPassword:"Choose a different password of at least 8 characters.",
    incorrectPassword:"The current access key or password is incorrect.",
    title:"Settings", system:"System", services:"Services", network:"Network and Tailscale",
    storage:"Storage and hardware", backup:"Backup", maintenance:"Maintenance",
    hostname:"Hostname", timezone:"Time zone (e.g. Asia/Ho_Chi_Minh)", save:"Save",
    ntp:"Automatic time sync", running:"Running", on:"On", off:"Off", more:"More actions", failedNone:"No failed units", enabled:"Autostart", allUnits:"All detected units",
    start:"Start", stop:"Stop", restart:"Restart", enable:"Enable", disable:"Disable",
    runBackup:"Create backup", sync:"Sync", verify:"Verify",
    autoMaintenance:"Automatic maintenance (04:00)", nextRun:"Next run", lastRun:"Last run",
    tempUsage:"Temp / cache", journal:"Journal", reclaimable:"Reclaimable",
    checkMaint:"Check", cleanNow:"Clean now", cleanConfirm:"Clean temp files, cache and journal per maintenance policy",
    commandLogs:"Command logs", errorsOnly:"Errors only", copyLogs:"Copy", downloadLogs:"Download", copied:"Copied.",
    failed:"Failed units",
    archiveList:"List archives", backupRecovery:"Backup & recovery", rclone_unconfigured:"Unconfigured", rclone_verified:"Verified", rclone_failed:"Check Drive permissions and OAuth", recoveryGuide:"Recovery guide", cloudUnknown:"No verification result yet", latestArchive:"Latest verified snapshot", baseline:"Baseline", baselineMissing:"Baseline missing", journal:"Journal disk usage", clean:"Clean up", cleanConfirm:"Remove archived journal files older than 30 days", failed:"Failed units",
    working:"Working…", done:"Completed.", error:"The action failed. Check the host for details.",
    confirm:"Confirm action: ", busy:"Another action is running. Try again later.", monitor:"Monitor schedule",
    rcloneConfig:"Rclone configuration", rcloneQuickRecovery:"Quick setup [tx3recovery]", rcloneNew:"+ New remote", rcloneEdit:"Edit", rcloneDelete:"Delete", rcloneTestShort:"Test", cancel:"Close", rcloneSave:"Save remote", rcloneTest:"Test connection", rcloneRemoteName:"Remote name", rcloneFolderId:"Root Folder ID (Drive)", rcloneTarget:"Target remote (Crypt)", rcloneToken:"Token JSON (leave blank to keep)", rcloneCloneFrom:"Clone OAuth from",
    backupPassTitle:"Backup password", backupPassLabel:"New password (8–256 characters)", backupPassConfirm:"Confirm password", backupPassMismatch:"Passwords do not match.", backupPassSave:"Set password",
    readOnly:"Read-only information", available:"Unavailable", refresh:"Refresh"
  }
};

let admin = null;
let maintState = null;
let logState = null;
let logErrorsOnly = false;
let adminOpen = false;
let selectedPage = "system";
let adminBusy = false;
let inventoryPending = null;
let updateState = null;
let rcloneState = null;
let rcloneEditing = null;
let updateRequest = null;
let updateError = null;
const outcomes = new Map();
const pending = new Set();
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
  if (action === "backup-inventory") return "archives";
  if (action === "service" || action === "adguard-toggle") return "services";
  if (action.startsWith("backup") || action.startsWith("rclone-")) return "backup";
  if (action.startsWith("journal") || action.startsWith("maintenance")) return "maintenance";
  if (action.startsWith("update")) return "updates";
  return "system";
}

function badge(text, tone) {
  const item = node("span", text);
  item.className = "badge " + tone;
  return item;
}

function toggle(key, label, checked, handler) {
  const busy = pending.has(key);
  const control = node("button");
  control.type = "button";
  control.className = "toggle";
  control.id = "toggle-" + key;
  control.setAttribute("role", "switch");
  control.setAttribute("aria-label", label);
  control.setAttribute("aria-checked", String(checked === true));
  const disabled = busy || checked === null;
  if (disabled) control.setAttribute("aria-disabled", "true");
  const track = node("span");
  track.className = "switch-track";
  track.setAttribute("aria-hidden", "true");
  control.append(node("span", label), track);
  if (busy || checked === null) control.append(badge(tr(busy ? "working" : "unknown"), busy ? "warn" : "neutral"));
  control.addEventListener("click", async () => {
    if (disabled || pending.has(key)) return;
    pending.add(key);
    renderAdmin();
    try {
      await handler(!checked);
    } finally {
      pending.delete(key);
      renderAdmin();
    }
  });
  return control;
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
        const cloudKnown = result.cloud_known !== false;
        const cloud = cloudKnown ? result.cloud.join("\n") || "—" : tr("cloudUnknown");
        const latest = cloudKnown ? result.cloud.at(-1) || "—" : "—";
        const baseline = "tx3-2026-12-02_030000.tar.gz";
        const baselineReady = result.local.includes(baseline) && result.cloud.includes(baseline);
        const baselineStatus = cloudKnown && !baselineReady ? tr("baselineMissing") :
          tr("baseline") + " · " + (baselineReady ? "OK" : "—");
        const rcloneStatus = result.rclone_recovery ? "\nRclone Recovery · " + tr("rclone_" + result.rclone_recovery) : "";
        report(area, label, baselineReady && result.rclone_recovery !== "failed" ? "good" : "warn",
          tr("latestArchive") + " · " + latest + "\n" + baselineStatus + "\nLocal (" + result.local.length + ")\n" +
          (result.local.join("\n") || "—") + "\nCloud" +
          (cloudKnown ? " (" + result.cloud.length + ")" : "") + "\n" + cloud + rcloneStatus);
      } else if (action === "update-install" || action === "update-rollback") {
        report(area, label, "warn", tr("queued"));
      } else if (result.maintenance) {
        const m = result.maintenance;
        const freed = formatSize(m.freed_bytes || 0);
        const warns = (m.warnings || []).join("\n");
        report(area, label, m.status === "failed" ? "bad" : m.status === "skipped_busy" ? "warn" : "good",
          (m.status || tr("done")) + " · " + tr("reclaimable") + ": " + freed + (warns ? "\n" + warns : ""));
      } else if (result.rclone_remotes) {
        rcloneState = result;
        renderRclone();
        report(area, label, "good", tr("done"));
      } else {
        report(area, label, "good", result.usage ? tr("journal") + " " + result.usage : tr("done"));
      }
      if (action !== "backup-inventory" && action !== "rclone-list" && action !== "rclone-test") await loadAdmin(true);
      return afterPlan && result.allowed ? result.changes : null;
    }
  } catch {
    if (csrf === session) report(area, label, "bad", tr("error"));
  } finally {
    adminBusy = false;
  }
}

function renderUpdates(restoreFocus = false) {
  const releaseLink = node("a", tr("releasePage"));
  releaseLink.href = updateState?.release_url || "https://github.com/blamag999/tx3-asf-monitor/releases";
  releaseLink.target = "_blank";
  releaseLink.rel = "noopener noreferrer";
  const check = actionButton(tr("check"), () => loadUpdates(true));
  check.id = "check-panel-updates";
  check.disabled = updateRequest !== null;
  const versions = node("dl");
  versions.className = "update-versions";
  function row(label, value) {
    const displayed = /^panel-v[0-9]+\.[0-9]+\.0$/.test(value)
      ? value.slice(7, -2) : value;
    versions.append(node("dt", tr(label)), node("dd", displayed));
  }
  row("installedVersion", updateState?.installed || "—");
  if (updateState?.latest) row("latestVersion", updateState.latest);
  if (updateState?.rollback) row("rollbackVersion", updateState.rollback);

  let message = updateError || "unchecked";
  if (updateRequest?.remote) message = "checking";
  else if (updateState?.check === "ok") {
    message = updateState.available ? "newer" :
      updateState.installed === updateState.latest ? "upToDate" : "ahead";
  } else if (updateState?.check === "unavailable") message = "noRelease";
  else if (updateState?.check === "failed") message = "checkFailed";

  const status = node("p", tr(message));
  status.className = "update-status";
  status.setAttribute("role", "status");
  const actions = actionGroup(check, releaseLink);
  if (updateState?.available && updateState.enabled) {
    actions.append(actionButton(tr("apply"), () => runAction("update-install",
      {tag:updateState.latest}, tr("apply") + " · " + updateState.latest, true)));
  }
  if (updateState?.rollback) {
    actions.append(actionButton(tr("rollback"), () =>
      runAction("update-rollback", null, tr("rollback") + " · " + updateState.rollback, true)));
  }
  const detail = [];
  if (updateState?.available && !updateState.enabled) detail.push(node("p", tr("keyRequired")));
  if (updateState?.last) {
    const label = {scheduled:"updateScheduled", queued:"updateScheduled", running:"updateInstalling", installed:"updateInstalled", failed:"updateFailed"}[updateState.last.state] || "unknown";
    detail.push(node("p", tr("lastUpdate") + " · " + updateState.last.tag + " · " + tr(label)));
  }
  el("admin-updates").replaceChildren(versions, status, actions, ...detail);
  if (restoreFocus) check.focus();
}

async function loadUpdates(remote = false) {
  const session = csrf;
  if (!session || updateRequest) return;
  const request = {remote};
  const restoreFocus = remote && document.activeElement?.id === "check-panel-updates";
  if (remote && updateState) updateState = {...updateState, latest:null, check:null, available:false};
  updateRequest = request;
  updateError = null;
  renderUpdates();
  try {
    const response = await fetch(remote ? "/api/updates" : "/api/updates/local");
    if (csrf !== session) return;
    if (response.status === 401) return setSession(null);
    if (!response.ok) throw new Error();
    const data = await response.json();
    if (csrf === session) updateState = data;
  } catch {
    if (csrf === session) updateError = remote ? "checkFailed" : "localFailed";
  } finally {
    if (updateRequest === request) {
      updateRequest = null;
      renderUpdates(restoreFocus && adminOpen && selectedPage === "maintenance");
    }
  }
}

function renderAdmin() {
  const focused = document.activeElement?.id;
  el("settings-label").textContent = tr("title");
  el("settings-title").textContent = tr(selectedPage === "maintenance" ? "maintenanceGroup" : selectedPage);
  document.querySelectorAll("[data-admin]").forEach(heading => {
    heading.textContent = tr(heading.dataset.admin);
  });
  for (const [area, result] of outcomes) renderResult(area, result);
  renderUpdates();
  if (!admin) return;
  el("overview-tailscale").replaceChildren(actionGroup(node("strong", "Tailscale"), stateBadge(admin.tailscale)));
  el("overview-hardware").replaceChildren(logText(admin.hardware.map(item =>
    item.policy + " · " + item.governor + " · " + item.mhz + " MHz")));
  el("admin-system").replaceChildren(
    controlForm("hostname", current?.hostname, value => runAction("hostname", {value}, tr("hostname"), true)),
    controlForm("timezone", admin.time.Timezone, value => runAction("timezone", {value}, tr("timezone"), true)),
    toggle("ntp", tr("ntp"), ["yes", "no"].includes(admin.time.NTP) ? admin.time.NTP === "yes" : null,
      value => runAction("ntp", {value}, tr("ntp") + " · " + tr(value ? "on" : "off"), true))
  );
  const services = admin.units.filter(entry => entry.managed).map(({unit, enabled, active}) => {
    const group = node("div");
    group.className = "admin-item";
    const heading = actionGroup(node("strong", unit));
    if (["failed", "activating", "deactivating"].includes(active)) heading.append(stateBadge(active));
    group.append(heading);
    const key = unit.split(".")[0];
    const stable = ["active", "inactive", "failed"].includes(active);
    const configKnown = ["enabled", "disabled"].includes(enabled);
    const act = operation => runAction("service", {unit, operation}, tr(operation) + " " + unit, true);
    group.append(toggle(key + "-running", tr("running"), stable ? active === "active" : null,
      value => act(value ? "start" : "stop")));
    group.append(toggle(key + "-startup", tr("enabled"), configKnown ? enabled === "enabled" : null,
      value => act(value ? "enable" : "disable")));
    if (unit === "asf.service") {
      const more = node("details");
      more.append(node("summary", tr("more")), actionButton(tr("restart"), () => act("restart")));
      group.append(more);
    }
    return group;
  });
  el("admin-services").replaceChildren(...services,
    toggle("adguard-telemetry", language === "vi" ? "Gửi thống kê AdGuard tới Personal Hub" : "Send AdGuard statistics to Personal Hub",
      admin.adguardTelemetry === true, value => runAction("adguard-toggle", {value}, "AdGuard telemetry", true)));
  const rcloneDetails = node("details");
  rcloneDetails.id = "admin-rclone-details";
  const rcloneSummaryEl = node("summary", tr("rcloneConfig"));
  const rcloneBody = node("div");
  rcloneBody.id = "admin-rclone";
  rcloneDetails.append(rcloneSummaryEl, rcloneBody);
  rcloneDetails.addEventListener("toggle", () => {
    if (rcloneDetails.open && !rcloneState) runAction("rclone-list", null, tr("rcloneConfig"));
  });
  const passDetails = node("details");
  passDetails.id = "admin-backup-pass-details";
  const passSummary = node("summary", tr("backupPassTitle"));
  const passForm = node("form");
  passForm.className = "password-form";
  const passIn = node("input");
  passIn.type = "password";
  passIn.minLength = 8;
  passIn.maxLength = 256;
  passIn.required = true;
  const passConfirm = node("input");
  passConfirm.type = "password";
  passConfirm.minLength = 8;
  passConfirm.maxLength = 256;
  passConfirm.required = true;
  const passWrap = (labelText, control) => {
    const box = node("div");
    box.className = "rclone-field";
    box.append(node("label", labelText), control);
    return box;
  };
  passForm.append(
    passWrap(tr("backupPassLabel"), passIn),
    passWrap(tr("backupPassConfirm"), passConfirm),
    actionGroup(Object.assign(node("button", tr("backupPassSave")), {type: "submit"}))
  );
  passForm.addEventListener("submit", async event => {
    event.preventDefault();
    if (passIn.value !== passConfirm.value) {
      report("backup", tr("backupPassTitle"), "bad", tr("backupPassMismatch"));
      return;
    }
    await runAction("backup-password", {password: passIn.value}, tr("backupPassTitle"), true);
    passIn.value = "";
    passConfirm.value = "";
  });
  passDetails.append(passSummary, passForm);

  el("admin-backup").replaceChildren(actionGroup(
    actionButton(tr("runBackup"), () => runAction("backup", null, tr("runBackup"), true)),
    actionButton(tr("sync"), () => runAction("backup-sync", null, tr("sync"), true)),
    actionButton(tr("verify"), () => runAction("backup-verify", null, tr("verify")))
  ), rcloneDetails, passDetails);
  renderRclone();
  renderMaintenance();
  renderLogs();
  if (focused?.startsWith("toggle-")) el(focused)?.focus({preventScroll:true});
}

function renderRclone() {
  const target = el("admin-rclone");
  if (!target) return;
  const remotes = rcloneState?.rclone_remotes || [];
  const hasRecovery = remotes.some(r => r.name === "tx3recovery");
  const list = node("ul");
  list.className = "service-list";
  for (const r of remotes) {
    const li = node("li");
    const title = node("strong", r.name);
    const editBtn = actionButton(tr("rcloneEdit"), () => { rcloneEditing = r; renderRclone(); });
    const testBtn = actionButton(tr("rcloneTestShort"), () => runAction("rclone-test", {name: r.name}, tr("rcloneTest") + " · " + r.name));
    const delBtn = actionButton(tr("rcloneDelete"), async () => {
      await runAction("rclone-delete", {name: r.name}, tr("rcloneDelete") + " · " + r.name, true);
      if (rcloneEditing?.name === r.name) { rcloneEditing = null; renderRclone(); }
    });
    li.append(title, actionGroup(editBtn, testBtn, delBtn));
    list.append(li);
  }
  const quickGroup = actionGroup(
    actionButton(tr("refresh"), () => runAction("rclone-list", null, tr("rcloneConfig"))),
    actionButton(tr("rcloneNew"), () => { rcloneEditing = {}; renderRclone(); })
  );
  if (!hasRecovery) {
    quickGroup.append(actionButton(tr("rcloneQuickRecovery"), () => runAction("rclone-setup-recovery", {}, tr("rcloneQuickRecovery"), true)));
  }
  const children = [quickGroup, list];
  if (rcloneEditing !== null) {
    const form = node("form");
    form.className = "password-form";
    const nameIn = node("input");
    nameIn.placeholder = "tx3recovery";
    nameIn.required = true;
    nameIn.value = rcloneEditing.name || "";
    const typeSel = node("select");
    for (const t of ["drive", "crypt"]) {
      const opt = node("option", t);
      opt.value = t;
      typeSel.append(opt);
    }
    typeSel.value = rcloneEditing.type === "crypt" ? "crypt" : "drive";
    const folderIn = node("input");
    folderIn.placeholder = "root_folder_id";
    folderIn.value = rcloneEditing.root_folder_id || "";
    const targetIn = node("input");
    targetIn.placeholder = "gdrive:tx3-backups";
    targetIn.value = rcloneEditing.remote || "";
    const cloneSel = node("select");
    cloneSel.append(node("option", "—"));
    cloneSel.firstChild.value = "";
    for (const r of remotes.filter(x => x.type === "drive" && x.name !== rcloneEditing.name)) {
      const opt = node("option", r.name);
      opt.value = r.name;
      cloneSel.append(opt);
    }
    const tokenIn = node("input");
    tokenIn.placeholder = '{"access_token":...}';
    const wrap = (labelText, control) => {
      const box = node("div");
      box.className = "rclone-field";
      box.append(node("label", labelText), control);
      return box;
    };
    const syncFields = () => {
      const isDrive = typeSel.value === "drive";
      folderIn.parentElement.hidden = !isDrive;
      cloneSel.parentElement.hidden = !isDrive;
      tokenIn.parentElement.hidden = !isDrive;
      targetIn.parentElement.hidden = isDrive;
    };
    form.append(
      wrap(tr("rcloneRemoteName"), nameIn),
      wrap("Type", typeSel),
      wrap(tr("rcloneCloneFrom"), cloneSel),
      wrap(tr("rcloneFolderId"), folderIn),
      wrap(tr("rcloneTarget"), targetIn),
      wrap(tr("rcloneToken"), tokenIn),
      actionGroup(
        Object.assign(node("button", tr("rcloneSave")), {type: "submit"}),
        actionButton(tr("cancel"), () => { rcloneEditing = null; renderRclone(); })
      )
    );
    typeSel.addEventListener("change", syncFields);
    syncFields();
    form.addEventListener("submit", async event => {
      event.preventDefault();
      const args = {name: nameIn.value.trim(), type: typeSel.value};
      if (typeSel.value === "drive") {
        if (folderIn.value.trim()) args.root_folder_id = folderIn.value.trim();
        if (cloneSel.value) args.clone_from = cloneSel.value;
        if (tokenIn.value.trim()) args.token = tokenIn.value.trim();
      } else if (targetIn.value.trim()) {
        args.remote = targetIn.value.trim();
      }
      await runAction("rclone-save", args, tr("rcloneSave") + " · " + args.name, true);
      rcloneEditing = null;
      renderRclone();
    });
    children.push(form);
  }
  target.replaceChildren(...children);
}

function formatSize(bytes) {
  if (bytes == null) return "—";
  if (bytes < 1024) return bytes + " B";
  if (bytes < 1048576) return (bytes / 1024).toFixed(1) + " KiB";
  return (bytes / 1048576).toFixed(1) + " MiB";
}

function renderMaintenance() {
  const target = el("admin-maintenance");
  if (!maintState) {
    target.replaceChildren(actionGroup(
      actionButton(tr("checkMaint"), () => runAction("maintenance-check", null, tr("checkMaint"))),
      actionButton(tr("cleanNow"), () => runAction("maintenance-run", null, tr("cleanConfirm"), true))
    ));
    return;
  }
  const u = maintState.usage || {};
  const tempBytes = (u.tx3_tmp_bytes || 0) + (u.incomplete_bytes || 0) + (u.apt_cache_bytes || 0);
  const rawNext = maintState.next_run;
  const nextDate = rawNext && /^\d+(?:\.\d+)?$/.test(String(rawNext)) ? new Date(Number(rawNext) * 1000) : new Date(rawNext || NaN);
  const nextText = Number.isFinite(nextDate.valueOf()) ? nextDate.toLocaleString(language) : "—";
  const last = maintState.last_run;
  const lastText = last ? `${last.status || "—"} (${formatSize(last.freed_bytes || 0)})` : "—";
  target.replaceChildren(
    toggle("maintenance-auto", tr("autoMaintenance"), maintState.enabled === true,
      value => runAction("maintenance-toggle", {value}, tr("autoMaintenance") + " · " + tr(value ? "on" : "off"), true)),
    logText([
      `${tr("nextRun")}: ${nextText}`,
      `${tr("lastRun")}: ${lastText}`,
      `${tr("tempUsage")}: ${formatSize(tempBytes)} · ${tr("journal")}: ${formatSize(u.journal_bytes || 0)}`,
      `${tr("reclaimable")}: ${formatSize(u.reclaimable_bytes || 0)}`,
      ...(maintState.warnings || [])
    ]),
    actionGroup(
      actionButton(tr("checkMaint"), () => runAction("maintenance-check", null, tr("checkMaint"))),
      actionButton(tr("cleanNow"), () => runAction("maintenance-run", null, tr("cleanConfirm"), true))
    )
  );
}

function renderLogs() {
  const target = el("admin-logs");
  if (!target) return;
  const filterBtn = actionButton(tr("errorsOnly") + (logErrorsOnly ? " (ON)" : ""), () => {
    logErrorsOnly = !logErrorsOnly;
    loadLogs();
  });
  const copyBtn = actionButton(tr("copyLogs"), async () => {
    const lines = (logState?.entries || []).map(e =>
      `[${e.ts}] ${e.action} (${e.status}, exit=${e.exit_code ?? "-"}) ${e.command}${e.output ? " | " + e.output : ""}`
    ).join("\n");
    try {
      await navigator.clipboard.writeText(lines);
      copyBtn.textContent = tr("copied");
      setTimeout(() => { copyBtn.textContent = tr("copyLogs"); }, 1500);
    } catch {}
  });
  const dlLink = node("a", tr("downloadLogs"));
  dlLink.href = "/api/logs/download?errors_only=" + (logErrorsOnly ? "1" : "0");
  dlLink.download = "tx3-commands.jsonl";
  const rows = logState?.entries || [];
  if (!rows.length) {
    target.replaceChildren(actionGroup(filterBtn, copyBtn, dlLink),
      Object.assign(node("p", tr("available")), {className: "card-note"}));
    return;
  }
  const wrap = node("div");
  wrap.className = "log-table-wrap";
  const table = node("table");
  table.className = "log-table";
  const thead = node("thead");
  const headRow = node("tr");
  for (const col of ["Time", "Action", "Status", "RC", "Command"]) {
    headRow.append(node("th", col));
  }
  thead.append(headRow);
  const tbody = node("tbody");
  for (const e of rows.slice(0, 30)) {
    const trEl = node("tr");
    const tsShort = (e.ts || "").replace("T", " ").replace("Z", "").slice(5, 19);
    trEl.append(node("td", tsShort || "—"), node("td", e.action || "—"));
    const stTd = node("td");
    const tone = e.status === "succeeded" ? "good" : e.status === "failed" ? "bad" : "warn";
    stTd.append(badge(e.status || "—", tone));
    trEl.append(stTd, node("td", e.exit_code != null ? String(e.exit_code) : "—"), node("td", e.command || "—"));
    tbody.append(trEl);
  }
  table.append(thead, tbody);
  wrap.append(table);
  target.replaceChildren(actionGroup(filterBtn, copyBtn, dlLink), wrap);
}

async function loadLogs() {
  if (!csrf) return;
  try {
    const res = await fetch("/api/logs?limit=50&errors_only=" + (logErrorsOnly ? "1" : "0"));
    if (res.status === 401) return setSession(null);
    if (res.ok) {
      logState = await res.json();
      renderLogs();
    }
  } catch {}
}

el("command-log-details")?.addEventListener("toggle", event => {
  if (event.currentTarget.open) loadLogs();
});

async function loadAdmin(afterMutation = false) {
  if (inventoryPending) {
    await inventoryPending;
    if (!afterMutation || inventoryPending) return inventoryPending;
  }
  const session = csrf;
  if (!session) return;
  inventoryPending = (async () => {
    try {
      const [response, maintResp] = await Promise.all([
        fetch("/api/admin"),
        fetch("/api/maintenance").catch(() => null)
      ]);
      if (csrf !== session) return;
      if (response.status === 401) return setSession(null);
      if (!response.ok) throw new Error();
      admin = await response.json();
      if (maintResp && maintResp.ok) maintState = await maintResp.json();
      el("inventory-feedback").hidden = true;
      renderAdmin();
    } catch {
      if (csrf === session) {
        el("inventory-feedback").textContent = tr("error");
        el("inventory-feedback").hidden = false;
      }
    }
  })();
  try {
    await inventoryPending;
  } finally {
    inventoryPending = null;
  }
}

function switchSection(settings) {
  adminOpen = settings;
  el("dashboard").hidden = !csrf || adminOpen;
  el("settings").hidden = !csrf || !adminOpen;
  document.querySelectorAll("[data-page]").forEach(button => {
    const active = adminOpen && button.dataset.page === selectedPage;
    button.setAttribute("aria-pressed", String(active));
  });
  document.querySelectorAll(".admin-grid > article").forEach(card => {
    card.hidden = selectedPage === "maintenance" ? !["card-backup","card-maintenance","card-updates"].includes(card.id) : card.id !== "card-" + selectedPage;
  });
  el("settings-title").textContent = tr(selectedPage === "maintenance" ? "maintenanceGroup" : selectedPage);
  document.body.classList.toggle("authenticated", !!csrf);
  el("overview-tab").setAttribute("aria-pressed", String(!adminOpen));
  el("settings-tab").setAttribute("aria-pressed", String(adminOpen));
  el("settings-tab").setAttribute("aria-expanded", String(adminOpen));
  el("settings-nav").hidden = !csrf;
  el("reload-admin").hidden = selectedPage === "updates";
  if (csrf && adminOpen && selectedPage === "updates") {
    if (!updateState) loadUpdates();
    loadAdmin();
  } else if (csrf && (adminOpen || !admin)) loadAdmin();
}

el("change-password-form").addEventListener("submit", async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const button = form.querySelector("button");
  const label = tr("changePassword");
  if (button.disabled || !csrf) return;
  const current = el("current-password").value;
  const next = el("new-password").value;
  if (next !== el("confirm-password").value) {
    return report("password", label, "bad", tr("differentPassword"));
  }
  const session = csrf;
  button.disabled = true;
  report("password", label, "warn", tr("working"));
  try {
    const response = await fetch("/api/password", {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-CSRF-Token": session},
      body: JSON.stringify({current, new: next})
    });
    if (csrf !== session) return;
    if (response.status === 401) {
      setSession(null);
      showNotice("expired");
      return;
    }
    if (response.ok) {
      setSession(null);
      showNotice("passwordChanged");
      el("password").focus();
      return;
    }
    const details = {400: "invalidPassword", 403: "incorrectPassword", 409: "busy", 429: "retry"};
    const message = details[response.status];
    report("password", label, "bad", message ? (tr(message) || t(message)) : tr("error"));
    if (response.status === 403) {
      el("current-password").value = "";
      el("current-password").focus();
    }
  } catch {
    if (csrf === session) report("password", label, "bad", tr("error"));
  } finally {
    button.disabled = false;
  }
});

el("archive-details").addEventListener("toggle", event => {
  if (event.currentTarget.open) runAction("backup-inventory", null, tr("archiveList"));
});
document.querySelectorAll("[data-page]").forEach(button => button.addEventListener("click", () => {
  selectedPage = button.dataset.page;
  switchSection(true);
}));
el("settings-tab").addEventListener("click", () => switchSection(true));
el("overview-tab").addEventListener("click", () => switchSection(false));
el("reload-admin").addEventListener("click", () => loadAdmin());
el("refresh").addEventListener("click", () => loadAdmin());
document.addEventListener("panel-language", renderAdmin);
document.addEventListener("panel-session", () => {
  el("sections").hidden = !csrf;
  if (!csrf) {
    admin = null;
    updateState = null;
    updateRequest = null;
    updateError = null;
    for (const area of outcomes.keys()) renderResult(area, null);
    outcomes.clear();
    pending.clear();
    el("change-password-form").reset();
  }
  switchSection(false);
});
renderAdmin();

/* === CP V8 Final Integration Extensions === */
(() => {
  const noticeEl = document.getElementById("notice");
  const noticeTextEl = document.getElementById("notice-text");
  const noticeCloseEl = document.getElementById("notice-close");
  let noticeTimer = null;

  function setStatusNotice(kind, text) {
    if (!noticeEl || !noticeTextEl) return;
    if (noticeTimer) { clearTimeout(noticeTimer); noticeTimer = null; }
    if (!text) { noticeEl.hidden = true; return; }
    noticeEl.dataset.kind = kind || "running";
    noticeTextEl.textContent = text;
    noticeEl.hidden = false;
    if (noticeCloseEl) noticeCloseEl.hidden = kind !== "error" && kind !== "warning";
    if (kind === "success") {
      noticeTimer = setTimeout(() => { noticeEl.hidden = true; }, 4000);
    }
  }
  if (noticeCloseEl) {
    noticeCloseEl.addEventListener("click", () => { if (noticeEl) noticeEl.hidden = true; });
  }

  async function v8Run(action, args = {}) {
    const csrfToken = document.cookie.match(/(?:^|;\s*)tx3_csrf=([^;]+)/)?.[1] || "";
    const headers = { "Content-Type": "application/json" };
    if (csrfToken) headers["X-CSRF-Token"] = decodeURIComponent(csrfToken);
    const res = await fetch("/api/admin/action", {
      method: "POST",
      headers,
      body: JSON.stringify({ action, args, confirm: true }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Request failed");
    if (data.job_id) {
      for (let i = 0; i < 60; i++) {
        await new Promise(r => setTimeout(r, 1000));
        const jr = await fetch(`/api/admin/job/${data.job_id}`);
        const jd = await jr.json();
        if (jd.state === "succeeded") return jd;
        if (jd.state === "failed") throw new Error(jd.error || "Job failed");
      }
      throw new Error("Timed out waiting for job");
    }
    return data;
  }

  async function refreshHomeServer() {
    try {
      const r = await fetch("/api/home-server");
      if (!r.ok) return;
      const hs = await r.json();
      const cr = hs.cr8806 || {};
      const ts = hs.tailscale || {};
      const crStatus = document.getElementById("cr8806-status");
      if (crStatus) {
        crStatus.textContent = cr.state || "—";
        crStatus.className = "badge " + (cr.state === "online" ? "good" : cr.state === "offline" ? "bad" : "neutral");
      }
      const crQual = document.getElementById("cr8806-quality");
      if (crQual) crQual.textContent = cr.state === "online" ? "Good" : (cr.state || "—");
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
        tsStatus.textContent = ts.state || "—";
        tsStatus.className = "badge " + (ts.state === "online" ? "good" : ts.state === "offline" ? "bad" : "neutral");
      }
      const tsIp = document.getElementById("tailscale-card-ip");
      if (tsIp) tsIp.textContent = ts.ip || "—";
      const tsPeers = document.getElementById("tailscale-peers");
      if (tsPeers) tsPeers.textContent = ts.peers_total != null ? `${ts.peers_online ?? 0}/${ts.peers_total}` : "—";
    } catch { /* ignore when unauthenticated */ }
  }

  async function refreshOptimization() {
    const optEl = document.getElementById("admin-optimization");
    const wireEl = document.getElementById("admin-wireless");
    const pwrEl = document.getElementById("admin-power");
    if (!optEl || !wireEl) return;
    if (pwrEl && !pwrEl.dataset.wired) {
      pwrEl.dataset.wired = "1";
      pwrEl.innerHTML = `<h3>Power</h3><div class="actions">
        <button type="button" id="btn-reboot">Reboot</button>
        <button type="button" id="btn-shutdown" class="danger-btn">Shutdown</button>
      </div>`;
      pwrEl.querySelector("#btn-reboot")?.addEventListener("click", async () => {
        if (!confirm("Reboot TX3 now?")) return;
        setStatusNotice("running", "Rebooting...");
        try { await v8Run("system-reboot"); setStatusNotice("success", "Reboot scheduled"); } catch (e) { setStatusNotice("error", e.message); }
      });
      pwrEl.querySelector("#btn-shutdown")?.addEventListener("click", async () => {
        if (!confirm("Shutdown TX3 now?")) return;
        setStatusNotice("running", "Shutting down...");
        try { await v8Run("system-shutdown"); setStatusNotice("success", "Shutdown scheduled"); } catch (e) { setStatusNotice("error", e.message); }
      });
    }
    try {
      const r = await fetch("/api/optimization");
      if (!r.ok) return;
      const data = await r.json();
      optEl.innerHTML = "<h3>System Optimization</h3>" + (data.optimizations || []).map(item => `
        <div class="gen-row">
          <div><strong>${item.label_en}</strong><div class="muted">${item.desc_en}${item.ramlog_enabled ? ` (RAMLog: ${item.ramlog_enabled})` : ""}</div></div>
          <div class="actions">
            <span class="badge ${item.active ? "good" : "neutral"}">${item.active ? "Active" : "Off"}</span>
            ${item.can_apply ? `<button type="button" class="compact-btn" data-opt-apply="${item.id}">Apply</button>` : ""}
            ${item.can_rollback ? `<button type="button" class="compact-btn" data-opt-rb="${item.id}">Rollback</button>` : ""}
          </div>
        </div>`).join("");
      optEl.querySelectorAll("[data-opt-apply]").forEach(b => b.addEventListener("click", async () => {
        if (!confirm(`Apply ${b.dataset.optApply}?`)) return;
        setStatusNotice("running", "Applying optimization...");
        try { await v8Run("optimization-apply", { id: b.dataset.optApply }); setStatusNotice("success", "Applied"); refreshOptimization(); } catch (e) { setStatusNotice("error", e.message); }
      }));
      optEl.querySelectorAll("[data-opt-rb]").forEach(b => b.addEventListener("click", async () => {
        if (!confirm(`Rollback ${b.dataset.optRb}?`)) return;
        setStatusNotice("running", "Rolling back optimization...");
        try { await v8Run("optimization-rollback", { id: b.dataset.optRb }); setStatusNotice("success", "Rolled back"); refreshOptimization(); } catch (e) { setStatusNotice("error", e.message); }
      }));

      wireEl.innerHTML = `<h3>Wireless Connectivity</h3>
        <p class="warn-text">Enabling radios may increase power and resource usage. Disabling Wi-Fi or Bluetooth disconnects active wireless links.</p>` +
        (data.wireless || []).map(w => `
          <div class="gen-row">
            <div><strong>${w.id === "wifi" ? "Wi-Fi" : "Bluetooth"}</strong>${w.active_connection ? ' <span class="badge neutral">Connected</span>' : ""}</div>
            <button type="button" class="switch-btn" aria-pressed="${w.enabled}" ${w.available ? "" : "disabled"} data-radio="${w.id}" data-next="${!w.enabled}" data-active="${w.active_connection}">${w.enabled ? "ON" : "OFF"}</button>
          </div>`).join("");
      wireEl.querySelectorAll("[data-radio]").forEach(b => b.addEventListener("click", async () => {
        const id = b.dataset.radio;
        const next = b.dataset.next === "true";
        const active = b.dataset.active === "true";
        if (!next && id === "wifi" && active) {
          if (!confirm("WARNING: Wi-Fi is currently active. Disabling it may drop your management connection. Continue?")) return;
        } else if (!next && id === "bluetooth" && active) {
          if (!confirm("Bluetooth has connected devices. Disable anyway?")) return;
        }
        setStatusNotice("running", `Updating ${id}...`);
        try {
          await v8Run("radio-toggle", { id, enabled: next, force: !next && id === "wifi" && active });
          setStatusNotice("success", `${id} updated`);
        } catch (e) {
          setStatusNotice("error", e.message);
        } finally {
          refreshOptimization();
        }
      }));
    } catch { /* ignore */ }
  }

  document.addEventListener("DOMContentLoaded", () => {
    refreshHomeServer();
    refreshOptimization();
  });
})();

(() => {
  const adguardBtn = document.getElementById("adguard-protection-toggle");
  if (adguardBtn) {
    const syncAdguardBtn = () => {
      const badge = document.getElementById("adguard-protection");
      if (!badge || badge.hidden) { adguardBtn.hidden = true; return; }
      const isOn = badge.classList.contains("good");
      adguardBtn.hidden = false;
      adguardBtn.textContent = isOn ? "Pause DNS" : "Enable DNS";
      adguardBtn.dataset.next = String(!isOn);
    };
    const obs = new MutationObserver(syncAdguardBtn);
    const badge = document.getElementById("adguard-protection");
    if (badge) obs.observe(badge, { attributes: true, childList: true });
    adguardBtn.addEventListener("click", async () => {
      const next = adguardBtn.dataset.next === "true";
      if (!confirm(`${next ? "Enable" : "Disable"} AdGuard DNS protection?`)) return;
      try {
        const csrfToken = document.cookie.match(/(?:^|;\s*)tx3_csrf=([^;]+)/)?.[1] || "";
        const headers = { "Content-Type": "application/json" };
        if (csrfToken) headers["X-CSRF-Token"] = decodeURIComponent(csrfToken);
        await fetch("/api/admin/action", {
          method: "POST",
          headers,
          body: JSON.stringify({ action: "adguard-toggle", args: { value: next }, confirm: true }),
        });
      } catch { /* ignore */ }
    });
  }

  async function refreshBackupV8() {
    const card = document.getElementById("card-backup");
    if (!card) return;
    let host = document.getElementById("backup-v8-panel");
    if (!host) {
      host = document.createElement("div");
      host.id = "backup-v8-panel";
      host.className = "settings-subsection";
      const resEl = document.getElementById("result-backup");
      card.insertBefore(host, resEl || card.lastElementChild);
    }
    try {
      const r = await fetch("/api/backup/status");
      if (!r.ok) return;
      const st = await r.json();
      const lc = st.lifecycle || {};
      const rk = st.recovery_key || {};
      const encOn = !!lc.encryption_enabled;
      const gens = lc.generations || [];
      host.innerHTML = `
        <div class="gen-row">
          <div><strong>Backup Encryption</strong><div class="muted">${encOn ? "Encrypted (AES-256)" : "Unencrypted — sensitive data is not password-protected"}</div></div>
          <button type="button" class="switch-btn" aria-pressed="${encOn}" id="v8-enc-toggle">${encOn ? "ON" : "OFF"}</button>
        </div>
        ${encOn ? `<div class="actions"><button type="button" class="compact-btn" id="v8-pw-rotate">Change password</button></div>` : ""}
        <details class="telemetry">
          <summary>Manage passwords (${gens.length})</summary>
          ${gens.length ? gens.map(g => `
            <div class="gen-row">
              <div><code>${g.id.slice(0, 8)}…</code> ${g.active ? '<span class="badge good">Active</span>' : ""} ${g.pinned ? '<span class="badge neutral">Pinned</span>' : ""}
                <div class="muted">Local: ${g.local_refs} · Cloud: ${g.cloud_refs}${g.reason ? ` · ${g.reason}` : ""}</div>
              </div>
              <button type="button" class="compact-btn danger-btn" data-del-gen="${g.id}" ${g.deletable ? "" : "disabled"}>Delete</button>
            </div>`).join("") : '<p class="muted">No password generations.</p>'}
        </details>
        <div class="gen-row">
          <div><strong>Schedule</strong><div class="muted">${st.schedule?.enabled ? "Enabled" : "Disabled"}</div></div>
          <button type="button" class="switch-btn" aria-pressed="${!!st.schedule?.enabled}" id="v8-sched-toggle">${st.schedule?.enabled ? "ON" : "OFF"}</button>
        </div>
        <div class="gen-row">
          <div><strong>Baseline</strong><div class="muted">${st.baseline?.name || "None"}</div></div>
          <button type="button" class="compact-btn" id="v8-baseline-set">Set / Clear</button>
        </div>
        <div class="settings-subsection">
          <h3>Recovery Key</h3>
          <p class="muted">${rk.synced ? `Synced (${rk.synced_at || ""})` : "Not synced"}${rk.needs_sync ? " — Locked / Needs unlock to sync" : ""}</p>
          <div class="actions">
            <button type="button" class="compact-btn" id="v8-rk-export">Export</button>
            <button type="button" class="compact-btn" id="v8-rk-import">Import</button>
            <button type="button" class="compact-btn" id="v8-rk-sync">Cloud Sync</button>
          </div>
        </div>`;

      const runAction = async (action, args = {}) => {
        const csrfToken = document.cookie.match(/(?:^|;\s*)tx3_csrf=([^;]+)/)?.[1] || "";
        const headers = { "Content-Type": "application/json" };
        if (csrfToken) headers["X-CSRF-Token"] = decodeURIComponent(csrfToken);
        const res = await fetch("/api/admin/action", {
          method: "POST", headers, body: JSON.stringify({ action, args, confirm: true }),
        });
        const d = await res.json();
        if (!res.ok) throw new Error(d.error || "Action failed");
        return d;
      };

      host.querySelector("#v8-enc-toggle")?.addEventListener("click", async () => {
        try {
          if (encOn) {
            if (!confirm("Warning: Disabling encryption means future backups will NOT be password-protected. Existing passwords are kept. Continue?")) return;
            await runAction("backup-encryption-disable");
          } else if (lc.has_registry) {
            await runAction("backup-encryption-enable", {});
          } else {
            const p1 = prompt("Enter initial backup password (min 8 chars):");
            if (!p1) return;
            const p2 = prompt("Confirm backup password:");
            if (p1 !== p2) { alert("Passwords do not match"); return; }
            await runAction("backup-encryption-enable", { password: p1 });
          }
          refreshBackupV8();
        } catch (e) { alert(e.message); }
      });

      host.querySelector("#v8-pw-rotate")?.addEventListener("click", async () => {
        const p1 = prompt("Enter new backup password (applies to future backups only):");
        if (!p1) return;
        const p2 = prompt("Confirm new backup password:");
        if (p1 !== p2) { alert("Passwords do not match"); return; }
        try { await runAction("backup-password-rotate", { password: p1 }); refreshBackupV8(); } catch (e) { alert(e.message); }
      });

      host.querySelectorAll("[data-del-gen]").forEach(btn => btn.addEventListener("click", async () => {
        if (!confirm(`Delete password generation ${btn.dataset.delGen}?`)) return;
        try { await runAction("backup-password-delete", { generation_id: btn.dataset.delGen }); refreshBackupV8(); } catch (e) { alert(e.message); }
      }));

      host.querySelector("#v8-sched-toggle")?.addEventListener("click", async () => {
        try { await runAction("backup-schedule-toggle", { value: !st.schedule?.enabled }); refreshBackupV8(); } catch (e) { alert(e.message); }
      });

      host.querySelector("#v8-baseline-set")?.addEventListener("click", async () => {
        const name = prompt("Enter local archive name to pin as baseline (leave empty to clear):", st.baseline?.name || "");
        if (name === null) return;
        try { await runAction("backup-baseline-set", { archive: name.trim() }); refreshBackupV8(); } catch (e) { alert(e.message); }
      });

      host.querySelector("#v8-rk-export")?.addEventListener("click", async () => {
        const rp = prompt("Enter Recovery Password (min 8 chars):");
        if (!rp) return;
        try {
          const res = await runAction("recovery-key-export", { recovery_password: rp });
          const rkData = res.recovery_key;
          if (rkData?.content_b64) {
            const blob = new Blob([atob(rkData.content_b64)], { type: "application/json" });
            const a = document.createElement("a");
            a.href = URL.createObjectURL(blob);
            a.download = rkData.filename || "tx3-recovery-key.tx3key.json";
            a.click();
          }
        } catch (e) { alert(e.message); }
      });

      host.querySelector("#v8-rk-import")?.addEventListener("click", () => {
        const inp = document.createElement("input");
        inp.type = "file";
        inp.accept = ".json,.tx3key.json";
        inp.onchange = async () => {
          const f = inp.files?.[0];
          if (!f) return;
          const rp = prompt("Enter Recovery Password to decrypt envelope:");
          if (!rp) return;
          const text = await f.text();
          try { await runAction("recovery-key-import", { envelope_b64: btoa(text), recovery_password: rp }); refreshBackupV8(); } catch (e) { alert(e.message); }
        };
        inp.click();
      });

      host.querySelector("#v8-rk-sync")?.addEventListener("click", async () => {
        const remote = prompt("Enter rclone remote name (e.g. tx3recovery):");
        if (!remote) return;
        const rp = prompt("Enter Recovery Password to unlock & sync:");
        if (!rp) return;
        try { await runAction("recovery-key-sync", { remote: remote.trim(), recovery_password: rp }); refreshBackupV8(); } catch (e) { alert(e.message); }
      });
    } catch { /* ignore */ }
  }

  document.addEventListener("DOMContentLoaded", refreshBackupV8);
})();
