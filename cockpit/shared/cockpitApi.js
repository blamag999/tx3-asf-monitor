/**
 * Thin wrapper around Cockpit 337 bridge APIs (spawn, permission, jump).
 */

export function hasCockpit() {
  return typeof window !== "undefined" && typeof window.cockpit === "object" && window.cockpit !== null;
}

export async function spawnJson(argv, { superuser = null, input = null } = {}) {
  if (!hasCockpit()) {
    throw new Error("Cockpit bridge unavailable");
  }
  const options = { err: "message" };
  if (superuser) {
    options.superuser = superuser;
  }
  const proc = window.cockpit.spawn(argv, options);
  if (input !== null && input !== undefined) {
    proc.input(typeof input === "string" ? input : JSON.stringify(input));
  }
  const stdout = await proc;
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
