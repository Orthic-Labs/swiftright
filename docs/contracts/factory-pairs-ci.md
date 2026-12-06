# Factory pairs CI: advisory reference (not a governing contract): Mac vs Windows pixel pairs, the renderer pin, staging and adding a control

Status: advisory reference, not a governing contract (see section 1, row "SwiftRight is not an app"). Draft after two adversarial reviews, 2026-10-29. No `legion run open` contract chain is to be opened against this document. Repo: Orthic-Labs/swiftright (public, default branch `master`, no branch protection: `gh api .../branches/master/protection` returns 404). HEAD at writing: 2a338b037 (2026-10-23 05:08 IST).
Scope: `factory/` pair cases (`factory/pipeline/**`, including `sr1-controls/`), each case's `pair.json`, `.github/workflows/factory-pairs.yml`, `factory/pipeline/ci-lists/*.txt` and `ci-case-lists.json`, `factory/tools/ci_pair.py`, `pair.py`, `ci_fetch.py`, `stage-product.py`, the tolerances (`edgeAATolerance`, `hazeTolerance`), `consolidation/results.jsonl`, the Mac vs Windows comparison, the renderer pin (`ci_pair.RENDERERS`, `factory/renderers/`), `swiftright-ci` (`ci.yml`), `render-windows.yml`, and how a new control is added end to end.
Source of each fact: `file:line` in the working tree at the time of writing, a named log or measurement path, or a `gh` run id (data window: 241 factory-pairs runs, 2026-10-15 23:38Z to 2026-10-22 13:45Z; the newest run of any workflow is 2026-10-22 23:38Z). Statements marked "(inferred)" come from reading code, not from an observed event. `decisions.md` in this document always means `/Volumes/D/claude/decisions.md` (the workspace root; it is not in the repo). GitHub figures (run counts, job timings, artifact expiry, commit counts) are not stored in the tree; they were produced with `gh run list --repo Orthic-Labs/swiftright --workflow factory-pairs --limit 1000 --json conclusion,createdAt`, `gh api repos/Orthic-Labs/swiftright/actions/runs/<id>/jobs|artifacts` and `git rev-list --count 00911a6d2..HEAD`, and were re-run on 2026-10-29 for the review (241 runs: 149 failure, 89 success, 3 cancelled; 342 commits; commits 897bf339e 2026-10-22, de933c6f8 2026-10-16, b0f7a36bf 2026-10-18 confirmed with `git log`). Treat them as dated queries, not as file facts.
Not read by this contract: the Windows renderer's Rust source, the SwiftUI runtime source, the body of every gate comparator (`pair_*_report.py`), the Dell local path beyond what `pair.py` shows.

## 1. Purpose and the owner's decisions

The factory proves that a SwiftUI view built by SwiftRight on Windows looks and behaves like the same view on macOS. A "case" is one view plus a script of inputs. Each case runs on a Mac (the reference) and on Windows (the product), both at one fixed density per case (default scale 2.5, 800 x 600 px for a 320 x 240 pt window; five cases set `captureScale` 1.0, 1.25 or 1.5: `button-focus-v1`, `button-focus-default-v1`, `button-focus-initial-v1` at 1.0, `sr1-gaps/swiftui.layout/scale-125-v1`, `scale-150-v1`), and the two captures are compared by gates declared in the case's `pair.json`. The CI lane (`factory-pairs.yml`) exists because the repo is public and its long runs belong in Actions.

Decisions that govern it (quoted):

| Source | Decision | Approved by |
| --- | --- | --- |
| `docs/sr1-decisions.md:8` | Item 2: "Exact glyph pixels for `Font.body` therefore cannot match. Text cases are judged on semantics instead ... A tolerance is never applied silently: each comparison report names the text regions it excludes from the pixel gate." | Session swiftright-87 under Adrian's 2026-10-13 grant ("carry on", "you have permission to do whatever it takes to move the project forward", `sr1-decisions.md:3-5`); not a recorded Adrian choice of this rule. |
| `docs/sr1-decisions.md:11` | Item 5: "A pixel within 1 px of a shape edge (an edge band derived from the Mac image) may differ by at most 32/255 per channel." | Same session and grant as the row above. |
| `docs/sr1-decisions.md:43` (C12; line 42 is C11) | Every Mac host pins window backing scale and `displayScale` to the capture scale, reports them (`MAC_ENV`), and `pair.py` fails a run whose Mac reported another scale. | Same session and grant (15 October entry). |
| `docs/sr1-decisions.md:66` (D9) | "A faint halo may differ by up to 3 levels (`hazeTolerance`) ... a case-level, named tolerance, never applied silently." Approved for the four dark switch cases. | Same session and grant. |
| `docs/sr1-decisions.md:339-348` (H17; the "only passes the value" bullet is line 348) and `/Volumes/D/claude/decisions.md:204-207` | The explicit render scale (ABI 0.10) is a product feature, with the factory passing 2.5 (`decisions.md:205`). Why: windows-2025 runners "use a Hyper-V display (1024x768, max per-monitor scale 125%)", so the 240 dpi the gates were fitted at is unreachable. | Legion (session swiftright-a8) on Sage's recommendation, "under Adrian's standing SR0/SR1 authority" (`decisions.md:206`). |
| `decisions.md:199-202` (A6; **CONFLICT with A24/A29** for the clause "long sweeps (N=20 batches, regressions) ... run in GitHub Actions"; see Q8) | "Local Mac/Dell work for iteration (unit tests, single-case reruns) is allowed; long sweeps (N=20 batches, regressions), signing and publication run in GitHub Actions." Approved by Adrian, 2026-10-16: "ok, then lets do local builds for now, as long as they're iterative and quick." | Adrian, 2026-10-16 (his words quoted in the row). |
| `decisions.md:1730-1760` (F-path) | Tolerances "reset from measurement" after a CI run contradicted the spike; "Reopen if any CI case exceeds these or a control passes." | SwiftRight lead (`decisions.md:1733`; the 2026-10-20 supersession `:1757` "Approved by: SwiftRight lead ... reviewed by Oracle"). Not Adrian. Astra was unavailable for the first call. |
| Commit de933c6f8 (2026-10-16) | "CI artifacts expire after 14 days ... ci_pair.py renderer: use the committed DLL first". This is the rule behind `factory/renderers/`. | An agent commit (2026-10-16, Co-Authored-By Claude); no recorded Adrian approval. |
| `AGENTS.md` (workspace) | "Build only through `rightkit-gate` ... public repos also qualify on CI in parallel (rustright#96)." | Adrian (workspace rule file). |
| Issue Orthic-Labs/swiftright#83 (Adrian, pinned, 2026-10-22; **CONFLICT with A25**: its pre-push hook is retired by the 2026-10-28 "no gate on push" decision; see Q7) | Every deterministic check runs locally on both machines before any push; "GitHub CI is the fallback only for what a host cannot run". Status in the issue: "This repository: not adopted yet." No `.githooks/` exists here. | Adrian ("pinned standing requirement from Adrian", paraphrase in the issue; no verbatim words). |
| `factory/README.md:3,54` (**CONFLICT with A13**: "work paused by Adrian" is false) | "work paused by Adrian" and "Private repository: use local tools; no billed GitHub Actions". Both are stale (see D17). | Not a decision; stale prose (D17). |
| `/Volumes/D/claude/decisions.md:2342-2346` (2026-10-29) | "SwiftRight is not an app, so app-scoped RightKit rules (M22 headless CLI, per-app parity table, E19 per-product signing, A22 ownership as an app) do not bind SwiftRight itself; they bind apps built on it. A contract for SwiftRight is welcome as an advisory reference." Adrian's words as recorded there: "Swiftright isn't an app and should never have been work through a contract there; though a contract there might be helpful". Caveat in the entry: relayed by the RightKit lead via Pulse chat 78dfb05c, "not independently read from the transcript". | Adrian (relayed). |
| `/Volumes/D/claude/decisions.md:205` (H17, 2026-10-16) | "The factory harness only passes 2.5." (the exact sentence; `sr1-decisions.md:348` reads "The harness only passes the value.") | Legion on Sage, as the H17 row. |

What this contract fixes: the lane's verdict rules, what a "pass" is allowed to mean, where evidence lives, who may change a tolerance, how the renderer pin is held, and the steps for a new control.

## 2. Components and boundaries

```
workflow_dispatch (inputs) ──> plan (ubuntu) ──matrix of cases──┬─> mac job per case     (xcode-27)   ──> artifact mac-N
                                                                └─> windows job per case (windows-2025) ──> artifact windows-N
                                              all done (always) ──> compare (ubuntu) ──> artifact compare-results (runs/ tree + results.jsonl)
local:  python3 factory/tools/ci_fetch.py <run-id>  ──> factory/pipeline/**/runs/<ts>/ + consolidation/results.jsonl
```

| Component | File | What it does | Interface |
| --- | --- | --- | --- |
| Workflow | `.github/workflows/factory-pairs.yml` | Hand-written, not right-git managed (`.rightgit.json` lists only lanes `ci` and `release-candidate`). `on: workflow_dispatch` only (line 12). `permissions: contents: read, actions: read` (the Windows job fetches the renderer artifact). Concurrency group `factory-pairs-${{ github.run_id }}` (unique per run, so dispatches never queue). | Inputs: section 8. |
| plan | `ci_pair.py plan` (124-150) | Reads `CASES` and/or `CASES_FILE`, de-duplicates, checks each is a case dir, `RUNS` 1..60. Emits matrix `{"include":[{idx,case,slug}]}`, `count`, `ts` (UTC `%Y%m%d-%H%M%S`) to `GITHUB_OUTPUT`. Before it, two guards run: `pass_capture_lease.py --check` and `pass_render_scale.py --check` (workflow lines 80-84). `plan` validates little else: it does not require `pair.json`, does not require the path to sit under `factory/pipeline`, does not validate `max_parallel`, and de-duplicates by string only (`./factory/x` and `factory/x` are two entries that write the same `runs/<ts>` dir; `ci_pair.py:130-134`). | Case = repo-relative dir with `mac-source/` and `package/`. |
| mac job | `mac-accessibility.sh`, `ci_pair.py mac` -> `pair.mac()` (pair.py:120-207) | Requires `swiftc --version` to contain the substring `Swift version 6.4 (swiftlang-6.4.0` (a shell `case` glob `*"..."*`, `factory-pairs.yml:120`, matched anywhere in the first line, so any 6.4.0.x build passes). Logs the four accessibility settings and sets any that are on to off; fails closed if still on; sets the scroller style the case asks for (`macScrollerStyle`). Applies `<case>/mac-defaults.json` with `defaults write -g` only when `GITHUB_ACTIONS=true` (ci_pair.py:200-216). Builds the case's `mac-source` with `swiftc` (or `swift build` when `mac-source/Package.swift` exists) and runs the host N times; a host with `macLaunch: "open"` is wrapped in an ad-hoc-signed `PairHost.app` (**CONFLICT with X2/E19**, which refuses an ad-hoc build; runner-only and holds no grant, see Q2) and started with `open -n -W` (pair.py:167-196). | Host CLI: `--plain --scale 2.5 --png FILE [--ax FILE] <macArgs>`, or `--observe --scale S --scratch-root DIR`, or `--clock t0,t1,.. --out DIR --prefix run-NN`. |
| windows job | `ci_pair.py stage`, `renderer`, `windows` (153-335) | Installs Swift 6.4.0 from swift.org (sha256 pinned `76169A85...2C03`), stages the product tree, fetches the pinned renderer, builds the case's `package/` with `swift build -c release` (single job), then runs a guest script from `factory/tools/sandbox/guest/` (`job-capture.ps1`, `job-clock.ps1` or `job-interact.ps1`, chosen by `pair.json`: `clock` -> clock, `steps` -> interact, else capture) in the runner's interactive session. | `job.json {id, kind, timeoutSec = runs*120+300, args}`; host launched with `--factory-capture-lease-seconds=120`, env `SWIFTRIGHT_RENDER_DLL`. |
| compare | `ci_pair.py compare` -> `pair.compare`, `semantic_gate`, `recorded_scale_guard` | Merges the Mac `build.json` with the Windows `build-windows.json`, runs the gates, appends one JSON record per case to `results.jsonl`, exits 1 on any fail. | Section 3 and section 5. |
| fetch | `factory/tools/ci_fetch.py` | Manual. `gh run download` into a new scratch dir (**CONFLICT with A36 and X5**: artifact copies left in `swiftright-ci-fetch` scratch dirs are never cleaned by the tool), copies any path under `factory/` (not only `factory/pipeline` as its docstring line 7 promises: `safe_rel`, lines 27-31, accepts any `factory/**`, so an artifact can create any new file under `factory/`); anything else is silently skipped. Refuses to overwrite a different local file. `results.jsonl` bypasses `safe_rel` (lines 94-97) and is appended pipeline-relative, de-duplicated on `(case, n, ts)` (line ~132), so a re-fetched corrected row is silently dropped. Default `--scratch` is `/Volumes/D/claude/swiftright-ci-fetch` (line 110): the documented command fails off the author's Mac unless `--scratch` is given. | `python3 factory/tools/ci_fetch.py <run-id>`. |
| staging (**CONFLICT with X5 and A36**: each stage is a source copy and nothing retires old ones; the Dell stage root `D:\Claude\swiftright\.factory-work\product-stage` accumulates) | `factory/tools/stage-product.py` | Two forms. CI: `ci_pair.py stage` re-uses `files_from_git` and re-implements the hash (ci_pair.py:153-172) and writes `<work>/product-stage/<commit9>-<tree8>/` plus `STAGE.json`. Local Dell: `stage-product.py` zips and `scp`s to `D:\Claude\swiftright\.factory-work\product-stage\` over `ssh win` (stage-product.py:16-17, 62-77). | Staged paths `PATHS` (stage-product.py:15-16): `packages/SwiftRightBridge`, `packages/SwiftRightHost`, `packages/SwiftRightCombine`, `probes/sr0-s/fresh-runtime`, two test-data dirs of `blocks-w0-i1`. |
| renderer pin | `ci_pair.py RENDERERS` (54-90, 12 entries), `factory/renderers/<label>/` | Label -> `{runId, artifact, sha256}`. `renderer` checks the committed DLL first and verifies its sha256, and the `SHA256` sidecar only `if side.is_file()` (`ci_pair.py:184`; a missing sidecar passes); otherwise `gh run download <runId> --name <artifact>`. `cmd_windows` verifies the sha256 again only `if want and sha != want` (`ci_pair.py:279-281`), so an unknown label gets no second check (it already died at `RENDERERS[a.label]`, line 176). | Section 6. |
| render build | `.github/workflows/render-windows.yml` | On push to `master` touching `render/**` (or dispatch): `cargo test --release --locked` and `cargo build --release --locked` for `x86_64-pc-windows-msvc`, uploads artifact `swiftright-render-<sha>` (DLL, `.sha256`, logs, `build-info.txt`), `retention-days: 14`. | Artifact is the only source of a new pin. |
| swiftright-ci | `ci.yml` (right-git template `rust-hybrid` 1.8.0, "Managed by right-git") + `scripts/gate.sh` | One Windows leg; `gate.sh` checks the sparse checkout is complete and that the tuple 12 renderer DLL's sha256 starts with `7578cd5d` (gate.sh:21-25). It runs no factory code. | Section 10, D10. |
| swift-host-tests | `.github/workflows/swift-host-tests.yml` | `swift test` for SwiftRightHost and fresh-runtime on Mac and Windows plus `python3 -m unittest discover -s factory/tools -p 'test_*.py'` (line 116). Path-triggered on `master`. | Adjacent; not part of the pair lane. |
| proven-controls | `.github/workflows/proven-controls.yml` | `generate.py --check` byte-compares `docs/proven-controls.json` with its sources (including `results.jsonl`). | Section 10, D11. |

RightKit owner: none (A22 does not bind SwiftRight itself, `decisions.md:2342-2346`; whether the sharding, stage and artifact-fetch tooling should still have a RightKit owner is an open placement question, Q9; the earlier "CONFLICT with A22" tag is withdrawn). `factory-pairs.yml` and `render-windows.yml` are hand-written (`factory-pairs.yml:2`, `render-windows.yml:1-6`); only `ci.yml` is right-git managed. No `rustright owns` query was run for this contract (the tool was blocked for this agent); treat "no RightKit owner" as the file headers' claim, not a verified ownership answer.

External parties: GitHub-hosted runners (`ubuntu-24.04`, `windows-2025` image `win25-vs2026`, label `xcode-27`), `download.swift.org`, Chocolatey (only when `screen_record = gdigrab`, unpinned), `gh` CLI with the job token.

### Wire formats

| Format | Where | Fields |
| --- | --- | --- |
| `pair.json` | `<case>/pair.json` | Section 8 table. Parsed by `pair.py` loaders and by `mac-accessibility.sh` (`macScrollerStyle`). |
| `STAGE.json` | stage dir | `name, commit, ref, mode ("git-archive"), dirty (false), treeSha256, files, paths, stagedUtc`. |
| `build.json` (Mac) | `runs/<ts>/build.json` | `mac{osVersion, osBuild, swiftc, clockHost, scaleGuard{captureScale,status,runs,reported,distinct,screens,mismatches,unreportedRuns}}`; after compare also `stage`, `renderer`, `windows{runner,capture,captureKind}`. |
| `build-windows.json` | `runs/<ts>/` | `stage, renderer{path,label,sha256}, case, captureKind, flickerProbe, runner{os,image,video,exeSha256,rendererSha256}, capture{ok,runs,done,bad,guestOk,guestError}, prebuild`. |
| `report.json` | `runs/<ts>/` | `edgeAAToleranceLevels, pairs, frames, exact, exactWithExclusions, edgeAA, fail, maxdiff, diffbbox, rows[], build, gate, excludedRegions`; each row has `verdict` and a `gate` object (`totalDiff, inBandDiff, outOfBandDiff, maxInBand, maxOutOfBand, bandPixels`, plus `overPixels, overFraction, meanAbs` with stats). |
| `results.jsonl` row | `ci_pair.py compare` (record built at 353-354, written at 385) | `stage, block, case, n, exit, out, secs, macRerun, recompared, tail[], done, ts, runnerRunId`, plus `scaleGuard`, and for negative controls `expectFail, gatePassed, controlRows`. `ci_fetch` rewrites `case` to pipeline-relative and `out` to the local path. |
| Capture file names | both sides | Mac `mac/run-NN[-fKK|-<label>].png`; Windows `windows/native-NN[-fKK|-<label>].png`; plus `uia-NN*.json`, `steps-NN.json`, `settle-NN-*.txt`, `done.json`. |

## 3. State and authority

| State | Lives in | Who may change it |
| --- | --- | --- |
| Case sources, `pair.json`, tolerances | `factory/pipeline/**` in git | Anyone with push rights; no CODEOWNERS file, no required review, master unprotected. A tolerance edit lands in the same commit or the next one after the code it excuses (example: 897bf339e "canvas-v1 tolerance from its measured pair (max 138, curves only)"). |
| Case lists | `factory/pipeline/ci-lists/*.txt` (42 files), `ci-case-lists.json` (regressionN3 40 cases, expectFailN3, confirmN20) | Same. Renderer for a list is named only in the list's comment line (for example `abi012-paths.txt:1`). |
| Renderer pins | `ci_pair.py RENDERERS` (12 labels), `factory/renderers/` (6 committed DLLs, 11.7 MB each) | Same. A new pin is a dict entry; there is no check that the DLL was built from a commit on `master`. |
| Stage identity | `STAGE.json` hash of `PATHS` only | Computed; changing a case, a gate or `pair.py` does not change the stage name. |
| Mac environment | The runner; `mac-accessibility.sh` sets reduce-motion etc. and the scroller style on the runner | The workflow. The macOS version is recorded, not required. |
| Run evidence | GitHub artifacts `mac-N`, `windows-N`, `compare-results` (30 days); the local `runs/` tree (gitignored: `.gitignore` "factory/pipeline/**/runs/", rows need `git add -f`) | `ci_fetch.py` copies; a human decides what to `git add -f`. |
| Verdict ledger | `factory/pipeline/consolidation/results.jsonl` (1,472 rows, 290 cases at writing) and `docs/proven-controls.json` (generated) | `ci_fetch.py` appends; `generate.py` derives; `docs/sr1-status.md` is hand-written and is a generator input. |
| Verdict | Exit code of `ci_pair.py compare` per case; the `compare` step fails the job when any case fails | The gates in `pair.py`. |

Authority rule today (from the code, not from a decision): the author of a case sets its own tolerance after seeing its first measured pair. Section 5 of the SR1 decisions asks for "measured and named"; nothing checks "measured" and only the edge tolerance checks "named" (D4).

## 4. Lifecycle, timers, limits and env gates

Per dispatch, per case (one matrix row; Mac and Windows jobs run in parallel after `plan`):

| Step | Value | Default / source |
| --- | --- | --- |
| plan job timeout | 10 min | `factory-pairs.yml:65` |
| mac and windows job timeout | 240 min each | lines 100, 156 |
| compare job timeout | 60 min | line 317 |
| Parallel case jobs per platform | `max_parallel`, default 6 | input; `decisions.md:2068` (a RightKit `ci.yml` capacity rule, applied here by analogy; not a SwiftRight decision) records "the free plan has five macOS runners" and "one full native matrix at a time" |
| Runs per case | `runs`, default 3, allowed 1..60 | input; `ci_pair.py:139` |
| Artifact retention | 30 days (pairs), 14 days (renderer) | workflow lines 145, 310, 368; `render-windows.yml` last step |
| Swift toolchain | Mac must read `Apple Swift version 6.4 (swiftlang-6.4.0`; Windows installer 6.4.0, sha256 pinned | workflow Mac and Windows install steps |
| Stage retry | 3 attempts, 10 s apart | workflow "Stage the product tree" |
| Windows build | `swift build ... --jobs 1 -Xswiftc -j1 -c release`, no timeout | `ci_pair.py:290-293` |
| Mac host run | 120 s per run (plus 20 s per clock step); package build 3600 s; `open -W` 180 s; `swiftc` single-file build no timeout | `pair.py:147,163,191,150` |
| Guest job timeout | `runs*120+300` s, also the Python `subprocess.run` timeout | `ci_pair.py:311-314` |
| Host lease | 120 s (`--factory-capture-lease-seconds`); hosts without the flag keep 10 s | `job-interact.ps1:689-690`; `pass_capture_lease.py --check` reports "already parsing 333, not applied 0" among its `targets()` (templates plus `FactoryProbe/main.swift` under `blocks-*`); a file with neither the fixed compare nor `leaseNS` is skipped uncounted (script line ~81), and hosts outside `blocks-*` are not scanned |
| Window appears | 30 s | `job-interact.ps1:702-703` |
| Settled capture | poll `PrintWindow` every 200 ms until 3 identical digests in a row, 20 s limit; the last settled bitmap is saved | `job-interact.ps1:321-352`, same rule in `pair/capture.ps1` |
| Cursor | parked at the primary screen's bottom-right before each run | `job-interact.ps1:700` |
| Render scale | host passes `renderScale: 2.5` (or the case's `captureScale` through `@@CAPTURE_SCALE@@`); the host throws `HostRenderScaleMismatch` when the renderer reports another scale | `pass_render_scale.py:34-39`; allowed scales `(1.0, 1.25, 1.5, 2.0, 2.5)` (`pair.py:19`) |
| Compare frame size | exactly `round(320*S) x round(240*S)` | `pair.py:435` |
| Edge band | 3x3 non-uniform in the Mac image, dilated by 1 | `pair.py:305-312` |
| Edge limit | `EDGE_AA` 32 levels by default (case may set `edgeAATolerance.levels`) | `pair.py:315,409` |
| Over level for statistics | 32 | `EDGE_OVER`, `pair.py:317` |
| Haze | `hazeTolerance`, default 0 | `pair.py:316,407` |
| Env gates | `GITHUB_ACTIONS=true` gates `mac-defaults.json` and the accessibility writes; `SWIFTRIGHT_SCREEN_RECORD` (gdigrab or wgc); `SWIFTRIGHT_WGC_RECORDER`; `SWIFTRIGHT_CACHE_ROOT`, `SWIFTRIGHT_CACHE_MOVED` (runner temp); `GH_TOKEN` (renderer download); `GITHUB_REPOSITORY` (slug) | workflow env blocks; `ci_pair.py:22,200-216` |

Observed timings (jobs of run 39789717309, 2026-10-22, one case, N=3): plan 51 s, mac 3 m 23 s, windows 9 m 28 s, compare 2 m 40 s, wall 13 m. The 128-case closure runs took 132 min (39008777713) and 131 min (39082277588) with 258 jobs (1 plan + 128 mac + 128 windows + 1 compare). Median run 9.7 min over the last 241.

Flow rules (as coded):

1. A missing side or a missing capture is a failed row, never a pass (`ci_pair.py:355-356`, `pair.py:432-433`).
2. Compare runs after both capture jobs whatever their result (`if: always() && plan.result == 'success'`); the artifact download steps are `continue-on-error: true`.
3. The scale guard is part of the verdict (`ok = ok and guard`; `ci_pair.py:365-366`).
4. A negative control (`expectFail`) passes only when every run is a valid capture whose verdict is `fail` and the scale guard passes (`ci_pair.py:369-378`). Three cases use it, all in `f-path`.
5. Re-running a result: `pair.py --recompare <run-dir>` re-judges stored captures with the current `pair.json` (used to fit a tolerance without a new capture).

## 5. Failure modes, what the operator sees, retries

| Failure | Exact text or signal | Retry / fallback |
| --- | --- | --- |
| No case given | `no cases: set the cases input or cases_file` (plan exits 1) | none |
| Case path wrong | `not a pair case (needs mac-source/ and package/): <case>` | none |
| List file not in the checkout | `FileNotFoundError: [Errno 2] No such file or directory: '.../factory/pipeline/ci-lists/issue84-windows-compile.txt'` (run 39753507956: the list was committed after the dispatch commit) | none; a Python traceback, no friendly message |
| `runs` out of range | `runs must be 1..60` (non-numeric: `ValueError` traceback) | none |
| Mac toolchain differs | `::error::Mac toolchain is not Swift 6.4.0 (local: Apple Swift version 6.4 (swiftlang-6.4.0.34.1)): <found>` | none |
| Mac accessibility setting stuck on | script exits 1 ("capture refused") | none |
| Mac scale mismatch | `mac side <case>: scale guard FAIL` and `scale guard FAIL run N: {...}` | none |
| Mac host unpinned (no `MAC_ENV`) | status `UNREPORTED`, run passes (strict mode never used in CI) | D6 |
| Swift installer hash differs | `Swift installer sha256 <actual> does not match the pin <pin>` | none |
| Installer fails | `Swift installer exit code N` (log tail printed); `swift.exe not found after the installer ran` | none; no retry |
| Installer or download hangs | no text; step has no timeout (D12) | job cap 240 min |
| Stage dies natively | `stage attempt N failed` | 3 attempts |
| Renderer label unknown | `KeyError: '<label>'` traceback in the Windows job (ci_pair.py:176) | none |
| Renderer hash differs | `committed renderer sha256 mismatch: <path>: <got> != <want>` / `committed SHA256 sidecar does not match the pin: <path>` / `renderer sha256 mismatch: <got> != <want>` / `expected one swiftright_render.dll in the artifact, found N` | none |
| Renderer artifact expired | `gh run download` error, job fails | none |
| Case does not compile on Windows | `windows build failed (N); see <out>/windows-swift-build.log` (log only in the artifact) | none; example runs 39787306348, 39788511837 |
| Guest scripts missing | `guest scripts for a <kind> job do not exist in the checkout: [...]` (the cause of 12 historic captures, `C:\sbq\guest\capture.ps1 ... does not exist`) | none |
| Window never shows | `window deadline`; `first present not observed within 20 s`; `GetClientRect failed: host window gone ...` (the text names the lease) | none inside a run; the whole run fails |
| Windows capture incomplete | `windows capture failed (guest exit N); see <out>/build-windows.json` (needs `done == runs` and none bad) | none |
| Prebuild command fails | `prebuild command failed (N): <cmd>` | none |
| Compare: a side missing | tail `missing side: mac=True windows=False`, row `exit 1`, `stage null` | none |
| Compare: capture missing or wrong size | row error `missing capture` or `size mac=(w, h) win=(w, h)` | none |
| Gate fail | `<case>: FAIL (stage <name>, n=N)`; per run lines `run NN <verdict> total=.. in-band=.. out-of-band=.. max-in-band=.. max-out-of-band=..`; summary `pairs=.. exact=.. exact-with-exclusions=.. edge-aa<=32=.. fail=.. maxdiff=.. diffbbox=..` | iterate: change code or tolerance, push, dispatch again |
| A gate tool throws inside compare | traceback, no `results.jsonl` row (D13, inferred) | none |
| `ci_fetch` conflict | `refusing to overwrite a different local file: <path>`; `artifact copies of <rel> differ and no single compare-results JSON copy decides them` | fix by hand |

Measured shape of failure (241 factory-pairs runs, 2026-10-15 to 2026-10-22): 89 success, 149 failure, 3 cancelled. Job-level failures over the 146 failed runs whose job lists could be read (three `gh` calls were cancelled by the API stream): the `compare` job failed in 142, the Windows "build and interactive capture" step in 36 jobs, the Mac job in 15 jobs, `plan` in 3 runs. Nearly every red run is the compare gate failing during tolerance fitting, or a case that did not yet compile on Windows; the red rate therefore says little about product regressions, and no run exists to count them (D1).

## 6. Compatibility and version pins

| Thing | Value | What breaks it |
| --- | --- | --- |
| Capture density | 2.5 for 410 of 415 `pair.json` files; `captureScale` 1.0 (3 files), 1.25, 1.5 | A Windows host whose source lacks `@@CAPTURE_SCALE@@` captures at 2.5 and fails the size check (fail visible). |
| Windows host to renderer | The host source (`SwiftRightBridge`, from the stage) and the renderer DLL (from the label) are built separately and meet only through the ABI revision. The ABI revisions in the pins: 0.9, 0.10 (explicit scale), 0.11 (wheel, scroll bar), 0.12 (paths, link role), 0.13 (accessibility extras), 0.14 (`swr_text_run_outline`). | A host that needs 0.12 paths run with the default label (0.10) fails or silently draws less. There is no ABI check in `plan` (inferred; observed only that the 15 newest reports used 0.14 and 348 reports used c13b62a4, `runs/*/report.json` `build.renderer.label`). |
| Renderer pin store | 12 labels in `RENDERERS`. 6 have a committed DLL under `factory/renderers/` (0.9-925df9f3, 0.10-d449e4de, 0.10-a15ebc5d, 0.10-a79258d6, 0.10-c13b62a4, 0.11-ffd1abe2); 6 have none (0.11-0f11374c, 0.11-edf8f7f2, 0.12-37f054db, 0.12-9bbe356f, 0.13-7bebe246, 0.14-3e84cb29). **The committed copies are never used on CI**: the Windows job's sparse checkout lists only `factory/native/windows/wgc-record`, `packages`, `probes/sr0-s/fresh-runtime`, `factory/pipeline`, `factory/tools` (`factory-pairs.yml:164-169`, cone mode), so `factory/renderers/` is absent on the runner, `local.is_file()` (`ci_pair.py:179`) is always false and `cmd_renderer` always falls through to `gh run download` (`ci_pair.py:189`). The independent review reports that run 39082277588 logged `LABEL: renderer-0.11-ffd1abe2` and `DLL: D:\a\_temp\renderer\swiftright_render.dll` (the artifact path) although that label's DLL was committed in 6aed0fd86, an ancestor of its head 00911a6d2; I could not re-read that log (`gh api .../jobs/117541646103/logs` returned nothing on 2026-10-29), so treat the observation as unconfirmed. The structural cause is verified from the workflow file and `ci_pair.py`. | Every label, committed or not, depends on a 14-day artifact (`gh api repos/Orthic-Labs/swiftright/actions/runs/<id>/artifacts`, queried 2026-10-29): 0.9-925df9f3 (run 38742361678) 2026-10-29T13:26Z; 0.10-d449e4de (38841885720) 2026-10-30T02:45Z; 0.10-a15ebc5d (38842731404) 2026-10-30T02:55Z; 0.10-a79258d6 (38991236961) 2026-10-31T01:33Z; **0.10-c13b62a4 (38991925100), the workflow default, 2026-10-31T01:44Z**; 0.11-ffd1abe2 (39063620618) 2026-10-31T19:44Z; the other six 2026-11-04 (0.11-0f11374c 08:02Z, 0.11-edf8f7f2 08:20Z, 0.12-37f054db 08:27Z, 0.12-9bbe356f 13:04Z, 0.13-7bebe246 13:22Z, 0.14-3e84cb29 14:38Z). After 2026-10-31T01:44Z a dispatch with the default label fails at "Pinned renderer". Lists naming 0.12 and 0.13 (`abi012-paths.txt`, `abi013-a11y.txt`, `issue50-ime.txt`, `issue53-clip.txt`, `issue61-images.txt`) stop on 2026-11-04. |
| Default renderer in the workflow | `renderer-0.10-c13b62a4` (`factory-pairs.yml:37`; commit cfc9bffd3 set it on 2026-10-17; the file was last edited 2026-10-18 in b0f7a36bf for the WGC recorder) | Every newer list needs the operator to type the label. Nothing but a comment in the list says which. |
| Other renderer pins | `examples/SliceApp/Windows/renderer-pin.json`: tuple 13, sha256 `1AA8AD22...`, ABI "0.7-baseline"; `scripts/gate.sh`: tuple 12 DLL with prefix `7578cd5d`; `release-candidate.yml` uses the tuple 13 path | Three pins, three subjects, no cross-check. `renderer-pin.json` itself says tuple 13 "Replaces the tuple 12 pin 7578CD5D", while `gate.sh` still asserts tuple 12. |
| Mac OS | All 1,379 `build.json` files that carry a `mac` block (882 + 309 + 169 + 19 by screen string, all local and CI runs under `factory/pipeline`): macOS 27.0.1 (26A434), Swift 6.4 (swiftlang-6.4.0.34.1). CI runner screens `[1024x768@1.0x]`; local Macs `[1600x1000@2.0x]` and `[1920x1080@1.0x]` | `runs-on: xcode-27` floats; the workflow pins Swift, not macOS. A new image changes the reference silently. The scale is pinned by C12, so the screen differences do not change pixels (observed: results agree across the three screens, inferred from the same pass rates, not compared directly). |
| Windows runner | 871 of 871 `build.json` files that carry a merged `windows` block (893 `build-windows.json` files exist; 22 were never merged by a compare): image `win25-vs2026`, video `Microsoft Hyper-V Video 10.0.26100.1150` (`runs/*/build.json` `windows.runner`). Software rasteriser (WARP per `docs/sr1-status.md` line 1) | `runs-on: windows-2025` floats; image and driver are recorded, never required. |
| Python and Pillow | 3.12, `pillow==11.3.0` (workflow); `pair_image_report.py:77-78` switches between `get_flattened_data` (Pillow 12+) and `getdata` (Pillow 11, "the CI pin") | `factory/requirements.lock` is not what CI installs and pins no Pillow at all (its header says "Resolved in factory/.venv on 2026-10-10 (Python 3.14)"; the workflow installs `pillow==11.3.0` inline), so local and CI Pillow can differ. |
| Windows long paths | `git config --system core.longpaths true`; sparse checkout lists | A new path root not in the sparse list is missing on the runner (the cause of lane gaps in f0c557c50). |
| Local vs CI | `pair.py --sandbox` (Dell Windows Sandbox) vs CI interactive session | `pair.py:558` "--renderer needs --sandbox"; the Dell-desktop session path ignores `--renderer`. |

Compatibility of old runs: `recorded_scale_guard` reports "not recorded (captured before decision C12)" and passes unless strict (pair.py:512-521). 702 of 2,047 stored `report.json` files predate the guard (no `scaleGuard`).

## 7. Logging and telemetry

Where each fact is recorded:

| Fact | Record |
| --- | --- |
| Which commit, which product tree | `STAGE.json`, `build.json.stage`, `results.jsonl.stage` (`<commit9>-<tree8>`) |
| Which renderer | `build.json.renderer{label,sha256}`; `windows.runner.rendererSha256` (hash of the DLL the guest actually loaded) |
| Which host exe | `windows.runner.exeSha256` |
| Mac environment | `build.json.mac{osVersion,osBuild,swiftc,clockHost,scaleGuard}`; `MAC_ENV` line in `mac-run-NN.log` (pinned scale, window backing scale, effective `displayScale`, screens) |
| Windows scale | Host line `HOST_SCALE_GUARD requested=.. renderer=.. clientDPI=.. status=PASS|MISMATCH`; renderer log `render-scale ready: client WxHpx expected WxHpx matches=` |
| Windows runner | `windows-job.json` (`video`, `ok`, `error`), `Display scale (log only)` step |
| Mac accessibility | `<RUNNER_TEMP>/pairs/mac-accessibility.txt` (before and after snapshots, `sw_vers`, scroller style) |
| Capture settling | `settle-NN-<label>.txt`: `settled polls=N stable=<digest> differing=K`; a warning when polls differ from the stable digest |
| Input steps | `steps-NN.json` (ok or error per step), `cursor-NN.txt` for real-cursor moves |
| Windows UI tree | `uia-NN[-label].json` |
| Verdict | `report.json`, `diff-NN*.png` (first failing pair), `results.jsonl` row, the job log lines of section 5 |
| Diagnostics, off by default | `flickerProbe` (BitBlt beside PrintWindow, `flicker-*.tsv`), `screen_record` gdigrab (`record-NN.mkv`, ffv1, 60 fps) or wgc (`record-NN-wgc/frames.jsonl` + PNGs), each with a `record-NN.json` sidecar |

Still silent (no event, no failure, no record):

1. Nothing starts a pair run unless a person dispatches one; nothing reports that none ran (D1).
2. `ci_fetch.py` drops every artifact path that does not start with `factory/` (`safe_rel`, `ci_fetch.py:27-31`), including `pairs/mac-accessibility.txt`, with no message; it also silently drops a re-fetched row whose `(case, n, ts)` is already in `results.jsonl`. The accessibility log therefore exists only inside the GitHub artifact (30 days).
3. A run whose `compare` job crashes inside Python writes no `results.jsonl` row (D13, inferred).
4. A confirmation run that passes is not recorded anywhere in the repo until someone runs `ci_fetch.py` (D2).
5. `secs` in a CI results row is the compare time (0 to 2 s in the last 12 rows of `results.jsonl`, for example run 39789717309), not the capture time; nothing records per-case capture duration except GitHub's job timings.
6. The Windows build log (`windows-swift-build.log`) is inside the artifact only; the job log prints a path on the runner, not the compiler error.
7. Pillow or tool-version drift on the compare runner is not logged.
8. A tolerance's origin ("measured on CI <id>") is free text in `reason`; no tool compares it with an actual report.

## 8. Settings and defaults

### Workflow inputs (`factory-pairs.yml:14-53`)

| Input | Type | Default | Notes |
| --- | --- | --- | --- |
| `cases` | string | "" | repo-relative dirs, whitespace or comma separated |
| `cases_file` | string | "" | repo-relative list file, `#` comments; used only when `cases` is empty. Actually the plan reads both and concatenates (`ci_pair.py:125-133`: `CASES` first, then every line of the file); the description says "when cases is empty". |
| `runs` | string | `"3"` | 1..60 |
| `max_parallel` | string | `"6"` | per platform |
| `renderer_label` | string | `renderer-0.10-c13b62a4` | must be a key of `RENDERERS` |
| `flicker_probe` | boolean | false | Windows interact and capture jobs only |
| `screen_record` | choice | `none` (`gdigrab`, `wgc`) | interact jobs only; ffmpeg via Chocolatey for gdigrab |

### `pair.json` keys (counts over the 415 tracked files; `pair.py` loaders)

| Key | Files | Meaning |
| --- | --- | --- |
| `steps` | 214 | Windows interaction script (`job-interact.ps1` vocabulary: key, char, click, down, up, move, drag, wheel, leave, ime, invoke, foreground, wait, dump, shot) |
| `macArgs` | 227 | Mac host arguments; `{repo}` expands to the repo root. 193 carry `--steps <json>`, a second hand-kept copy of the script in the Mac host's own vocabulary (23 differ from `steps`, by design for scroll cases) |
| `phaseShots` | 70 | Labelled shots compared like the final frame |
| `clock` | 32 | Manual-clock times; Windows replays `Graph.tick(now:)`, Mac moves its manual clock |
| `excludeRects` | 190 | Named rects (px) removed from the pixel gate and reported (`exact-with-exclusions`) |
| `edgeAATolerance` | 65 | `{levels, reason, maxOverPixels, maxOverFraction, maxMeanAbs}`; `reason` is asserted non-empty (`pair.py:410-411`) |
| `hazeTolerance` | 56 (48 non-zero) | Out-of-band differences up to N levels do not fail the edge gate; no reason required |
| `semanticGate`, `listGate`, `clockGate`, `textGate`, `textColourGate`, `textOriginGate`, `imeGate`, `buttonGate`, `controlGate`, `blockGate`, `symbolGate`, `alphaGate`, `scrollGate`, `imageFrame` | 157, 26, 24, 16, 69, 25, 9, 11, 5, 8, 11, 8, 12, 5 (same order) | Select comparator tools in `semantic_gate` (pair.py:488-503). `semantic_decides` (506-509) lets the semantic gate override a failing pixel gate for `clockGate`, `imageFrame`, `controlGate`, `buttonGate`, `symbolGate`, `alphaGate`, `blockGate`, `scrollGate`, and `semanticGate.pixels == "report-only"` |
| `resampleGate` | 32 | Declared but not wired into `pair.py` or `ci_pair.py` (D21); run only by `blocks-w1-i2/run_i2.py` |
| `captureScale` | 5 | 1.0, 1.25 or 1.5; default 2.5 |
| `dashGeometry` | 2 | Dash edge count and angle gate |
| `expectFail` | 3 | Negative control |
| `macLaunch` | 5 | `"open"`: start the Mac host as a real app (focus ring, caret) |
| `macScrollerStyle` | 2 | `overlay`; default legacy |

Sidecar case files: `mac-defaults.json` (1 file: `AppleKeyboardUIMode 3`, CI only), `prebuild.json` (1 file: `stageExtra` paths and shell commands run with line-ending conversion off, for MarkdownUI).

### The verdict, exactly (what "pass" means)

Per run and per phase shot (`pair.compare`, `edge_gate`):

1. Both PNGs exist and are `round(320*S) x round(240*S)`.
2. Excluded rects are zeroed in the difference. `band` = pixels within 1 px of an edge in the Mac image.
3. Without stats: `exact` if nothing differs; `edge-aa<=32` if (nothing out of band, or the out-of-band maximum is at most `hazeTolerance`) and the in-band maximum is at most `EDGE_AA`; else `fail` (`pair.py:337`).
4. With `maxOverPixels`, `maxOverFraction` or `maxMeanAbs`: the same, plus the listed statistics over the band, verdict `edge-aa-stats` (`pair.py:351`).
5. `dashGeometry` can only turn a verdict into `fail`.
6. If excluded rects exist and the verdict is `exact` while an excluded region differs, it is relabelled `exact-with-exclusions`.
7. The case's pixel result is "all rows pass". If a semantic gate exists, `passed = scale_guard and semantic and (pixels or semantic_decides)`. Otherwise `passed = pixels and scale_guard`.
8. Over 893 recorded Windows CI captures the row verdicts are: `exact-with-exclusions` 4,207; `edge-aa<=32` 3,240; `exact` 2,461; `fail` 1,396; `missing capture` 60; `size mac=(800, 600) win=(320, 240)` 27 (a pre-scale-pin era); `edge-aa-stats` 5 (`runs/*/report.json` rows whose `build.windows` exists).

What this does not prove: that glyph pixels match (excluded by decision 2); that anything outside the 320 x 240 pt window matches; that a Windows build on another GPU or driver matches (one rasteriser is recorded); that a tolerance is tight (D4).

## 9. Measured evidence (real logs, not unit tests)

| Measurement | Source |
| --- | --- |
| Run population: 241 runs, 89 success, 149 failure, 3 cancelled, 2026-10-15 23:38Z to 2026-10-22 13:45Z; median 9.7 min | `gh run list --workflow factory-pairs --limit 1000` |
| Full-matrix runs: 39008777713 (2026-10-17, success, 132 min, 258 jobs, head 824696b1d, 128 cases at N=3, stage 824696b1d-931573f0, renderer c13b62a4); 39082277588 (2026-10-18 00:18Z, success, 131 min, head 00911a6d2); 38995318951 failure (128 min); 39075506291 cancelled | `gh api .../actions/runs/<id>`; `docs/sr1-status.md` line 1 |
| 342 commits to HEAD since the last full run's head 00911a6d2; no full run since | `git rev-list --count 00911a6d2..HEAD`; the run list above |
| Last day's single-case runs: 39789717309 success (observable-object-v1, f8bdaf302, N=3, 12 pairs all `exact`, maxdiff 0, renderer 0.14-3e84cb29, scale guard OK); the two before it failed at the Windows build (39787306348, 39788511837) | `runs/20261022-134634/report.json`, `build.json`; `results.jsonl` last rows |
| Tolerance fitting loop on 2026-10-22: lazy-vgrid-v1 failed (39736660642, 39737499220: 3/3 fail, maxdiff 32) -> tolerance set from the measurement (97bb20805, `levels 40`, reason "Measured on CI 39737499220 (3 identical runs): 2 pixels differ (max 32)...") -> pass (39738420412). shadow-v1 failed (39742566365, maxdiff 101) -> `levels 110`, `maxMeanAbs 1.5`, `hazeTolerance 1` -> pass (39743761838). canvas-v1 failed (39739973494: maxInBand 138) -> `levels 150` -> pass (39741070062) | `gh run view`; `pair.json` reason strings; `runs/*/report.json` |
| Both passing confirmations above are absent from `results.jsonl`; its latest row for lazy-vgrid-v1 and shadow-v1 is the failing one (`exit 1`) | `consolidation/results.jsonl` (recorded runner ids include 39736660642, 39737499220, 39742566365; not 39738420412, 39743761838) |
| Only 62 distinct runner run ids are recorded in `results.jsonl` (895 CI rows) of 241 runs; 11 cases show a failing row as their latest result (method-dependent: 11 by run-directory timestamp, 17 by file order, 22 by `ts` field only) | script over `results.jsonl` |
| 17 of 18 CI result rows whose run directory is not tracked in git belong to `sr1-controls`; 877 of 895 are tracked | `git ls-files factory/pipeline` against the rows' `ts` |
| Swift installer step on the Windows job: 40 jobs, minimum 1.3 min, median 1.5 min, maximum 86.9 min (run 39753695320, job `windows (2, .../truncation-mode-v1)`, 09:15:06Z to 10:41:58Z, step conclusion success; the job then ran 3 more minutes) | `gh api .../jobs` step timestamps |
| 893 recorded Windows captures: 15 not ok (12 historic `C:\sbq\guest\capture.ps1 ... does not exist`, 2 `GetClientRect failed`, 1 `first present not observed within 20 s`) | `runs/*/build-windows.json` `capture` |
| Environment sameness: 871 of 871 Windows runner records `win25-vs2026` + `Hyper-V Video 10.0.26100.1150`; every Mac record macOS 27.0.1 (26A434) | `runs/*/build.json` |
| Edge and haze population: 65 `edgeAATolerance`, 54 with `levels > 32` (29 at 160), 3 of those with no statistics (`continuous-shape-large` x3, levels 220, 210, 130) and 3 more at levels 255, one with no-op statistics (band ungated, D4); 48 non-zero `hazeTolerance`, 44 without `hazeReason` | script over `factory/pipeline/**/pair.json` |
| Case coverage: 365 case dirs (`mac-source/` + `package/` + `pair.json`); 216 of the 365 appear in some CI list as cases with a `pair.json`; 149 never. A further 42 distinct listed directories have `mac-source/` and `package/` but no `pair.json` (24 under `blocks-6-10`, 7 `blocks-17-20`, 7 `pilot-delivery-five-v1`, 4 `blocks-11-16`), 258 distinct listed in all; `plan` accepts them and they run on the default gates (32 edge levels, no exclusions, no semantic gate); the review's "all under pilot-delivery-five-v1" is wrong, checked with a directory scan; all 23 `sr1-controls` cases listed | script over `ci-lists/*.txt` and `ci-case-lists.json` |
| `proven-controls` workflow: 34 consecutive non-success runs after the last success (2026-10-22T00:32Z); latest failure 39791807031 prints `hand-entries.json violates the registry rules: foundations.image-layout: no row 'I2' in docs/sr1-status.md`; the same check fails locally today | `gh run list --workflow proven-controls`; `generate.py --check` |

## 10. Defects, gaps, and required proof

### Defects found

| # | Defect | Evidence | Effect |
| --- | --- | --- | --- |
| D1 | The pair lane has no automatic trigger: `workflow_dispatch` only. No push, schedule or pull-request run exists. The last full 128-case run is 2026-10-18; 342 commits since, renderer pins moved 0.11 to 0.14. | `factory-pairs.yml:12`; run list; `git rev-list --count 00911a6d2..HEAD` | A regression in an old control is found only by whoever dispatches a run. "Passes at N=3" in `sr1-status.md` is true for a commit that is no longer HEAD. |
| D2 | `results.jsonl` is not the ledger it claims to be. Only 62 of 241 runs were fetched into it; passing confirmations are missing (39738420412, 39743761838), so the file says lazy-vgrid-v1 and shadow-v1 fail while CI shows them passing; 11 cases show a failing latest row by my method (latest by run-directory timestamp, taken from `out` when `ts` is absent; the independent review counted 17 by file order and 22 by `ts` alone, so the figure depends on the method). `proven-controls` generates from it. | `results.jsonl`; `ci_fetch.py` is manual | A reader of the repo sees a false failure; a reader of GitHub sees a pass that the repo does not record. |
| D3 | Pass evidence for `sr1-controls` is not committed: `factory/pipeline/**/runs/` is gitignored and 17 of the 18 untracked CI rows are `sr1-controls`; GitHub artifacts expire after 30 days (the 2026-10-22 runs expire 2026-11-21). | `.gitignore`; script over `git ls-files`; workflow retention | After 2026-11-21 the pixels behind the `sr1-controls` pass claims cannot be reproduced or shown, only re-run. |
| D4 | Tolerances are fitted to the first measured Windows output, after the fact, by the author of the code, with no review: 54 of 65 edge tolerances exceed decision 5's 32; 29 sit at 160; the F-path limits were reset the same day (2026-10-20) CI contradicted the spike (`decisions.md:1730` and `:1754`; run 39386884574 was created 2026-10-20T07:29Z), both by the SwiftRight lead. Three tolerances ungate the edge band outright: `levels 255` in `f-path/.../ring-track-dashed-v1`, `ring-trim-dashed-butt-v1` and `sr2-r6/swiftui.clip/clip-bitmap-v1`, the last with no-op statistics (`maxOverFraction 1.0`, `maxMeanAbs 255`; its reason says the band is "reported, not gated"), which the "3 with no statistics" count in section 9 does not catch. The result label also lies: `edge_gate` hard-codes `edge-aa<=32` for any `EDGE_AA` (160 and 220 included; `pair.py:337`); only the summary line appends "(edge-AA tolerance N levels, named in pair.json)" (`pair.py:484`), the per-run lines and every `report.json` row keep the 32 label. `hazeTolerance` needs no reason, and `hazeReason` is a dead key that no code reads (`apply_gate_config` loads only `hazeTolerance`, `pair.py:407`) (`apply_gate_config` asserts a reason only for `edgeAATolerance`, `pair.py:410-411`), 44 of 48 non-zero haze values have none, `sr1-images/swiftui.image-data/png-icc-grey-v1` carries 4 where decision D9 approved at most 3 (for the four dark switches, which do carry 3), and haze removes the "exact out of band" gate for any number of pixels (`pair.py:337,351`) while the comment at `pair.py:315` claims a larger tolerance "never loosens the out-of-band exact gate". | `pair.json` scan; `decisions.md:1730-1760`; `sr1-decisions.md:66`; pair.py lines cited | A green pair means "unchanged since the day it was measured", not "matches the Mac". A new regression of the same size is accepted. |
| D5 | The semantic gate can override a failing pixel gate for 8 gate kinds (`semantic_decides`), so a case can pass with the pixels failing; the report does not say so on the result line. `scrollGate` cases are pixel report-only. | `pair.py:506-509`; `ci_pair.py:368` | "PASS" does not distinguish "pixels exact" from "pixels ignored". `exact-with-exclusions` is the most common verdict (4,207 rows). |
| D6 | In CI the Mac scale guard never runs strict: a host that prints no `MAC_ENV` is `UNREPORTED` and passes (`ci_pair.py:225,365`; `pair.py:252,519`). A missing `build.json` also passes ("not recorded (captured before decision C12)"). All 258 distinct listed directories (216 with a `pair.json`, 42 without) are pinned (checked for `ScalePin.`), but 20 of 457 `mac-source` trees are not, all under `pilot-delivery-five-v1`. | files cited | A new Mac host that forgets `ScalePin` follows the attached screen and the pass depends on the runner's screen (C11 measured exactly this failure). |
| D7 | The plan-job guards (`pass_render_scale.py --check`, `pass_capture_lease.py --check`) scan `factory/pipeline/blocks-*` only. At least 57 hosts under `sr1-controls`, `sr2-r1`, `sr2-r6`, `sr2-snap`, `f-path` are never scanned. All of them pass the scale today. | both scripts' docstrings; counts from `grep -l renderScale` | A new control host that calls `bridge.run` without `renderScale` is not caught before capture; it fails later with `HostRenderScaleMismatch` or a size mismatch, after the 1.5 min Swift install. |
| D8 | **Time-critical.** The committed-DLL rule of de933c6f8 is ineffective in CI: the Windows job's sparse checkout omits `factory/renderers/` (`factory-pairs.yml:164-169`), so every label is fetched from a 14-day artifact. Expiry: 0.9-925df9f3 2026-10-29T13:26Z, 0.10-d449e4de 2026-10-30T02:45Z, 0.10-a15ebc5d 2026-10-30T02:55Z, 0.10-a79258d6 2026-10-31T01:33Z, the workflow default 0.10-c13b62a4 2026-10-31T01:44Z, 0.11-ffd1abe2 2026-10-31T19:44Z, the six newer labels (0.11-0f11374c ... 0.14-3e84cb29) 2026-11-04. The workflow default (0.10) is also older than the 0.14 the 15 newest reports used, and any dispatch without a typed label (including proof journeys 1 and 3) starts failing on 2026-10-31. The label is validated only inside the Windows job (`KeyError` at `ci_pair.py:176`), not in `plan`. | `factory-pairs.yml:37,164-169`; `ci_pair.py:176-189`; `RENDERERS`; `gh api .../artifacts`; run 39082277588 log; `report.json` labels | After the dates above the pinned renderers cannot be fetched and the lane cannot run those lists; a typed or default label is the only protection. (Contract only: the workflow is not changed here; section "Recommended invariants" proposes adding `factory/renderers` to the sparse list.) |
| D9 | Three independent renderer pins disagree: `gate.sh` asserts tuple 12 (`7578cd5d`, 8 hex characters), `renderer-pin.json` says tuple 13 replaced it, and the factory pins 0.9 to 0.14. | `gate.sh:21-25`; `renderer-pin.json`; `ci_pair.py:54-90` | No single answer to "which renderer is the product's"; `swiftright-ci` green says nothing about it. |
| D10 | `swiftright-ci` runs no factory, pair or Mac check: its gate proves the sparse checkout is complete and one DLL prefix matches. | `gate.sh`; `ci.yml` run 39873080426: three jobs (`private-repo-guard`, `supersede` on ubuntu; `ci` on one windows leg, 56 s) | A green `swiftright-ci` on every push is not evidence about the factory. |
| D11 | `proven-controls` has been red for 34 non-success runs in a row since 2026-10-22; nothing blocks pushes (no branch protection, no required checks). The cause (`hand-entries.json` row `I2` missing from `sr1-status.md`) still fails locally. | `gh run list`; `generate.py --check` output | The drift check that guards `docs/proven-controls.json` has stayed red since 2026-10-22T00:43Z; all 34 red runs fall between 2026-10-22T00:32Z and 13:59Z and no workflow has run since 2026-10-22T23:38Z (nothing pushed since 2a338b037), so "not fixed before activity stopped", not "ignored for a week"; the published control list may be stale. |
| D12 | No timeout on the Swift installer step or on `swift build`; one of 40 Windows jobs spent 86.9 min in the installer and still passed; a hang would run to the 240 min job cap; no retry on a flaky download. | run 39753695320; `ci_pair.py:290-293` | One stuck job holds the whole matrix's compare for hours (that run's compare started 10:45 for a 09:13 dispatch). |
| D13 | A Python exception inside `ci_pair.py compare` (corrupt PNG, `dash_edges` `ValueError`, a comparator import error) exits before the `results.jsonl` write (the write is at `ci_pair.py:385`, after the `else` block that runs the gates). The shell loop sets `fail=1`, but no row is recorded. The gates run inside `contextlib.redirect_stdout(buf)` (`ci_pair.py:361`) and `buf` is printed only after the block (380), so on any exception every per-run verdict line already produced is discarded and only the traceback reaches the log. (Inferred from code; not observed.) | `ci_pair.py:349-388`; workflow compare step | A case can vanish from the ledger on a crash. |
| D14 | Environment is not pinned, only recorded: `windows-2025` and `xcode-27` float; no step requires the macOS version, the image version or the Hyper-V driver. 871 of 871 Windows records are identical today. | workflow `runs-on`; `build.json` scan | A runner image update would change pixels or timing with no check to say so; the failure would be attributed to the code. |
| D15 | No documented procedure for a new control; each block ships its own stamper (11 `new-case.py`, 10 `CaptureHost.template.swift`); the 23 `sr1-controls` hosts are 23 distinct hand-copied `main.swift` (each hash unique); 149 of 365 cases are in no CI list. | `find factory/pipeline -name new-case.py`; `md5` of the hosts; list scan | A new control's host can drift from the guard-tested template; coverage of old controls is by memory. |
| D16 | Unit-test blind spots: no test calls `cmd_compare`, `merge_build`, `recorded_scale_guard`, `cmd_stage` or `cmd_renderer`; `factory/tools/proven-controls/test_hand_entries.py` sits in `proven-controls/`, which has no `__init__.py` and a hyphenated name; `unittest.loader.TestLoader._find_test_path` returns `None, False` for a non-namespace sub-directory without `__init__.py` (read from the installed `unittest/loader.py`), so `test_hand_entries.py` is never discovered by `swift-host-tests.yml:116` (confirmed from source; no test was run). `swift-host-tests` only runs on path changes. | grep of `test_*.py`; workflow line 116 | The code that decides a pass is tested only through `pair_*_report` comparators and the offline `mutation-calibration` (which re-runs `pair.py --recompare`, not the CI compare). |
| D17 | Stale and contradictory statements: `factory/README.md:3` "work paused by Adrian" and `:54` "Private repository ... no billed GitHub Actions" (the repo is public and the lane is Actions); `render-windows.yml:2-3` ("policy ... forbids local Cargo on public repositories: compile and test only in GitHub Actions") and `.rightgit.json` `"compile": "github-actions-only"`, both against A6, the `.rightkit-local-build.json` grant, #83 and the workspace rule to build through `rightkit-gate`; `job-interact.ps1:686` "213 of the 353 FactoryProbe copies" (the checker now says 333 parse the flag); workflow header says `cases_file` is used "when cases is empty" but `plan` concatenates both. | lines cited | An agent following the README would not use the lane that exists. |
| D18 | Tolerance and gate provenance has no machine check: `reason` can cite a CI run that never measured the numbers; nothing compares the `reason`'s numbers with the case's report. `ci_fetch.py` silently skips non-`factory/` artifact paths (the Mac accessibility log). | `pair.py:410-411`; `ci_fetch.py:27-31` (`safe_rel`, applied at 98-100) | The word "measured" in a reason is a claim, not an enforced fact. |
| D19 | `ci-lists/*.txt` hold repo-relative paths, `ci-case-lists.json` holds pipeline-relative paths, `results.jsonl` stores pipeline-relative paths; the renderer for a list exists only in prose. | the three files | Joins between a list, its runs and its renderer are done by eye. |
| D20 | The lane does not follow issue #83's stated rule (local deterministic checks first, CI as fallback); the local path (`pair.py` + `ssh win` + Dell Sandbox) and the CI path (`ci_pair.py` + runner session) are two code paths for the same verdict, and CI's `stage` re-implements the hash of `stage-product.py`. | #83; `ci_pair.py:153-172` vs `stage-product.py:48-52` | Two implementations can disagree; the lane's CI form is the one that produces the evidence the repo cites. |
| D21 | `resampleGate` is dead in the pair path: 32 `pair.json` files declare it, none declares another gate, and neither `pair.py` nor `ci_pair.py` references it (`semantic_gate`, `pair.py:488-503`). Only `blocks-w1-i2/run_i2.py` and `pair_images.py` call `pair_resample_report.py`. (Found by the Muse review; re-verified with `grep -rl resampleGate factory/tools` and a scan of the 415 files.) | `pair.py:488-509`; grep results | Through the CI lane these 32 cases are judged on pixels only, with the resample tolerance (decisions G56/G57) never applied; their lane verdict is not the verdict the decisions describe. |
| D22 | `semantic_gate` picks one primary tool by a fixed priority chain (`pair.py:495`) and runs only a hard-coded list of secondaries (line 497). Co-declared gates outside that list are silently dropped, for example `listGate` + `buttonGate` or `clockGate` + `controlGate` (the observed combinations today are `semanticGate`+`textColourGate` 42, `textColourGate`+`textGate` 7, `listGate`+`semanticGate` 2, `buttonGate`+`textColourGate` 1, all of which run; the hole is for future cases). (Muse review; inferred from the chain.) | `pair.py:495-497` | A new case that declares two deciding gates gets one of them, with no message. |
| D23 | `pair.py _exit` flips any exit 1 to 0 under `expectFail` (`pair.py:524-528`), so locally a missing capture or size mismatch counts as a control pass; CI requires every run to be a valid capture that fails (`ci_pair.py:369-378`). The local comment claims the opposite ("A crash is never a pass"). (Muse review; verified in code.) | `pair.py:524-528`; `ci_pair.py:369-378` | A broken negative control looks healthy on the Dell and red in CI, or the reverse for the author who only runs local. |
| D24 | The comparator subprocess in `semantic_gate` has no timeout (`pair.py:500`), and malformed gate config asserts (`pair.py:410-418`) or an out-of-range `excludeRects` / `dash_edges` `ValueError` raise inside `compare`. Each crashes the compare step before the `results.jsonl` write, concrete instances of D13; a hung comparator burns the 60-minute compare job. (Muse review; inferred.) | `pair.py:410-418,500`; `ci_pair.py:385` | The case vanishes from the ledger, or the whole matrix's verdict is delayed an hour. |
| D25 | `merge_build` indexes `w["stage"]`, `w["renderer"]`, `w["runner"]`, `w["capture"]`, `w["captureKind"]` unconditionally (`ci_pair.py:341-345`); a truncated `build-windows.json` raises `KeyError` with no row and no named failure. (Muse review; verified in code.) | `ci_pair.py:341-345` | Same as D13; the first sign is a traceback in the compare log. |
| D26 | `ci_fetch.py` accepts any `factory/**` path (not only `factory/pipeline`, contrary to its docstring), so an artifact can create any new file under `factory/`; its `(case, n, ts)` de-duplication silently drops a corrected re-fetch; its default `--scratch` is a `/Volumes/D` path. (Muse review; verified at `ci_fetch.py:7,27-31,94-97,110`.) | lines cited | Fetched evidence is trusted more than its docstring says; a corrected row cannot replace a bad one without hand edits. |
| D27 | `hazeReason` is read by nothing (`pair.py:407`), so the four files that carry it document nothing the tool checks; and the renderer sidecar `SHA256` passes when absent (`ci_pair.py:184`). (Muse review; verified.) | lines cited | Two "checks" named in prose do not exist as checks. |
| D28 | `plan` validates only that a case dir has `mac-source/` and `package/`; no `pair.json` check, no path root check, no `max_parallel` check, no ABI check, no requirement that a `pair.json` exists (42 listed directories have none and run on the default gates, including `blocks-1-20-closure.txt`), and string-only de-duplication so `./factory/x` and `factory/x` run twice and collide on one `runs/<ts>` dir. (Muse review; verified at `ci_pair.py:124-150`.) | `ci_pair.py:124-150` | Two jobs write one directory; the second's captures overwrite or mix with the first's. |
| D29 | Toolchain checks are weaker than stated: the Mac Swift check is a substring glob (`factory-pairs.yml:120`, `*"Swift version 6.4 (swiftlang-6.4.0"*`, any 6.4.0.x passes) and `pass_capture_lease.py --check`'s 333 count omits files with neither pattern. | `factory-pairs.yml:120`; `pass_capture_lease.py:78-83` | "Pinned" and "all hosts parse the flag" are looser than they read. |

### Decision conflicts added to the defect table (from the 2026-10-29 decisions pass)

| # | Defect | Evidence | Effect |
| --- | --- | --- | --- |
| D30 | CONFLICT with A6 against A24/A29: section 1 and the workflow header keep "long sweeps (N=20 batches, regressions) ... run in GitHub Actions" (`decisions.md:201`, 2026-10-16) while A24 (rustright#96) and A29 (#83) say CI is kept only where local would take longer. The two Adrian statements disagree; the lane follows A6. | `decisions.md:201`; `factory-pairs.yml:1-10`; Q8 | The lane's existence rests on the older statement; a reader applying A29 would call it wrong. |
| D31 | CONFLICT with A29 and A25: issue #83 rule 2 (every deterministic check local before any push, via a pre-push hook) is not adopted here (no `.githooks/`) and is retired in its hook form by A25 (2026-10-28, "Why would push and commit need a gate?"). The contract's section 1 row cites #83 as in force. | #83; `GATE-CONTRACT.md:37`; Q7 | The contract cites a rule that is both unadopted and superseded. |
| D32 | CONFLICT with A36/X5: stage trees (`product-stage/<commit9>-<tree8>` on the Dell and runner), `ci_fetch` scratch downloads (`/Volumes/D/claude/swiftright-ci-fetch/run-*`), the `swiftright-cache` build and run roots and the macpkg copies (`pair.py:141-148`) are copies of source or output with no retirement step in the tools (the cache sweep covers only the Mac cache roots). | `ci_fetch.py:110-114`; `stage-product.py:15-17`; `cache_paths.py`; Q4 | Copies accumulate until a person sweeps; X5 forbids new ones. |
| D33 | **NOT APPLICABLE to SwiftRight itself** (E19 binds apps built on it, `decisions.md:2342-2346`): the Mac host for `macLaunch: "open"` cases is ad-hoc signed (`pair.py:175`) and the Windows hosts are unsigned. Kept as a note: runner-only, no grant held. | `pair.py:167-175` | None for this subsystem; an app built on SwiftRight would apply E19 to its own builds. |
| D34 | CONFLICT between A37 and A26: the Mac run root is the internal `~/Library/Caches/SwiftRightFactory/run/<lane>/` (2 GB cap, `factory/README.md` cache table) while A26 puts the internal disk out of bounds. Only the local path uses it; CI uses runner temp. | `factory/README.md` "Mac build caches"; Q5 | Local pair runs break a stated boundary or cannot launch (TCC prompt from `/Volumes/D`). |
| D35 | No contract text for A4 (no GUI test apps on Adrian's Mac): the lane is CI-only for the Mac side by construction, but `pair.py` run locally launches windowed hosts (`open -n -W`) with no guard for "Adrian is working". | `pair.py:167-196`; memory `no-mac-gui-while-adrian-works.md` | A local `pair.py` run on his Mac disrupts him; nothing refuses it. |
| D36 | **NOT APPLICABLE to SwiftRight itself** (A28 / #85 is a per-app table, `decisions.md:2342-2346`). Kept as a note: the per-case verdicts in `report.json` and `results.jsonl` are available to an app's own parity table. | #85 | None for this subsystem. |
| D37 | Three `levels 255` tolerances plus one no-op statistics block leave the edge band ungated (see D4). Counted separately because the section 9 statistic hides it. | `f-path/swiftui.path/ring-track-dashed-v1/pair.json`, `ring-trim-dashed-butt-v1/pair.json`, `sr2-r6/swiftui.clip/clip-bitmap-v1/pair.json` | A one-pixel staircase or any in-band error passes. |
| D38 | `ci_fetch.py` is not atomic: the first conflict calls `sys.exit` (`ci_fetch.py:125`) after earlier files were copied (127) and before results are appended (132+). | `ci_fetch.py:122-132` | A partial fetch leaves untracked run files with no ledger row, the inverse of D2. |
| D39 | The Mac accessibility log is clobbered in compare: every `mac-N` artifact holds `pairs/mac-accessibility.txt` at the same path and compare downloads them with `merge-multiple: true` (`factory-pairs.yml:339,345`), so the `compare-results` copy is one arbitrary case's. Per-case evidence survives only in the individual `mac-N` artifacts for 30 days. (Inferred from the merge semantics.) | `factory-pairs.yml:339,345`; `mac-accessibility.sh` | The environment record for a given case is not recoverable from the fetched tree. |

### Decisions of record (rules)

Rules marked "not applicable to SwiftRight itself" are kept only so a reader can see why they are not applied here.

Each rule is written in Adrian's words only where the digest has exact words; otherwise it says "derived from". Source: `/Volumes/D/scratch/swiftright-decisions-digest.md` table `factory-pairs-ci`, itself built from `decisions.md`, the gate contract and issues.

| Rule | Decision | Source (date) | Adrian's quote (exact) | What it requires of this contract |
| --- | --- | --- | --- | --- |
| DR1 (A6) | Local Mac/Dell work is allowed for iteration; long sweeps, signing and publication run in GitHub Actions. | `/Volumes/D/claude/decisions.md:201` (2026-10-16); `.rightkit-local-build.json` (83056d3c6) | "ok, then lets do local builds for now, as long as they're iterative and quick." | Single-case reruns may run locally; the N=20 and regression runs stay in the Actions lane until Q8 is answered. CONFLICT with A24/A29 noted (D30). |
| DR2 (A29) | Broker builds everything; every deterministic check runs locally on both machines before any push; CI is fallback only; publication uploads only locally qualified approved bytes. | issue #83 (2026-10-22, "pinned standing requirement from Adrian"; paraphrase, no verbatim words) | none (derived from #83) | The lane is the fallback. CONFLICT with A25 (D31); Q7. |
| DR3 (A24) | CI is kept only where the queue is longer than the job would take locally. | bogusyogi/rustright#96 comment (words of 2026-10-16, posted 2026-10-17); `decisions.md:1204-1205` | "the only place CI should be kept is IF the queue is longer than how long it'll take" | The CI lane needs a stated reason per job class (Mac not usable while he works, A4; shared Dell; no 240 dpi on the runner, H17). Today only H17 is written (D30). |
| DR4 (A25) | Commit and push run no gate and no local hooks; the gate is for building; CI runs preflight on every push. | `/Volumes/D/claude/rightkit/docs/GATE-CONTRACT.md:37` (2026-10-28); `decisions.md:2326` | "Why would push and commit need a gate?" | No pre-push hook is required of this repo (D31). `swiftright-ci` runs on every push (confirmed). |
| DR5 (A23) | One entry point into builds and CI: locally through the broker, in the cloud directly; every build, check and test through rightkit-gate. | `/Volumes/D/claude/decisions.md:2072-2075` (2026-10-25) | "I want only a single entry point into builds and CI" | `ci_pair.py`, `pair.py` and `stage-product.py` are three entry points (D20); the rule asks for one. |
| DR6 (A13) | No pause or hold on SwiftRight work unless Adrian says so himself. | issue #20 comment (2026-10-18); memory `no-hold-on-swiftright.md` (2026-10-20) | "what pause? i don't remember issuing any pause to you" | `factory/README.md:3` must lose "work paused by Adrian" (D17, now tied to A13). |
| DR7 (A4) | No GUI test apps on the Mac while Adrian is using it; windowed Mac runs use a separate test user or a CI runner, never his screen. | memory `no-mac-gui-while-adrian-works.md` (2026-10-09); `docs/sr0-findings.md:262`; `docs/contracts/test-harness.md:21` | "it's disrupting my work" | Mac captures run on the CI runner only (matches the lane); local `pair.py` Mac runs need a guard (D35); Q12 asks for a test user. |
| DR8 (A28; **not applicable to SwiftRight itself**, binds apps built on it, `decisions.md:2342-2346`) | Full Mac vs Windows parity table per app: a row per stage, feature and behaviour; a row with no number on one platform is a gap, not n/a. | issue #85 body (2026-10-22, status "Not started") | "I want full parity table between Mac and Windows. I want to know exactly where and why my apps differ on both platforms." | This subsystem's evidence (`report.json`, `results.jsonl`) is the data source for the table (D36; Q15). |
| DR9 (A22; **not applicable to SwiftRight itself** as an app rule; placement of the tooling is an open question, Q9) | Placement by class, never by consumer count; a single-app platform need is a RightKit option; non-product code needs an expiring exception. | `/Volumes/D/claude/decisions.md:1982-1985` (2026-10-24) | "can you lock this as my decision and then get it done too?" | "RightKit owner: none" is a CONFLICT (section 2; Q9). |
| DR10 (A36) | Do not leave repo copies or stage directories behind on the Dell or Mac; a few rolling stages, clean up when a lane finishes. | memory `cleanup-build-copies.md` (2026-10-09) | "delete the files on both machines" | Stage and fetch directories need a retirement step (D32). |
| DR11 (X1; M22 is **not applicable to SwiftRight itself**, `decisions.md:2342-2346`; it binds apps built on it) | M22: every app exposes a headless CLI contract; shape in `/Volumes/D/scratch/pulse-cli-trace/SHAPE.md`. | `/Volumes/D/claude/decisions.md:2338-2340` (2026-10-29) | "Cli for every app, yes." | `factory/tools/pair.py`, `ci_pair.py` are developer tools, not an app surface (derived from the digest's X1 note: outside M22 unless Adrian says otherwise, Q1). |
| DR12 (X2; E19 is **not applicable to SwiftRight itself**, `decisions.md:2342-2346`) | One signing identity per product for every build (E19); ad-hoc or unsigned builds refused. | `/Volumes/D/claude/rightkit/docs/GATE-CONTRACT.md:34,206` (2026-10-29) | "every build has to have the same signing identity" | D33; Q2. |
| DR13 (X3; **not applicable to SwiftRight itself**: it is not an app) | Apps are separate products per OS and may version and release independently; infrastructure products do not. | derived from the lead brief of 2026-10-29 (no recorded Adrian words) | none (derived) | Section 6: the pair lane compares one product version on both OSes, which fits an infrastructure product; a per-OS app would need a version column in `results.jsonl` (derived; Q3). |
| DR14 (X4) | Publication runs through CI by default; local only on Adrian's own words for the named build. | `GATE-CONTRACT.md:39` (2026-10-29; paraphrase) | none (derived) | The lane publishes nothing: no secrets, no signing, read-only permissions (`factory-pairs.yml` header). No conflict. |
| DR15 (X5) | No scratch copies: delete all scratch copies of source, stages and builds; no new ones. | derived from the lead brief of 2026-10-29; related words in A26 and A36 | none (derived) | CONFLICT (D32); Q4. |

### Decisions needing Adrian (open questions that touch this contract)

**Q4. What exactly is a "scratch copy", and how are they deleted on the Dell?**
- What it is: whether stage trees, the `ci_fetch` download dirs, `swiftright-cache` and the macpkg copies count as scratch copies under X5, and how they are removed (A17c forbids deleting over SSH).
- Why my recommendation: define a scratch copy as any copy of repo source, stage tree or build output outside the primary checkout and the gate snapshot; log files under `/Volumes/D/scratch` stay; delete by one Adrian-approved sweep (Recycle Bin on the Dell, `trash` on the Mac), then stop creating them. Derived from the digest's Q4.
- Evidence for and against: for, A26/A36 already forbid extra stage trees and X5 says delete; against, A17c, A26 and the permanent-delete hook, plus the lane itself needs `product-stage` on the runner (ephemeral, so no residue) and on the Dell for local runs (`stage-product.py:17`), and `cache_paths.py` already moves rather than deletes.

**Q5. May run roots live on the internal disk?**
- What it is: the Mac run root `~/Library/Caches/SwiftRightFactory/run/<lane>/` (2 GB cap) is internal; A26 puts the internal disk out of bounds; A37 says run from a capped internal directory (D34).
- Why my recommendation: one explicit exemption for the capped run root, since launching from `/Volumes/D` triggers TCC prompts (A5); everything else stays on `/Volumes/D`.
- Evidence for and against: for, A5, A7, A10, A37; against, A26 and the digest's note that the Dell C: is out of bounds too.

**Q7. Does pinned issue #83 stand, given A25?**
- What it is: whether the pre-push hook of #83 rule 2 is retired (D31).
- Why my recommendation: amend #83 to "broker builds everything, checks run locally before building, CI fallback only" and drop the hook; the contract then cites the amended text.
- Evidence for and against: for, A25 is later and locked (`decisions.md:2326`); `GATE-CONTRACT.md:37`; against, #83 says "do not drop it" and was lost twice before, and this repo has no hook.

**Q8. Do the N=20 pair sweeps run locally on both hosts (A24/A29) or stay in Actions (A6)?**
- What it is: where long sweeps and regressions run (D30).
- Why my recommendation: keep the Actions lane for N=20 and regressions and run single-case iteration locally through the gate; write the split into section 1. The Mac may not be used while he works (A4) and the Dell is shared.
- Evidence for and against: for local, A24 and #83 rule 3 ("unless local would take longer than CI"); against, 241 runs in a week (section 9), the 132-minute full matrix, the Mac reserved by A4, and the runner's Hyper-V display versus the 240 dpi the gates were fitted at (H17; the explicit render scale now removes that constraint, which weakens the H17 argument).

**Q9. (Open placement question, not an A22 conflict: A22 does not bind SwiftRight itself.) Should the factory tooling have a RightKit owner or an expiring exception?**
- What it is: whether the factory tooling (sharding, staging, fetch, renderer pin) needs a RightKit owner or an expiring exception (section 2 CONFLICT).
- Why my recommendation: treat SwiftRight as the platform owner and file the CI sharding and artifact-fetch tooling as RightKit add-on candidates under expiring exceptions.
- Evidence for and against: for, A22 text and four contracts recording "no RightKit owner"; against, SwiftRight is a platform not an app and the tooling is specific to its renderer pins.

**Q12. Host changes the proofs need (Mac test user, Dell logon, Hyper-V).**
- What it is: a Mac test user lets the Mac side run locally without using his screen (A4, D35).
- Why my recommendation: one time-boxed go for the Mac test user if local Mac pair runs are wanted; otherwise keep the Mac side CI-only.
- Evidence for and against: for, A4 and the 12-minute single-case runs; against, agents must not create OS accounts and the runner already supplies a clean Mac.

**Q15. (Not applicable to SwiftRight itself, `decisions.md:2342-2346`.) Does an app built on SwiftRight draw its parity table from these pair results?**
- What it is: whether this subsystem produces the parity table (D36).
- Why my recommendation: one table in the repo, generated from `proven-controls.json` and the pair results, with a column for Mac value, Windows value, differs, why, owner, issue.
- Evidence for and against: for, A28 is his explicit ask; against, the pairs already measure per case and a hand-kept second table would drift (D2 shows the ledger already drifts).

Q1, Q2 and Q3 (M22, E19, per-OS versioning) are not applicable to SwiftRight itself per `decisions.md:2342-2346` and are closed for this document; they bind apps built on it.

### Gaps not fixed by this document

- No decision exists that says when a Windows pair is "done": N, which renderer, which stage. `docs/sr1-status.md` states results per block; the lane never checks them.
- Real-GPU rendering is untested in CI (Hyper-V video, software). `decisions.md:204-207`: "The Dell keeps periodic real-DPI runs"; no schedule or record of such a run was found in this review.
- Mac reference and Windows capture run on different physical hosts; the Mac reference is regenerated every run (no stored golden), so a Mac OS change moves the reference silently (D14).
- `swiftright-ci`'s Rust path (`render/`) is built and tested in `render-windows.yml` (success on 8 of the last 10 runs; failures 39822328656 and 39818045598); this contract does not cover its test content.

### Recommended invariants (advisory; none adopted by Adrian)

This is a recommendation list for the owner of the lane. Nothing below has been approved; rules 1 and 3 are proposals that need Adrian (Q8 for where the lane runs).

1. **Proposal, needs Adrian (Q8):** a pair run happens on every push that changes `packages/**`, `probes/sr0-s/fresh-runtime/**`, `render/**`, `factory/tools/**` or a case, at least for a regression list (the 40-case `regressionN3` exists only as pipeline-relative JSON in `ci-case-lists.json`; it must first become a `ci-lists/*.txt` file with repo-relative paths, since `cases_file` cannot read the JSON), and a full-matrix run is dispatched on a schedule. A missed window is visible.
2. A run's verdict is recorded in the repo within the same working session: `ci_fetch` is run (or replaced by a workflow step that commits the compact record), and a passing confirmation is recorded the same way as a failure.
3. **Proposal, needs Adrian (no recorded source):** a tolerance is a record with: the run id that measured it, the measured numbers, and a margin; `hazeTolerance` carries `hazeReason`; a tool checks both; a change to a tolerance is reviewed by someone other than the author of the code it excuses.
4. The renderer pin is one table, every label has a committed DLL, `factory/renderers` is on the Windows job's sparse-checkout list so the committed copy is actually used (F1/D8), the workflow default names a label whose DLL the runner can see, and `plan` rejects an unknown label and a label older than the product's required ABI.
5. The result line says which gate decided (`pixels`, `semantic`, or `both`).
6. The scale guard is strict in CI; every host under `factory/pipeline` is scanned by the plan guards, not only `blocks-*`.
7. A step that can hang has a timeout; a download step retries once.
8. Environment (runner image version, driver, macOS build) is compared with the previous green run and a change is a visible event before any pixel judgement.

### Adding a new control, end to end (as the code works today)

1. **Source of the control.** Implement it in `probes/sr0-s/fresh-runtime/Sources/SwiftRightRuntime/` (and the host or renderer if needed) with a unit test (commit 90d5045dd added `Canvas.swift` and `CanvasTests.swift`). A renderer feature also needs a new renderer pin (step 6).
2. **Case directory.** `factory/pipeline/sr1-controls/<block>/<case>-v1/` with `mac-source/Sources/MacHost/{CaptureHost,Witness}.swift`, `package/Package.swift`, `package/Sources/FactoryProbe/{main,FactoryViewport,Witness}.swift`, and `pair.json`. The two `Witness.swift` files must hold the same view (`#if os(Windows)` header, as in `make_pass3_cases.py:10`). Copy a nearby case (for example `swiftui.progress/progress-determinate-v1`, the template `make_pass3_cases.py` uses). The Windows host must pass `renderScale: factoryRenderScale` (2.5 or `@@CAPTURE_SCALE@@`) and parse `--factory-capture-lease-seconds=`; the Mac host must include `ScalePin.` so it prints `MAC_ENV`.
3. **pair.json.** Declare `steps` (Windows) and the same inputs in `macArgs --steps`, `phaseShots` for each `shot`, `excludeRects` for glyph regions (text is never pixel-gated), the deciding gate keys, and a provisional `edgeAATolerance` with a `reason`. Mark it provisional in the commit message (the practice in `#82`).
4. **CI list.** Add `factory/pipeline/ci-lists/<name>.txt` with the case path and a comment naming the issue and the renderer label.
5. **Commit and push to `master`.** The runner builds from the pushed commit (`git archive HEAD`); a list file or case that is not pushed does not exist on the runner (run 39753507956 failed `plan` for that reason).
6. **Renderer.** If the control needs renderer changes: push under `render/**`; `render-windows.yml` builds `swiftright-render-<sha>`; add a `RENDERERS` entry (run id, artifact, sha256) and commit the DLL to `factory/renderers/<label>/` with a `SHA256` sidecar before the 14-day expiry.
7. **Dispatch.** `workflow_dispatch` of `factory-pairs` with `cases_file`, `runs` 3, and the `renderer_label` typed (the default is 0.10).
8. **Read the result.** Job logs, then `python3 factory/tools/ci_fetch.py <run-id>` to bring `runs/<ts>/` and `results.jsonl` rows local.
9. **Fit and confirm.** If the pair differs only on edges, set the tolerance from the measured `report.json` (`pair.py --recompare <runs/ts>` re-judges the stored captures), commit, dispatch again; the confirming run must pass at N=3.
10. **Record.** Update `docs/sr1-status.md` with the case, run ids and measured numbers; run `python3 factory/tools/proven-controls/generate.py` and commit `docs/proven-controls.json`; `git add -f` the `runs/<ts>` directory if the evidence must outlive 30 days.
11. **Review.** Oracle (or another independent reviewer) reads the pair; nothing requires it today.

Steps 4, 7 and 10 are manual and unenforced; steps 3 and 9 are the defects D4 and D5.

### Proof journeys required on installed or runner builds

Run these from a clean `master` checkout; each is read from the GitHub run and the fetched `runs/` tree, not from a unit test.

1. **Round trip of one existing control** (type the renderer label; the default stops resolving on 2026-10-31): dispatch `factory/pipeline/blocks-37-38/swiftui.slider/click-track-v1` (the plan requires the repo-relative path) at N=3 with an explicit label; expect `report.json` `fail 0`, `build.json` scale guard `OK`, Windows `HOST_SCALE_GUARD ... PASS`; `ci_fetch` appends exactly one row with `runnerRunId`.
2. **Negative control still fails**: dispatch the three `f-path` `neg-*` cases; each row `expectFail true`, `controlRows.allFail true`, `exit 0`.
3. **Unpinned host fails**: copy a case, remove its `ScalePin` use, dispatch; expect the run to fail (today it passes with `UNREPORTED`; this is the proof D6 is closed).
4. **Unknown renderer label**: dispatch with a typo; expect `plan` to fail before any runner installs Swift (today it fails inside the Windows job, D8).
5. **Committed DLL is used** (can run now): after 2026-10-29T13:26Z, when the renderer-0.9-925df9f3 artifact has expired, dispatch a one-case list with `renderer_label renderer-0.9-925df9f3`; expect the `DLL:` env line to point under `factory/renderers/` (today it points under `D:\a\_temp\renderer` and the step fails on the expired artifact). Repeat for the default label after 2026-10-31T01:44Z.
6. **Stale ledger**: after a passing dispatch, confirm `results.jsonl` and `proven-controls` reflect it without a manual step (D2).
7. **Hang**: a hosted runner offers no operator control over `download.swift.org`, so prove D12 by reading the fixed workflow: the installer and `swift build` steps carry `timeout-minutes` and the download retries; then replay the slow-install log of run 39753695320 against the new limits (inferred; no live reproduction is possible).
8. **Environment drift**: record the runner image and Hyper-V driver of the last green run and the new run; expect a logged comparison (D14).
9. **Regression catch**: on a case with no `hazeTolerance` and no `excludeRects` over the changed region, introduce a 1-level colour change on a flat (out-of-band) region of a runtime-drawn view in a case whose verdict is `exact` (an in-band change would be accepted by the edge gate); expect the lane (on push, rule 1) to fail the case; then the same change in a case whose `edgeAATolerance` is 160 and report whether it is caught (D4).
10. **Full matrix**: dispatch with `cases_file` `factory/pipeline/ci-lists/blocks-1-20-closure.txt` (128 cases, N=3) at HEAD with renderer 0.14 and record the pass count separately for the 216 declared cases and the 42 default-gated directories without `pair.json`, the wall time (expect about 130 min) and the run id in `docs/sr1-status.md`.
