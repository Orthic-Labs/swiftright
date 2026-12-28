#!/usr/bin/env node
// F8: write a LOCAL .appinstaller feed file for SliceApp so the Windows Sandbox can exercise the real App Installer
// update route (install via the .appinstaller, then OnLaunch update check finds a newer feed) without touching R2.
//
//   node make-local-appinstaller.mjs --feed <SliceApp.appinstaller> --msix <SliceApp_0.1.1.0_x64.msix> --out <feed dir> \
//        [--base https://localhost:8443/sliceapp] [--hours 0]
// --feed is the file right-package made beside that .msix (dist/win). Only its two addresses and the hours between checks change,
// so the feed matches the package. It copies nothing else: place the .msix next to it yourself. It never uploads anything.
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
const args = process.argv.slice(2);
const one = (n, d) => { const i = args.indexOf(n); return i >= 0 ? args[i + 1] : d; };
const feed = one("--feed"), msix = one("--msix"), out = one("--out");
if (!feed || !msix || !out) { console.error("usage: make-local-appinstaller.mjs --feed <SliceApp.appinstaller> --msix <file> --out <dir> [--base <https url>] [--hours <n>]"); process.exit(2); }
const base = one("--base", "https://localhost:8443/sliceapp").replace(/\/$/, "");
if (!/^https:\/\/[^\s"'<>&]+$/.test(base)) throw new Error(`--base is not a plain https address: ${base}`);
const hours = one("--hours", "0");
if (!/^\d{1,3}$/.test(hours)) throw new Error(`--hours is not a number: ${hours}`);
const file = path.basename(msix);
let text = readFileSync(feed, "utf8");
const version = /<MainPackage [^>]*Version="([^"]+)"/.exec(text)?.[1];
if (!version || !file.includes(version)) throw new Error(`${feed} is for version ${version}, not for ${file}`);
for (const [what, value] of [
  [/(<AppInstaller [^>]*Uri=")[^"]*/, `${base}/SliceApp.appinstaller`],
  [/(<MainPackage [^>]*Uri=")[^"]*/, `${base}/${file}`],
  [/(HoursBetweenUpdateChecks=")[^"]*/, hours],
]) {
  if (!what.test(text)) throw new Error(`${feed} has no ${what}`);
  text = text.replace(what, (_, before) => before + value);
}
mkdirSync(out, { recursive: true });
writeFileSync(path.join(out, "SliceApp.appinstaller"), text);
console.log(`wrote ${path.join(out, "SliceApp.appinstaller")} (version ${version}, MainPackage ${base}/${file})`);
