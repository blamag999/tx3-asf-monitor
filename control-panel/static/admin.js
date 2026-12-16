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


const polishCopy = {
  systemSettings: ["Cấu hình hệ thống", "System settings"],
  systemOptimization: ["Tối ưu hệ thống", "System optimization"],
  backupRecovery: ["Sao lưu và phục hồi", "Backup & recovery"],
  cloudStorage: ["Lưu trữ đám mây", "Cloud storage"],
  backupEncryption: ["Mã hóa bản sao lưu", "Backup encryption"],
  recoveryKey: ["Khóa khôi phục", "Recovery key"],
  scheduledMaintenance: ["Bảo trì định kỳ", "Scheduled maintenance"],
  softwareUpdates: ["Cập nhật phần mềm", "Software updates"],
  activityLog: ["Nhật ký hoạt động", "Activity log"],
  adguardTelemetry: ["Gửi thống kê AdGuard tới Personal Hub", "Send AdGuard statistics to Personal Hub"],
  serviceName: ["Tên dịch vụ", "Service name"], runningColumn: ["Hoạt động", "Running"],
  menu: ["Thao tác", "Actions"], close: ["Đóng", "Close"],
  confirmAction: ["Xác nhận", "Confirm"], cancel: ["Hủy", "Cancel"],
  recheck: ["Kiểm tra lại", "Check again"], reboot: ["Khởi động lại TX3", "Reboot TX3"],
  shutdown: ["Tắt TX3", "Shut down TX3"],
  wifiWarning: ["Tắt Wi-Fi có thể ngắt kết nối quản trị.", "Turning off Wi-Fi may disconnect your management session."],
  bluetoothWarning: ["Thiết bị Bluetooth đang kết nối sẽ bị ngắt.", "Connected Bluetooth devices will disconnect."],
  pauseProtection: ["Tạm dừng bảo vệ DNS", "Pause DNS protection"],
  enableProtection: ["Bật bảo vệ DNS", "Enable DNS protection"],
  optApply: ["Áp dụng", "Apply"], optOff: ["Chưa áp dụng", "Off"], unsupported: ["Không hỗ trợ", "Unsupported"],
  optActive: ["Đang áp dụng", "Active"],
  archive: ["Tệp bản sao", "Archive"], local: ["Cục bộ", "Local"], cloud: ["Đám mây", "Cloud"],
  verified: ["Đã xác minh", "Verified"], configured: ["Đã cấu hình", "Configured"],
  present: ["Có sẵn", "Available"], missing: ["Thiếu", "Missing"], unconfigured: ["Chưa cấu hình", "Unconfigured"],
  archiveEmpty: ["Chưa có bản sao.", "No archives yet."], remoteEmpty: ["Chưa có remote.", "No remotes yet."],
  archiveStage: ["Chuẩn bị phục hồi", "Stage for restore"],
  stageWarning: ["Kiểm tra và giải nén vào thư mục riêng để phục hồi qua SSH.", "Validate and unpack into a private staging directory for recovery over SSH."],
  archiveDelete: ["Xóa bản sao cục bộ", "Delete local archive"],
  baselineChange: ["Đổi baseline", "Change baseline"], baselineNone: ["Không ghim baseline", "No pinned baseline"],
  encryptionWarning: ["Chỉ các bản sao mới sẽ không được mã hóa.", "Only new backups will be unencrypted."],
  encrypted: ["Đã mã hóa", "Encrypted"], legacy: ["Định dạng cũ", "Legacy"],
  password: ["Mật khẩu", "Password"], confirmPassword: ["Xác nhận mật khẩu", "Confirm password"],
  changePassword: ["Đổi mật khẩu", "Change password"], managePasswords: ["Quản lý mật khẩu", "Manage passwords"],
  activePassword: ["Mật khẩu hiện tại", "Active password"], olderPassword: ["Mật khẩu trước đây", "Older password"],
  protected: ["Đang được bảo vệ", "Protected"], delete: ["Xóa", "Delete"],
  recoveryPassword: ["Mật khẩu khôi phục", "Recovery Password"],
  configure: ["Cấu hình", "Configure"], exportKey: ["Xuất", "Export"], importKey: ["Nhập", "Import"],
  syncKey: ["Đồng bộ lên đám mây", "Cloud Sync"], notSynced: ["Chưa đồng bộ", "Not synced"],
  synced: ["Đã đồng bộ", "Synced"], locked: ["Đã khóa", "Locked"],
  fileLabel: ["Tệp khóa khôi phục", "Recovery key file"], releaseNotes: ["Ghi chú phát hành", "Release notes"],
  unknownJob: ["Chưa xác định kết quả tác vụ. Kiểm tra lại trạng thái trước khi thử lại.",
               "Task outcome is unknown. Check its state before trying again."],
  disconnected: ["Mất kết nối. Chưa thể xác định kết quả.", "Connection lost. The outcome is unknown."],
  invalidForm: ["Dữ liệu chưa hợp lệ hoặc máy chủ từ chối.", "The input is invalid or the server rejected it."],
  timeLabel: ["Thời gian", "Time"], actionLabel: ["Thao tác", "Action"], statusLabel: ["Trạng thái", "Status"],
  exitLabel: ["Mã thoát", "Exit code"], commandLabel: ["Lệnh", "Command"], typeLabel: ["Loại", "Type"],
  lastBackup: ["Sao lưu gần nhất", "Last backup"], lastVerified: ["Xác minh gần nhất", "Last verified"],
  backupSchedule: ["Lịch sao lưu", "Backup schedule"], runNow: ["Chạy ngay", "Run now"],
  maintenanceWarnings: ["Có cảnh báo trong nhật ký hoạt động.", "Warnings are available in the activity log."],
  succeeded: ["Thành công", "Succeeded"], failed: ["Lỗi", "Failed"], skipped_busy: ["Đang bận", "Busy"],
  testing: ["Đang kiểm tra", "Testing"], passwordMismatch: ["Hai mật khẩu không khớp.", "Passwords do not match."],
  invalidPasswordLength: ["Mật khẩu phải dài 8–256 byte UTF-8.", "Use 8–256 UTF-8 bytes for the password."],
  radioUnavailable: ["Không khả dụng", "Unavailable"]
};
for (const [locale, copy] of Object.entries(adminCopy)) {
  for (const [key, value] of Object.entries(copy)) translations[locale]["admin:" + key] = value;
}
for (const [key, [vi, en]] of Object.entries(polishCopy)) {
  translations.vi["admin:" + key] = vi;
  translations.en["admin:" + key] = en;
}
const tr = key => t("admin:" + key);
let selectedPage = "overview";
let admin, maintState, backupState, optimization, rcloneState, updateState, updateRequest, updateError;
let logState, logErrorsOnly = false, logsPending = false;
let task, dockTimer, openMenu, modalSubmit, prefetchTimer;
const pageRequests = new Map();
const pageLoadedAt = new Map();
const pageCacheMs = 30000;
let firstPassword = false;
let recoveryFailed = false;
const remoteTests = new Map();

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
  row("latestVersion", updateState?.latest || "—");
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
  const actions = actionGroup(check);
  if (updateState?.available && updateState.enabled) {
    actions.append(actionButton(tr("apply"), () => runAction("update-install",
      {tag:updateState.latest}, tr("apply") + " · " + updateState.latest, true)));
  }
  if (updateState?.rollback) {
    actions.append(actionMenu([[tr("rollback"), () =>
      runAction("update-rollback", null, tr("rollback") + " · " + updateState.rollback, true, true)]]));
  }
  const notes = node("details");
  notes.append(node("summary", tr("releaseNotes")));
  if (updateState?.release_notes) {
    const body = node("p", updateState.release_notes);
    body.className = "release-notes";
    notes.append(body);
  }
  notes.append(releaseLink);
  const detail = [notes];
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
    const response = await panelRequest(remote ? "/api/updates" : "/api/updates/local");
    if (csrf !== session) return;
    if (!response?.ok) throw new Error();
    const data = await response.json();
    if (csrf === session) updateState = data;
  } catch {
    if (csrf === session) updateError = remote ? "checkFailed" : "localFailed";
  } finally {
    if (updateRequest === request) {
      updateRequest = null;
      renderUpdates(restoreFocus && selectedPage === "maintenance");
    }
  }
}

function formatSize(bytes) {
  if (bytes == null) return "—";
  if (bytes < 1024) return bytes + " B";
  if (bytes < 1048576) return (bytes / 1024).toFixed(1) + " KiB";
  return (bytes / 1048576).toFixed(1) + " MiB";
}

function valueList(rows) {
  const list = node("dl");
  list.className = "update-versions";
  for (const [label, value] of rows) list.append(node("dt", label), node("dd", value));
  return list;
}

function renderMaintenance() {
  const target = el("admin-maintenance");
  if (!maintState) {
    target.replaceChildren(actionGroup(
      actionButton(tr("checkMaint"), () => runAction("maintenance-check", null, tr("checkMaint"))),
      actionButton(tr("runNow"), () => runAction("maintenance-run", null, tr("cleanConfirm"), true))
    ));
    return;
  }
  const u = maintState.usage || {};
  const tempBytes = (u.tx3_tmp_bytes || 0) + (u.incomplete_bytes || 0) + (u.apt_cache_bytes || 0);
  const rawNext = maintState.next_run;
  const nextDate = rawNext && /^\d+(?:\.\d+)?$/.test(String(rawNext)) ? new Date(Number(rawNext) * 1000) : new Date(rawNext || NaN);
  const nextText = Number.isFinite(nextDate.valueOf()) ? nextDate.toLocaleString(language) : "—";
  const last = maintState.last_run;
  const lastText = last ? [formatDate(last.finished_at || last.ts || last.at), tr(last.status) || "—"].join(" · ") : "—";
  target.replaceChildren(
    toggle("maintenance-auto", tr("autoMaintenance"), maintState.enabled === true,
      value => runAction("maintenance-toggle", {value}, tr("autoMaintenance") + " · " + tr(value ? "on" : "off"), true)),
    valueList([
      [tr("nextRun"), nextText],
      [tr("lastRun"), lastText],
      [tr("tempUsage"), formatSize(tempBytes)],
      [tr("journal"), formatSize(u.journal_bytes || 0)],
      [tr("reclaimable"), formatSize(u.reclaimable_bytes || 0)]
    ]),
    ...(maintState.warnings?.length ? [node("p", tr("maintenanceWarnings"))] : []),
    actionGroup(
      actionButton(tr("checkMaint"), () => runAction("maintenance-check", null, tr("checkMaint"))),
      actionButton(tr("runNow"), () => runAction("maintenance-run", null, tr("cleanConfirm"), true))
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
  for (const col of ["timeLabel", "actionLabel", "statusLabel", "exitLabel", "commandLabel"]) {
    headRow.append(node("th", tr(col)));
  }
  thead.append(headRow);
  const tbody = node("tbody");
  for (const e of rows.slice(0, 30)) {
    const trEl = node("tr");
    const tsShort = (e.ts || "").replace("T", " ").replace("Z", "").slice(5, 19);
    trEl.append(node("td", tsShort || "—"), node("td", e.action || "—"));
    const stTd = node("td");
    const tone = e.status === "succeeded" ? "good" : e.status === "failed" ? "bad" : "warn";
    stTd.append(badge(tr(e.status) || "—", tone));
    trEl.append(stTd, node("td", e.exit_code != null ? String(e.exit_code) : "—"), node("td", e.command || "—"));
    tbody.append(trEl);
  }
  table.append(thead, tbody);
  wrap.append(table);
  target.replaceChildren(actionGroup(filterBtn, copyBtn, dlLink), wrap);
}

async function loadLogs() {
  if (!csrf || logsPending || document.hidden) return;
  const session = csrf;
  logsPending = true;
  try {
    const res = await panelRequest("/api/logs?limit=50&errors_only=" + (logErrorsOnly ? "1" : "0"));
    if (csrf !== session) return;
    if (res?.ok) {
      logState = await res.json();
      renderLogs();
    }
  } catch {} finally { logsPending = false; }
}

el("command-log-details")?.addEventListener("toggle", event => {
  if (event.currentTarget.open) loadLogs();
});

function badge(text, tone = "neutral") {
  const item = node("span", text);
  item.className = "badge " + tone;
  return item;
}

function sectionTable(headings, entries) {
  const wrap = node("div");
  wrap.className = "compact-table-wrap";
  const table = node("table");
  table.className = "compact-table";
  const heading = table.createTHead().insertRow();
  for (const title of headings) {
    const cell = node("th", title);
    cell.scope = "col";
    heading.append(cell);
  }
  const body = table.createTBody();
  for (const entriesRow of entries) {
    const row = body.insertRow();
    for (const value of entriesRow) row.insertCell().append(value);
  }
  wrap.append(table);
  return wrap;
}

function actionMenu(items) {
  const trigger = actionButton("⋮", () => {
    if (openMenu?.trigger === trigger) return closeMenu();
    closeMenu();
    const popover = node("div");
    popover.className = "action-popover";
    popover.setAttribute("role", "group");
    popover.setAttribute("aria-label", tr("menu"));
    for (const [label, action] of items) {
      popover.append(actionButton(label, () => {
        closeMenu(true);
        action();
      }));
    }
    document.body.append(popover);
    const anchor = trigger.getBoundingClientRect();
    const {width, height} = popover.getBoundingClientRect();
    popover.style.left = Math.max(8, Math.min(anchor.right - width, innerWidth - width - 8)) + "px";
    popover.style.top = (anchor.bottom + height + 8 <= innerHeight ? anchor.bottom : Math.max(8, anchor.top - height)) + "px";
    trigger.setAttribute("aria-expanded", "true");
    openMenu = {trigger, popover};
    popover.firstElementChild.focus();
  });
  trigger.className = "menu-trigger";
  trigger.title = tr("menu");
  trigger.setAttribute("aria-label", tr("menu"));
  trigger.setAttribute("aria-expanded", "false");
  return trigger;
}

function closeMenu(restoreFocus = false) {
  if (!openMenu) return;
  const {trigger, popover} = openMenu;
  openMenu = null;
  popover.remove();
  trigger.setAttribute("aria-expanded", "false");
  if (restoreFocus && trigger.isConnected) trigger.focus();
}
document.addEventListener("pointerdown", event => {
  if (openMenu && !openMenu.popover.contains(event.target) && !openMenu.trigger.contains(event.target)) closeMenu();
});
document.addEventListener("keydown", event => {
  if (openMenu && event.key === "Escape") { event.preventDefault(); closeMenu(true); }
});
window.addEventListener("resize", () => closeMenu());
window.addEventListener("scroll", () => closeMenu(), true);

function field(label, options = {}) {
  const {choices, value = "", ...attrs} = options;
  const row = node("label");
  row.className = "form-field";
  const input = node(choices ? "select" : "input");
  Object.assign(input, attrs);
  if (choices) for (const [key, text] of choices) input.add(new Option(text, key));
  if (input.type !== "file") input.value = value;
  row.append(node("span", label), input);
  return [row, input];
}

function showModal(title, fields, submit, {danger = false, label = tr("confirmAction")} = {}) {
  const dialog = el("panel-dialog");
  if (dialog.open) return;
  el("dialog-title").textContent = title;
  el("dialog-fields").replaceChildren(...fields);
  el("dialog-error").hidden = true;
  el("dialog-submit").textContent = label;
  el("dialog-submit").className = danger ? "destructive" : "primary";
  modalSubmit = submit;
  dialog.showModal();
}
el("dialog-cancel").addEventListener("click", () => el("panel-dialog").close());
el("panel-dialog").addEventListener("close", () => {
  el("dialog-fields").replaceChildren();
  modalSubmit = null;
});
el("dialog-form").addEventListener("submit", async event => {
  event.preventDefault();
  const submit = modalSubmit;
  if (!submit || el("dialog-submit").disabled) return;
  el("dialog-error").hidden = true;
  el("dialog-submit").disabled = true;
  el("dialog-cancel").disabled = true;
  try {
    await submit();
  } catch (error) {
    if (el("panel-dialog").open && modalSubmit === submit) {
      el("dialog-error").textContent = error.message || tr("invalidForm");
      el("dialog-error").hidden = false;
    }
  } finally {
    el("dialog-submit").disabled = false;
    el("dialog-cancel").disabled = false;
  }
});
el("panel-dialog").addEventListener("cancel", event => {
  if (el("dialog-submit").disabled) event.preventDefault();
});

function feedback(kind, message, recoverable = false) {
  clearTimeout(dockTimer);
  const dock = el("task-dock");
  dock.hidden = !message;
  dock.dataset.kind = kind;
  el("task-message").textContent = message || "";
  el("task-recheck").hidden = !recoverable;
  el("task-dismiss").hidden = !message || kind === "running";
  if (kind === "success") dockTimer = setTimeout(() => feedback("", ""), 5000);
}

async function panelRequest(path, options = {}, timeout = 20000) {
  const session = csrf;
  const response = await fetch(path, {...options, signal: AbortSignal.timeout(timeout)});
  if (csrf !== session) return null;
  if (response.status === 401) {
    setSession(null);
    showNotice("expired");
    return null;
  }
  return response;
}

async function readPanel(path) {
  const response = await panelRequest(path);
  if (!response?.ok) throw new Error(tr("connection"));
  return response.json();
}

function finishTask(entry, kind, message) {
  if (task !== entry) return;
  task = null;
  feedback(kind, entry.label + " · " + message);
}

function markUnknown(entry) {
  if (task !== entry) return;
  entry.unknown = true;
  feedback("warning", entry.label + " · " + tr("unknownJob"), true);
}

async function pollJob(entry) {
  if (entry.polling || task !== entry || document.hidden || !entry.id) return;
  entry.polling = true;
  entry.unknown = false;
  feedback("running", entry.label + " · " + tr("working"));
  try {
    const response = await panelRequest("/api/jobs/" + encodeURIComponent(entry.id));
    if (task !== entry) return;
    if (!response?.ok) return markUnknown(entry);
    const result = await response.json();
    if (task !== entry) return;
    if (result.state === "running") {
      entry.timer = setTimeout(() => pollJob(entry), 1100);
      return;
    }
    if (result.state !== "succeeded" || result.maintenance?.status === "failed") {
      entry.complete?.(false);
      finishTask(entry, "error", tr("error"));
      return;
    }
    if (result.maintenance?.status === "skipped_busy") {
      finishTask(entry, "warning", tr("busy"));
      return;
    }
    try {
      entry.complete?.(true, result);
    } catch {
      finishTask(entry, "error", tr("error"));
      return;
    }
    finishTask(entry, "success", entry.action.startsWith("update-") ? tr("queued") : tr("done"));
    pageLoadedAt.clear();
    await refreshPage({force: true, afterMutation: true});
    if (el("command-log-details").open) loadLogs();
  } catch {
    markUnknown(entry);
  } finally {
    entry.polling = false;
  }
}

async function startJob(action, args, label, confirmed, complete, modal = false) {
  if (!csrf || task) {
    if (modal) throw new Error(tr("busy"));
    return;
  }
  const id = Array.from(crypto.getRandomValues(new Uint8Array(16)),
    byte => byte.toString(16).padStart(2, "0")).join("");
  const entry = {id, action, label, complete};
  task = entry;
  feedback("running", label + " · " + tr("working"));
  const body = {action};
  if (args !== null) body.args = args;
  if (confirmed) body.confirm = true;
  let response;
  try {
    response = await panelRequest("/api/jobs", {
      method: "POST",
      headers: {"Content-Type": "application/json", "X-CSRF-Token": csrf, "X-Job-ID": id},
      body: JSON.stringify(body)
    }, 12000);
  } catch {
    markUnknown(entry);
    if (modal) el("panel-dialog").close();
    return;
  }
  if (task !== entry || !response) return;
  if (response.status === 409) {
    finishTask(entry, "warning", tr("busy"));
    if (modal) throw new Error(tr("busy"));
    return;
  }
  if (!response.ok) {
    finishTask(entry, "error", tr("invalidForm"));
    if (modal) throw new Error(tr("invalidForm"));
    return;
  }
  if (modal) el("panel-dialog").close();
  try {
    if ((await response.json()).id !== id) return markUnknown(entry);
    pollJob(entry);
  } catch {
    markUnknown(entry);
  }
}

function runAction(action, args, title, confirmed = false, danger = false, message = "") {
  if (confirmed) {
    showModal(title, message ? [node("p", message)] : [], () => startJob(action, args, title, true, null, true), {danger});
    return;
  }
  return startJob(action, args, title, false);
}

el("task-dismiss").addEventListener("click", () => {
  if (task?.unknown) task = null;
  feedback("", "");
});
el("task-recheck").addEventListener("click", async () => {
  if (task?.id) return pollJob(task);
  await refreshPage({force: true});
  if (task?.unknown) feedback("warning", tr("disconnected"), true);
});
document.addEventListener("visibilitychange", () => {
  if (!document.hidden && task?.id && !task.unknown) {
    clearTimeout(task.timer);
    pollJob(task);
  }
});

function toggle(key, label, checked, handler, {compact = false} = {}) {
  const button = actionButton(checked === null ? tr("radioUnavailable") : checked ? "ON" : "OFF", () => handler(!checked));
  button.id = "toggle-" + key;
  button.className = "panel-switch";
  button.setAttribute("role", "switch");
  button.setAttribute("aria-label", label);
  button.setAttribute("aria-checked", String(checked === true));
  button.disabled = checked === null;
  if (compact) return button;
  const row = node("div");
  row.className = "switch-row";
  row.append(node("span", label), button);
  return row;
}

function formatDate(value) {
  const date = typeof value === "number" ? new Date(value * 1000) : new Date(value || NaN);
  return Number.isFinite(date.valueOf()) ? date.toLocaleString(language === "vi" ? "vi-VN" : "en") : "—";
}

function renderSystem(renderSettings = true) {
  if (admin && renderSettings) {
    el("admin-system").replaceChildren(
      controlForm("hostname", admin.hostname || current?.hostname, value => runAction("hostname", {value}, tr("hostname"), true)),
      controlForm("timezone", admin.time?.Timezone, value => runAction("timezone", {value}, tr("timezone"), true)),
      toggle("ntp", tr("ntp"), ["yes", "no"].includes(admin.time?.NTP) ? admin.time.NTP === "yes" : null,
        value => runAction("ntp", {value}, tr("ntp"), true))
    );
    const rows = admin.units.filter(unit => unit.managed && unitVisible(unit.unit)).map(unit => {
      const name = serviceName(unit.unit);
      const label = node("strong", name);
      label.title = unit.unit;
      const service = operation => runAction("service", {unit: unit.unit, operation}, tr(operation) + " · " + name, true);
      return [
        label,
        toggle(unit.unit + "-running", name + " · " + tr("runningColumn"), ["active", "inactive", "failed"].includes(unit.active) ? unit.active === "active" : null,
          value => service(value ? "start" : "stop"), {compact: true}),
        toggle(unit.unit + "-enabled", name + " · " + tr("enabled"), ["enabled", "disabled"].includes(unit.enabled) ? unit.enabled === "enabled" : null,
          value => service(value ? "enable" : "disable"), {compact: true}),
        unit.unit === "asf.service" ? actionMenu([[tr("restart"), () => service("restart")]]) : ""
      ];
    });
    el("admin-services").replaceChildren(
      sectionTable([tr("serviceName"), tr("runningColumn"), tr("enabled"), ""], rows),
      ...(moduleVisible("adguard") ? [toggle("adguard-telemetry", tr("adguardTelemetry"), admin.adguardTelemetry === true,
        value => runAction("adguard-toggle", {value}, tr("adguardTelemetry"), true))] : [])
    );
  }
  el("admin-wireless").replaceChildren(...["wifi", "bluetooth"].map(id => {
    const radio = optimization?.wireless?.find(item => item.id === id);
    const title = id === "wifi" ? "Wi-Fi" : "Bluetooth";
    return toggle(id, title, radio?.available ? radio.enabled : null, enabled => {
      const risk = !enabled && (id === "wifi" || radio.active_connection);
      const args = {id, enabled, force: id === "wifi" && !enabled && radio.active_connection === true};
      if (risk) runAction("radio-toggle", args, title, true, true, tr(id === "wifi" ? "wifiWarning" : "bluetoothWarning"));
      else startJob("radio-toggle", args, title, true);
    });
  }));
  const target = el("admin-optimization");
  target.replaceChildren(...(optimization?.optimizations || []).map(item => {
    const row = node("div");
    row.className = "compact-item";
    const text = node("div");
    const description = node("p", item["desc_" + language]);
    description.className = "muted";
    text.append(node("strong", item["label_" + language]), description);
    const state = item.unsupported ? "unsupported" : item.active ? "optActive" : "optOff";
    const actions = actionGroup(badge(tr(state), item.active ? "good" : "neutral"));
    if (item.can_apply) actions.append(actionButton(tr("optApply"), () =>
      runAction("optimization-apply", {id: item.id}, tr("optApply") + " · " + item["label_" + language], true)));
    if (item.can_rollback) actions.append(actionMenu([[tr("rollback"), () =>
      runAction("optimization-rollback", {id: item.id}, tr("rollback") + " · " + item["label_" + language], true, true)]]));
    row.append(text, actions);
    return row;
  }));
  if (!target.childElementCount) target.append(badge(tr("available")));
}
function rememberArchiveList() {
  return el("archive-details")?.open ?? false;
}

function renderBackups() {
  const host = el("admin-backup");

  if (!backupState) {
    host.replaceChildren(badge(tr("available")));
    return;
  }
  const st = backupState;
  const base = st.baseline || {};
  const baselineStatus = base.state === "available" ? "present" : base.state;
  const baseRow = node("div");
  baseRow.className = "compact-item";
  const baseLabel = node("div");
  baseLabel.append(node("strong", tr("baseline")), node("p", base.name || tr("baselineNone")));
  const baseControls = actionGroup(badge(tr(baselineStatus) || tr("unknown"), baselineStatus === "missing" ? "warn" : "neutral"),
    actionButton(tr("baselineChange"), () => {
      const [row, select] = field(tr("baseline"), {value: base.name || "", choices: [
        ["", tr("baselineNone")],
        ...[...new Set([...st.local, ...(base.name ? [base.name] : [])])].map(name => [name, name])
      ]});
      showModal(tr("baselineChange"), [row], () =>
        startJob("backup-baseline-set", {archive: select.value}, tr("baselineChange"), true, null, true));
    }));
  baseRow.append(baseLabel, baseControls);

  const details = node("details");
  details.id = "archive-details";
  details.open = rememberArchiveList();
  details.append(node("summary", tr("archiveList")));
  const archives = [...new Set([...st.local, ...st.cloud, ...(base.name ? [base.name] : [])])].sort().reverse();
  const rows = archives.map(archive => {
    const local = st.local.includes(archive) || (archive === base.name && base.local);
    const cloud = st.cloud.includes(archive) || (archive === base.name && base.cloud);
    const present = value => value ? "✓" : "—";
    const time = archive.match(/^tx3-(\d{4}-\d\d-\d\d)_(\d\d)(\d\d)(\d\d)/);
    const archivedAt = time ? time[1] + " " + time.slice(2).join(":") : "—";
    const encryption = {encrypted: "encrypted", plain: "off", legacy: "legacy"}[st.archive_format?.[archive]];
    const actions = [];
    if (local || cloud) actions.push([tr("archiveStage"), () =>
      runAction("backup-archive-stage", {archive, source: local ? "local" : "cloud"}, tr("archiveStage") + " · " + archive, true, false, tr("stageWarning"))]);
    if (local && archive !== base.name) actions.push([tr("archiveDelete"), () =>
      runAction("backup-archive-delete", {archive}, tr("archiveDelete") + " · " + archive, true, true)]);
    return [archive, archivedAt, present(local), cloud ? "✓" : st.cloud_known ? "—" : "?", tr(encryption) || "—",
      cloud && st.verified_at ? badge(tr("verified"), "good") : "—", present(archive === base.name),
      actions.length ? actionMenu(actions) : ""];
  });
  details.append(rows.length ? sectionTable(
    [tr("archive"), tr("timeLabel"), tr("local"), tr("cloud"), tr("backupEncryption"), tr("verified"), tr("baseline"), ""],
    rows) : node("p", tr("archiveEmpty")));
  const guide = node("a", tr("recoveryGuide") || tr("archiveStage"));
  guide.href = "https://github.com/blamag999/tx3-asf-monitor/blob/main/docs/07-RECOVERY.md";
  guide.target = "_blank";
  guide.rel = "noopener noreferrer";
  details.append(guide);
  const sourceState = node("p", tr("local") + " · " + st.local.length + "  /  " + tr("cloud") + " · " +
    (st.cloud_known ? st.cloud.length : tr("unknown")));
  const last = st.last_backup;
  const lastTone = {saved: "good", failed: "bad", running: "warn"}[last?.state] || "neutral";
  el("overview-backup").replaceChildren(activityRow("", t(last?.state) || t("unknown"), lastTone, timestamp(last?.at)));
  host.replaceChildren(
    sourceState,
    actionGroup(
      actionButton(tr("runBackup"), () => runAction("backup", null, tr("runBackup"), true)),
      actionButton(tr("sync"), () => runAction("backup-sync", null, tr("sync"), true)),
      actionButton(tr("verify"), () => runAction("backup-verify", null, tr("verify")))
    ),
    toggle("backup-schedule", tr("backupSchedule"), st.schedule?.enabled ?? null,
      value => runAction("backup-schedule-toggle", {value}, tr("backupSchedule"), true)),
    baseRow, details
  );
}

function remoteForm(remote) {
  const [nameRow, name] = field(tr("rcloneRemoteName"), {value: remote?.name || "", required: true,
    pattern: "[A-Za-z0-9_\\-]{1,32}", readOnly: Boolean(remote)});
  const [typeRow, type] = field(tr("typeLabel"), {choices: [["drive", "Drive"], ["crypt", "Crypt"]],
    value: remote?.type || "drive", disabled: Boolean(remote)});
  const [folderRow, folder] = field(tr("rcloneFolderId"), {value: remote?.root_folder_id || ""});
  const [targetRow, target] = field(tr("rcloneTarget"), {value: remote?.remote || ""});
  const [tokenRow, token] = field(tr("rcloneToken"), {type: "password", autocomplete: "off"});
  const [cloneRow, clone] = field(tr("rcloneCloneFrom"), {choices: [
    ["", "—"], ...(rcloneState?.rclone_remotes || []).filter(item => item.name !== remote?.name && item.type === "drive")
      .map(item => [item.name, item.name])
  ]});
  function updateFields() {
    const drive = type.value === "drive";
    folderRow.hidden = tokenRow.hidden = cloneRow.hidden = !drive;
    targetRow.hidden = drive;
    target.required = !drive;
  }
  type.addEventListener("change", updateFields);
  updateFields();
  showModal(tr(remote ? "rcloneEdit" : "rcloneNew"), [nameRow, typeRow, folderRow, targetRow, tokenRow, cloneRow], async () => {
    const args = {name: name.value, type: type.value};
    if (type.value === "drive") {
      args.root_folder_id = folder.value.trim();
      if (token.value) {
        try { JSON.parse(token.value); } catch { throw new Error(tr("invalidForm")); }
        args.token = token.value;
      }
      if (clone.value) args.clone_from = clone.value;
    } else args.remote = target.value.trim();
    await startJob("rclone-save", args, tr("rcloneSave"), true, (ok, data) => {
      if (ok) {
        remoteTests.delete(args.name);
        rcloneState = data;
        renderRclone();
      }
    }, true);
  }, {label: tr("save")});
}

function renderRclone() {
  const remotes = rcloneState?.rclone_remotes || [];
  const rows = remotes.map(remote => {
    const result = remoteTests.get(remote.name) || (backupState?.verified_remote === remote.name ? "verified" : "unknown");
    const actions = [[tr("rcloneTestShort"), () => startJob("rclone-test", {name: remote.name},
      tr("rcloneTest") + " · " + remote.name, false, ok => {
        remoteTests.set(remote.name, ok ? "verified" : "failed");
        renderRclone();
      })]];
    if (["crypt", "drive"].includes(remote.type)) actions.unshift([tr("rcloneEdit"), () => remoteForm(remote)]);
    actions.push([tr("delete"), () => runAction("rclone-delete", {name: remote.name},
      tr("rcloneDelete") + " · " + remote.name, true, true)]);
    return [remote.name, remote.type, badge(tr(result), result === "verified" ? "good" : result === "failed" ? "bad" : "neutral"),
      actionMenu(actions)];
  });
  el("admin-rclone").replaceChildren(
    rows.length ? sectionTable([tr("rcloneRemoteName"), tr("typeLabel"), tr("statusLabel"), ""], rows) :
      node("p", tr(rcloneState ? "remoteEmpty" : "available")),
    actionGroup(actionButton(tr("rcloneNew"), () => remoteForm(null)))
  );
}

function passwordFields(confirmPassword) {
  const [passwordRow, password] = field(tr("password"), {type: "password", required: true, maxLength: 256,
    autocomplete: confirmPassword ? "new-password" : "current-password"});
  const [confirmRow, repeat] = field(tr("confirmPassword"), {type: "password", required: true, maxLength: 256,
    autocomplete: "new-password"});
  return {
    fields: confirmPassword ? [passwordRow, confirmRow] : [passwordRow],
    value() {
      const length = new TextEncoder().encode(password.value).length;
      if (length < 8 || length > 256 || /[\0\r\n]/.test(password.value)) throw new Error(tr("invalidPasswordLength"));
      if (confirmPassword && password.value !== repeat.value) throw new Error(tr("passwordMismatch"));
      return password.value;
    }
  };
}

function renderEncryption() {
  const lifecycle = backupState?.lifecycle;
  const target = el("admin-encryption");
  if (firstPassword && !lifecycle?.encryption_enabled && target.querySelector("form")) return;
  target.replaceChildren(actionGroup(toggle("backup-encryption", tr("backupEncryption"), lifecycle?.encryption_enabled ?? null, enabled => {
    if (!enabled) return runAction("backup-encryption-disable", null, tr("backupEncryption"), true, true, tr("encryptionWarning"));
    if (lifecycle.has_registry) return startJob("backup-encryption-enable", {}, tr("backupEncryption"), true);
    firstPassword = true;
    renderEncryption();
    target.querySelector("input").focus();
  }, {compact: true})));
  if (firstPassword && !lifecycle?.encryption_enabled) {
    const password = passwordFields(true);
    const form = node("form");
    form.className = "stack-form";
    const error = node("p");
    error.setAttribute("role", "alert");
    const save = node("button", tr("save"));
    save.className = "primary";
    const cancel = actionButton(tr("cancel"), () => { firstPassword = false; renderEncryption(); });
    form.append(...password.fields, error, actionGroup(cancel, save));
    form.addEventListener("submit", async event => {
      event.preventDefault();
      if (save.disabled || task) return;
      save.disabled = true;
      try {
        const value = password.value();
        await startJob("backup-encryption-enable", {password: value}, tr("backupEncryption"), true,
          (ok) => {
            if (ok) { firstPassword = false; form.reset(); }
          });
      } catch (failure) {
        error.textContent = failure.message;
      } finally {
        save.disabled = false;
      }
    });
    target.append(form);
  }
  if (!lifecycle?.encryption_enabled) return;
  target.append(actionGroup(actionButton(tr("changePassword"), () => {
    const password = passwordFields(true);
    showModal(tr("changePassword"), password.fields, () =>
      startJob("backup-password-rotate", {password: password.value()}, tr("changePassword"), true, null, true));
  })));
  const list = node("details");
  list.append(node("summary", tr("managePasswords")));
  for (const generation of lifecycle.generations || []) {
    const line = node("div");
    line.className = "compact-item";
    line.append(node("span", tr(generation.active ? "activePassword" : "olderPassword") + " · " +
      tr("local") + " " + generation.local_refs + " · " + tr("cloud") + " " + generation.cloud_refs));
    line.append(generation.deletable ? actionMenu([[tr("delete"), () =>
      runAction("backup-password-delete", {generation_id: generation.id}, tr("delete"), true, true)]]) :
      badge(tr("protected")));
    list.append(line);
  }
  target.append(list);
}

function recoveryModal(operation) {
  const create = operation === "export" || operation === "configure";
  const title = tr({export: "exportKey", configure: "configure", import: "importKey", sync: "syncKey"}[operation]);
  const password = passwordFields(create);
  const [fileRow, file] = field(tr("fileLabel"), {type: "file", accept: ".json", required: true});
  const [remoteRow, remote] = field(tr("rcloneRemoteName"), {required: true, value: backupState?.recovery_key?.remote || "",
    choices: [["", "—"], ...(rcloneState?.rclone_remotes || []).map(item => [item.name, item.name])]});
  const fields = [...password.fields];
  if (operation === "sync" || operation === "configure") fields.unshift(remoteRow);
  if (operation === "import") fields.unshift(fileRow);
  showModal(title, fields, async () => {
    const args = {recovery_password: password.value()};
    if (operation === "sync" || operation === "configure") args.remote = remote.value;
    if (operation === "import") {
      if (!file.files[0] || file.files[0].size > 45000) throw new Error(tr("invalidForm"));
      const bytes = new Uint8Array(await file.files[0].arrayBuffer());
      args.envelope_b64 = btoa(Array.from(bytes, byte => String.fromCharCode(byte)).join(""));
    }
    await startJob("recovery-key-" + (operation === "configure" ? "sync" : operation), args, title, true,
      (ok, result) => {
        recoveryFailed = !ok;
        renderRecovery();
        if (!ok || operation !== "export" || !result.recovery_key?.content_b64) return;
        const text = atob(result.recovery_key.content_b64);
        const bytes = Uint8Array.from(text, char => char.charCodeAt(0));
        const url = URL.createObjectURL(new Blob([bytes], {type: "application/json"}));
        const download = node("a");
        download.href = url;
        download.download = result.recovery_key.filename || "tx3-recovery-key.tx3key.json";
        download.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
      }, true);
  });
}

function renderRecovery() {
  const key = backupState?.recovery_key;
  const state = recoveryFailed ? "failed" : !key ? "available" : key.synced && !key.needs_sync ? "synced" : "notSynced";
  const actions = [
    ["configure", "configure"], ["export", "exportKey"], ["import", "importKey"], ["sync", "syncKey"]
  ].map(([operation, label]) => actionButton(tr(label), () => recoveryModal(operation)));
  el("admin-recovery").replaceChildren(actionGroup(badge(tr(state), state === "synced" ? "good" : state === "failed" ? "bad" : "neutral"),
    ...(key?.sync_state === "locked" && state !== "synced" ? [badge(tr("locked"))] : [])), actionGroup(...actions));
}

function renderActivePage() {
  document.querySelectorAll("[data-admin]").forEach(item => { item.textContent = tr(item.dataset.admin); });
  el("page-title").textContent = selectedPage === "overview" ? t("overview") : moduleLabels()[selectedPage] || tr(selectedPage);
  if (selectedPage === "system") renderSystem();
  if (selectedPage === "modules") moduleForm();
  if (selectedPage === "backup") {
    renderBackups();
    renderRclone();
    renderEncryption();
    renderRecovery();
  }
  if (selectedPage === "maintenance") {
    renderMaintenance();
    renderUpdates();
    if (el("command-log-details").open) renderLogs();
  }
}

function updateRefreshButton() {
  const busy = pageRequests.has(selectedPage);
  const button = el("refresh");
  button.disabled = busy;
  button.setAttribute("aria-busy", String(busy));
}

function schedulePrefetch() {
  clearTimeout(prefetchTimer);
  const session = csrf;
  prefetchTimer = setTimeout(async () => {
    if (!session || csrf !== session || document.hidden || task || pageRequests.size || selectedPage==="modules") return;
    for (const page of ["system", "maintenance"]) {
      if (csrf !== session || document.hidden || task || pageRequests.size) return;
      if (page !== selectedPage && !pageLoadedAt.has(page)) await refreshPage({page, background: true});
    }
  }, 700);
}

async function refreshPage({page = selectedPage, force = false, background = false, afterMutation = false} = {}) {
  const session = csrf;
  const pending = pageRequests.get(page);
  if (pending && afterMutation) await pending;
  if (csrf !== session || !session || document.hidden || pageRequests.has(page)) return;
  if (!Object.hasOwn(moduleCards,page) && page !== "overview" && !force && Date.now() - (pageLoadedAt.get(page) || 0) < pageCacheMs) {
    if (page === "maintenance" && !background && !updateState) loadUpdates();
    return;
  }
  const request = (async () => {
    if (page === "modules") return;
    if (page === "overview" || Object.hasOwn(moduleCards,page)) return refresh();
    const reads = page === "system" ? [
      ["/api/admin", data => { admin = data; }, () => renderSystem()],
      ["/api/optimization", data => { optimization = data; }, () => renderSystem(false)]
    ] : [
      ["/api/backup/status", data => { backupState = data; }, () => {
        renderBackups(); renderEncryption(); renderRecovery(); renderRclone();
      }],
      ["/api/maintenance", data => { maintState = data; }, renderMaintenance],
      ["/api/backup/remotes", data => { rcloneState = data; }, renderRclone]
    ];
    for (let i=reads.length-1;i>=0;i--) {
      const path=reads[i][0];
      if ((path==="/api/optimization" && !moduleVisible("optimization")) ||
          (path.startsWith("/api/backup/") && page!=="backup") ||
          (path==="/api/maintenance" && page!=="maintenance")) reads.splice(i,1);
    }
    async function read([path, store, render]) {
      try {
        const data = await readPanel(path);
        if (csrf !== session) return false;
        store(data);
        if (selectedPage === page) render();
        return true;
      } catch {
        return false;
      }
    }
    let results;
    if (background) {
      results = [];
      for (const item of reads) {
        if (document.hidden || csrf !== session || task ||
            (page !== selectedPage && pageRequests.has(selectedPage))) return;
        results.push(await read(item));
      }
    } else {
      results = await Promise.all(reads.map(read));
    }
    if (csrf !== session) return;
    if (results.every(Boolean)) pageLoadedAt.set(page, Date.now());
    if (selectedPage !== page) return;
    if (page === "maintenance") {
      if (!updateState) loadUpdates();
      if (el("command-log-details").open) loadLogs();
    }
    if (!results.every(Boolean) && el("task-dock").hidden) feedback("warning", tr("available"));
  })();
  pageRequests.set(page, request);
  updateRefreshButton();
  try {
    await request;
  } finally {
    if (pageRequests.get(page) === request) pageRequests.delete(page);
    updateRefreshButton();
    if (!background && csrf === session) schedulePrefetch();
  }
}

function switchPage(page) {
  if (selectedPage !== page) window.scrollTo(0, 0);
  selectedPage = page;
  closeMenu();
  el("dashboard").hidden = !csrf || page !== "overview";
  el("settings").hidden = !csrf || page === "overview";
  el("system-cards").hidden = page !== "system";
  el("maintenance-cards").hidden = page !== "maintenance";
  el("command-log-details").hidden = page !== "maintenance";
  moduleLayout(page);
  el("page-header").hidden = !csrf;
  el("page-tools").hidden = !csrf;
  el("sections").hidden = !csrf;
  document.body.classList.toggle("authenticated", Boolean(csrf));
  el("overview-tab").setAttribute("aria-pressed", String(page === "overview"));
  document.querySelectorAll("[data-page]").forEach(btn => btn.setAttribute("aria-pressed", String(btn.dataset.page === page)));
  const menu = el("page-menu");
  menu.replaceChildren();
  if (csrf) menu.append(actionMenu([
    [tr("reboot"), () => runAction("system-reboot", null, tr("reboot"), true, true)],
    [tr("shutdown"), () => runAction("system-shutdown", null, tr("shutdown"), true, true)]
  ]));
  renderActivePage();
  updateRefreshButton();
  if (csrf) { refreshPage(); schedulePrefetch(); }
}

el("overview-tab").addEventListener("click", () => switchPage("overview"));
document.querySelectorAll("[data-page]").forEach(btn => btn.addEventListener("click", () => switchPage(btn.dataset.page)));
el("refresh").addEventListener("click", () => selectedPage==="modules" ? loadModules(csrf) : refreshPage({force: true}));
document.addEventListener("panel-language", () => {
  const page = selectedPage;
  moduleNav(); moduleLayout(page);
  const label = el("page-menu").querySelector("button");
  if (label) { label.title = tr("menu"); label.setAttribute("aria-label", tr("menu")); }
  renderActivePage();
  if (page === "overview") updateProtectionButton();
});
document.addEventListener("panel-session", () => {
  if (!csrf) {
    if (el("panel-dialog").open) el("panel-dialog").close();
    if (task) clearTimeout(task.timer);
    task = null;
    feedback("", "");
    admin = maintState = optimization = backupState = rcloneState = updateState = logState = null;
    updateRequest = updateError = null;
    remoteTests.clear();
    clearTimeout(prefetchTimer);
    pageRequests.clear();
    pageLoadedAt.clear();
    firstPassword = recoveryFailed = false;
    el("command-log-details").open = false;
  }
  moduleState = null;
  if (csrf) {
    el("dashboard").hidden = true;
    loadModules(csrf,true);
  } else switchPage("overview");
});

function updateProtectionButton() {
  const button = el("adguard-protection-toggle");
  const status = current?.adguard?.protection_enabled;
  button.hidden = typeof status !== "boolean";
  if (!button.hidden) button.textContent = tr(status ? "pauseProtection" : "enableProtection");
}
el("adguard-protection-toggle").addEventListener("click", () => {
  const enable = current?.adguard?.protection_enabled === false;
  runAction("adguard-protection", {value: enable}, tr(enable ? "enableProtection" : "pauseProtection"), true);
});
const protectionObserver = new MutationObserver(updateProtectionButton);
protectionObserver.observe(el("adguard-protection"), {childList: true, attributes: true});
renderActivePage();
