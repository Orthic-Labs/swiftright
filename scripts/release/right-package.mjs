// Runs RightKit's right-package (signs and packs apps) with the given arguments. RIGHT_PACKAGE names a built one; without it, as in CI,
// the version below is built from RightKit's public source.
import { spawnSync } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const RIGHTKIT_COMMIT = "db536b7001027590b43960e168e1088c49fcb45a";
let built;

function find() {
  if (process.env.RIGHT_PACKAGE) return process.env.RIGHT_PACKAGE;
  if (built) return built;
  const folder = mkdtempSync(path.join(process.env.RUNNER_TEMP || tmpdir(), "right-package-"));
  const tool = `github.com/bogusyogi/rightkit/r2-upload/cmd/right-package@${RIGHTKIT_COMMIT}`;
  const made = spawnSync("go", ["install", "-trimpath", tool], { stdio: ["ignore", 2, 2], env: { ...process.env, GOBIN: folder } });
  if (made.error || made.status !== 0) throw new Error(`could not build ${tool}: ${made.error?.message ?? `exit ${made.status}`}`);
  return (built = path.join(folder, process.platform === "win32" ? "right-package.exe" : "right-package"));
}

export function rightPackage(...args) {
  const done = spawnSync(find(), args, { stdio: "inherit" });
  if (done.error || done.status !== 0) throw new Error(`right-package ${args[0]} failed: ${done.error?.message ?? `exit ${done.status}`}`);
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try { rightPackage(...process.argv.slice(2)); } catch (error) { console.error(error.message); process.exit(1); }
}
