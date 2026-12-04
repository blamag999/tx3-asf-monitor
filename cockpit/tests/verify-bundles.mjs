import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const DIST_DIR = path.join(__dirname, "..", "dist");
const PACKAGES = [
  "cockpit-compact-overview",
  "cockpit-home-server",
  "cockpit-backup",
  "cockpit-optimization",
  "cockpit-maintenance",
];

let failed = 0;
function assert(cond, msg) {
  if (!cond) {
    console.error("FAIL:", msg);
    failed++;
  }
}

for (const pkg of PACKAGES) {
  const dir = path.join(DIST_DIR, pkg);
  for (const file of ["manifest.json", "index.html", "index.js", "index.css"]) {
    assert(fs.existsSync(path.join(dir, file)), `Missing ${pkg}/${file}`);
  }
  const manifest = JSON.parse(fs.readFileSync(path.join(dir, "manifest.json"), "utf8"));
  assert(manifest.requires?.cockpit === "337", `${pkg} requires.cockpit !== "337"`);
  assert(typeof manifest["content-security-policy"] === "string", `${pkg} missing CSP`);
  const js = fs.readFileSync(path.join(dir, "index.js"), "utf8");
  assert(!js.includes("192.168.31.11"), `${pkg} contains hardcoded IP`);
  assert(!js.includes("https://cdn."), `${pkg} contains external CDN`);
}

const sums = fs.readFileSync(path.join(DIST_DIR, "SHA256SUMS"), "utf8").trim().split("\n");
for (const line of sums) {
  const [expected, rel] = line.trim().split(/\s+/);
  const actual = crypto.createHash("sha256").update(fs.readFileSync(path.join(DIST_DIR, rel))).digest("hex");
  assert(actual === expected, `Checksum mismatch for ${rel}`);
}

const distSums = fs.readFileSync(path.join(DIST_DIR, "DISTRIBUTION.SHA256SUMS"), "utf8").trim().split("\n");
const rootDir = path.join(__dirname, "..", "..");
for (const line of distSums) {
  const [expected, rel] = line.trim().split(/\s+/);
  const actual = crypto.createHash("sha256").update(fs.readFileSync(path.join(rootDir, rel))).digest("hex");
  assert(actual === expected, `Distribution checksum mismatch for ${rel}`);
}

const compactApp = fs.readFileSync(path.join(__dirname, "..", "packages", "cockpit-compact-overview", "src", "App.jsx"), "utf8");
assert(compactApp.indexOf("<CurrentMetrics") < compactApp.indexOf("<SystemCard"), "CurrentMetrics must render above SystemCard");

if (failed > 0) process.exit(1);
console.log(`PASS: Verified ${PACKAGES.length} Cockpit 337 bundles, ${sums.length} UI checksums, and ${distSums.length} distribution checksums.`);
