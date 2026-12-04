/**
 * Thin wrapper around Cockpit 337 bridge APIs (spawn, file, visibility, permission, jump).
 */

export function hasCockpit() {
  return typeof window !== "undefined" && typeof window.cockpit === "object" && window.cockpit !== null;
}

export function isPageVisible() {
  if (typeof document !== "undefined" && document.hidden) return false;
  if (hasCockpit() && window.cockpit.hidden) return false;
  return true;
}

export function onVisibilityChange(handler) {
  if (typeof document === "undefined") return () => {};
  document.addEventListener("visibilitychange", handler);
  const cp = hasCockpit() ? window.cockpit : null;
  if (cp && typeof cp.addEventListener === "function") {
    cp.addEventListener("visibilitychange", handler);
  }
  return () => {
    document.removeEventListener("visibilitychange", handler);
    if (cp && typeof cp.removeEventListener === "function") {
      cp.removeEventListener("visibilitychange", handler);
    }
  };
}

function makeAbortError(message = "Aborted") {
  const err = new Error(message);
  err.name = "AbortError";
  return err;
}

export async function readFileOnce(path, { superuser = null, maxBytes = 65536, signal = null } = {}) {
  if (!hasCockpit()) {
    throw new Error("Cockpit bridge unavailable");
  }
  if (signal?.aborted) {
    throw makeAbortError("File read aborted");
  }
  const options = {};
  if (superuser) {
    options.superuser = superuser;
  }
  const file = window.cockpit.file(path, options);
  let onAbort = null;
  try {
    const readPromise = file.read();
    const content = await (signal
      ? new Promise((resolve, reject) => {
          onAbort = () => {
            try {
              file.close?.();
            } catch {
              // ignore close errors
            }
            reject(makeAbortError("File read aborted"));
          };
          signal.addEventListener("abort", onAbort, { once: true });
          readPromise.then(resolve, reject);
        })
      : readPromise);
    if (typeof content === "string" && content.length > maxBytes) {
      return content.slice(0, maxBytes);
    }
    return content;
  } finally {
    if (signal && onAbort) {
      signal.removeEventListener("abort", onAbort);
    }
    try {
      file.close?.();
    } catch {
      // ignore close errors
    }
  }
}

export async function spawnText(
  argv,
  { superuser = null, input = null, err = "message", timeoutMs = 30000, signal = null } = {}
) {
  if (!hasCockpit()) {
    throw new Error("Cockpit bridge unavailable");
  }
  if (signal?.aborted) {
    throw makeAbortError("Process aborted");
  }
  const options = { err };
  if (superuser) {
    options.superuser = superuser;
  }
  const proc = window.cockpit.spawn(argv, options);
  if (input !== null && input !== undefined) {
    proc.input(typeof input === "string" ? input : JSON.stringify(input));
  }

  let timer = null;
  let onAbort = null;
  try {
    return await new Promise((resolve, reject) => {
      if (timeoutMs > 0) {
        timer = setTimeout(() => {
          try {
            proc.close?.("timeout");
          } catch {
            // ignore close errors
          }
          reject(new Error(`Helper timed out after ${Math.round(timeoutMs / 1000)}s`));
        }, timeoutMs);
      }
      if (signal) {
        onAbort = () => {
          try {
            proc.close?.("cancelled");
          } catch {
            // ignore close errors
          }
          reject(makeAbortError("Process aborted"));
        };
        signal.addEventListener("abort", onAbort, { once: true });
      }
      Promise.resolve(proc).then(resolve, reject);
    });
  } finally {
    if (timer !== null) {
      clearTimeout(timer);
    }
    if (signal && onAbort) {
      signal.removeEventListener("abort", onAbort);
    }
  }
}

export async function spawnJson(
  argv,
  { superuser = null, input = null, timeoutMs = 30000, signal = null } = {}
) {
  const stdout = await spawnText(argv, { superuser, input, err: "message", timeoutMs, signal });
  try {
    return JSON.parse(stdout);
  } catch {
    throw new Error("Invalid JSON response from helper");
  }
}

export function jumpTo(location) {
  if (hasCockpit() && typeof window.cockpit.jump === "function") {
    window.cockpit.jump(location);
  }
}

export function getSuperuserPermission() {
  if (!hasCockpit() || typeof window.cockpit.permission !== "function") {
    return { allowed: false, addEventListener: () => {} };
  }
  return window.cockpit.permission({ admin: true });
}
