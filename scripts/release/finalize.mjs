// right-git releaseChain entry points for SliceApp: signs and finalizes the EXACT unsigned candidate built earlier in the same run.
//   windows   unpack the unsigned MSIX candidate, verify it against its seal, re-pack and sign it with `right-package msix`
//   macos     extract the unsigned .app from the candidate DMG, sign + notarize + staple it, rebuild the DMG, sign + notarize + staple that
//   qualify   verify the finalized Windows package (seal, Authenticode) and install/uninstall it on the runner
//   verify-evidence | publish   fail closed: SliceApp candidates never publish (admission forces publish=false)
// This file only orchestrates. Signing, notarization, stapling, DMG and MSIX mechanics all come from RightKit's right-package.
import { cpSync, existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, statSync, writeFileSync } from "node:fs";
import { createHash } from "node:crypto";
import { spawnSync } from "node:child_process";
import path from "node:path";
import { rightPackage } from "./right-package.mjs";

const env = process.env;
const repo = path.resolve(import.meta.dirname, "..", "..");
const appRoot = path.join(repo, "examples", "SliceApp");
const mode = process.argv[2];

const need = (name) => { const v = env[name]; if (!v) throw new Error(`${name} is not set`); return v; };
const sha256 = (file) => createHash("sha256").update(readFileSync(file)).digest("hex");
// Spotlight can hold a new volume for a moment. A mount that will not detach fails the step: it is never silently left behind.
const detachMount = (mount) => {
  for (let attempt = 1; attempt <= 8; attempt++) {
    if (spawnSync("hdiutil", ["detach", mount, ...(attempt > 5 ? ["-force"] : [])], { stdio: "inherit" }).status === 0) return;
    spawnSync("sleep", ["1"]);
  }
  throw new Error(`hdiutil could not detach ${mount}`);
};
const run = (cmd, args, options = {}) => {
  const r = spawnSync(cmd, args, { stdio: "inherit", ...options });
  if (r.error || r.status !== 0) throw new Error(`${path.basename(cmd)} ${args.slice(0, 2).join(" ")} failed (${r.status ?? r.error?.message})`);
};
const capture = (cmd, args) => {
  const r = spawnSync(cmd, args, { encoding: "utf8" });
  if (r.error || r.status !== 0) throw new Error(`${path.basename(cmd)} ${args.slice(0, 2).join(" ")} failed: ${r.stderr || r.stdout || r.error?.message}`);
  return r.stdout;
};
const findFile = (root, name) => {
  const hits = [];
  const walk = (dir) => {
    for (const entry of readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) walk(full);
      else if (entry.name === name) hits.push(full);
    }
  };
  if (existsSync(root)) walk(root);
  if (hits.length !== 1) throw new Error(`expected exactly one ${name} under ${root}, found ${hits.length}`);
  return hits[0];
};
const tmp = (label) => mkdtempSync(path.join(env.RUNNER_TEMP || env.TMPDIR || "/tmp", `${label}-`));
const log = (message) => console.log(`finalize: ${message}`);
const writeJson = (file, value) => { mkdirSync(path.dirname(file), { recursive: true }); writeFileSync(file, `${JSON.stringify(value, null, 2)}\n`); };

async function finalizeWindows() {
  const unsignedRoot = need("RIGHT_GIT_UNSIGNED_CANDIDATE_ROOT");
  const outRoot = path.resolve(need("RIGHT_GIT_FINALIZED_WINDOWS_ROOT"));
  const revision = need("RIGHT_GIT_SOURCE_REVISION");
  const msix = findFile(unsignedRoot, "SliceApp_0.1.0.0_x64.msix");
  const seal = JSON.parse(readFileSync(findFile(unsignedRoot, "msix-seal.json"), "utf8"));
  const identity = JSON.parse(readFileSync(findFile(unsignedRoot, "build-identity.json"), "utf8"));
  const unsignedSha = sha256(msix);
  if (seal.signed !== false) throw new Error("candidate seal says signed; expected an unsigned candidate");
  if (unsignedSha !== seal.msix.sha256 || unsignedSha !== identity.msixSha256) throw new Error(`unsigned MSIX sha256 ${unsignedSha} differs from the candidate seal/identity`);
  if (identity.sourceRevision !== revision) throw new Error(`candidate was built from ${identity.sourceRevision}, expected ${revision}`);
  log(`exact unsigned candidate ${path.basename(msix)} sha256 ${unsignedSha}`);

  // Unpack the candidate and prove its payload is byte-identical to what the candidate job sealed.
  const unpacked = path.join(tmp("unsigned-msix"), "payload");
  mkdirSync(unpacked, { recursive: true });
  run(path.join(env.SystemRoot, "System32", "tar.exe"), ["-xf", msix, "-C", unpacked]); // an MSIX is a zip; Git's tar, first on PATH, reads none
  for (const entry of seal.payload) {
    const file = path.join(unpacked, ...entry.name.split("/"));
    if (!existsSync(file) || sha256(file) !== entry.sha256) throw new Error(`unpacked candidate differs from its seal at ${entry.name}`);
  }
  log(`candidate payload matches the seal (${seal.payload.length} files)`);

  // right-package packs from a flat directory: the payload files exactly as sealed.
  const stage = path.join(tmp("msix-stage"), "stage");
  mkdirSync(stage, { recursive: true });
  const sealed = new Set(seal.payload.map((entry) => entry.name));
  for (const entry of readdirSync(unpacked, { withFileTypes: true })) {
    if (entry.isFile() && sealed.has(entry.name) && entry.name !== "AppxManifest.xml") cpSync(path.join(unpacked, entry.name), path.join(stage, entry.name));
  }

  const packed = path.join(outRoot, "package");
  rightPackage("msix", "--from", stage, "--out", packed, path.join(appRoot, "right-msix.json"));
  const out = path.join(packed, path.basename(msix));

  // The re-packed package must differ from the candidate only by signatures.
  const signedSeal = JSON.parse(readFileSync(path.join(packed, "msix-seal.json"), "utf8"));
  const before = new Map(seal.payload.map((entry) => [entry.name, entry.sha256]));
  const changed = [];
  for (const entry of signedSeal.payload) {
    if (!before.has(entry.name)) throw new Error(`signed package has a file the candidate lacked: ${entry.name}`);
    if (before.get(entry.name) !== entry.sha256) changed.push(entry.name);
  }
  if (signedSeal.payload.length !== seal.payload.length) throw new Error("signed package payload file count differs from the candidate");
  const nonPe = changed.filter((name) => !/\.(exe|dll)$/i.test(name));
  if (nonPe.length) throw new Error(`non-PE files differ from the candidate: ${nonPe.join(", ")}`);
  log(`only signed PE files changed (${changed.length}); identity ${signedSeal.identity.name} ${signedSeal.identity.version}`);

  writeJson(path.join(outRoot, "finalize-evidence.json"), {
    schema: 1, platform: "windows", architecture: "x86_64", sourceRevision: revision,
    unsignedCandidate: { file: path.basename(msix), sha256: unsignedSha },
    signed: { file: path.basename(out), sha256: sha256(out), sizeBytes: statSync(out).size },
    signedPeFiles: changed,
    authenticode: "verified by right-package (signtool verify /pa, subject Damned Ventures LLC, timestamped) for each signed PE and the MSIX",
  });
  log(`signed ${path.basename(out)} sha256 ${sha256(out)}`);
}

async function finalizeMacos() {
  const unsignedRoot = need("RIGHT_GIT_UNSIGNED_CANDIDATE_ROOT");
  const outRoot = path.resolve(need("RIGHT_GIT_FINALIZED_MACOS_ROOT"));
  const revision = need("RIGHT_GIT_SOURCE_REVISION");
  const dmg = findFile(unsignedRoot, "SliceApp_0.1.0_aarch64-unsigned.dmg");
  const identity = JSON.parse(readFileSync(findFile(unsignedRoot, "build-identity.json"), "utf8"));
  const unsignedSha = sha256(dmg);
  if (unsignedSha !== identity.dmgSha256) throw new Error(`unsigned DMG sha256 ${unsignedSha} differs from the candidate identity ${identity.dmgSha256}`);
  if (identity.sourceRevision !== revision) throw new Error(`candidate was built from ${identity.sourceRevision}, expected ${revision}`);
  log(`exact unsigned candidate ${path.basename(dmg)} sha256 ${unsignedSha}`);

  const work = tmp("mac-finalize");
  const mount = path.join(work, "mnt");
  mkdirSync(mount);
  const app = path.join(work, "SliceApp.app");
  run("hdiutil", ["attach", dmg, "-readonly", "-nobrowse", "-noautoopen", "-mountpoint", mount]);
  try { run("/usr/bin/ditto", [path.join(mount, "SliceApp.app"), app]); }
  finally { detachMount(mount); }
  const exeSha = sha256(path.join(app, "Contents", "MacOS", "SliceApp"));
  if (exeSha !== identity.executableSha256) throw new Error(`candidate app executable ${exeSha} differs from the candidate identity ${identity.executableSha256}`);
  log("candidate app executable matches the candidate identity");

  // Signs inside out with the Developer ID, notarizes and staples the app, then builds, signs, notarizes and staples the DMG.
  const packed = path.join(outRoot, "package");
  rightPackage("--app", app, "--commit", revision, "--out", packed, path.join(appRoot, "right-package.json"));
  const images = readdirSync(packed).filter((name) => name.endsWith(".dmg"));
  if (images.length !== 1) throw new Error(`expected one DMG in ${packed}, found ${images.length}`);
  const finalDmg = path.join(packed, images[0]);
  run("codesign", ["--verify", "--strict", "--verbose=2", finalDmg]);
  run("xcrun", ["stapler", "validate", finalDmg]);
  // Open the finished DMG and assess the app Gatekeeper would run.
  const check = path.join(work, "final-mnt");
  mkdirSync(check);
  run("hdiutil", ["attach", finalDmg, "-readonly", "-nobrowse", "-noautoopen", "-mountpoint", check]);
  try {
    const mounted = path.join(check, "SliceApp.app");
    run("codesign", ["--verify", "--deep", "--strict", "--verbose=2", mounted]);
    run("spctl", ["--assess", "--type", "execute", "--verbose=4", mounted]);
    run("xcrun", ["stapler", "validate", mounted]);
  } finally { detachMount(check); }

  writeJson(path.join(outRoot, "finalize-evidence.json"), {
    schema: 1, platform: "macos", architecture: "arm64", sourceRevision: revision,
    unsignedCandidate: { file: path.basename(dmg), sha256: unsignedSha, executableSha256: exeSha },
    signed: { file: path.basename(finalDmg), sha256: sha256(finalDmg), sizeBytes: statSync(finalDmg).size },
    checks: ["codesign --verify --strict (dmg)", "stapler validate (app, dmg)", "codesign --verify --deep --strict (app in dmg)", "spctl --assess --type execute (app in dmg)"],
  });
  log(`signed ${path.basename(finalDmg)} sha256 ${sha256(finalDmg)}`);
}

async function qualify() {
  const root = path.resolve(need("RIGHT_GIT_FINALIZED_WINDOWS_ROOT"));
  const evidenceRoot = path.resolve(need("RIGHT_GIT_QUALIFICATION_EVIDENCE_ROOT"));
  const msix = findFile(root, "SliceApp_0.1.0.0_x64.msix");
  const seal = JSON.parse(readFileSync(findFile(root, "msix-seal.json"), "utf8"));
  const sha = sha256(msix);
  if (seal.signed !== true || sha !== seal.msix.sha256) throw new Error(`finalized MSIX sha256 ${sha} does not match its signed seal`);
  const name = seal.identity.name;
  const script = [
    "$ErrorActionPreference = 'Stop'",
    `$s = Get-AuthenticodeSignature -LiteralPath '${msix.replace(/'/g, "''")}'`,
    "if ($s.Status -ne 'Valid' -or $s.SignerCertificate.Subject -notmatch 'CN=Damned Ventures LLC' -or -not $s.TimeStamperCertificate) { throw ('signature: ' + $s.StatusMessage) }",
    `Add-AppxPackage -Path '${msix.replace(/'/g, "''")}'`,
    `$p = Get-AppxPackage -Name '${name}'`,
    "if (-not $p) { throw 'package not registered after install' }",
    "if (-not (Test-Path (Join-Path $p.InstallLocation 'SliceApp.exe'))) { throw 'SliceApp.exe missing from the install location' }",
    "Write-Output ('installed ' + $p.PackageFullName)",
    "Remove-AppxPackage -Package $p.PackageFullName",
    `if (Get-AppxPackage -Name '${name}') { throw 'package still registered after removal' }`,
  ].join("; ");
  run("pwsh", ["-NoProfile", "-NonInteractive", "-Command", script]);
  writeJson(path.join(evidenceRoot, "installed-qualification.json"), {
    schema: 1, sourceRevision: need("RIGHT_GIT_SOURCE_REVISION"), version: need("RIGHT_GIT_RELEASE_VERSION"),
    msix: { file: path.basename(msix), sha256: sha }, authenticode: "verified by Get-AuthenticodeSignature (valid, Damned Ventures LLC, timestamped)",
    installed: true, uninstalled: true, launched: false,
  });
}

if (mode === "windows") await finalizeWindows();
else if (mode === "macos") await finalizeMacos();
else if (mode === "qualify") await qualify();
else if (mode === "verify-evidence" || mode === "publish") throw new Error("SliceApp release candidates are never published; admission forces publish=false");
else throw new Error(`usage: finalize.mjs windows|macos|qualify|verify-evidence|publish (got ${mode})`);
