import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { fileURLToPath } from "node:url";
import * as esbuild from "esbuild";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PACKAGES_DIR = path.join(__dirname, "packages");
const DIST_DIR = path.join(__dirname, "dist");

const ALL_PACKAGES = [
  "cockpit-compact-overview",
  "cockpit-home-server",
  "cockpit-backup",
  "cockpit-optimization",
  "cockpit-maintenance",
];

const BACKUP_FILES = [
  "registry.json",
  "backup.sh",
  "aes_archive.py",
  "password_lifecycle.py",
  "recovery_envelope.py",
];

const RECOVERY_FILES = [
  "stage.py",
  "restore-data.py",
];

function sha256File(filePath) {
  const hash = crypto.createHash("sha256");
  hash.update(fs.readFileSync(filePath));
  return hash.digest("hex");
}

async function buildPackage(pkgName) {
  const pkgDir = path.join(PACKAGES_DIR, pkgName);
  const manifestSrc = path.join(pkgDir, "manifest.json");
  const htmlSrc = path.join(pkgDir, "index.html");
  const entrySrc = path.join(pkgDir, "src", "index.jsx");

  if (!fs.existsSync(manifestSrc) || !fs.existsSync(entrySrc)) {
    throw new Error(`Missing package files in ${pkgDir}`);
  }

  const outDir = path.join(DIST_DIR, pkgName);
  fs.mkdirSync(outDir, { recursive: true });

  await esbuild.build({
    entryPoints: [entrySrc],
    bundle: true,
    minify: true,
    sourcemap: false,
    format: "iife",
    target: ["es2020"],
    outfile: path.join(outDir, "index.js"),
    loader: {
      ".woff": "dataurl",
      ".woff2": "dataurl",
      ".ttf": "dataurl",
      ".svg": "dataurl",
      ".png": "dataurl",
    },
    define: {
      "process.env.NODE_ENV": '"production"',
    },
  });

  // Ensure index.css exists even if JS didn't emit CSS
  const cssOut = path.join(outDir, "index.css");
  if (!fs.existsSync(cssOut)) {
    fs.writeFileSync(cssOut, "/* no-extra-css */\n", "utf8");
  }

  fs.copyFileSync(manifestSrc, path.join(outDir, "manifest.json"));
  fs.copyFileSync(htmlSrc, path.join(outDir, "index.html"));
  const noticeSrc = path.join(pkgDir, "NOTICE");
  if (fs.existsSync(noticeSrc)) {
    fs.copyFileSync(noticeSrc, path.join(outDir, "NOTICE"));
  }
  console.log(`Built ${pkgName} -> ${outDir}`);
}

function generateManifestAndChecksums() {
  const rootDir = path.join(__dirname, "..");
  const files = [];
  const distFiles = [];
  const packages = {};

  for (const pkgName of ALL_PACKAGES) {
    const pkgOut = path.join(DIST_DIR, pkgName);
    if (!fs.existsSync(pkgOut)) continue;
    const manifest = JSON.parse(
      fs.readFileSync(path.join(pkgOut, "manifest.json"), "utf8")
    );
    const pkgFiles = [];
    for (const file of fs.readdirSync(pkgOut).sort()) {
      const full = path.join(pkgOut, file);
      if (fs.statSync(full).isFile()) {
        const rel = `${pkgName}/${file}`;
        const sha = sha256File(full);
        files.push({ path: rel, sha256: sha });
        pkgFiles.push({ path: `cockpit/dist/${rel}`, sha256: sha });
        distFiles.push({ path: `cockpit/dist/${rel}`, sha256: sha });
      }
    }
    packages[pkgName] = {
      cockpit_requires: manifest.requires?.cockpit || "337",
      menu: manifest.menu || {},
      files: pkgFiles,
    };
  }

  const helpersDir = path.join(__dirname, "helpers");
  const helpers = fs
    .readdirSync(helpersDir)
    .filter((f) => f.endsWith(".py"))
    .sort()
    .map((f) => {
      const rel = `cockpit/helpers/${f}`;
      const sha = sha256File(path.join(helpersDir, f));
      distFiles.push({ path: rel, sha256: sha });
      return { path: rel, sha256: sha };
    });

  const optDir = path.join(rootDir, "optimization");
  const optimization = fs.existsSync(optDir)
    ? fs
        .readdirSync(optDir)
        .filter((f) => f.endsWith(".sh"))
        .sort()
        .map((f) => {
          const rel = `optimization/${f}`;
          const sha = sha256File(path.join(optDir, f));
          distFiles.push({ path: rel, sha256: sha });
          return { path: rel, sha256: sha };
        })
    : [];

  const installerRel = "cockpit/install-extensions.sh";
  const installerSha = sha256File(path.join(__dirname, "install-extensions.sh"));
  distFiles.push({ path: installerRel, sha256: installerSha });

  const versionFile = path.join(__dirname, "VERSION");
  const version = fs.existsSync(versionFile) ? fs.readFileSync(versionFile, "utf8").trim() : "cockpit-v1.0.0";
  if (fs.existsSync(versionFile)) {
    distFiles.push({ path: "cockpit/VERSION", sha256: sha256File(versionFile) });
  }

  const backup = BACKUP_FILES.map((f) => {
    const rel = `backup/${f}`;
    const sha = sha256File(path.join(rootDir, "backup", f));
    distFiles.push({ path: rel, sha256: sha });
    return { path: rel, sha256: sha };
  });

  const recovery = RECOVERY_FILES.map((f) => {
    const rel = `recovery/${f}`;
    const sha = sha256File(path.join(rootDir, "recovery", f));
    distFiles.push({ path: rel, sha256: sha });
    return { path: rel, sha256: sha };
  });

  const releaseManifest = {
    schema: 2,
    version,
    cockpit_target: "337",
    patternfly_target: "6.1.0",
    built_at: new Date().toISOString(),
    packages,
    helpers,
    optimization,
    backup,
    recovery,
    installer: { path: installerRel, sha256: installerSha },
    files,
  };
  fs.writeFileSync(
    path.join(DIST_DIR, "release-manifest.json"),
    JSON.stringify(releaseManifest, null, 2) + "\n",
    "utf8"
  );

  const checksumLines = files.map((f) => `${f.sha256}  ${f.path}`).join("\n") + "\n";
  fs.writeFileSync(path.join(DIST_DIR, "SHA256SUMS"), checksumLines, "utf8");

  const distLines = distFiles.map((f) => `${f.sha256}  ${f.path}`).join("\n") + "\n";
  fs.writeFileSync(path.join(DIST_DIR, "DISTRIBUTION.SHA256SUMS"), distLines, "utf8");
  console.log(`Generated release-manifest.json, SHA256SUMS (${files.length} UI files), DISTRIBUTION.SHA256SUMS (${distFiles.length} total files)`);
}

async function main() {
  const requested = process.argv.slice(2);
  const targets = requested.length > 0 ? requested : ALL_PACKAGES;
  for (const pkg of targets) {
    if (!ALL_PACKAGES.includes(pkg)) {
      throw new Error(`Unknown package: ${pkg}`);
    }
    await buildPackage(pkg);
  }
  generateManifestAndChecksums();
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
