# Release and packaging contract: signing, installers, updater, clean-machine qualification

**Changed 28 December 2026.** RightKit deleted its Node release tool. SliceApp is packed and signed by `right-package` (Go), configured in
`right-msix.json`, `right-package.json` and `Mac/Info.plist`; `examples/SliceApp/PACKAGING.md` has the commands. Below, `right-release`,
`right-release.config.mjs` and `swift-package.json` describe the tool in use until that day. The decisions and the open defects stand, except
those about that tool's own behavior. M08 (interrupted `install-app` on a Mac) has nothing left to interrupt and stays "not implemented".

**Advisory reference, not a governing contract.** Adrian, 2026-10-29: "Swiftright isn't an app and should never have been work through a contract there; though a contract there might be helpful" (`/Volumes/D/claude/decisions.md:2342`; typed 2026-10-29T10:36:18Z, relayed by the RightKit lead via Pulse chat 78dfb05c-ce0c-49ab-8dba-ded550ee5af9; not independently read from the transcript). App-scoped rules (M22 headless CLI, per-app parity table, E19 per-product signing, A22 ownership as an app) bind apps built on SwiftRight, not SwiftRight itself. Where this document says CONFLICT it means a rule that binds SwiftRight; app-scoped rules appear as NOTE only.

Status: draft rev 4 for adversarial review, 2026-10-29, after two Muse Wonder Full review rounds (both FAIL). A claim that could not be verified this round is marked "(inferred)" or was removed. Subsystem name `release-packaging`.
Scope: how SwiftRight products are packaged (Windows MSIX + App Installer, Mac DMG), signed, installed, updated and repaired; how the clean-machine harnesses prove it; the W08 repair guard; issues #47 (non-admin install, Task Scheduler), #64 (App Installer production host, install swap window), #67 (Mac recorder signing).
Citation rule: every `file:line` below was re-read against the working tree at HEAD `2a338b037` on 2026-10-29 (tracked files clean; `git status --short` showed only untracked files). `gh` claims were queried that day and are not archived in the repo. Inferred items say "(inferred)". No credential was read or printed.

Reading rule: only SliceApp (`examples/SliceApp`) has a release contract. Real SwiftRight products (the Pulse notch is the SR2 target) have none (inferred: no other `right-release.config.mjs` exists; `examples/SliceApp/right-release.config.mjs:80` says "SliceApp is an example").

## 1. Purpose and the owner's decisions

Purpose, narrowed to what exists: produce signed, notarized/Authenticode-signed packages of a SwiftRight app, and prove on clean machines that install, update, interrupted update, uninstall and data survival work. **Windows has an updater (App Installer, `right-release.config.mjs:197`). macOS has none:** the Mac target declares only a DMG installer artifact (`:103-125`, no `updater` key). A Mac "update" is manual DMG replacement (M06) or the dev-only RightKit `install-app`. No Sparkle or equivalent exists (grep of `examples`, `packages`, `scripts` found only SF Symbol names).

| Source | Decision |
|---|---|
| `/Volumes/D/claude/docs/rules/release-signing.md:8-10` | "Code signing, notarization, and release publication are SOLVED, OWNED workspace capabilities. RightKit `right-release` is the pipeline." |
| same `:14` | "Never write new signing, notarization, or installer-build code inside a product repository." |
| same `:20-29` | Native-host invariant (build, sign, package, verify, seal on the native host, steps 1-4; step 4 allows the other host over `win`/`ssh mac` when Adrian asks for both). Exception stated at `:29`: public CI runs public-repo tests, qualification, Windows OIDC signing and macOS Developer ID signing/notarization; public products publish to GitHub Releases only through a separate generated job after installed qualification. SliceApp's CI signing is that exception. |
| same, "Dev installs (Adrian, 2026-10-17)" | "A dev build installs IN PLACE at the production path under the production bundle id... The old copy is NEVER backed up: no `<name>.previous`, no rollback copy." |
| `docs/sr0-status.md:11` | "W08 accepted (18 October 2026, Adrian). 'I accept the repair guard as the W08 fix now; an upstream RightKit change can follow later.'" Issue #19 CLOSED (queried 2026-10-29). **The same file contradicts itself:** `:48` still reads "NOT PASS (W08)" and `:34` "SR0 is OPEN" (defect R23). Closure authority is the issue state plus Adrian's quote, not one line. |
| `/Volumes/D/claude/decisions.md:1567-1571` | 2026-10-19 #21: keep `finalize.mjs`, do not adopt `right-release sign-candidate` (RightKit `0.2.172`, per `:1568`). The pinned release is `0.2.162` (`package.json:10`), so the decision rejects a tool the pinned version does not have; it matters only if the pin moves. Approved by Astra, not Adrian. |
| `/Volumes/D/claude/decisions.md:1499-1503` | 2026-10-18 #20: Adrian directed the package builds (tuple 12 QA packages, signed, qualification only, no publication); Astra approved only the CI-branch mechanism, not a product decision. |
| `examples/SliceApp/PACKAGING.md` "Fixed install paths and identities" (Adrian 2026-10-17) | "no new id, no new folder": one fixed path, one bundle id, one signing identity per app or helper. |
| Memory `no-tcc-prompts-from-volumes-d`, `no-mac-gui-while-adrian-works` | Never prompt Adrian with a TCC dialog; no windowed Mac sweeps while he works. Why #67 is stuck. |

### 1.1 Rules from Adrian's decisions

Source for all rows: `/Volumes/D/scratch/swiftright-decisions-digest.md` (2026-10-29); each quote below was re-read at the cited source line today. "derived" rows have no exact Adrian words and say from what they derive. Decisions by Astra, the lead or Sage are not listed as Adrian's (see section 1 table).

| Rule | Decision id | Rule text | Source | Adrian's words (exact) |
|---|---|---|---|---|
| RULE 1 | A10 | Every app, service or helper installs and updates in place at one fixed path with one stable signing identity and bundle id. | issue #28 body (2026-10-17, relayed by the RK3 Mac lead); `docs/sr1-decisions.md:388` | "Fix it. No new id, no new folder, for every app." |
| RULE 2 | A8 | Dev installs replace the production path and id in place and are never backed up: no `.previous`, no rollback copy. Supersedes the `.previous` clause of A10/H30 for dev installs. | `/Volumes/D/claude/decisions.md:1248` (2026-10-17); `release-signing.md` "Dev installs" | "when installing dev, old copy must never be backedup. we always have older dmgs to install, it's absolutely pointless." |
| RULE 3 | A7 | A dev build installs in place at the production path under the production bundle id (no separate dev identity). | `decisions.md:1239` (2026-10-17) | "dev build will use the same path and ID else there's permission issues." |
| RULE 4 | A9 | Every macOS dev build is signed with the release Developer ID and a stable designated requirement. | `decisions.md:240` (2026-10-16) | "we sign all so that permissions don't need to be re granted at every stage" |
| RULE 5 | A9b (superseded by X2) | Windows dev builds stay unsigned. Superseded 2026-10-29 by RULE 13. | `decisions.md:238` (2026-10-16) | "no permissions issue" |
| RULE 6 | A11 | W08 is accepted as fixed by the Tier 2 repair guard; an upstream RightKit change may follow later. | issue #19 comment (2026-10-18); `docs/sr0-status.md:11` | "I accept the repair guard as the W08 fix now; an upstream RightKit change can follow later." |
| RULE 7 | A5 | Never run a freshly built unsigned or ad-hoc binary from `/Volumes/D` on the Mac and never trigger a TCC prompt on Adrian's screen. | derived from memory `no-tcc-prompts-from-volumes-d` (2026-10-09; no verbatim words) | none (derived) |
| RULE 8 | A4 | No GUI test apps on the Mac while Adrian is using it; windowed Mac runs use a separate test user or a CI runner. | memory `no-mac-gui-while-adrian-works.md:7` (2026-10-09) | "it's disrupting my work" |
| RULE 9 | A35 | A headless Tart clean macOS VM and a separate Mac test user created by Adrian are approved for packaging and windowed Mac checks. | derived from memory `swiftright-clean-mac-vm` and `no-mac-gui-while-adrian-works` (2026-10-09) | none (derived) |
| RULE 10 | A22 | Placement by class, never by consumer count: non-product code stays in an app only under an approved, expiring exception. | `decisions.md:1982-1985` (2026-10-24, "Adrian, binding") | "can you lock this as my decision and then get it done too?" |
| RULE 11 | A28 | A full Mac vs Windows parity table per app; a row with no number on one platform is a gap, not n/a. | issue #85 body (2026-10-22, status "Not started") | "I want full parity table between Mac and Windows. I want to know exactly where and why my apps differ on both platforms." |
| RULE 12 | A36 | Do not leave repo copies or stage directories behind on the Dell or Mac. | memory `cleanup-build-copies` (2026-10-09) | "delete the files on both machines" |
| RULE 13 | X2 (E19) | One signing identity per product for every build; an unsigned or ad-hoc build is refused. | `/Volumes/D/claude/rightkit/docs/GATE-CONTRACT.md:34,206` (2026-10-29) | "every build has to have the same signing identity" |
| RULE 14 | X1 (M22) | Every app exposes a headless CLI contract; no app declares it not applicable. Whether SwiftRight-built apps are covered is open (Q1). | `decisions.md:2338-2340` (2026-10-29) | "Cli for every app, yes." |
| RULE 15 | X3 | Apps are separate products per OS: Mac and Windows may carry different versions and release independently; infrastructure products do not. | derived from the lead brief of 2026-10-29 (no recorded words) | none (derived) |
| RULE 16 | X4 | Publication runs through CI by default; local publication only on Adrian's own words for the named build, quoted in the record. | `GATE-CONTRACT.md:39` (attributes it to Adrian, 2026-10-29; paraphrase) | none (paraphrase) |
| RULE 17 | X5 | No scratch copies: delete scratch copies of source, stages and builds; make no new ones. | derived from the lead brief of 2026-10-29 and RULE 12 | none (derived) |
| RULE 18 | SwiftRight is not an app | SwiftRight is not an app, so app-scoped RightKit rules (RULE 10, 11, 13, 14, 15, 16 and 17 as app rules) do not bind SwiftRight itself; they bind apps built on it. A contract for SwiftRight is an advisory reference. | `decisions.md:2342` (2026-10-29, relayed) | "Swiftright isn't an app and should never have been work through a contract there; though a contract there might be helpful" |

Applicability: RULE 1 to 9 and RULE 12 are rules about Adrian's machines and dev installs and bind SwiftRight's own scripts. RULE 10, 11, 13, 14, 15, 16 and 17 are app-scoped (RULE 18); `examples/SliceApp` is "an example" (`right-release.config.mjs:80`), not a product, and is not in the ten-app list (`decisions.md:1999`). Statements below that touch those rules are NOTES for the first real app, not defects of SwiftRight. `release-signing.md:14` ("Never write new signing, notarization, or installer-build code inside a product repository") is likewise N/A to this repo, which is not a product repo; this document does not flag `finalize.mjs`, `msix-unsigned.mjs`, the Mac DMG step or the guard installer under it.

Consequences already recorded elsewhere in this contract: RULE 2 and RULE 1 are the dev-install rule in the section 1 table and R7; RULE 6 is the W08 closure row; RULE 7 and RULE 8 are why #67 and Mac windowed proofs are held (R14, J8). Contradictions between decisions (the digest's list): RULE 5 against RULE 13 (later wins, RULE 13), and RULE 1's `.previous` rollback clause against RULE 2 (RULE 2 wins for dev installs; `examples/SliceApp/PACKAGING.md:73` and `install-in-place.sh` are out of date).

## 2. Components and boundaries

| Component | Owner | Role | Interface |
|---|---|---|---|
| `@rightkit/release` (`right-release`) | RightKit | MSIX build/sign, DMG, notarization, App Installer file, seal, hardening, QA gate, `install-app`, ownership check | Pinned `0.2.162` exact (`package.json:10`, `examples/SliceApp/package.json:8`); installed copy reads `0.2.162` |
| `right-git` | RightKit | Managed `ci.yml`, `release-candidate.yml`, `.rightgit.json` | `compile: github-actions-only`, windows-2025 + xcode-27, Node 26.15.0, pnpm 12.29.0 |
| `.github/workflows/release-candidate.yml` | right-git generated | DAG in 4.1 | `admission` runs on `macos-15` (`:46`) |
| `scripts/release/candidate.mjs` (65 lines) | SwiftRight | `admit` (`:25-42`), `summary` (`:43-58`), `build`/`check` (`:59-64`) | Needs `GITHUB_ACTIONS=true` (`:14`); refuses `RIGHT_GIT_PUBLISH=true` (`:40`); dispatches on `process.platform`, not `RIGHT_GIT_RELEASE_PLATFORM` (`:60-64`) |
| `scripts/release/windows-candidate.ps1` (159 lines) | SwiftRight | `build`: installs Swift 6.4.0 from swift.org with a pinned sha256 (`:17-19`), builds, stages with the tuple 13 renderer (`:92`), writes `swift-package.ci.json` (`:88`), packs the UNSIGNED MSIX; `check`: re-reads hash vs seal, identity (hard-coded `OrthicLabs.SliceApp`, `0.1.0.0`, x64 at `:152`), renderer vs pin | MSIX path hard-coded `SliceApp_0.1.0.0_x64.msix` (`:15`). Header says signing "is not provisioned yet" (`:6`) and the check text says "tuple 12 pin" (`:155`): both stale |
| `scripts/release/msix-unsigned.mjs` | SwiftRight | Calls RightKit's `msix-target.mjs`/`msix-build.mjs` with `sign:false` (NOTE X2: unsigned package; see R47, R54) | Inputs from `right-release.config.mjs` (`:14`) |
| `scripts/release/mac-candidate.sh` (78 lines) | SwiftRight | `build`: `swift build`, assemble `.app` believed unsigned (R47, R54), build UDZO DMG with `right-release dmg build`; `check`: `hdiutil verify`, structure, arch, bundle id `dev.orthic.sliceapp`, version `0.1.0`, unsigned | DMG path hard-coded `SliceApp_0.1.0_arm64.dmg` (`:14`); asserts at `:67-68`; header says signing "not provisioned yet" (`:5-6`) |
| `scripts/release/finalize.mjs` (223 lines) | SwiftRight (orchestration; mechanics from RightKit) | `windows`, `macos`, `qualify` (4.1); `publish`/`verify-evidence` always throw (`:222`) | Reads `msix-seal.json`, `build-identity.json`; writes `finalize-evidence.json`, `installed-qualification.json` |
| `packages/SwiftRightBridge/Sources/SwiftRightBridge/RepairGuard.swift` (181 lines) | SwiftRight | On each normal packaged launch (`Bridge.swift:183`, folder `repairGuardName ?? title`) writes `repair-guard.ps1` and runs it hidden with `-Install -Pfn` | `powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File ... -Install -Pfn ...` (`RepairGuard.swift:150-153`) |
| `packages/SwiftRightBridge/guard/msix-repair-guard.ps1` (415 lines) + `rightkit-pin.json` | RightKit script, SwiftRight byte copy | Per-user task `<PFN>-Repair`: event 751 (`Microsoft-Windows-AppXDeploymentServer/Operational`, `:111`), logon (`:121`), one-shot retry/daily time trigger; repair tries the feed first (`-AppInstallerFile`, `:360-381`) and only if that does not heal uses the recorded msix (`-Path`, `:382-405`) | Pin: RightKit `1cf6ab31`, 0.2.156, guard v2, sha256 `5abc0a4d72ae851be349c082482c99c9b7ec73ffe0a04117e2cde535f0ba37e5`. Verified 2026-10-29 that the pinned file and `node_modules/@rightkit/release/msix-repair-guard.ps1` (0.2.162) hash the same |
| `packages/SwiftRightBridge/tools/gen-repair-guard.mjs` | SwiftRight | Regenerates guard copy, Swift embed and pin; `--check` (`:59-65`) compares embed, copy and `pin.sha256` only | Not called from `.github`, `scripts`, either `package.json` or `scripts/gate.sh` (grep 2026-10-29) |
| `packages/SwiftRightBridge/Tests/.../RepairGuardTests.swift` | SwiftRight | Embed vs source file (`:9`), decisions, marker, byte-identical deploy (`:50`); embed vs pin test only under `#if canImport(CryptoKit)` (`:77-78`, absent on Windows) | Receipt: "compiled but not run in CI" (`...0.2.156/RECEIPT.md:88`); `scripts/gate.sh` runs no Swift tests |
| `qualification/run.py` `package` stage | SwiftRight | Passes a platform only when every declared check `W00-W14` / `M00-M11` is implemented and PASS | `sr0-a.package-receipt/v2`, `qualification/clean-machine/receipt.schema.json` |
| `qualification/clean-machine/windows/*` | SwiftRight | Sandbox harness: `run-sandbox.ps1`, `guest/sandbox-run.ps1` (W00-W14, Offline = all but W12, Network = W00, W01, W12: `:46-47`), `guest/w08-recovery-guest.ps1`, `clean-machine.wsb.tmpl`, `with-desktop-lock.ps1` | `.wsb`: vGPU Disable, 4096 MB, packages and harness read-only |
| `qualification/clean-machine/mac-clean-run.sh` | SwiftRight | Tart clone harness, **profile-split**: `automated` M00-M10, then separate `window-server` or `manual` M11 (`mac-clean-checklist.md:25-33`) | Union of run dirs is what `run.py package` evaluates |
| `qualification/install-in-place.sh`, `install-mac-recorder.sh` | SwiftRight | Install a signed helper `.app` at `$HOME/Applications/SwiftRight/<name>.app` | `install_in_place <app> <name> <bundle-id>` |
| `qualification/prepare-mac-recorder.sh` | SwiftRight | Builds F1MacRecord from a pinned source archive; **never signs**; installs only an already-signed bundle (team `6KLGD3LLKF`, id `com.orthiclabs.swiftright.f1macrecord`), else leaves the build in scratch (`:4-11`) (NOTE X2 for the unsigned build; the scratch copy conflicts with A36, R50) | Signing HELD (`docs/sr0-tuple12-mac-recorder-recovery.md:13`) |
| `examples/SliceApp/right-release.config.mjs` (205 lines), `swift-package.json` | SwiftRight config | Release contract; Mac identity `dev.orthic.sliceapp`, build `"1"`, `minimumSystemVersion: "14.0"` (`swift-package.json:37-39`) | Section 8 |

RightKit owners used: `right-release`, `right-git` (the configured gate is the local `scripts/gate.sh`, `.rightgit.json:20-22`; no other gate call site is cited here). Not RightKit-owned (NOTE A22, app-scoped; R51): the five `scripts/release` files, `RepairGuard.swift`, the qualification runner and both harnesses. `rustright owns` was not run (read-only task); the owner check is proof journey J11.

Wire formats (copied from source, not paraphrased):

- Seal: `msix-seal.json` (`signed`, `msix.sha256`, `payload[]{name,sha256}`, `identity{name,version}`) (`finalize.mjs:58-66`).
- `build-identity.json` is two different files. Windows (`windows-candidate.ps1:114-125`): `schema, sourceRevision, platform, architecture, signed, swiftVersion, swiftInstallerSha256, msixSha256, msixBytes, sliceAppExeSha256, rendererSha256`. Mac (`mac-candidate.sh:31-39`): `schema, sourceRevision, platform, architecture, signed, swiftVersion, appZipSha256, appZipBytes, executableSha256`. No file holds both hash families.
- `guard.json` (written non-atomically with `WriteAllText`, `msix-repair-guard.ps1:293-294`): `guardVersion, pfn, name, publisher, feed, msix, task, dir, installedUtc`.
- Result file (`Write-Result`, `:90-96`): runs that call it write `status, code, mode, timeUtc, guardVersion, guardSha256, guardSha256Lf, detail`. **Only non-install runs** add `attemptLaunched`, `launchFailure` (`:92`), so `install-result.json` has neither. Conditional fields: `lastLaunchUtc` only when `retry.json` has `lastLaunchEpoch` (`:94`); `retryDailyMode` only with `dailyMode` (`:95`); `nextRetryUtc` and `retryAttempt` only with `nextEpoch` (`:96`). **Three exits write no result file:** foreign event 751 (`:319-320`), mutex busy (`:322-323`), uninstall cleanup (`:331-337`); `last-result.json` then keeps the previous run's content (a silent stale-state path).
- `retry.json` (`Set-Retry`, `:178-181`): `attempt, firstFailureEpoch, nextEpoch, delayMinutes, reason`; plus `dailyMode, windowStartEpoch, windowAttempts` in daily mode; plus `lastLaunchEpoch` when an installer was started.
- App-side files: `install-attempt.json` `{epoch, sha256}`, `install-launch-failure.json` `{epoch, sha256, launchFailure}` (`RepairGuard.swift:56-70`).
- `repair.log`: not append-only. `Log` renames it to `repair.log.old` once it exceeds 262,144 bytes (`msix-repair-guard.ps1:79`), replacing any earlier `.old`; evidence older than two generations is lost.
- Exit codes (`:17-19`): 0 healthy/repaired/cleaned/another run active, 1 repair failed (retry scheduled), 2 misconfigured or refused, 3 no source, 4 unhandled error (retry scheduled).

## 3. State and authority

| State | Where | Who may change it |
|---|---|---|
| Signing identities | Windows: Azure Artifact Signing via OIDC variables in the `release` environment; subject `CN=Damned Ventures LLC, O=Damned Ventures LLC, L=new york, S=New York, C=US` (`right-release.config.mjs:146`; `swift-package.json:16`). Mac: Developer ID Application: Adrian D'souza (6KLGD3LLKF), notary profile `apple-dev-notary` (`config:121`) | Agents provision; never printed; not inspected here |
| Package identity and version | `OrthicLabs.SliceApp`, `0.1.0.0` and Mac `0.1.0` (NOTE X3: one source version for both OS products, R48) (`config:17-18`, `swift-package.json:5,19`) | Config; also hard-coded in the files listed in R8 |
| Candidates | CI artifacts `swiftright-<run>-<attempt>-candidate|signed-...` | CI only; `publish` forced false (`candidate.mjs:41`) |
| Tuple pins | `qualification/tuple-final.json` (recorded 2026-10-11, tuple 11), `tuple13-candidate.json` | Qualification lane |
| Package receipts | `qualification/receipts/package-t12`, `package-t13`, `package` | Harness writes; only `M11` may be manual |
| App data | Windows `%LOCALAPPDATA%\SliceApp\rows.json` (`fileSystemWrite: disabled`, `config:172`); Mac `~/Library/Application Support/SliceApp/rows.json` | The app; uninstall keeps it |
| Guard files and task | `%LOCALAPPDATA%\<repairGuardName ?? title, sanitized>\repair\*` and task `<PFN>-Repair`, `InteractiveToken`, `LeastPrivilege`, `StartWhenAvailable`, `ExecutionTimeLimit PT30M` (`guard:124-134`) | The app, the guard, any process of the same user (R24) |
| Mac helpers | `$HOME/Applications/SwiftRight/*.app` | `install-in-place.sh` |
| Dell desktop lock | `D:\Claude\desktop.lock` | Any desktop job (R32) |

Closure authority: W08 is Adrian's (done). #47, #64, #67 are open; no lane may declare them closed.

## 4. Lifecycle, timers, limits, gates

### 4.1 CI DAG (`release-candidate.yml`)

`private-repo-guard` (`:37`) -> `admission` (`:43`, macos-15; runs `right-release ownership --app . --advisory-when-pending` at `:97-99`, so the ownership check is advisory while approvals are pending; behavior on a real owner violation is not verified here; then `release:admit`) -> `candidate` (windows-2025 and xcode-27, believed unsigned, see R54; NOTE X2/A9b, R47) -> `windows-sign` (`:235`, needs admission+candidate, `environment: release`, `id-token: write`) and `macos-sign` (`:367`, needs admission+candidate, `environment: release`) in parallel -> `installed-qualification` (`:503`: **needs only `admission, candidate, windows-sign`**, `if: always() && signed_qualification=='true' && candidate success`, `environment: release`, runner `vars.SWIFTRIGHT_QUALIFICATION_RUNNER || 'windows-2025'`, fails closed when `windows-sign` did not succeed, `:526-530`) -> `publish` (`:593`: needs `admission`, `installed-qualification` and `macos-sign` (`:594`), runs only when `publish == 'true'`, runs `release:verify-evidence` and `release:publish-qualified`).
NOTE X4 (R49): `publish` is unreachable by construction, not merely skipped: admission writes `publish=false` always (`candidate.mjs:41`), refuses `RIGHT_GIT_PUBLISH=true` (`:40`), and `finalize.mjs publish|verify-evidence` always throws (`:222`).

Windows finalize (`finalize.mjs:53-125`): unpack candidate, compare each sealed file to the seal, stage only **top-level sealed files except `AppxManifest.xml`** (`:84-86`), re-pack and sign through RightKit `buildMsix`, which regenerates the manifest and App Installer from config (`:94-101`), then compare the new seal's `payload[]` entries to the old (`:104-112`). Scope of what this proves: sealed payload entries differ only in `.exe`/`.dll`. It does **not** compare `AppxManifest.xml`, `AppxBlockMap.xml`, the signature or any file outside `seal.payload` (R22).
Mac finalize (`:127-190`): extract app from the candidate archive, check the executable hash, sign inside-out, notarize and staple the app, build the DMG, sign, notarize, staple, mount and `spctl --assess` the app.
`qualify` (`:192-217`): see R5.

### 4.2 Guard

| Timer or gate | Value | Source |
|---|---|---|
| Opt-out | `SWIFTRIGHT_REPAIR_GUARD=0` (default on) | `RepairGuard.swift:84` |
| Runs only | packaged Windows launches, non-empty `LOCALAPPDATA` | `:85-86` |
| Task-exists probe | `schtasks /query`, 10 s; doubt = exists | `:160-170` |
| Failed-install suppression | 24 h from `install-attempt.json`, unless embedded script hash changes; a future-dated marker (`age < 0`) does not block (`:45-46`) | `:26,98-101` |
| Feed fetch | 20 s, 3 redirects; https or loopback http enforced by `Test-AllowedUri` (`:211`), final feed URI rechecked after the fetch (`:229`); the MSIX redirect is checked only after the download completes (`:238-240`) | `guard:211,227-229,238-240` |
| MSIX download | `TimeoutSec 900`; no byte or disk cap on feed or MSIX (R42) | `guard:239` |
| Task run limit | `PT30M`, `AllowHardTerminate true`, `MultipleInstancesPolicy IgnoreNew`; the script puts no timeout on either `Add-AppxPackage` call | `guard:126,129,134,372,395` |
| Settle sleeps | 10 s absence re-check, 8 s not-healthy settle | `guard:328,341` |
| Retry ladder | +2, +5, +15, +60 min, hourly to 24 h from first failure, then one attempt per 24 h forever | `guard:56-58,175` |
| Event 751 | passes `$(EventRecordID)`; exit quietly unless the event names this family; unreadable event fails open | `guard:112,319` |
| App Installer | `hoursBetweenUpdateChecks: 8`, `showPrompt: false`, `updateBlocksActivation: false` (adds `<AutomaticBackgroundTask/>`) | `config:187-194` |
| Minimum OS | Windows `10.0.19041.0` (tested `10.0.26100.0`); Mac `14.0` | `config:156-157`; `swift-package.json:39` |

### 4.3 Qualification

| Gate | Value | Source |
|---|---|---|
| Default stage order | `mac-oracle win-replay compare workload native smoke package` | `qualification/run.py:76` |
| Windows GUI jobs | the `win-replay` and `smoke` stages fail with "refused: Windows GUI jobs need --confirm-windows-gui" without the flag; `package` evaluates receipts and has no such gate. A skip or fail of a required stage exits 1 | `qualification/run.py:45,1019-1021,1170-1172`; `docs/qualification.md` "R8 hardening, F3" |
| W00 | requires an elevated token | `guest/sandbox-run.ps1:555-571` |
| W08 induction | cancel `AddPackageAsync` at staging + 360 then 330 ms, `max-attempts 5`, job timeout 1500 s | receipt "Procedure"; `sched-blocked/job.json` |
| Dell desktop | take `D:\Claude\desktop.lock` (20 s poll, 720 min max); Sandbox kept behind other windows | `with-desktop-lock.ps1:5-9`; `run-w08-recovery.ps1` header |
| Mac clean run | Tart clone only; refuses root, `adrdsouza`, uid 501 outside a VM, paths outside `$HOME` | `mac-clean-checklist.md` |

## 5. Failure modes

Windows users see nothing from SwiftRight code in any row: all text goes to `repair.log`, `last-result.json` or `install-result.json`. Install-time and repair-time are different modes; retry scheduling exists only in repair mode (`guard:408`).

| Failure | Mode | What happens | Text (log) | Retry |
|---|---|---|---|---|
| Update cancelled mid-registration | repair | Package `Modified, NeedsRemediation`; task fires within ~1 s | Windows event: `Windows failed to undo changes with error code 0x80073CF8 ...` | Feed repair; Sandbox 12.3 s |
| Feed unreachable at **install** | install | Logs and continues; guard installs with whatever source is already recorded, possibly none; result still `installed` (`guard:280,297`) | `feed not readable at install time (<uri>): ...` | none (R30) |
| Feed unreachable at repair | repair | Falls through to msix; if none, exit 1 | `feed unreachable, skipping -AppInstallerFile: ...` | ladder |
| Feed or msix of another identity | repair | Refused, nothing installed | `REFUSED feed <uri>: <reason>` (`guard:366`), e.g. `Name OrthicLabs.OtherApp differs from OrthicLabs.SliceApp` (receipt); for an msix `REFUSED msix <uri>: <reason>` (`:391`) | ladder |
| Corrupt msix | repair | Identity read fails, installer never runs | `REFUSED msix: corrupt or unreadable package: ...` (`:388`) | ladder |
| Installer ran and failed | repair | `Launched=true` (`:394`) | `-Path failed: <msg> | <id>` (`:395`) | ladder |
| No feed and no msix known | repair | exit 3 | `FAILED: no App Installer feed and no msix uri recorded; cannot repair. Reinstall from the original source or use Settings > Apps > Advanced options > Repair.` (`:344`) | none |
| Task creation denied (#47, Sandbox ACE) | install | App launches; install fails; 24 h marker | `[install] MISCONFIGURED (code 2): task registration failed: Access is denied.`; next launch `[app] install skipped: the previous installer attempt did not finish successfully less than 24 h ago (...)` | none; update stays NeedsRemediation |
| Installer cannot be spawned | app | no marker; failure record | `[app] installer launch failed: CreateProcessW failed, error N (no attempt marker written; the next launch retries)` | next launch |
| Cannot create/write the repair folder | app | `catch { return }` (`RepairGuard.swift:105`) | none | every launch |
| Unpackaged run | app | returns (`:85`) | none by design | n/a |
| Package absent twice, 10 s apart | repair | Guard deletes its folder and task | only `%TEMP%\<family>-repair-cleanup.log` (`guard:333`) | none (R29) |
| Cancelled update before the guard was ever installed | n/a | no repair | none | not covered (inferred, R16) |
| Mac `install-app` SIGKILL between renames | dev | path absent until `--recover` | RESULT-R7 table | `--recover` |

## 6. Compatibility

| Axis | Fact |
|---|---|
| OS | MSIX min `10.0.19041.0`; Sandbox `10.0.26100`; Dell Windows 11 Pro 26300 (relayed). Mac DMG arm64 only, `minimumSystemVersion 14.0`, bundle id `dev.orthic.sliceapp`, `build: "1"` (`swift-package.json:37-39`); the Mac build number never changes (R31). No Linux package. |
| RightKit versions | CI and installed tree 0.2.162; W08 proof on 0.2.156; guard bytes identical (verified). `PACKAGING.md` still says 0.2.138 and "prep only" (R19); `rightkit-pin.json` records 0.2.156 and `--check` does not compare version or commit (R9). |
| Update routes | Windows: App Installer (8 h check setting, background task). Mac: none (R21). |
| App Installer association | Guard learns the feed from `GetAppInstallerInfo()`, else `-Feed`, else the recorded `guard.json` feed (`guard:264-273`). A package added with `Add-AppxPackage -Path` has none; CI `qualify` installs that way (`finalize.mjs:203`). |
| Signature trust | **Tuple 13 W02 shows platform trust:** `signature_status_before: Valid`, `in_trusted_people: False`, `imported_public_cer: False` (`qualification/receipts/package-t13/win-t13-Offline/W02-signer-trust.json:15-20`), as did the earlier smoke (`w08-tier2-signed-20261014/RECEIPT.md`, "Package smoke"). Both were in an admin Sandbox. The 0.2.156 W08 runs imported the signer into `TrustedPeople` first (`guest/w08-recovery-guest.ps1:657-658`). |
| Tuple pin | A bare `run.py` defaults to `tuple-final.json` (`run.py:107`), tuple 11; the frozen tuple is 13. `qualification/tuple13-run.sh` defaults `TUPLE` to `tuple13-candidate.json` and passes `--tuple` (`:5,35`). |
| Mac clean-run tool | `mac-clean-checklist.md` hard-codes `@rightkit+release@0.2.145`; current 0.2.162. |

## 7. Logging and telemetry

| Event | Where | Fields |
|---|---|---|
| Guard decisions | `repair.log` (+ `.old` rotation at 256 KiB) | ISO time, `[mode]`, message |
| Guard results | `last-result.json`, `install-result.json` | section 2 field sets |
| Retry state | `retry.json` | section 2 |
| CI stage | `stage-summary.json` (`candidate.mjs:58`) | stage, producer, status, version, revision, run id, artifact hashes (finalize stages only) |
| Finalize | `finalize-evidence.json`, receipts, `installed-qualification.json` (`finalize.mjs:212-216`) | hashes; `launched: false` |
| Qualification | `events.jsonl`; package receipts | `sr0-a.package-receipt/v2` |
| Sandbox long run | `longrun/snapshots/*.json` | task state, retry.json, run gaps |

Silent paths: stale `last-result.json` after the three no-result exits (section 2); repair folder not writable (`RepairGuard.swift:105`); `appendLog`/`recordLaunch` swallow errors (`:112-130`); `Log` swallows errors (`guard:81`); opt-out env; task-probe doubt; guard self-removal noted only in `%TEMP%` (`guard:333`); no telemetry leaves the machine, so a user's failed repair is invisible to us.

## 8. Settings and defaults

| Setting | Value | Source |
|---|---|---|
| `distribution.provider` | `r2-rightapps` ("this placeholder is not a decision") | `config:80-81` |
| App Installer `uri`, `msixUri` | `https://TODO-R2-PUBLIC-HOST.invalid/...` | `config:182,185` |
| Capabilities | none; RightKit adds `runFullTrust` and restricted `unvirtualizedResources` | `config:154,172` |
| Signing contracts | mac `macos-developer-id-notarized-portable-v1` (`:105`); win `windows-msix-signed-v1` (`:128`) | config |
| QA gate | `source` and `installed` scenario sets listed (`:96-100`); the driver throws for `RIGHT_RELEASE_QA_STAGE=installed` (`qa/drive-windows.ps1:413-414`) | |
| Guard env | `SWIFTRIGHT_REPAIR_GUARD=0` | `RepairGuard.swift:84` |
| Sandbox | vGPU Disable, 4096 MB, Offline/Network | `clean-machine.wsb.tmpl` |
| Mac fixed dir | `SR_APP_DIR` default `$HOME/Applications/SwiftRight`; under `$HOME`, not `/Volumes/*` | `install-in-place.sh:14-15` |

## 9. Measured evidence (real logs)

Windows packaging evidence is from the Windows Sandbox on the Dell, as an administrator, release-signed bytes unless noted. No evidence exists from a physical-PC user session of a cancelled update.

| Claim | Measurement | Path |
|---|---|---|
| Guard repairs a cancelled update | Pair `fb0767c2...` (run 38551981243) to `dded378a...` (run 38552030862): r-a, cancel at 360 ms, `Modified, NeedsRemediation`, repaired to 0.1.1.0 Ok in 12.3 s from the cancel, data sha equal, guard sha `5abc0a4d...` | `qualification/clean-machine/windows/w08-tier2-signed-20261014-0.2.156/RECEIPT.md`, `r-a/` |
| Earlier pair | 12.6 s and 14.1 s from the cancel; `r360-a` 8/8 and kill-client 12/12 completed anyway (never reached NeedsRemediation) | `.../w08-tier2-signed-20261014/RECEIPT.md` |
| Controls | Each control PASS in the receipt table, with caveats: **mutex** ran with a harness warning that the package was already Ok at method start ("the run does not test the method", `...0.2.156/RECEIPT.md:45`), so it is evidence only of the log line plus one repair; **stale** was a same-version repair (0.1.0.0 over 0.1.0.0, `...0.2.156/RECEIPT.md:37`): PASS for what it tested; a true downgrade is untested (R24) |
| Timings after an outage | From the cancel to Ok, with the feed restored at: wrongid 146.7 s (restored 61.5 s, 85.2 s after restore), corrupt 149.4 s (restored 61.1 s, 88.3 s after), feed-down 153.5 s (restored 70.4 s, 83.1 s after) (`...0.2.156/RECEIPT.md:36`). The earlier phrase "145 to 153 s when the feed is back" was wrong | `...0.2.156/RECEIPT.md` |
| Retry ladder, real clock | 27 runs to 15 Oct 18:15 IST on schedule; one daily firing observed 16 Oct 17:12:23 and re-armed; no sleep, reboot or logoff, so catch-up is unexercised | `longrun/snapshots/20261015T005804Z.json`, `20261016T134639Z.json`; receipt "Long-run status" |
| Real-Dell no-window checks | parse 0 errors; task XML registered under the real user; relayed, no file in the repo | receipt "Real-Dell no-window checks" |
| Task Scheduler blocked (#47) | GPO "Prohibit New Task Creation" does not stop `Register-ScheduledTask`; a root-folder ACE does; guard `MISCONFIGURED (code 2)`; 3 PASS runs; `sched-blocked/receipts/log.txt`: "block effective=True app launched=True/True guard registered=False"; `result.json` also records `restore_error ... 0x80070005` (DACL restored by a SYSTEM service per the receipt) | `...0.2.156/sched-blocked*/` |
| Tuple 13 CI (in repo) | `qualification/tuple13-candidate.json:6` says only "signed, installed-qualification passed" for runs 39220477732 / 39220481624 | `tuple13-candidate.json` |
| Tuple 13 Windows package stage | Offline 14/14 (W00-W11, W13, W14), Network 3/3; W08 observations: 9 genuine interruptions all `old-registered-ok`, 2 kill-client `completed-anyway` | `qualification/receipts/package-t13/` |
| Mac package stage | Automated and window-server PASS; DMGs `14d5874d...` / `cc8bab86...` (tuple 12 packages, reused) | `qualification/receipts/package-t12/mac-t12-*` |
| Mac notarization | One DMG only: the old DMG `9698efc5...` (run 38535084834): `hdiutil verify` VALID, `spctl` Notarized Developer ID, stapler validate. The new DMG was explicitly not checked | `.../w08-tier2-signed-20261014/dmg-check.txt`, receipt "Mac DMG" |
| Mac refs, Accessibility | 320/320 on the host Mac 18 Oct; `sr0-status.md:26` says the re-signed recorder ran "so the existing AX grant applied without a prompt", and the capture doc says the recorder works "through external Accessibility (AX), not Screen Recording" | `docs/sr0-status.md:26`; `docs/sr0-tuple12-mac-capture.md:3` |
| R7 swap window | SIGKILL between renames leaves the app absent until `--recover` | `examples/SliceApp/RESULT-R7.md:52-62` |

### Unarchived observations (made 2026-10-29, not reproducible from the repo)

| Observation | How |
|---|---|
| `gh run view` on runs 39220477732 and 39220481624 listed every job success and `publish` skipped | `gh` query |
| Installed `F1MacRecord.app`: Developer ID (6KLGD3LLKF), id `com.orthiclabs.swiftright.f1macrecord`, signed 18 Oct 2026 20:42:05, identity-based designated requirement (not a cdhash); `F1MacRecord.previous.app` also present | local `codesign -dv`, `-dr -`, `ls` |
| `node_modules/@rightkit/release/msix-repair-guard.ps1` (0.2.162) has the same sha256 as the pinned guard | local `shasum` |

## 10. Defects found, gaps, proof journeys

### 10.1 Defects

| # | Defect | Evidence | Effect |
|---|---|---|---|
| R1 | Production App Installer `uri` and `msixUri` are `TODO-R2-PUBLIC-HOST.invalid`; finalize writes `SliceApp.appinstaller.placeholder-uris` | `config:182,185`; `finalize.mjs:100` | No real feed; the guard has no known-good production source (would exit 3, inferred from `guard:264-281,344`); #64 untestable |
| R2 | Guard depends on Task Scheduler with no fallback | `sched-blocked/receipts/log.txt` | Cancelled update stays NeedsRemediation; user sees nothing |
| R3 | Harness cannot test a non-admin user: W00 requires elevation; Sandbox account is an administrator | `guest/sandbox-run.ps1:3,555-571` | #47's non-admin claim never exercised; every PASS is an admin PASS |
| R4 | Package-stage W08 PASS is not guard proof; induction of NeedsRemediation is separate and timing-dependent | `package-t13/.../W08-interrupted-update.json`; `...20261014/RECEIPT.md` r360-a | "W08 15/15" reads as guard proof; it is not |
| R5 | CI `installed-qualification` installs with `Add-AppxPackage -Path`, checks the exe exists, removes, writes `launched: false`; no pre-state check, no version/publisher/arch assert, no guard check, no launch; runner may be overridden by `vars.SWIFTRIGHT_QUALIFICATION_RUNNER` | `finalize.mjs:195-215`; `release-candidate.yml:507` | The publication gate never launches or updates the app. On a non-ephemeral runner it could upgrade over and then remove a pre-existing install and still pass (inferred) |
| R6 | `-Path` installs have no App Installer association, so no feed | `finalize.mjs:203`; `guard:264-281` | No repair source on that route (inferred) |
| R7 | **CONFLICT with A8 (RULE 2) and the `.previous` clause of A10:** `install-in-place.sh` keeps `<name>.previous.app` and `rm -rf`s the older one; `F1MacRecord.previous.app` exists on disk; `PACKAGING.md`, `prepare-mac-recorder.sh:9-10` and the recorder doc repeat it | `install-in-place.sh:22-36`; `release-signing.md` "Dev installs"; `ls ~/Applications/SwiftRight` | Breaks Adrian's 2026-10-17 rule; docs disagree with the owner rule `install-in-place.sh:28` also permanently deletes (`rm -rf`) the older `.previous.app`, against memory `cleanup-build-copies` (recycle, no permanent delete). |
| R8 | Version `0.1.0`/`0.1.0.0` is hard-coded in: `right-release.config.mjs:17-18`; `swift-package.json:5,19`; `examples/SliceApp/package.json`; `Windows/SliceApp.manifest:6` (Win32 assembly version); `windows-candidate.ps1:15,135,152`; `mac-candidate.sh:14,44,68`; `finalize.mjs:57,131,195`. Two bump episodes: run 38538717695 (bump `576349418`, reverted `e782338a4`, older receipt `:8`, which lists the files it touched) and run 38552030862 (bump `2e7b578f1`; first revert `071638504` re-committed the bump because `git revert -q` failed; real revert `aba51adb5`, newer receipt `:21`) | files cited | Any second version needs a master commit or branch touching every site; a wrong revert nearly shipped the bump |
| R9 | `gen-repair-guard.mjs --check` is wired to no gate and compares only `pin.sha256`, not pin version/commit against the installed package (pin says 0.2.156, installed 0.2.162); the one embed-vs-pin Swift test is `#if canImport(CryptoKit)` (absent on Windows) and Swift tests do not run in CI (`gate.sh` runs none) | `gen-repair-guard.mjs:59-65`; `RepairGuardTests.swift:77-78`; receipt `:88` | A RightKit guard change can go unnoticed; today's equality is luck, not a check |
| R10 | W08 guard controls ran on pair 38551981243/38552030862; the frozen tuple 13 MSIX (39220477732/39220481624) never went through them. The RightKit version of the tuple 13 runs is unresolved: `tuple13-candidate.json:9` records `"release": "0.2.151"` (meaning not stated there), the current pin is 0.2.162, and no run-bound lockfile was read | `docs/sr0-status.md:5`; receipt; `tuple13-candidate.json:9` | Guard accepted on a package that is not the one frozen; guard bytes in the tuple 13 packages are not verified (inferred equal) |
| R11 | `-ExecutionPolicy Bypass` does not override a machine-policy execution policy; constrained language/AppLocker would block the script (inferred, Windows behavior, no evidence) | `RepairGuard.swift:152-153`; `guard:112` | Install may fail on managed PCs; marker then blocks retries 24 h |
| R12 | Silent paths: directory/script write failure returns without a line; all app log writes swallowed | `RepairGuard.swift:105,112-130` | No guard and no log on a locked or redirected profile |
| R13 | `docs/qualification.md` (last commit 2026-10-11) and `qualification/tuple-final.json` describe tuple 11 as final while tuple 13 is frozen | `git log -1`; `sr0-status.md:5` | A bare `run.py run` pins the wrong tuple (`run.py:107`; `tuple13-run.sh:35`) |
| R14 | #67 mixes gates. (a) Signing: RightKit's signing agent has no no-UI key-use control for `codesign` (recorder doc `:13`). (b) F1MacRecord's 18 Oct no-prompt runs used an existing **Accessibility** grant (`sr0-status.md:26`, "existing AX grant applied without a prompt"; `sr0-tuple12-mac-capture.md:3`; the earlier cite to recorder doc `:19` was wrong), which proves neither (a) nor a fresh grant. (c) **Screen Recording** belongs to SckRecorder (`PACKAGING.md:61`), and the issue's Done-when text names a Screen Recording prompt; the issue text is not archived in the repo | `gh issue view 67` (unarchived); cited files | Issue cannot close on one proof; SckRecorder and WorkloadMac have no recorded signing receipt (inferred) |
| R15 | `mac-clean-checklist.md` still names the R3 DMGs (`b976ac70`/`75f3cd75`), RightKit 0.2.145 and macOS 26.6.2 (`:3`). The tuple 13 DMGs `14d5874d...` / `cc8bab86...` (`tuple13-candidate.json:43-54`) already have clean-VM receipts bound to exactly those hashes (`package-t12/mac-t12-automated/M01-artifacts-bound.json:2-5`; M00-M10 and M11 receipts). Tuple 13 Mac receipts are tuple 12 runs, disclosed at `sr0-status.md:8` | `tuple13-candidate.json:65` | Stale checklist; no Mac proof gap on the pinned DMGs (the DMGs are byte-identical to tuple 12 per the tuple file) |
| R16 | Guard is installed only by a normal launch | `RepairGuard.swift:81-111` | An update cancelled before first launch is unprotected (inferred) |
| R17 | Event-751 filter proven only with this package's own record | receipt "Windows-only proofs" | Foreign-751 path unproven |
| R18 | Clock-skew daily test cannot be repeated while others use the worker; clock restored by host sync, not the script | receipt "Oracle review corrections" | Daily-mode evidence rests on guard files |
| R19 | Stale headers claiming status that no longer holds: `PACKAGING.md:3-4` ("prep only, nothing signed"); `right-release.config.mjs:4-6` ("PREP, not yet run", written against 0.2.138, pin is 0.2.162); `candidate.mjs:6-7` ("those jobs fail at their login/identity steps"); `windows-candidate.ps1:2` ("pinned tuple 12 renderer"), `:6` (signing "not provisioned yet"); `mac-candidate.sh:5-6`; `qualification/clean-machine/windows/guest/sandbox-run.ps1:1` ("Prep only; not yet run") | cited lines | Misleads on what is proven |
| R20 | No real SwiftRight product has a release contract | only one config exists (inferred) | First real release meets R1, R3, R21 together |
| R21 | No Mac updater and no Mac update proof beyond manual DMG replace (M06); Windows-only wording had been generalized | `config:103-125`; checklist M06 | Mac users get no update path and no repair path |
| R22 | The "signed MSIX differs only by signed PE" check covers `seal.payload` entries only; the manifest is excluded from the stage and regenerated by `buildMsix`; BlockMap, manifest and signature drift are not compared | `finalize.mjs:84-86,94,104-112` | A regenerated manifest could differ from the candidate's and pass |
| R23 | `docs/sr0-status.md` contradicts itself on W08 and SR0 state (`:11` accepted, `:48` "NOT PASS (W08)", `:34` "SR0 is OPEN" vs `:5` frozen) | cited lines | Readers cannot tell closed from open |
| R24 | No guard-side version floor: the identity check is Name and Publisher only (`guard:221-224`). The stale control reinstalled the registered 0.1.0.0 from a 0.1.0.0 feed, which is a same-version repair, so a true below-registered downgrade is untested; Windows' own downgrade refusal is documented separately (`PACKAGING.md:278`). The guard script and `guard.json` live in user-writable `%LOCALAPPDATA%` and the task runs the script with `Bypass` and no run-time hash check (`guard:112`) | `guard:221-224,112`; `...20261014/RECEIPT.md:24`; `...0.2.156/RECEIPT.md:37` | Risk is persistence and rollback by a same-user process with a publisher-signed older package, not privilege escalation (inferred) |
| R25 | Install mode has no mutex (the mutex is created after the install branch exits at `:298`); two launches can both pass `needsInstall` and race `Register-GuardTask` and the non-atomic `guard.json` write | `guard:292-298,322`; `RepairGuard.swift:96-108` | Torn `guard.json` or double registration (inferred) If the `guard.json` write (`:294`) throws after `Register-GuardTask` succeeded (`:292`), the install trap returns `error 4` (`:260`) while a live task points at a missing or partial `guard.json`; repair then exits 2 at `:309` with no retry. |
| R26 | Guard folder is `LOCALAPPDATA` and `SystemRoot` from the environment, and `repairGuardName ?? title`; a title change or collision orphans the old guard and task | `RepairGuard.swift:86,94`; `Bridge.swift:31,183` | Silent orphaning; the fixed `\SliceApp\repair` path only holds while the title does |
| R27 | Task needs an interactive logon (`InteractiveToken`); locked, disconnected, slept, logged-off PCs and `StartWhenAvailable` catch-up are unexercised | `guard:124,130`; receipt `:98` | No journey covers them |
| R28 | 24 h backoff ignores a future-dated marker (`age >= 0`) and the retry epochs share the wall-clock assumption | `RepairGuard.swift:45-46` | A clock set backwards disables the backoff or the ladder |
| R29 | Guard removes its folder and task when the package is absent twice 10 s apart; only `%TEMP%` records it | `guard:327-337` | A deployment glitch over 10 s permanently removes protection |
| R30 | Install succeeds and reports `installed` even when the feed was unreadable and no msix was recorded | `guard:276-281,297` | Manufactures a later exit 3 while reporting success |
| R31 | NOTE X3 (app-scoped) for the one-version part: Mac `build: "1"` and bundle id `dev.orthic.sliceapp` never change; upgrade checks key on the short version | `swift-package.json:37-38`; `mac-candidate.sh:67-68` | No monotonic build identity for Mac updates |
| R32 | Desktop lock is check-then-write with a 300 ms re-read; default label `T10/12/4` is shared; `finally` writes `free` unconditionally | `with-desktop-lock.ps1:7,18-21,32-33` | Two same-label waiters can both hold it; a stale holder can free a successor's lock A missing or unreadable lock file reads as an empty string, never `free` (`with-desktop-lock.ps1:17`), so the wrapper waits up to 720 min and throws with no "lock file absent" message (D4). |
| R33 | Admission compares the dispatch version only to `examples/SliceApp/package.json`, never to `config` or `swift-package.json`; `build`/`check` dispatch by host OS, not the declared platform | `candidate.mjs:38-39,59-64` | Version skew passes admission; wrong-platform dispatch not rejected |
| R34 | The managed `ci.yml` checks out the tuple 12 renderer dir `tuple12-renderer-recovery-v1/recovered-artifacts-r3` (`ci.yml:187-193`) and `gate.sh:7,20-25` hard-codes that path and the `7578cd5d` hash, while `.rightgit.json` sparse lists the tuple 13 renderer dir and the candidate stages tuple 13 (`windows-candidate.ps1:92`); the check text says "tuple 12 pin" (`:155`). Generator drift, not only a script line. `ci.yml` runs are green (latest 39873080426, queried 2026-10-29, unarchived) because they check the tuple 12 DLL | `ci.yml:187-193`; `gate.sh:7,20-25`; `.rightgit.json` | The gate proves nothing about the tuple 13 renderer that ships |
| R35 | Helper installer verifies with `codesign --verify --strict` without `--deep`; the bundle id is matched with `grep` as a regex (dots); `mv dest prev` then `mv incoming dest` leaves the fixed path absent on SIGKILL, the same window #64 flags for RightKit `install-app`; it also moves the source bundle | `install-in-place.sh:18,21,26-31` | Shallow verification and an unlisted swap window in our own code |
| R36 | Task `PT30M` with `AllowHardTerminate` bounds the whole repair, while the msix download alone allows 900 s and neither `Add-AppxPackage` call is bounded by the script; a kill mid-deployment yields no result, retry state or cleanup | `guard:129,134,239,372,395,412-414` | A hard kill can recreate the interrupted-deployment state the guard exists to repair (inferred) |
| R37 | Repair mode validates `guard.json` before the mutex and retry setup; a corrupt or edited `guard.json` (missing pfn, wrong task, folder not named `repair`, bad URI) exits 2 with no retry, and nothing re-runs the install without an app launch, impossible for a NeedsRemediation app. No section 5 row covered this family | `guard:308-317` | Guard permanently inert until the app can launch (inferred) |
| R38 | `Set-Retry` and `Clear-Retry` log, but swallow, a task re-registration failure, so `retry.json` can claim a schedule with no trigger, and a healthy run can finish with a stale trigger live | `guard:150-153,155-182` (registration at `:141`) | Silent false state (inferred from the swallowed catch at `:153`) |
| R39 | Unknown expected identity makes repair mode schedule endless retries; the repair trap schedules a retry only after `$script:Ctx` is set | `guard:351-356,302-306` | Retries that can never succeed; failures before context get no retry |
| R40 | App-side install runs on a detached utility queue with no completion hold; a short launch and quit may leave no script, marker, installer or log line | `RepairGuard.swift:87-111` | Guard install can be lost on short launches (inferred) |
| R41 | Script upgrade window: the new app overwrites the live script before re-registration, so an old task can fire the new script against the old `guard.json` | `RepairGuard.swift:102-105`; receipt `...0.2.156/RECEIPT.md:87` | Variant behaviour already noted by the receipt; unmodelled |
| R42 | Feed XML and MSIX downloads have time limits but no byte or disk caps; hard-killed runs leave temp MSIX files outside `finally` cleanup | `guard:227-229,239,412-414` | Disk fill and stranded temp files (inferred) |
| R43 | W12 uses a local feed from RightKit's generator and exercises an OnLaunch update check (`make-local-appinstaller.mjs:3`, `sandbox-run.ps1:991-993`); production declares 8 h checks and a background task (`config:187-192`) | cited lines | W12 PASS proves neither the production timing nor background mode (the generator's own defaults were not read) |
| R44 | Mac finalize binds the candidate app only by the executable hash (`finalize.mjs:145-146`); entitlements and DMG background come from the signing-runner checkout (`:154`, rebuild call), so bundle, plist or resource drift against the candidate is not examined (Mac analogue of R22) | `finalize.mjs:143-156` | Candidate and final Mac bundle can differ outside the executable unnoticed (inferred) |
| R45 | No minimum-OS proof: Windows runs are on 10.0.26100 against a 10.0.19041 minimum (`config:156`), Mac clean VM on macOS 26.6.2 against 14.0 (`checklist:3`, `swift-package.json:39`); the guard's `conhost.exe --headless` task action (`guard:112`) is unverified on 19041 (inferred) | cited lines | Floor claims unproven |
| R46 | Install keeps a previously recorded feed and msix whenever the package has no App Installer association, with no expiry or host-change rule; and the guard and task are current-user only (`Get-Family`/task per user), so a second user on a shared PC gets separate, unproven guard state and provisioned or all-user installs are outside the contract | `guard:263-273,198-199` | A placeholder or decommissioned host can persist; multi-user unsupported and unstated (inferred) |
| R47 | NOTE (X2/E19 is app-scoped, RULE 18; A9b superseded): candidate packages are built unsigned and signed afterwards (`windows-candidate.ps1:6`, `msix-unsigned.mjs:14`, `mac-candidate.sh:5-6`). For the first real app whether unsigned intermediates are allowed is open (Q2). Not a SwiftRight defect | cited lines; `GATE-CONTRACT.md:206` | none for SwiftRight |
| R48 | NOTE (X3 is for apps; SwiftRight is infrastructure and SliceApp an example, RULE 18): one source version drives both OS packages (`swift-package.json:5`, `config:17-18`, `candidate.mjs:38-39`) | cited lines | none for SwiftRight; the first real app must version per OS |
| R49 | NOTE (X4, app-scoped): no CI publication path exists and `publish` cannot run (`candidate.mjs:40-41`, `finalize.mjs:222`); see R20 | cited lines | none for SwiftRight |
| R50 | **CONFLICT with A36 (RULE 12):** the evidence trail relies on copies the rule forbids: build output in `$OUT` scratch (`prepare-mac-recorder.sh:19`), CI artifacts under `/Volumes/D/scratch/swiftright/sr0-artifacts/` (receipts), source tarballs copied to `D:\Claude\sliceapp-sr0p` (`PACKAGING.md:94-97`), Sandbox staging `.work/w08t2` (receipt). X5 (derived from the lead brief) says the same | cited files | New scratch copies are still made; what counts as a scratch copy is open (Q4) |
| R51 | CI runs the app ownership gate on a non-app repo: `pnpm exec right-release ownership --app . --advisory-when-pending` in `release-candidate.yml:99` and `ci.yml:269-271`, and `.rightgit.json` enrolls the repo (profile `rust-hybrid`). Adrian says SwiftRight is not an app (RULE 18). Because it runs advisory, the effect of a real violation is not verified here | `release-candidate.yml:99`; `ci.yml:269-271`; `.rightgit.json` | RightKit's app contract is applied to a non-app; the reviewer's reading of "a contract there" (inferred) |
| R52 | CLOSED, not applicable: M22 (RULE 14) does not apply to SwiftRight (RULE 18) and SliceApp is an example outside the ten-app list. It binds the first real app at that app's own contract (Pulse notch, SR2) | `decisions.md:2342,1999` | none |
| R53 | NOTE (A28 parity table is per app, RULE 18): none exists for packaging; applies to the first product built on SwiftRight. Issue #85 "Not started" | issue #85 | none for SwiftRight |
| R54 | The Mac candidate "unsigned" check rejects only `Authority=` or `TeamIdentifier=` (`mac-candidate.sh:71-74`), so an ad-hoc signature passes as unsigned; the candidate job sets `RIGHTKIT_DEV_SIGNING: "ci-adhoc"` (`release-candidate.yml:117`). The arm64 linker ad-hoc-signs executables by default (inferred; not read back) | cited lines | The candidate is probably ad-hoc signed while labelled unsigned |
| R55 | `installed-qualification` is Windows-only (`release-candidate.yml:503-507`) and `publish` needs only `macos-sign` success (`:594-595`): the signed, notarized DMG is never installed or launched in CI; Mac clean-VM receipts are tuple 12 runs (`sr0-status.md:8`) | cited lines | Mac has no CI installed gate (beside R5) |
| R56 | `distribution.provider: "r2-rightapps"` (`config:81`) is the private-product R2 route, but the repo is public and `release-signing.md:29` routes public products to GitHub Releases | cited lines | Provider disagrees with the owner rule; moot while SliceApp is an example (Q6) |

Defect rows: 56. Of these R47, R48, R49 and R53 are NOTES and R52 is CLOSED (not applicable), so the defect count is 51.

### 10.2 Gaps not fixed (this document fixes nothing)

- #47: physical PC and non-admin user (plan in the issue comment of 22 Oct); harness lists `C:\Program Files\WindowsApps`, unreadable by a standard user.
- #64: production host, TLS and swap window; needs R1 first.
- #67: held (R14).
- The real-world control that blocks task creation is unknown (GPO is UI only).

### 10.3 Proof journeys on installed builds

Nothing ships today (`publish` is unreachable, R49; SliceApp is an example). The bound bytes are the tuple 13 pair `5f77ccbb...` / `478b3beb...` now and the first product's bytes later. Each journey records the sha256 of the bytes it ran and writes a receipt. Order: J4 before J1a (J1a needs the real feed).

| # | Journey | Pass condition |
|---|---|---|
| J1a | Non-admin install via the `.appinstaller` route, then update to 0.1.1.0 through the real feed | `Get-AppxPackage` shows 0.1.1.0, status `Ok`; app launches and its window is visible; `rows.json` sha equal before and after; `guard.json` `feed` equals the real feed; the update trigger (launch or background task) recorded |
| J1b | Non-admin install by MSIX double-click or `-Path` (no association) | Version, `Ok`, launch, window, `rows.json` sha recorded; `guard.json` contents recorded; either a repair source exists or the route is declared unsupported by a product decision |
| J2 | Cancelled update on a physical PC as that user | Pre-state evidence is the guard's own `package NOT healthy: <state>` line (`guard:340`) plus the 0x80073CF8 event, not an observer's `Get-AppxPackage` race; then 0.1.1.0 `Ok`, app launches, window visible, `rows.json` sha equal; `repair.log` names the trigger. Completed-anyway runs (8/8, 12/12 seen) do not count |
| J3 | Same with task creation actually denied | `MISCONFIGURED` line; version, `Ok` and launch of the pre-update build verified; `rows.json` sha equal; a documented manual repair route exists in the product |
| J4 | Production feed on the real host (#64) | TLS chain valid; `.appinstaller` served; a new version installs by the App Installer launch or background trigger (named, not assumed from the 8 h setting); then version, `Ok`, launch, window, `rows.json` sha; cancel and repair from that feed |
| J5 | Update on the `-Path` route | Cancelled update repaired (version, `Ok`, launch, window, `rows.json` sha) or a recorded product decision that the route is unsupported; "none" is a failing result |
| J6 | Guard controls on the tuple 13 pair `5f77ccbb...` / `478b3beb...` | All controls PASS, and the mutex control's pre-method state must be `NeedsRemediation` (the 0.2.156 mutex run did not test the method, `RECEIPT.md:45`) |
| J7 | CI installed stage with a launch | Runner and session type named (a GUI-capable interactive session, since `windows-2025` hosted runners may not give one: inferred) and the packaged-activation route named; launch and window evidence from an external UIA or process check, not the `launched` field written by `finalize.mjs:215` |
| J8a | Mac signing without a keychain prompt, through RightKit's signing agent | Process-level evidence that no key-use dialog appeared (#67 part a) |
| J8b | Two separate proofs: (i) F1MacRecord Accessibility grant survives a re-signed rebuild with no prompt (AX); (ii) SckRecorder Screen Recording grant on a fresh identity, then a signed rebuild with no prompt (needs a one-time human grant or MDM PPPC) | Receipts naming the TCC service for each; one does not substitute for the other |
| J9 | (deleted: the tuple 13 DMGs `14d5874d...` / `cc8bab86...` already have clean-VM receipts, see R15) | n/a |
| J10 | Gate: `gen-repair-guard.mjs --check` in CI, extended to compare the pin's version and sha256 against the installed package; the RightKit commit is verified only against a RightKit checkout or registry provenance, named explicitly (the generator reads the installed version only, `gen-repair-guard.mjs:34`, and takes the commit as a `--commit` input) | gate fails on drift; the commit check is separate and named |
| J11 | `rustright owns` for each capability (signing, MSIX, updater, repair), run for the first real product, not for SwiftRight | owner named per row of section 2 |
| J12 | Guard on a locked, disconnected and slept PC (R27), with a clock set back (R28) | Version, `Ok`, launch, window, `rows.json` sha after the event, trigger source in `repair.log`; or a failing record. A recorded limit alone is not a pass |
| J13 | Mac update path for the first real product (R21) | a Mac updater exists and is proven, or manual DMG replace is declared that product's policy by Adrian (not decided for the SliceApp example) |

### 10.4 Decisions needing Adrian

Source: `/Volumes/D/scratch/swiftright-decisions-digest.md` open questions, kept here only where they touch this contract. Recommendations are the digest author's and are not Adrian's decisions. Q7, Q8, Q10, Q11, Q13 and Q14 do not touch this contract. Q1 and Q9 are closed or replaced by Adrian's 2026-10-29 decision (RULE 18).

**Q1. CLOSED: M22 does not apply to SwiftRight.** (R52, RULE 14, RULE 18)
- What it is: whether SwiftRight or SliceApp must ship a headless CLI.
- Why my recommendation: none needed; Adrian decided (`decisions.md:2342`): app-scoped rules bind apps built on SwiftRight, not SwiftRight. SliceApp is an example outside the ten-app list (`decisions.md:1999`). M22 binds the first real app (Pulse notch) at that app's own contract.
- Evidence for and against: for, RULE 18 and `right-release.config.mjs:80`. Against, none found; `decisions.md:2340` ("No app declares M22 not applicable") is about apps.

**Q2. For the first real app: does E19 cover unsigned CI candidates?** (R47, R54, RULE 13; not a SwiftRight rule, RULE 18)
- What it is: whether the unsigned (or ad-hoc, R54) candidate stage before signing is allowed.
- Why my recommendation: E19 covers every build that is installed or granted a permission; unsigned intermediates are exempt only if the sealed output carries the identity; also fix R54 so an ad-hoc candidate is not labelled unsigned.
- Evidence for and against: for, `GATE-CONTRACT.md:206` refuses "an unsigned or ad-hoc build" and `:34` says the same. Against, E19 is worded for permission persistence and runner builds hold no grants.

**Q3. For the first real app: per-OS versions?** (R48, RULE 15; not a SwiftRight rule, RULE 18)
- What it is: whether Mac and Windows packages of an app version and release separately.
- Why my recommendation: yes for apps, one version for infrastructure; SwiftRight is infrastructure (RULE 18).
- Evidence for and against: for, X3 (derived) and tuple 13 binding renderer, bridge and MSIX together (`sr0-freeze.md`). Against, SliceApp's single source version, which is an example.

**Q4. What exactly is a scratch copy, and how are they deleted on the Dell?** (touches R50, RULE 12, RULE 17)
- What it is: scope and method of the "delete all scratch copies" rule for build output, downloaded CI artifacts and Sandbox staging.
- Why my recommendation: a scratch copy is any copy of source, stage tree or build output outside the primary checkout and the gate snapshot; run logs under `/Volumes/D/scratch` stay; one Adrian-approved sweep (Recycle Bin on the Dell, `trash` on the Mac), then prevent new copies.
- Evidence for and against: for, A26 and A36 forbid extra stage trees and X5 says delete. Against, never delete over SSH (A17c, `sr0-findings.md:290`), no automatic deletes without approval (A26), and the harness still needs `.work` trees until the gate snapshot supplies them. Unknown whether the artifact download cache counts.

**Q5. May installed signed SwiftRight binaries and run roots live on the internal disk?** (touches RULE 1, RULE 3, `install-in-place.sh`)
- What it is: whether the fixed install path `$HOME/Applications/SwiftRight` (and `/Applications/SliceApp.app`) is an allowed exception to "internal drives out of bounds" (A26).
- Why my recommendation: one explicit exemption for fixed-path installed bundles and a capped run root, because running from `/Volumes/D` triggers TCC prompts (A5) and the path must be fixed (A7, A10).
- Evidence for and against: for, A5, A7, A10 and A37 all force internal installs and `install-in-place.sh:14-15` already requires `$HOME`. Against, A26 (2026-10-17) puts the Mac internal disk out of bounds and plans a D partition.

**Q6. What is the publication path under "CI by default"?** (touches R49, R20, RULE 16)
- What it is: where a real release would publish, and which artifact is a release.
- Why my recommendation: record that nothing is published today, and add a generated right-git publication job only when a real product release contract exists; local publication only on named-build words.
- Evidence for and against: for, `release-signing.md` says public products publish through a generated job after installed qualification. Against, `publish` is unreachable by construction (`finalize.mjs:222`), the feed host is a placeholder (R1), and it is undecided whether the runtime tuple or SliceApp is a release. Also `distribution.provider` is the private R2 route in a public repo (R56).

**Q9. CLOSED as asked; replaced by R51.** (RULE 10, RULE 18)
- What it is: A22 does not bind SwiftRight (not an app, `decisions.md:2342`). The real open point is why CI runs the app ownership gate on this repo.
- Why my recommendation: decide whether to un-enroll SwiftRight from `right-release ownership --app .` (`release-candidate.yml:99`, `ci.yml:269-271`) or keep it advisory.
- Evidence for and against: for un-enrolling, RULE 18. Against, the check is advisory and the managed workflows are generated from `.rightgit.json`, so removal is a right-git change.

**Q12. Host changes the proofs need.** (touches #47, #67, J1 to J3, J8)
- What it is: a second Dell user logon (#47), a Mac test user (A4), and a one-time Screen Recording or Accessibility grant (#67).
- Why my recommendation: one time-boxed go for the Dell (about 1 hour for #47) and no agent-created OS accounts.
- Evidence for and against: for, #47 and #64 stay open without it. Against, each is a system change or takes the console from his session; A4 and A5 restrict it.

**Q15. For the first real app: parity table.** (R53, RULE 11; not a SwiftRight rule, RULE 18)
- What it is: #85's per-app Mac vs Windows parity table.
- Why my recommendation: build it for the first product, generated from `proven-controls.json` and factory pair results; none for SwiftRight.
- Evidence for and against: for, #85 says "where and why my apps differ". Against, SwiftRight is not an app and a second table can drift.

### 10.5 Worst three

R1 (placeholder production feed, guard has no production source), R3 (harness requires admin, #47's non-admin claim untestable), R5 (the publication gate installs and removes but never launches or updates).
