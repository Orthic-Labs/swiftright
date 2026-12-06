# IME composition over TSF and our own candidate list (advisory subsystem reference)

Status: ADVISORY REFERENCE, not a governing or Legion-governed contract (no `legion run` chain). Adrian, 2026-10-29 (`/Volumes/D/claude/decisions.md:2342`, relayed, not independently read from the transcript): "Swiftright isn't an app and should never have been work through a contract there; though a contract there might be helpful". SwiftRight is not an app: app-scoped RightKit rules bind apps built on it, not this subsystem. Draft for adversarial review, 2026-10-29. Issue: Orthic-Labs/swiftright#45 (read with `gh issue view 45 --comments`; the comments are not numbered, they are cited here by their date and opening words).
Scope: the Windows renderer's IMM32 composition path, the opt-in TSF text store (`render/swiftright-render/src/tsf.rs`), our own candidate list (`cand.rs`, `cand_popup.rs`, the UIA part of `ax.rs`), the `view.rs` glue (caret, `WM_SWR_*` messages), and the env gates `SWIFTRIGHT_IME_TSF`, `SWIFTRIGHT_IME_UILESS`, `SWIFTRIGHT_IME_SYSTEM_CARET`, `SWIFTRIGHT_IME_FOLLOW_MODE`, `SWIFTRIGHT_IME_UILESS_PICK`.
Source of each fact: `file:line` in the working tree on 2026-10-29 (branch master, HEAD 2a338b037), or a named log under `probes/sr0-b/native-interaction/out/` (called `out/` below), or a quoted decision. Anything I could not prove from those says "(inferred)". Rows that rest only on GitHub issue comments or git history (not files in the tree) are labelled "issue-sourced" or "history-sourced": they cannot be re-checked from the working tree alone.
Method note: I read the five source files and the logs; I ran no build, test, cargo or Dell run. CI run ids were read with `gh run view` / `gh run list` on 2026-10-29. Revision 5 (2026-10-29) answers the independent Oracle review `/Volumes/D/scratch/review-ime-tsf-candidate.md` (F1-F9, M1-M7) and applies Adrian's "SwiftRight is not an app" decision. Revision 4 added the owner-decisions pass (section 11, with the Adrian decisions digest `/Volumes/D/scratch/swiftright-decisions-digest.md`). Revisions 2 and 3 (2026-10-29) answer the two Muse Wonder Full reviews (`/Volumes/D/scratch/muse-ime-tsf-candidate.out`, rounds 1 and 2); every cited line was re-read against the current source. Severity basis (stated once): S1/S2/S3 below assume the gates ARE ON, because with the gates off none of the TSF or own-list code runs (see 1.3); the two IMM32-path rows (D39, D15 partly) are the exceptions and say so.

## 1. Purpose and the owner's decisions

### 1.1 What this subsystem is for

A SwiftUI app on Windows hosts text fields in the SwiftRight renderer (a GPUI 0.2.2 window). A person typing Japanese through the Microsoft IME needs three things to work: composition text shown in the field, the IME's candidate list shown next to the caret, and that list staying next to the caret when the app's layout moves the field. The first two work on the default IMM32 path. The third does not: the open candidate list stays where it opened (issue #33, #45). #45 is the work to fix that.

The fix in the tree is two opt-in layers:

1. TSF text store. We implement `ITextStoreACP` ourselves so the IME talks to us instead of to GPUI's IMM32 handlers (`tsf.rs:1-11`).
2. Own candidate list ("UI-less" mode). We answer the IME's `BeginUIElement` with `pbShow = FALSE`, so the system list is hidden, read the candidates from `ITfCandidateListUIElement`, and draw our own popup that we place at the caret on every layout (`tsf.rs:1076-1093`, `view.rs:1530-1605`).

Both are OFF by default (section 4, section 8).

### 1.2 Owner decisions that govern it

All rows are in `/Volumes/D/claude/decisions.md`.

| Date | Decision (quoted) | Line |
|---|---|---|
| 2026-10-19 | "drop for SR0; SR1 owns the TSF ITextStoreACP route (outline b)." Reason given: applying the held patch "reopens the renderer and every tuple 12 member bound to it, for an author-estimated ~25% chance of effect". | decisions.md:1573 (heading), 1574-1576 (body) |
| 2026-10-21 | #33: "IMM path kept, TSF store held, issue closed as accepted limit." Astra chose option A. "Shipping TSF would add about 800 lines and untested risk with no gain for #33." | decisions.md:1821 (heading), 1822 (body) |
| 2026-10-21 | #33: "moving the IME candidate window ourselves rejected". Astra rejected `SetWindowPos` on the explorer-hosted candidate window: "Uniqueness, proximity and visibility timing do not prove the window belongs to this composition, and an asynchronous move can act on stale state." | decisions.md:1825 (heading), 1826 (body) |
| 2026-10-23 | "#45 TSF stays opt-in (SWIFTRIGHT_IME_TSF / UILESS default off)". "do not default TSF or the own candidate list on yet." Approved by: lead (standing rule: decide, do not ask). | decisions.md:1920 (heading), 1921 (body) |
| 2026-10-23 | "#45 R7 gate result (supersedes the earlier 'stays opt-in' evidence)": ime-f7-tsf 10/10 runs 19 pass / 0 fail on a quiet desktop. "Still opt-in (default off) until the other-TIP fallback matrix is run; own candidate list (UILESS) also needs Narrator speech + per-monitor DPI." | decisions.md:1923 (heading), 1924 (body) |

Issue #45 rows that bind the design (issue-sourced: GitHub comments, dates are the comment dates, all 2026; not verifiable from the tree):

- 22 Oct, "reference host (Edge ...)": Edge's open list moves down with the field. So "this is NOT an IME limit". This reverses the premise of the 21 Oct #33 decision.
- 22 Oct, "UI-less spike works": drawing our own list is feasible; "Decision needed: schedule it now or keep #45 as a documented limit". The issue does not record who scheduled it; the later steps were built anyway (commits f6d7a9c02 onward).
- 22 Oct, "step-0 gate R1 PASSED": "key handling stays with the IME (Mac-parity) and the overlay only has to draw and place."
- Last comment, "What is left on #45": Narrator speech, per-monitor DPI, and "Default-on: ... the own candidate list stays opt-in until (1) and (2) are checked."

### 1.3 Contract in one paragraph (what we promise, what we do not)

With the gates unset (the shipped state), the IMM32 path is unchanged, and an open candidate list does NOT follow a layout move (the `out/native-ime-f7live-tuple13.txt` family of runs fails exactly one check, `candidate-window-follows-layout-move`; section 9.1). With both gates set on a Windows machine with the Microsoft Japanese IME, the measured record is: the list is drawn by us and followed a 60 px layout move in every F7live run that checked it; it flipped above the caret near the work-area bottom in `flip-flip-b` (the predecessor `flip-flip-a` failed its first, wrong, expectation); it was exposed to UIA in `uialist-uia-a`; in `clickpick-click-c` the check passed, but only from the renderer's own `tsf_composition event=end` line: the same run's field read still showed `marked=[??]` after the pick, as in the failing `clickpick-click-b`; the earlier `click-a` failed too. The field is therefore not proven committed in either run (section 9.3 F2, D5). That state has been measured only on one Dell, one IME, one monitor, from staged (not installed) builds.

Not promised (explicitly out of scope today): reconversion, clause (bunsetsu) resizing and function-key conversions that need a ranged selection, display attributes or hit-testing. The store collapses ranged selections, offers no display attributes and does not implement `GetACPFromPoint` (D11); none of these features was exercised in any log, so their behaviour with TSF on is unknown.

## 2. Components and boundaries

### 2.1 Who calls whom

```
Swift host  --C ABI (ime_* callbacks, swiftright.h)-->  view.rs host bridge (with_ime)
                                                          ^   |
GPUI 0.2.2 window (HWND, subclassed by ime_subclass_proc) |   | tsf_host_* (view.rs:1311-1431)
                                                          |   v
Microsoft IME (TIP) <==TSF COM==>  tsf.rs  TextStore (ITextStoreACP + ITfContextOwnerCompositionSink)
                    <==TSF COM==>  tsf.rs  UiSink (ITfUIElementSink)  -- CandState --> view.rs cand_refresh
                                                                             |-> cand_popup.rs CandPopup (owned Win32 window, Direct2D)
                                                                             |-> ax.rs AxCand (UIA ListBox "Candidates")
```

| Edge | Interface | Where |
|---|---|---|
| Host text bridge | C ABI callbacks `ime_get_selection`, `ime_get_marked`, `ime_copy_text`, `ime_replace`, `ime_replace_and_mark`, `ime_unmark`, `ime_caret_bounds`; UTF-16 offsets; caret rects in client physical px | `view.rs:1311-1431`; callback signatures in `render/swiftright-abi/include/swiftright.h:250-283`. Precondition: every callback except `drain` is OPTIONAL (`swiftright.h:223`), so a host may leave `ime_*` null (D43) |
| Non-reentrancy | `with_ime` + `host_active()`; at most one host callback at a time (`HOST_ACTIVE`) | `rt.rs:430-458`, used by `tsf.rs:236,358,1365` |
| TSF store | `ITextStoreACP` (several methods are E_NOTIMPL or no-ops, see 2.3) + `ITfContextOwnerCompositionSink` | `tsf.rs:285-752` |
| IME UI | `ITfUIElementSink` advised on the thread manager through `ITfSource`; element read through `ITfUIElementMgr::GetUIElement` as `ITfCandidateListUIElement` (+ `ITfIntegratableCandidateListUIElement` for number visibility, + `ITfCandidateListUIElementBehavior` for select/finalize) | `tsf.rs:758-782, 1049-1115, 997-1047, 875-908, 1173-1182` |
| Active TIP id | `ITfInputProcessorProfileMgr::GetActiveProfile`, called through a hand-written vtable slot 10 because the crate gates the struct behind a feature we do not enable | `tsf.rs:949-995` |
| Window messages (all `WM_APP`+offset, posted, handled in the subclass) | `WM_SWR_PAINT` +0x5A1 (pace.rs), `WM_SWR_MODAL` +0x5A2 (`view.rs:212`), `WM_SWR_TSF` +0x5A3 (`tsf.rs:37`), `WM_SWR_CARET` +0x5A4 (`view.rs:1821`), `WM_SWR_CAND` +0x5A5, `WM_SWR_CAND_PICK` +0x5A6, `WM_SWR_CAND_WHEEL` +0x5A7 (`tsf.rs:42-46`) | `view.rs:1906-1958` |
| Popup window | Class `SwiftRightImeCandidates`, `WS_POPUP` owned by the render window, `WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW`, `WM_MOUSEACTIVATE` -> `MA_NOACTIVATE`; Direct2D HWND render target; DWM rounded corners | `cand_popup.rs:609-662, 534-575` |
| UIA | AccessKit nodes in the reserved id range `u64::MAX-0xFFF ..`: ListBox "Candidates" (+0), polite live label (+1), ListBoxOption per row (+16+row, max 64) | `ax.rs:87-190` |
| Pure geometry | `place` and `CandState` are used in production (`view.rs:1568`, `tsf.rs:1038`). `hit_row` and `popup_width` are dead code kept with tests: production uses `hit_client`, `clamp_width` and `measure` in `cand_popup.rs:116-121, 225`; their only callers are the tests at `cand.rs:193-218`. Their tests prove nothing about popup behaviour. No Win32 in the file | `cand.rs:17-98` |

### 2.2 Pins

`windows = "=0.61.3"` with `Win32_UI_TextServices`, `Win32_UI_Input_Ime`, `Win32_Graphics_Direct2D`, `Win32_Graphics_Dwm`, `Win32_UI_HiDpi` and others; `windows-core = "=0.61.2"` (needed by the `implement` macro) (`render/swiftright-render/Cargo.toml:32-34`). The whole crate is `#![cfg(windows)]` (`src/lib.rs:9`).

### 2.3 What the store does and does not implement

| TSF method | Behaviour | Line |
|---|---|---|
| `RequestLock` | Grants synchronously when no lock is held and the host bridge is idle (also for async requests); else sync request returns `TS_E_SYNCHRONOUS`; else queues (`TS_S_ASYNC`) and posts `WM_SWR_TSF` | `tsf.rs:350-373` |
| `AdviseSink` / `UnadviseSink` | Requires `riid == ITextStoreACPSink`; stores the sink and mask; unadvise clears sink, mask, pending lock and logs `tsf_unadvise_sink` | `tsf.rs:329-348` |
| `QueryInsert` | Echoes the test range back; only rejects negative or reversed ranges | `tsf.rs:379-399` |
| `GetStatus` | `dwStaticFlags = TS_SS_NOHIDDENTEXT`, dynamic 0 (never read-only) | `tsf.rs:375-377` |
| `GetSelection` / `GetText` / `GetEndACP` | read through the host callbacks; need a lock | `tsf.rs:401-429, 472-511, 665-671` |
| `SetSelection` | A non-collapsed range is collapsed to its END and `tsf_set_selection_collapsed` is logged | `tsf.rs:431-470` |
| `SetText` / `InsertTextAtSelection` | `TextStore::edit`: inside a composition re-marks the merged range, else commits | `tsf.rs:291-324, 513-524, 552-596` |
| `GetTextExt` | caret rect from the host (union of both ends), client to screen, never clipped | `tsf.rs:681-710` |
| `GetScreenExt`, `GetWnd`, `GetActiveView` | client rect in screen px, our hwnd, view cookie 1 | `tsf.rs:673-675, 712-725` |
| `GetACPFromPoint`, `GetFormattedText`, `GetEmbedded`, `InsertEmbedded`, `InsertEmbeddedAtSelection` | `E_NOTIMPL` | `tsf.rs:526-532, 542-550, 598-607, 677-679` |
| `QueryInsertEmbedded` | returns `BOOL(0)` (embedding refused), not `E_NOTIMPL` | `tsf.rs:534-540` |
| Attribute requests | accepted, return nothing (no display attributes are ever offered) | `tsf.rs:609-663` |
| `OnStartComposition` / `OnEndComposition` | sets `composing`; on end unmarks the host text (commits it) | `tsf.rs:728-752` |
| `OnUpdateComposition` | no-op | `tsf.rs:737-739` |

### 2.4 RightKit owner

Open placement question, not a conflict (RULE 6, RULE 14; D48): A22 binds non-product code in an app, and SwiftRight is not an app. Whether a Windows IME/TSF add-on should be RightKit-owned is left to the lead; no catalogue entry or ownership row exists. Current state: none. `rustright owns ime` and `rustright owns text-input` both answered "No matching RustRight capability" (run 2026-10-29 on the Mac). The only ownership position the tree records for this code is the renderer crate itself; this subsystem is non-product platform code inside it, which A22 says needs an approved, expiring exception if it stays outside RightKit (none found; not required while SwiftRight is not an app). Literal output of both commands: `No matching RustRight capability. Try a capability name from the session ownership index.` The only RightKit crate in the renderer is `rightkit-logs = "=0.3.0"` (`Cargo.toml:38`), used by `trace.rs:318` (`RotatingTextWriter`) for the performance trace file only; it is the §7 trace channel and carries none of this subsystem's `tsf_*` lines. So: no RightKit IME or text-input owner, and no RightKit setting for it.

## 3. State and authority

| State | Stored in | Who may change it |
|---|---|---|
| `enabled()`, `uiless()` | process-global `OnceLock<bool>`, first call decides for the life of the process (`tsf.rs:80-90`) | Only the process environment at launch. No Settings entry, no ABI call. |
| `sys_caret_enabled()` | `OnceLock` (`view.rs:1814-1817`) | Same. |
| `SWIFTRIGHT_IME_FOLLOW_MODE` | NOT cached: `std::env::var` on every `layout_changed()` while composing (`tsf.rs:1403`) | Environment, live. |
| TSF objects (thread manager, document manager, context, `State`) | `thread_local` `TSF`, `CUR`, `UIMGR` on the UI thread (`tsf.rs:1131-1139`) | UI thread only; created at the first focused field (`tsf.rs:1298-1313`), released at `WM_DESTROY` (`tsf.rs:1421-1427`). |
| `FAILED` | thread-local; set on any init failure, never retried until the window is destroyed (`tsf.rs:1138, 1308-1312`) | `init`. |
| Composition truth | The host app's text field (model), reached only through `tsf_host_*`. The store's own `State` holds the sink and its advise mask, the granted and pending lock flags, `hwnd`, `node`, `last_snap`, `Known { sel, len, hash }`, and the flags `composing`, `associated` and `cand_open` (`tsf.rs:131-147`). `cand_open` is a write-only dead field (set at `tsf.rs:776, 1107`, never read); popup visibility uses the function `tsf::cand_open()`, which tests `UILESS_ID` (`tsf.rs:826`). | The IME through the store; the host app by its own edits (detected by `notify_host_changes`, `tsf.rs:249-280`). |
| Candidate list | `UILESS_STATE` (`CandState`) thread-local; copied into `ax::CAND` (a `Mutex`) for UIA (`tsf.rs:786-801`, `ax.rs:110`, `view.rs:1466-1473`) | `UiSink` callbacks write it; `cand_refresh` reads it. |
| Popup | `POPUP` thread-local in view.rs; `GEOM`, `HOVER` thread-locals in cand_popup.rs (`view.rs:1457-1463`, `cand_popup.rs:495-500`) | UI thread. |
| Which text field has IME focus | `IME_NODE` atomic (declared `rt.rs:160`), stored by the transaction-commit path as `focus` only when the focused node is editable AND not disabled, else 0 (`lib.rs:497-505`) | Host. `tsf::sync` follows it, but only from the paint hook (`view.rs:1119 -> 1756-1760`). |

Authority rules in the code:

- The store is the single owner of the window's input while `associated` (a text field has IME focus). GPUI's `WM_IME_STARTCOMPOSITION/ENDCOMPOSITION/COMPOSITION` are dropped in the subclass then (`view.rs:1968-1973`, logged as `tsf_imm_msg_dropped`, first 400 only).
- IMM32 composition/candidate forms are not set while associated (`view.rs:1888-1891`), because setting them ended the TSF composition at every caret move (comment cites Dell run ime33-tsf2; `out/native-ime-f7live-ime33-tsf2.txt` shows 9 fail).
- The IMM context is NOT removed. `tsf.rs:1210-1212` says it is kept so IMM open/conversion status still maps to the TSF compartments. This contradicts the module header (`tsf.rs:6-7`: "its IMM context is NULL") and the design note (section 6.2).

## 4. Lifecycle and every timer, limit and env gate

### 4.1 Env gates (all read from the environment of the process that loaded the renderer, i.e. the Swift host)

| Gate | Value that turns it on | Default | Effect | Read |
|---|---|---|---|---|
| `SWIFTRIGHT_IME_TSF` | exactly `1` | off | TSF store owns composition; IMM composition messages dropped while a field is focused | `tsf.rs:80-83`, `view.rs:2003-2006` (prints `tsf_enabled env=SWIFTRIGHT_IME_TSF` once per `install_ime_subclass` call, i.e. per window) |
| `SWIFTRIGHT_IME_UILESS` | exactly `1`, and only with `SWIFTRIGHT_IME_TSF=1` | off | System candidate list hidden (`pbShow=FALSE`), own popup drawn | `tsf.rs:87-90` |
| `SWIFTRIGHT_IME_SYSTEM_CARET` | exactly `1` | off | CONFLICT with A27 (RULE 5; D47): proven-ineffective experiment kept in a shipped renderer. Invisible Win32 caret at the composition caret, moved from `WM_SWR_CARET`; works on BOTH the IMM and the TSF path (`place_ime_windows` calls it, `view.rs:1886`) | `view.rs:1814-1817` |
| `SWIFTRIGHT_IME_FOLLOW_MODE` | exactly `recreate` | unset | CONFLICT with A27 (RULE 5; D47): experiment/dev-control code in a shipped renderer. After `OnLayoutChange(TS_LC_CHANGE)` also sends `TS_LC_DESTROY` then `TS_LC_CREATE` (experiment) | `tsf.rs:1403-1407`; the harness sets it from `<Base>\ime-follow-mode.txt` (`probes/.../scripts/native-common.ps1:76-77`) |
| `SWIFTRIGHT_IME_UILESS_PICK` | an integer row | unset | CONFLICT with A27 (RULE 5; D47): diagnostic code in a shipped renderer. Diagnostic: 2 s after the first `BeginUIElement` that resolves to a candidate list (once per process: `PICK_ARMED`, `tsf.rs:49, 1084`), a background thread posts a pick of that row | `tsf.rs:860-873` |

`SWIFTRIGHT_IME_TSF`, `_UILESS` and `_SYSTEM_CARET` are enabled only by exactly `1` (`== "1"`; `true`, `on`, `"1 "` do not enable them). `_FOLLOW_MODE` needs exactly `recreate` (`tsf.rs:1403`). `_UILESS_PICK` is parsed as a trimmed `usize` (`tsf.rs:862`), so `" 2 "` works and a non-number silently disables it. CONFLICT with A27 (D47) for the diagnostic gates only: they are read in a shipped renderer with no qa-feature guard. The two user-facing gates (`_TSF`, `_UILESS`) are a product opt-in, not dev control; whether an env-only opt-in is acceptable is Q10. No gate has an installed-build switch (no Settings key, no ABI flag, no registry); the harness sets them in the driver's environment (`probes/sr0-b/native-interaction/scripts/drive-ime.ps1:37-39`). Historical search (2026-10-29, before this contract and before sibling contracts such as `docs/contracts/test-harness.md` (env names today at lines 127, 267, 315) existed or mentioned the names), `grep -rIl SWIFTRIGHT_IME . --exclude-dir=out --exclude-dir=.git --exclude-dir=target --exclude-dir=node_modules`: only drive-ime.ps1, native-common.ps1, Cargo.toml (comment), tsf.rs, view.rs and the two held-patch files. The claim I stand behind now is narrower: no setter exists under `render/` or in the harness scripts; A later search of `packages`, `examples`, `factory` and `scripts` finds no `SWIFTRIGHT_IME` string, so no in-repo Swift host sets it either. `SWIFTRIGHT_IME_UILESS_PICK` has no setter in any script (drive-ime.ps1 sets only SYSTEM_CARET, TSF, UILESS; native-common.ps1 only FOLLOW_MODE); how it was set for the pick experiments is not located. A host that sets the variable itself before loading the renderer can enable the gates, but that is unsupported and undocumented.

### 4.2 Limits and timers

| Item | Value | Where |
|---|---|---|
| Capped log budget | 600 lines per process, never refilled | `tsf.rs:92-107` |
| IMM message log cap | first 400 `ime_msg` / `tsf_imm_msg_dropped` lines (shared counter) | `view.rs:1969, 1983` (`IME_MSG_LOGS`) |
| Async lock grants merged | up to 8 per flush | `tsf.rs:228` |
| Rows read per page | at most 9 strings (`first.saturating_add(9)`) | `tsf.rs:1024` |
| UIA rows | at most 64 (`CAND_MAX_ROWS`), but production strings are already capped at 9 per page, so this limit never binds | `ax.rs:98`, `tsf.rs:1024` |
| `GetText` buffer | 4096 UTF-16 units, retried once at the length the host reports if that length is under 2^22 (4,194,304 units, about 8 MiB). A field of 2^22 units or more is NOT retried: the first 4096 units are returned as if complete (D37) | `view.rs:1337-1358` |
| Popup row height / padding / width | 24 / 4 / clamped 120..600 logical px, times scale | `cand_popup.rs:86-118` |
| Popup gap / left offset | `round(2*scale)` / `round(8*scale)` | `cand.rs:63, 77` |
| Diagnostic pick delay | 2000 ms | `tsf.rs:866-871` |
| IME first composition after idle | about 3 s late (measured, section 9.4) | issue #45, comment "R7 gate met for TSF mode"; `out/native-ime-f7-tsf-r7g-1.txt` |
| TSF lock flags | `TS_LF_SYNC` 1, `READ` 2, `READWRITE` 6 | `tsf.rs:51-53` |

There is no timer or watchdog in the store. Nothing times out a stuck composition or an open candidate element.

### 4.3 Lifecycle

1. Window created: `install_ime_subclass` (`view.rs:2002-2008`).
2. First paint after a field gains IME focus (`IME_NODE != 0`): `tsf::sync` -> `init` (COM STA init, thread manager `Activate`, document manager, context with our store, `Push`, advise the UI element sink) (`tsf.rs:1145-1197`). Failure stages are `threadmgr`, `activate`, `documentmgr`, `context`, `push`; any failure sets `FAILED` and leaves IMM untouched (`tsf_init_failed`).
3. Focus on a field: `associate` = `AssociateFocus(hwnd, dm)` + `SetFocus(dm)` (`tsf.rs:1201-1214`); the `AssociateFocus` result is only logged (`tsf_associate hr=`) and the `SetFocus` result is discarded, then `associated=true` is set whatever they returned (D20). Focus to another field: composition terminated, store told text/selection/layout changed (`tsf.rs:1321-1358`). Focus to none: `dissociate` = terminate composition, `AssociateFocus(hwnd, None)`, hide popup, destroy system caret (`tsf.rs:1216-1231`).
4. Composition: the IME calls `RequestLock`; we grant and it edits through `SetText`/`InsertTextAtSelection`; `OnStartComposition` ... `OnEndComposition`.
5. Candidate list: `BeginUIElement` (we set `pbShow=FALSE` in UI-less mode), `UpdateUIElement` on each change, `EndUIElement` (`tsf.rs:1076-1115`). `BeginUIElement` posts only when UI-less is on and the window is associated (`tsf.rs:1081, 1090`); `UpdateUIElement` and `EndUIElement` post only when the element id equals the tracked `UILESS_ID` (`tsf.rs:1097, 1108`); `EndUIElement` writes the dead `cand_open` flag for any id (no effect, see section 3) and clears the tracked state only for the tracked `UILESS_ID` (`tsf.rs:1107-1111`); the real crosstalk is that any candidate-list `Begin` overwrites `UILESS_ID` (`tsf.rs:1060-1062`). Each posted message is `WM_SWR_CAND`, coalesced to one in flight (`CAND_PENDING`, `tsf.rs:846-858`); the handler `cand_refresh` shows, moves or hides the popup (`view.rs:1940-1946, 1530-1605`).
6. Layout move while composing: `ime_replace_on_layout` (called at the end of every paint, `view.rs:1119`) returns early unless a field has IME focus (`IME_NODE != 0`, `view.rs:1762`), a composition is active (the store's `composing` when associated, else an IMM composition string, `view.rs:1766-1778`), a caret rect is available (`view.rs:1783`), the rect differs from the last remembered one (`view.rs:1789`) and a previous rect exists (`old.0 != i32::MIN`, `view.rs:1795`; the first rect of a composition is only remembered). Then it logs `ime_replace reason=layout` and calls `place_ime_windows`, `tsf::layout_changed` (OnSelectionChange then OnLayoutChange(TS_LC_CHANGE), Chromium's order, `tsf.rs:1384-1408`) and `post_cand_refresh` (`view.rs:1795-1801`).
7. Hide triggers for the popup: `WM_KILLFOCUS`, `WM_IME_ENDCOMPOSITION`, `WM_ACTIVATE`(inactive), `WM_SHOWWINDOW`(hide), `WM_SIZE`(minimised) (`view.rs:1955-1958`); element end; dissociate; teardown.
8. Teardown at `WM_DESTROY`: popup destroyed, thread manager deactivated, COM balanced (`view.rs:1933-1938`, `tsf.rs:1248-1279`).

The popup is NOT repositioned on a window move or DPI change: there is no `WM_MOVE`/`WM_WINDOWPOSCHANGED`/`WM_DPICHANGED` handling in the subclass or the popup (`view.rs:1906-1958`, `cand_popup.rs:7`: "the popup ignores WM_DPICHANGED"). See defect D7.

## 5. Failure modes

None of these paths shows the user any text. This subsystem has no user-visible message for any failure; the user's experience is "the list is in the wrong place" or "the list is missing" or "typing behaves as plain IMM32".

| Failure | What the user sees | Code behaviour | Retry/fallback | Log |
|---|---|---|---|---|
| TSF init fails (any of 5 stages) | Nothing; typing runs on IMM32 as if the gate were off | `FAILED=true`, IMM path untouched (`tsf.rs:1308-1312`) | None; not retried for this window | `tsf_init_failed stage=.. hr=0x..` (uncapped) |
| UI element sink advise fails | Our popup is never driven; with UI-less on, the system list shows (BeginUIElement is never answered) (inferred) | `ui_cookie` stays 0 | none | `tsf_ui_sink_failed hr=..` |
| TIP ignores `pbShow=FALSE` | Both the system list and ours show from `Begin` until the first `UpdateUIElement`: our refresh is posted at `Begin` (`tsf.rs:1090`) but suppression happens only at the first Update through `IsShown` (`tsf.rs:1097, 928-947`). If the TIP sends no Update, the double list persists for the element's life | `recheck_shown` sets `UILESS_IGNORED` at that first update | Ours hidden for that element once suppressed | `tsf_uiless_ignored id=..` / `tsf_uiless_hidden id=..` / `tsf_uiless_isshown_failed` |
| TIP honours `pbShow=FALSE` but gives 0 strings | NO candidate list at all (system list is hidden, ours has no rows) (inferred; the first `begin` of every MS IME element has count=0, then fills, see 9.2) | `cand_refresh` hides when `rows()==0` (`view.rs:1538-1542`) | none | `tsf_uiless ... count=0` |
| TIP honours `pbShow=FALSE` and `GetString` fails for some index | A row whose text is the literal `<err 0x........>` is drawn, announced by UIA and may be picked: the error text is pushed as a candidate string (`tsf.rs:1025-1030`; D38) | none | none | `tsf_uiless cand i=.. text=<err 0x..>` |
| Our popup window cannot be created (`ensure_window` false) | NO candidate list at all (system list is hidden) | `CandPopup::show` returns `()` and returns early (`cand_popup.rs:664-672`) | next show retries creation | NONE; `cand_refresh` still logs `tsf_cand show ...` and publishes the UIA list (`view.rs:1572-1603`) |
| Our popup window exists but the Direct2D target cannot be created or painted | A visible but BLANK (unpainted) popup window of the right size: `SetWindowPos(SWP_SHOWWINDOW)` and `visible = true` happen before the paint, and a paint failure only drops the render target (`cand_popup.rs:674-686`) | `paint_window` returns false, `hwnd_rt` dropped | the next show retries the target | NONE for the failure itself; `cand_refresh` still logs `tsf_cand show ...` and publishes the UIA list (`view.rs:1572-1603`) |
| Field of 2^22 UTF-16 units or more read by the store | IME sees only the first 4096 units as the whole text (D37) | `tsf_host_text` truncates without error (`view.rs:1352-1356`) | none | none |
| Host busy / no field when asked for the anchor | Popup stays where it was (stale) until the next event | `cand_anchor` None -> return (`view.rs:1547`) | next layout/list event | none |
| Host callback fails during `SetText` | IME gets `E_FAIL` | `edit` returns `E_FAIL` (`tsf.rs:320-322`) | IME decides | none (the failure itself is not logged) |
| Pick click when the list closed meanwhile | nothing | `tsf_cand pick ... skipped=no_open_list` / `row_out_of_page` | none | those lines |
| Pick click while composition ended but the list is still tracked | Enter is typed into the focused window (inferred, D5) | `cand_pick` always calls `send_enter()` after `SetSelection` (`tsf.rs:903-907`) | none | `tsf_cand pick ... enter_sent=N` |
| Synchronous lock request while host busy | IME told `TS_E_SYNCHRONOUS` | `tsf.rs:364-367` | IME may retry async | `tsf_lock sync_denied` (capped) |
| Capped log budget exhausted | Not user-visible; diagnostics silently stop | `tsf_log_capped` no-ops after 600 | none | none |
| Non-Japanese or no composing IME with TSF on | Typing reaches the field unchanged; no composition starts | measured | n/a | `out/native-ime-f7live-plain-plain-b.txt` 8/8 |

## 6. Compatibility

### 6.1 Platforms and versions

- Windows only (`#![cfg(windows)]`, `lib.rs:9`). Mac and Linux builds do not contain this code. `cand.rs` is pure Rust and its 14 tests run on any host, but the module is declared inside the Windows-only crate (`lib.rs:24-26`), so in practice only the Windows CI job compiles it.
- Verified IME: Microsoft Japanese IME, TIP CLSID `{03B5835F-F03C-411B-9CE2-AA23E1171E36}`, langid 0x0411 (`tsf_active_tip` line in `out/native-ime-f7live-numberpick-num-i.txt`). The Dell has only en-US plus this IME (issue #45, comment "Fallback check ...").
- No other TIP was ever run (Chinese, Korean, Chinese handwriting, emoji panel, touch keyboard, voice typing). Design-doc "Main risks" lists them as manual smoke; none is recorded.
- Display: one monitor, `dpi=240` (scale 2.5) in every F7live run I read (`out/native-ime-f7live-clickpick-click-c.txt`: "dpi=240"). Scales 1.0, 1.25 and 2.5 are unit-tested in `cand.rs` (`place_scale_1_25`, `place_scale_2_5`) and 1.0 and 2.5 in the offscreen painter tests (`cand_popup.rs:896`); 2.5 is the only scale ever run live. Per-monitor DPI changes: untested (issue #45 last comment).

### 6.2 Documents that disagree with the code

| Document | Says | Code says |
|---|---|---|
| `docs/held-patches/swiftright-03-tsf-design.md` (Window association) | `ImmAssociateContextEx(hwnd, NULL, 0)` while associated "so GPUI's IMM handlers go quiet" | IMM context kept; IMM messages dropped in the subclass instead (`tsf.rs:1210-1212`, `view.rs:1968`) |
| `tsf.rs:6-7` header | "its IMM context is NULL" | same as above |
| `docs/sr0-freeze.md:19` | "IME candidate list does not follow a layout move: an accepted limit of the Microsoft IME (#33 closed)" | False since 22 Oct: Edge's list follows (issue #45 comment "reference host", `out/ime-ref-edge-d/*.png`). The freeze doc still carries it as "to be revisited in #45", but names the IME as the cause. |
| `tsf.rs:756-757` UiSink doc | "Shows every IME UI (pbShow stays TRUE)" | `BeginUIElement` sets `pbShow=FALSE` for a candidate list in UI-less mode (`tsf.rs:1085`) |
| `tsf.rs:889` `cand_pick` doc | "selects it and finalizes" | `Finalize` is not called; Return is sent instead (`tsf.rs:903-906`) |
| design doc Stage-2 "Outcome (21 October): not shipped" and `decisions.md:1820-1822` | "shipping TSF would add about 800 lines" | `tsf.rs` is now 1435 lines, `cand_popup.rs` 926, `cand.rs` 259 (`wc -l`) |

### 6.3 Old and new builds

The gates are read with `std::env::var` inside the renderer cdylib, which the Swift host loads explicitly with `LoadLibraryW` (`swiftright.h:43-44`); so they are the HOST process's environment, and the host build is irrelevant to them. Renderers built from commits 8a6ced20d (2026-10-21 07:57 +0530) to a74868aee (08:43, the revert to the IMM path) ran the TSF store UNCONDITIONALLY: that code has no `SWIFTRIGHT_IME_TSF` gate (`git show 8a6ced20d:render/swiftright-render/src/tsf.rs` contains no `SWIFTRIGHT_IME` string; 40fb7c785 added only `_FOLLOW_MODE`). The `ime33-*` runs used those staged renderers. From a74868aee until f041d0628 (2026-10-22 20:49 +0530) there is no TSF code. Only staged #33 builds are known to carry the ungated store; whether any is still on disk is unknown (inferred; D56). The held patch `docs/held-patches/swiftright-03-tsf-store.patch` does not apply any more (issue #45, 22 Oct comment: "Cargo.toml/view.rs drift"). The SR0 tuple 13 renderer is frozen and has no TSF code (`docs/held-patches/swiftright-03-tsf-design.md:61`, "Pins": "SR0 tuple 13 stays frozen"); the TSF-capable renderer is an SR1 pin only.

## 7. Logging and telemetry

All lines go to stderr through `eprintln!` with the prefix `[swiftright-render]`. The renderer's trace file (`trace.rs:286-318`, `rightkit_logs::RotatingTextWriter`) is a separate, performance-trace channel; none of the `tsf_*` lines go there (I found no code path writing them to it). Whether the packaged app's stderr reaches any file is not established by anything in the tree (inferred: a GUI-subsystem process has no console). Every measurement in section 9 therefore comes from the harness capturing the child's stderr.

### 7.1 Events written

| Line prefix | When | Capped? |
|---|---|---|
| `tsf_enabled env=SWIFTRIGHT_IME_TSF` | each `install_ime_subclass` (`view.rs:2003`) when on | once per window |
| `tsf_ready hwnd=` / `tsf_init_failed stage= hr=` / `tsf_ui_sink_failed` / `tsf_teardown` | init / failure / sink advise failure / destroy | no |
| `tsf_advise_sink mask=` / `tsf_unadvise_sink` | TSF advising our store | no |
| `tsf_associate node=` / `tsf_dissociate` / `tsf_focus_moved node=` / `tsf_terminate_composition hr=` | focus | no |
| `tsf_lock granted flags= hr=` / `queued` / `sync_denied` | each lock | yes (budget) |
| `tsf_edit marked range= n= mark= mark_len=` / `tsf_edit commit range= n=` | each IME edit | yes |
| `tsf_get_text_ext acp= rect=` | each extent query | yes |
| `tsf_text_change` / `tsf_selection_change` | host-side change outside a lock | yes |
| `tsf_layout_selection_change hr=` / `tsf_layout_change view= hr=` / `tsf_layout_recreate` | layout move | no |
| `tsf_composition event=start` / `event=end unmark_ok=` | composition | no |
| `tsf_set_selection_collapsed start= end=` | ranged SetSelection | no |
| `tsf_ui_element event=open|change|end id= candidate_list=` | candidate UI element | yes |
| `tsf_active_tip skipped: ...` / `tsf_uiless <what> id= candidate_list=false` | profile manager or `GetActiveProfile` failed (`tsf.rs:972, 993`); an element that is not a candidate list (`tsf.rs:1067`) | no |
| `tsf_active_tip clsid= langid=` | once per UI thread (`TIP_LOGGED` is a thread-local, `tsf.rs:793`) | once per thread |
| `tsf_uiless begin|update|end id= ... count= selection= page= pages= first= end= page_hr=` | each element event | NO |
| `tsf_uiless cand i= text=` | one line per string per event (up to 9) | NO |
| `tsf_uiless_hidden` / `_ignored` / `_isshown_failed` | the IsShown re-check | no |
| `tsf_cand show rect= side= sel= page= rows= row_h= qpc=` | every `cand_refresh` that reaches the popup, even if the popup did not draw | no |
| `tsf_cand hide qpc=` | once per shown->hidden transition | no |
| `tsf_cand pick row= index= set_hr= enter_sent=` / `pick ... skipped=` / `pick_scheduled` / `pick_posted` | pick | no |
| `tsf_cand wheel dir= from= to= hr=` | wheel | no |
| `tsf_imm_msg_dropped msg=` | IMM message dropped while associated | first 400 |
| `ime_cand event=open|change ...` (written by `log_candidate_ui`, also from the TSF sink) | candidate open/change | no |
| `ime_replace reason=layout old= new=` / `ime_replace_timing qpc= tid=` | layout move | no |
| `ime_sys_caret create|pos|destroy` | system caret (gate) | no |
| `ime_msg msg= wparam= lparam=` | IMM messages (IMM path) | first 400 |

The harness parses existing `ime_*` lines by their trailing fields, so those lines must not be changed (design doc, "Stage 1 side findings").

### 7.2 Still-silent paths

- Popup creation or paint failure (D9).
- The pick's `SetSelection` HRESULT is logged (`set_hr=`) but not acted on (D21); the wheel's `SetSelection` HRESULT is logged (`tsf.rs:922-923`). `Finalize` is no longer called.
- Host callback failure inside `edit`, `GetText`, `GetSelection` (returned as COM errors, not logged).
- Capped lines after the 600th (D11). A 53-second F7 run produced 157 capped lines (`out/native-ime-f7-tsf-r7g-1.txt`), so a longer real session exhausts the budget.
- Wheel handling: never exercised in any log I found (`grep -al "tsf_cand wheel" out/*.txt` returns nothing).
- No counters, no health event, no lifecycle event for "TSF on/off", "UI-less on/off" other than the one-time `tsf_enabled` line (which does not say whether UI-less is on).

## 8. Settings and defaults

| Setting | Where | Default | Persisted |
|---|---|---|---|
| `SWIFTRIGHT_IME_TSF` | process env | off | no |
| `SWIFTRIGHT_IME_UILESS` | process env | off | no |
| `SWIFTRIGHT_IME_SYSTEM_CARET` | process env | off | no |
| `SWIFTRIGHT_IME_FOLLOW_MODE` | process env | unset | no |
| `SWIFTRIGHT_IME_UILESS_PICK` | process env | unset | no |
| Popup theme | read from the registry at every show: `AppsUseLightTheme`, `AccentColorMenu`, `SPI_GETHIGHCONTRAST` (`cand_popup.rs:282-306`) | follows system | n/a |
| Popup font | `NONCLIENTMETRICS.lfMessageFont` at 96 dpi, Segoe UI 12 px fallback (`cand_popup.rs:149-176`) | system message font | n/a |

There is no user setting and no host setting to enable TSF or the own list. The default is the owner's decision recorded in `decisions.md:1920-1924`. The shipped behaviour is IMM32, i.e. the open list does not follow a layout move.

## 9. Measured evidence

All runs: Dell "BOGUS-DELL", user adrds, session 1, Microsoft Japanese IME, 3456x2160 desktop, dpi 240; renderer DLL sha256 prefix shown. CONFLICT with X5 only (RULE 11; D49; A36 allows a few rolling stages): All builds are STAGED and run by a scheduled task (`registered=SR0N-...`), not installed MSIX builds. Bases by run family (first `ARTIFACT base=` line): the #45 UI-less, click, number, flip, UIA, plain and R7 runs use `D:\Claude\swiftright\.work\sr0-ime45\src`; the #33 experiments (`ime33-*`, `down-e1down-a`, `ref-edge-*`) use `...\.work\sr0-ime33\src`; the IMM32 baseline `native-ime-f7live-tuple13.txt` uses `...\.work\sr0-r13\typecheck\src`. All are developer staging directories (other families, e.g. tuple07..12, not enumerated). I found no log from a packaged install with these gates on.

### 9.1 Baseline (IMM32, gates off): the symptom

`out/native-ime-f7live-tuple13.txt` family (tuple07..13, final): `pass=20 fail=1`, the single failure is `candidate-window-follows-layout-move`. `out/native-ime-f7-tuple13.txt`: pass=20 fail=0, not_run=1 (the F7 non-live variant). `decisions.md:1573-1576`: the R9 gate "already allows only `candidate-window-follows-layout-move` as FAIL".

### 9.2 What the IME hands us (UI-less spike)

`out/native-ime-f7live-numberpick-num-i.txt`, `uiless-r1-c`, `uiless-pop-d`: the first `BeginUIElement` of a candidate list carries `count=0 ... pages=0`; the next carries `count=19 pages=3`, then counts 51-53 (6 pages), 26-27 (3 pages), 23, then after the conversion key `begin ... count=16 selection=1 pages=2`. Element id was `0` in every line. Page size 9. Both the prediction list and the conversion list are `ITfCandidateListUIElement` (issue, step-0 comment "R3").

### 9.3 Measured facts requested for the record

| # | Fact | Evidence |
|---|---|---|
| F1 | `ITfCandidateListUIElementBehavior::Finalize` alone returns S_OK but leaves the composition marked. Click-pick therefore does `SetSelection(index)` and then types Enter with `SendInput`. | `out/native-ime-f7live-clickpick-click-a.txt` (renderer 2FC64FB6): pick line `set_hr=0x00000000 hr=0x00000000` (the Finalize variant), check `own-candidate-click-pick FAIL ... marked=[??]`. Code comment `tsf.rs:905`. |
| F2 | Click-pick = `SetSelection` + Enter. `click-c` PASSES (12/12) with `value before=[Row 2ka???] after=[Row 2ka??] marked=[??]`, `composition-ended-after-pick=True`, foreground unchanged 27724444, `pick row=1 index=1 set_hr=0x00000000 enter_sent=2`: the PASS comes from the renderer's own `tsf_composition event=end` log line, while the read of the field still showed marked text `??`. `click-b` (same build E44077E0, 11/12) read `before=[Row 2ka??] after=[Row 2ka??] marked=[??]`, i.e. it started from a different pre-click value, and the composition end appears in its log only later. The observed difference between b and c is the pre-click value and the log line; field state after the pick is not proven committed in either run (D5). | `out/native-ime-f7live-clickpick-click-c.txt` (16.2 s), `click-b.txt` (28.6 s), `click-a.txt` |
| F3 | A digit key picks the candidate and CLOSES the list; the text stays marked until Enter. Same with the system list and with ours. | `out/native-ime-f7live-numberpick-num-i.txt`: `own-candidate-number-key-closes-popup PASS :: digit 3 closes the IME list and our popup, composition stays marked ... composition-ended=False`; control run `numberpick-sys-sys-a.txt` (system list) showed `own-candidate-number-key-commits FAIL composition-ended=False` for digit 2, i.e. the old "commits" assumption was wrong. Runs b..h failed the earlier check wordings (`...-commits`, `...-selection-shown`, popup sel=-1) before the check was rewritten. UI-less R1: digit 3 -> selection index 2 (`uiless-r1-c`). |
| F4 | (issue-sourced for the "~3 s"; the gap is log-visible) The IME's first composition after idle starts ~3 s late. The driver now warms it up (types A, Esc, Esc, ~28 s into the run) before the real keys. | issue #45 comment "R7 gate met for TSF mode: ... its first composition starts ~3 s late after idling". In logs the gap from the first romaji key to the second is 2.1-3.6 s (`flip-flip-b`: 4.5 s -> 6.6 s; `clickpick-click-c`: 5.8 s -> 9.4 s; also 2.2 s in the IMM baseline `native-ime-f7-tuple13.txt` 24.8 s -> 27.0 s). Warm-up lines: `out/native-ime-f7-tsf-r7g-1.txt` (`warmup-A`, `warmup-esc1`, `warmup-esc2`). |
| F5 | Flip hysteresis: near the work-area bottom the popup flips above the caret; once above it stays above while above still fits, even after room below returns. | `out/native-ime-f7live-flip-flip-b.txt` (12/12): popup `1177,1130,1477,1690 side=Above` after moving the window by dy=867 (work area bottom 2040), then `1199,263,1499,823 side=Above` after moving back. `flip-flip-a.txt` failed `own-candidate-returns-below-with-room` (the first, wrong expectation); the design was then recorded as hysteresis. Unit tests `place_hysteresis_keeps_above` and `place_hysteresis_gives_up_when_above_no_longer_fits` in `cand.rs`. |
| F6 | UI-less follows a 60 px layout move: popup top 833 -> 893 (side Below kept) for caret 260 -> 320 client px (the check `own-candidate-list-follows-layout-move` compares both deltas with tol=30). The issue's "within a millisecond" is NOT carried: the logs hold raw QPC ticks only and no tick frequency; the two `show` lines at 833 and 893 are 9,573,771 ticks apart (`pop-d.txt` lines 1269 and 1276), which is not a latency I can state. | `out/native-ime-f7live-uiless-pop-d.txt` (renderer 2FC64FB6, 10/10); same check in every later F7live run: `caret delta=(0,60) popup delta=(0,60) tol=30`. |
| F7 | UIA exposes a List "Candidates" with 9 options named `<candidate> N of 16`; selection follows Down; the list leaves the tree after Escape. Narrator speech not tested. | `out/native-ime-f7live-uialist-uia-a.txt` (13/13). |
| F8 | TSF on with no composing IME types plain text; no composition starts. | `out/native-ime-f7live-plain-plain-b.txt` (8/8; `plain-a` had 2 harness fails, then fixed). |
| F9 | (issue-sourced) The IMM-specific checks needed TSF variants; two clean `ime-f7-tsf` runs 20/20 on e44077e0. | issue #45 comment "TSF-mode regression"; I found run files for r7b..r7g, not for those two "clean" runs by name. |
| F10 | (issue-sourced, with the named logs; the event streams are the two files under `out/ime45-events/`: `edge-events.txt`, `swiftright-events-posted-caret.txt`) System caret, TSF store alone, IMM32 forms, Down-key update, selection/layout notification in Chromium order, `TS_LC_DESTROY+CREATE`: none makes the SYSTEM list follow; Edge's does. | issue #45 comments 22 Oct (E1, reference host, system caret, combined experiment, event-stream); logs `out/native-ime-f7live-down-e1down-a.txt` (`IME_CANDIDATE_AFTER_MOVE state=other dx=0 dy=0 caretDy=60`), `syscaret-syscaret-a`, `tsf-caret-tsfcaret-b`, `ime-ref-edge-d/`, `ime45-events/`. |

### 9.4 The R7 loop (TSF mode, renderer E44077E0 unless noted)

| Series | Files | Result |
|---|---|---|
| r7 (renderer 0FB0FF82) | `out/native-ime-f7-tsf-r7-1..10.txt` | run 1: 16 pass / 4 fail; runs 2..10: 6-12 pass, 8-13 fail ("Could not open the process token", desktop in use, per the issue) |
| r7b (E44077E0) | r7b-1..10 | 3 runs 20/0 (5, 6, 8); 6 runs 16/4 (1, 2, 3, 7, 9, 10); run 4: pass 1, fail 10 (`precondition-row2 NOT_FOUND`, `ime-not-active`, lost foreground). Matches the issue's "3 clean, 6 with the same 4 failures, 1 lost foreground". |
| r7c, r7e, r7f | r7c-1..8, r7e-1..6, r7f-1..2 | 1-11 failures per run (r7f-1: 11; r7e-3 and r7e-6: 10 each, with pass=1, i.e. lost desktop, as r7b-4); r7f-2 has no NATIVE_SUMMARY (incomplete run, unreported); these are intermediate driver iterations |
| r7g (driver rewritten) | r7g-1..10 | 10 of 10: `pass=19 fail=0 not_run=1` |

The same four failures in r7b-1: `marked-text-tracks-composition` (observed `[ | | h | ? | ?n | ??]` for the first keys, i.e. the first two keys not shown as marked text), `conversion-to-nihon` (4 Space presses), `commit-replaces-marked-range-utf16-selection`, `model-state-edits-during-real-ime`. The IMM32 baseline in the same driver does not show the blank first keys (`native-ime-f7-tuple13.txt`: `observed=[n | ? | ?h | ?? | ??n | ???]`).

What changed between r7b and r7g (issue comment, and commit 060c05377): the driver warms the IME up and reads marked text from the renderer's own `tsf_edit` log instead of UIA. The issue attributes the earlier failures to a stale or throttled UIA read and to a changed learned candidate order, and says "Neither is proven product-side". That has not been closed: r7g measures the renderer's log of what it did, not what the field displays, and it hides the cold start with a warm-up. See D10.

R7 is weaker than recorded (Oracle review F1, verified). `decisions.md:1924` ("TSF itself now meets R7", 10/10, 19 pass / 0 fail) rests on a check set that is smaller than r7b's and partly self-reported:
- In TSF mode, when `EnumWindows` does not find the IME candidate window, `drive-ime.ps1:888-892` sets `candidate-window-anchored-to-caret` to PASS from "our GetTextExt answers at the caret". That is the renderer's own report, not an observation of where the IME drew its window. This fallback came with commit 060c05377, the same commit that added the warm-up.
- The same branch never adds `candidate-window-follows-caret-after-commit` (it is emitted only in the `else` branch, `drive-ime.ps1:911`): it is neither PASS, FAIL nor NOT-RUN. r7g-1 has 20 CHECK lines against 21 in r7b-5.
- So r7g is not like-for-like with r7b. R7 is NOT met for the IME-window position on the TSF path. The lead's 2026-10-23 entries (`decisions.md:1923-1924`) were recorded without this.
- The own-candidate-list runs (F7live UI-less) do measure the popup's real rect (`caret delta=(0,60) popup delta=(0,60)`), but those are a different path (the system list is hidden), so they say nothing about the Microsoft IME's own window under TSF-only.

### 9.5 CI

Workflow `.github/workflows/render-windows.yml:47` (step name; the test command is at line 49) runs the whole crate's unit tests (the release-profile, locked, x86_64-pc-windows-msvc test command), not only the #45 tests. Runs for commits that touch the section 2 files, oldest first (`gh run list --workflow render-windows`, `gh run view`; the same set appears in `docs/contracts/renderer.md` 9.8):

| Run | Commit | Result | Time (UTC, 2026-10-22) |
|---|---|---|---|
| 39814059820 | e858843bc (UI-less spike) | success | 16:26 |
| 39818045598 | f6d7a9c02 (steps 1+2) | FAILURE | 16:54 |
| 39818858838 | 071183374 (`GetModuleHandleW` PCWSTR fix) | success (first green for the 14 cand.rs and 5 cand_popup.rs tests) | 17:00 |
| 39820264234 | 7d41f3155 (step 3 popup wired) | success | 17:10 |
| 39822328656 | 7dbd411d2 (steps 4+5: click pick, UIA list) | FAILURE (`E0308`, "could not compile swiftright-render (lib test)", from `gh run view --log-failed`) | 17:23 |
| 39822838787 | e868fc646 (ax.rs test fix) | success | 17:27 |

`git log e868fc646..HEAD -- render` is empty, so the last green run covers HEAD 2a338b037's renderer sources. Two of six runs failed on compile errors fixed in the next commit. The live Dell runs of renderer E44077E0 are not tied to a CI run id (the DLL hash is not recorded in the CI run; issue-sourced: "renderer e44077e0").

## 10. Defects, gaps and proof journeys

### 10.1 Defects found

Severity: S1 = the user can lose input or sees no candidates; S2 = wrong place or unverified claim; S3 = hygiene.

| ID | Defect | Evidence | Effect | Sev |
|---|---|---|---|---|
| D1 | The shipped product has the original bug (open list does not follow a layout move) and has no SUPPORTED way to turn the fix on. The gates are environment variables of the process that loads the renderer (the Swift host); no Settings key, ABI flag, installer setting or documentation exists. A host that sets the variable itself before `LoadLibraryW` would work, unsupported. | `tsf.rs:80-90`; `swiftright.h:43-44`; grep scope in section 4.1; `decisions.md:1920-1924` | The #45 work reaches no user through a supported path | S2 |
| D2 | `docs/sr0-freeze.md:19` still says the limit is "an accepted limit of the Microsoft IME". Edge's list follows (issue 22 Oct; `out/ime-ref-edge-d/`). The design doc and `tsf.rs:6-7` still say the IMM context is NULL; code keeps it (`tsf.rs:1210`). The design doc's "~800 lines" is now 1435 + 926 + 259. | section 6.2 | A reader (or a #33-style decision) can reuse a false premise | S2 |
| D3 | Every measurement is from staged developer builds (bases per family in section 9) on one Dell, run by a scheduled task. No log from an installed MSIX with the gates on. The verification rule asks for installed-build evidence (AGENTS.md "How dispatch works": "Verify behavior on the requested platform, mode & installed build"); the copies themselves are D49. | `ARTIFACT base=D:\Claude\swiftright\.work\sr0-ime45\src` in every F7live log | "Verified on the Dell" claims do not cover the shipped package path (signing, MSIX identity, TSF in packaged apps) | S2 |
| D4 | One TIP only. The UI-less path hides the list of every TIP that honours `pbShow=FALSE` and then depends on `GetString`, `GetPageIndex`, `GetSelection` working. A TIP that answers `pbShow=FALSE` but returns 0 strings, a different page size (we read at most 9 per page, `tsf.rs:1024`) or no page table gets NO visible list, or a list missing rows; rows past 9 are dropped and a selection on them highlights nothing (`CandState::selected_row`, `cand.rs:44-50`). The fallback matrix (design doc: Chinese, Korean, emoji, touch) was not run. | issue last comments; `tsf.rs:1076-1093, 1011-1031` | Possible invisible candidate list for non-Japanese users if the gates were on | S1; S3 while opt-in |
| D5 | Click-pick is not proven reliable and has an unguarded side effect. (a) Same build, two runs: `click-c` pass, `click-b` fail; but both runs read `marked=[??]` from the field after the pick, and `click-c` passes only on the renderer's `tsf_composition event=end` line (F2): field commit is not proven in either run; the pre-click values also differed. (b) After `SetSelection`, `cand_pick` always injects Return with `SendInput` to whatever window is foreground (`tsf.rs:903-907, 1430-1435`); it never checks that the composition is still open, that the list is still the same list, or that our window is foreground. If the composition ended but the IME has not yet sent `EndUIElement` (the list is still tracked), or the foreground changed between click post and handling, the Return goes to the app (new line, form submit) (inferred from code; not reproduced). | `out/native-ime-f7live-clickpick-click-b.txt` vs `click-c.txt`; `tsf.rs` | Possible stray Enter in the user's field or another app; flaky commit | S1 |
| D6 | Popup failures are invisible and unlogged, and the log claims success. (a) `ensure_window` fails: no popup, and the system list is already hidden, so no list at all. (b) Window created but the Direct2D target fails: the popup is shown (`SWP_SHOWWINDOW`, `visible=true`) and left unpainted, i.e. a blank rectangle (`cand_popup.rs:674-686`). The popup's `WM_PAINT` only validates (`cand_popup.rs:568-571`) and paints happen only in `show`, so occlusion, device loss or a remote-session change leaves a blank or stale popup until the next IME refresh (inferred). In all cases `cand_refresh` still logs `tsf_cand show` and publishes the UIA list (`view.rs:1572-1603`). | `view.rs:1572-1603`, `cand_popup.rs:664-690` | No candidate list or a blank box, no error, and the log says shown | S1 |
| D7 | The popup does not follow a WINDOW move or a DPI change. It is a separate screen-positioned window; the subclass has no move/DPI handler, and `ime_replace_on_layout` compares CLIENT rects, which do not change when the window moves. In `flip-flip-b.txt` the popup repositioned at each Down key (sel 3, 4), not at the window move. Re-activation after `WM_ACTIVATE`(inactive) hides it and nothing re-shows it until the next list event. The issue says the popup "follows window moves" (flip comment); the logs show it follows the next list event after a move. | `view.rs:1906-1958`; `out/native-ime-f7live-flip-flip-b.txt` show lines (the `Above` rects carry `sel=3`, `sel=4`); `cand_popup.rs:7` | Dragging the window mid-composition leaves the list behind (inferred, not run) | S2 |
| D8 | Window messages 0x5A3..0x5A7 sit in the `WM_APP` range shared with the host and pace.rs by convention only; no registry or test checks collisions (comments cross-reference +0x5A1/+0x5A2/+0x5A4). | `tsf.rs:36-46`, `view.rs:212, 1821` | A future message at the same offset silently collides | S3 |
| D9 | Log budget: `tsf_log_capped` stops all high-frequency lines after 600 per process, forever, with no "budget exhausted" line; meanwhile `tsf_uiless cand i=..` (one line per candidate per event, 99 lines in a 17-second run `clickpick-click-c`) is uncapped. In a packaged app stderr probably goes nowhere (inferred); `docs/contracts/renderer.md` 9.7 records zero renderer stderr lines in the installed MSIX logs it read. | `tsf.rs:92-107, 1018-1030`; counts from `out/native-ime-f7live-clickpick-click-c.txt` | Field failures cannot be diagnosed; long sessions lose the lines you want and keep the noisy ones | S2 |
| D10 | The R7 "gate met" is not an equal comparison. IMM32 passes the first-keys check without warm-up (`native-ime-f7-tuple13.txt`); TSF failed it 6 of 10 runs (r7b) with blank first keys; r7g then changed the observer (renderer's `tsf_edit` log instead of UIA) and added a warm-up. In r7g-1 `marked-text-tracks-composition` PASSES with `observed=[? | ? | ?? | ?? | ??? | ???]` against `expected=[n | ? | ?h | ?? | ??n | ???]` (`out/native-ime-f7-tsf-r7g-1.txt`, 31.9 s): it compares width-normalised LENGTHS only, and the decisive check `tsf-text-store-log-matches-live-composition` compares `tsf_edit` mark lengths (`[1 1 2 2 3 3 ...]`), so characters and displayed field content are not asserted in this mode. The leading suspect (UIA throttling) was never proven; product-side is "not proven". An extra composition start/end at acp 8 in the failing logs was noted in the issue and not explained. | section 9.4; issue comments "R7 loop..." and "Looked at the 6 failing R7 runs..." | A real user's first keys after idle may be dropped or shown late with TSF on (inferred) | S2 | Further: the TSF driver passes `candidate-window-anchored-to-caret` from our own `GetTextExt` answers and silently omits `candidate-window-follows-caret-after-commit` (D51).
| D11 | `ITextStoreACP::SetSelection` collapses any ranged selection to its end (`tsf.rs:445-448`), ignores a reversed (`TS_AE_START`) end and every selection after the first (`tsf.rs:439-444`). Never logged in any run (`grep -al tsf_set_selection_collapsed out/*.txt` empty). Display attributes and `GetACPFromPoint` are not implemented (`tsf.rs:609-663, 677`). Reconversion, clause resizing and function-key conversions need these (not promised, section 1.3). | code | Japanese users may find these features missing or wrong with TSF on (inferred: not run) | S2 |
| D12 | `tsf::sync` runs only from the paint hook (`view.rs:1119 -> 1760`). A focus change is applied at the next frame, and only if one is painted. Meanwhile `associated()` is stale. | code | Short window where GPUI IMM handlers are active while the store thinks otherwise, or the reverse (inferred) | S3 |
| D13 | Design "no-go" criteria were not measured: R10 (leak under 5 MB/min with TSF), F1 native smoke 17/17 with the new renderer, ime-f8, and a Chinese/Korean/touch smoke. The issue records R7 only. I found no R10 or F1 log for a TSF-on renderer. | design doc "Acceptance and re-runs"; no matching file in `out/`; issue comments | A COM reference leak (the design's first listed risk) is unchecked | S2 |
| D14 | Narrator speech for the candidate list is untested: only the UIA tree (names `<candidate> N of 16`) was read. The options expose no action (no click/focus action added for options; `ax.rs:145-190`), so an AT user cannot pick through UIA. | `ax.rs:145-190`; issue last comment | Screen-reader users get at most announcements | S2 |
| D15 | Dead experiments remain on live paths: `SWIFTRIGHT_IME_SYSTEM_CARET` (proven not to move the list; also runs on the IMM path, `view.rs:1886`) and `SWIFTRIGHT_IME_FOLLOW_MODE` (`std::env::var` read on every layout change while composing, `tsf.rs:1403`). | issue comments 22 Oct; code | Extra code and an env read per layout move; confusion about which gate matters | S3 |
| D16 | Same-ms hide/show churn: with UI-less on, going from the prediction list to the conversion list emits `tsf_uiless end` + `tsf_cand hide` + `tsf_cand show` back to back (`clickpick-click-c.txt`, after the first Space). Duplicate identical `show` lines are also written (no change detection), each re-measuring and repainting through Direct2D. Visual flicker was not measured. | `out/native-ime-f7live-clickpick-click-c.txt` log tail | Possible flicker and extra work per keystroke (inferred) | S3 |
| D17 | `cand_anchor` truncates the caret rect with `as i32` while `GetTextExt` uses floor/ceil (`view.rs:1522-1526` vs `tsf.rs:699-703`); at fractional scales the popup anchor and the IME-reported caret can differ by 1 px. | code | Cosmetic | S3 |
| D18 | The pick path uses `SendInput` (global, foreground). The harness proves "no foreground abort" but there is no production guard that a pick never fires while another app is foreground, and the injected Return cannot be told apart from a real one by the host or logs beyond `enter_sent=2`. | `tsf.rs:1430-1435` | Part of D5 | S1 |
| D19 | Unauthenticated control message. Any same-desktop process can `PostMessage` `WM_SWR_CAND_PICK` (0x8000+0x5A6) to the render window; the handler goes straight to `cand_pick` and `SendInput` Return (`view.rs:1947-1948`, `tsf.rs:890-907, 1430`). D8 covers only offset collisions. | code | A foreign `PostMessage` injects Return only while a candidate list is open and tracked: `cand_behavior` needs `UILESS_ID` set and `GetUIElement` to succeed (`tsf.rs:877-886`), the row must be on the page (`tsf.rs:898`), and `EndUIElement` clears the tracking (`tsf.rs:1108-1110`) (inferred: no sender check; UIPI limits it to same or lower integrity) | S2 |
| D20 | `Tsf::associate` ignores both focus results: the `AssociateFocus` HRESULT is only logged and the `SetFocus` result is discarded (`tsf.rs:1203-1209`), then `associated = true` is set unconditionally (`tsf.rs:1212`); the subclass then drops IMM composition messages (`view.rs:1968`). If TSF focus failed, neither path owns composition. | code | A field that cannot take Japanese input, no failure handling (inferred) | S1 |
| D21 | `cand_pick` stores the `SetSelection` HRESULT but sends Return regardless (`tsf.rs:903-906`); a failed `SetSelection` commits the previously selected candidate. A partial `SendInput` return is logged as `enter_sent=1` and not handled. | code | Wrong candidate committed, or half a key press | S1 |
| D22 | Pick page race: the popup posts a page-relative row (`cand_popup.rs:558`); the handler re-reads the current state and computes `first_on_page + row` at handling time (`tsf.rs:894-902`). If the page changed between post and handling, the wrong candidate is picked. | code | Wrong candidate committed (inferred) | S2 |
| D23 | UI element tracking crosstalk: any candidate-list `BeginUIElement` overwrites the tracked `UILESS_ID` (`tsf.rs:1060-1062`), so a second candidate element replaces the first; `BeginUIElement` resets `UILESS_IGNORED` for any element, even a non-candidate one (`tsf.rs:1082`); the one-shot `IsShown` re-check is consumed even when it errors (`tsf.rs:932`) and never retried. (The `EndUIElement` write to `cand_open` has no effect: dead flag, section 3.) | code | Popup hidden or wrongly shown when two UI elements overlap (inferred) | S2 |
| D24 | The UI element sink is not post-only. `note()` calls `log_candidate_ui` (`tsf.rs:779`), which calls back into the host (`ime_caret_rect`, `view.rs:1734`) and runs `EnumWindows` (`view.rs:1731`) inside the TIP callback on every candidate change, gate on UI-less or not. This contradicts the "sink callbacks ... only post" comment at `tsf.rs:844-845`. | code | Latency and re-entrancy risk inside the IME callback | S2 |
| D25 | If either the `ITfSource` or `ITfUIElementMgr` cast fails, the sink is silently not advised and `tsf_ready` is still printed (`tsf.rs:1173-1183`); `tsf_ui_sink_failed` covers only an `AdviseSink` failure. | code | UI-less would silently not work | S3 |
| D26 | Without a page table the fallback reads candidates from index 0 (`tsf.rs:1015-1017`) and stores empty `page_starts` (`tsf.rs:1042`), so `first_on_page()` is 0 (`cand.rs:34`); on a later page the popup shows the first strings and a click maps to index `row`, picking the wrong candidate. D4 mentions only missing rows. | code | Wrong pick on TIPs with paging but no page table (inferred) | S2 |
| D27 | TIP-controlled allocation and masked errors: `vec![0; pages]` sized from a TIP-supplied count (`tsf.rs:1006`); `GetCount`, `GetSelection`, `GetCurrentPage` failures are coerced to 0 (`tsf.rs:999-1001`). | code | A bad TIP can allocate large memory or show an empty or mis-selected list with no log | S3 |
| D28 | Borrow-failure desync: `cand_refresh` borrow failure leaves `shown=false` without a log or UIA update (`view.rs:1572-1580`); `cand_hide` can skip `pp.hide()` on a failed borrow yet still clear UIA and log `tsf_cand hide` (`view.rs:1485-1495`). | code | Popup visible while log and UIA say hidden (inferred) | S3 |
| D29 | Monitor or DPI query failure is silent: the fallback work area is anchor +-4000 px and DPI 96 (`view.rs:1552-1556`), then the success line is logged (`view.rs:1594`). | code | Wrong placement or scale with a success log | S3 |
| D30 | Composition end failures are swallowed: `OnEndComposition` returns `Ok` after a failed unmark (`tsf.rs:744-748`); `terminate_composition` clears `composing` even when the service cast is absent (`tsf.rs:1237-1243`). | code | Marked text left in the field while the store believes composition is over (inferred) | S2 |
| D31 | Privacy: `tsf_uiless cand i= text=` writes every candidate string, including learned predictions, to stderr, uncapped (`tsf.rs:1029`), and section 10.3 asks for persistent log files. No redaction. | `tsf.rs:1029`; section 10.3 | Typed-content leakage into log files | S2 |
| D32 | No read-only or secure-field contract: `GetStatus` never reports read-only (`tsf.rs:375-377`) and the ABI callbacks carry no editable or secure flag (`swiftright.h:253-256` says only "focused editable node"). Password and read-only behaviour with TSF on is undefined; candidate strings for a password field would be logged (D31) and drawn. | code, header | Possible IME use in secure fields (inferred) | S2 |
| D33 | The popup text format uses locale `en-us` for CJK candidates (`cand_popup.rs:214`); Han-variant glyph choice is untested outside the CJK ink test, which is skipped when Yu Gothic is absent (test `render_cjk_rows_when_yu_gothic_is_installed`). | code | Wrong glyph forms for Chinese or Korean users (inferred) | S3 |
| D34 | The popup has no page indicator or paging affordance: `PopupModel` carries only rows, selection, number flag, first number (`cand_popup.rs:63-68`). A 6-page list looks complete on page 1; only the UIA names say "N of 16". | code | Users cannot tell a list has more candidates | S3 |
| D35 | The diagnostic pick thread posts to a captured raw HWND after 2 s with no liveness or identity check (`tsf.rs:868-871`); HWND values are reusable. | code | Diagnostic only (env-gated): stray message to another window | S3 |
| D36 | Singleton and unload hazards: the popup class is registered once under `GetModuleHandleW(NULL)`, i.e. the host EXE's instance, with a window procedure inside the renderer DLL, and never unregistered (`cand_popup.rs:614-628, 764-776`); a `RegisterClassExW` failure is ignored (`cand_popup.rs:628`). If the DLL were unloaded and loaded at another base, the registered class would point at a dangling procedure (inferred; nothing in the tree unloads the DLL). `teardown(hwnd)` ignores its argument (`tsf.rs:1421-1427`) and TSF state is a single thread-local: one window per thread. | code | A second render window or a DLL reload would share or dangle state (inferred) | S3 |
| D37 | `tsf_host_text` truncates or fails at 4096 units. A field of 2^22 UTF-16 units or more is not retried and the first 4096 units are returned as the whole text (`view.rs:1352-1356`). A host that grows between the two reads can exhaust the 2-pass loop and return `None` (`view.rs:1339-1358`), so the IME gets `E_FAIL` instead of text. `GetText`, `GetEndACP` and the change hash are affected. | code | Wrong text or length, or E_FAIL, for huge or fast-growing fields under TSF (inferred) | S3 |
| D38 | A failed `GetString` becomes the literal string `<err 0x........>` and is pushed as a candidate row (`tsf.rs:1025-1030`), then drawn, exposed through UIA and pickable (`view.rs:1538-1542` only checks the row count). | code | A bogus candidate row shown and announced (inferred; never seen in a log) | S2 |
| D39 | IMM32-path truncation, reachable with the gates OFF: GPUI's `text_for_range` copies at most 4096 UTF-16 units, no retry, and returns the lossy prefix as the range text (`view.rs:1177-1187`). Unlike D37 it does not need TSF. | code | Wrong text for ranges over 4096 units on the shipped path (inferred) | S2 (shipped path) |
| D40 | `SetSelection` outside the marked range calls `tsf_host_replace(Some((pos,pos)), &[])` (`tsf.rs:463`), an empty insert that per the header "clears the marked range" (`swiftright.h:266-268`) and raises the commit notice (`view.rs:1370`). A caret move by the IME can therefore commit marked text. | code | Composition committed by a selection move (inferred; not seen) | S2 |
| D41 | On a focus move to another field the store sends `OnTextChange` with `acpOldEnd = acpNewEnd = ` the NEW field's length (`tsf.rs:1345-1347`), so the reported old length is wrong. | code | The IME may mis-track the old text (inferred) | S3 |
| D42 | The popup never repaints on invalidation (`cand_popup.rs:568-571`): occlusion, device loss, display change or RDP leave it blank until the next list event (see D6). | code | Blank or stale popup (inferred) | S2 |
| D43 | Optional host callbacks: every callback except `drain` is optional (`swiftright.h:223`). With TSF on, the store associates and drops IMM composition (`view.rs:1968`) even if the host left `ime_*` null; every `tsf_host_*` then fails, so the field is dead for Japanese input. No precondition is checked or logged. | header, code | Dead IME input for a host without IME callbacks (inferred) | S2 |
| D44 | "UI thread only" is stated, not enforced: only `sync` checks the thread (`tsf.rs:1294`); the COM objects are created under STA init, but `CoInitializeEx` with another mode (not S_OK/S_FALSE) proceeds (`tsf.rs:1146-1148`). An off-thread TIP callback would touch `Rc` and thread-local state from the wrong thread (inferred). | code | Undefined behaviour if a TIP calls from another thread (inferred) | S3 |
| D45 | No handling analysis or log for window deactivation or TIP changes mid-composition: the popup hides on `WM_ACTIVATE`(inactive) while TSF stays associated and nothing re-shows it on return (`view.rs:1955-1958`); the TIP is logged once per thread (`tsf.rs:966`), so a switch with Win+Space is invisible in logs. | code | Composition continues with no list after Alt-Tab (inferred); TIP switch undiagnosable | S2 |
| D46 | The popup anchors at the caret inside the marked range, not necessarily at the converting clause: selection at the marked end anchors it at the composition end (`view.rs:1514-1527`). Long multi-clause compositions may place the list away from the clause being converted (inferred). | code | List far from the target clause (inferred) | S3 |
| D47 | CONFLICT with A27 ("QA, test, mock and dev-control code is stripped from release builds entirely, never behind a flag", AGENTS.md "RightKit first"; derived, no dated Adrian words). The renderer ships `SWIFTRIGHT_IME_FOLLOW_MODE` (`tsf.rs:1403`, a live env read per layout change), `SWIFTRIGHT_IME_UILESS_PICK` (`tsf.rs:860-873`, a background thread that posts a pick) and the `SWIFTRIGHT_IME_SYSTEM_CARET` experiment (`view.rs:1814-1817`) in the same binary as production; there is no qa-feature guard. The TSF/UILESS product opt-in is separate (Q10). | code; digest row A27 | Diagnostic and experiment control code reachable in a release renderer | S2 |
| D48 | OPEN PLACEMENT QUESTION (not a conflict). SwiftRight is not an app (RULE 14), so A22's text (decisions.md:1983, non-product code "in an app") does not bind it. What remains open for the lead: should a Windows IME/TSF text store and own candidate list be a RightKit add-on, or stay platform code in the renderer? `rustright owns ime` and `rustright owns text-input` return no capability and no ownership entry exists. | section 2.4; digest Q9 | Unplaced platform code; no owner decision recorded | S3 |
| D49 | Conflicts with X5 (no scratch copies; derived from the lead brief of 2026-10-29). A36 itself allows "a few rolling stage dirs (e.g. one per lane ...)" (memory `cleanup-build-copies.md`, how to apply), so running from `.work\sr0-ime45\src` does not by itself breach A36; it is breached only if stages remain after the lane finished, and that state is unknown. Every live measurement ran from a staged copy (`sr0-ime45`, `sr0-ime33`, `sr0-r13\typecheck`). The logs show the scheduled task deleted (`exists_after=False`) but record no stage cleanup (inferred). Related: staged 21 Oct renderers carry the ungated store (D56). | `ARTIFACT base=` lines in `out/`; digest rows A36, X5 | Scratch copies may still exist; new evidence runs should take source from the gate snapshot (Q4) | S3 |
| D50 | Evidence gap (not a conflict). E19 ("every build has to have the same signing identity", GATE-CONTRACT.md:34, :206) is a per-product rule for apps; SwiftRight is not an app (RULE 14), so it binds apps built on SwiftRight, not this subsystem. The ARTIFACT lines still carry only `exe_sha256` and `dll_sha256`, no signature result (0 matches for "Authenticode" and "signature" in `out/native-ime-f7live-clickpick-click-c.txt`), so the tested binary's identity is unknown (inferred). | `out/*.txt` ARTIFACT lines | Cannot show the tested binary matches a shipped one | S3 |
| D51 | R7 is not like-for-like (Oracle F1, verified): in TSF mode the driver passes `candidate-window-anchored-to-caret` from our own `GetTextExt` answers when the IME window is not found (`drive-ime.ps1:888-892`, commit 060c05377) and silently omits `candidate-window-follows-caret-after-commit` (`drive-ime.ps1:911` is the `else` branch); r7g-1 has 20 CHECK lines, r7b-5 has 21. Every r7g run logs the fallback line. | `drive-ime.ps1:884-914`; `out/native-ime-f7-tsf-r7g-1.txt`, `r7b-5.txt` | `decisions.md:1924` "TSF itself now meets R7" overstates; the IME-window position on the TSF path is unproven | S2 |
| D52 | UIA/accessibility geometry: the candidate ListBox is published in the render window's tree with bounds in that window's client coordinates (`view.rs:1578-1592`), but the popup is a separate top-level window, so the bounds can lie outside the owner's client area (for example above or below it). The popup HWND has an empty title and no UIA provider of its own (`cand_popup.rs:632-645`), so exploring the popup by touch or pointer reaches an unnamed window (inferred). | code | A screen-reader user may not reach the list by pointer | S2 |
| D53 | `cand_overlay_fits` silently drops the whole UIA candidate list when any host node or run id is `>= CAND_ID_BASE`, with no log (`ax.rs:128-130, 219`). | code | UIA list missing with no diagnosis | S3 |
| D54 | Placement edge cases not run live: the production width is not clamped to the work-area width (the dead `popup_width` did, `cand.rs:92-96`; the live `clamp_width` does not, `cand_popup.rs:116-118`; up to 1500 px at 2.5x); when neither side fits, `place` pins the popup to `work.top` or `work.bottom - h` (`cand.rs:70-74`), which can cover the composition text. | code | Oversized or covering popup on small work areas (inferred) | S3 |
| D55 | Each change of hover row posts `WM_SWR_CAND` (`cand_popup.rs:541-548`), so a full `cand_refresh` runs (host callbacks for the anchor, monitor and DPI queries, measuring, a Direct2D repaint) for every row the mouse crosses. Not covered by D16. | code | Repaint and host-callback churn on mouse move (inferred) | S3 |
| D56 | History: staged renderers from 8a6ced20d..a74868aee (21 Oct) run the TSF store with no gate (6.3). Any such binary still on disk enables TSF unconditionally. Ties to D49 and Q4. | `git show 8a6ced20d:...tsf.rs` has no `SWIFTRIGHT_IME` | An ungated TSF renderer may be run by mistake (inferred) | S3 |
| D57 | `teardown(hwnd)` ignores `hwnd` and resets `FAILED` (`tsf.rs:1421-1427`), and it runs on `WM_DESTROY` of any subclassed window on the UI thread (`view.rs:1933-1938`); destroying a secondary window would tear down TSF for the live one and a later window would retry init. D36 does not say this. | code | TSF lost for the live window when another subclassed window is destroyed (inferred) | S3 |

### 10.2 Gaps not fixed (known, open on #45)

1. Narrator speech check (needs a person; the loopback harness hears only English words).
2. Per-monitor DPI (needs a second monitor at another scale).
3. Other-TIP fallback matrix (needs hardware/IMEs the Dell does not have).
4. Default-on decision (owner: off until 1 and 3 are done; `decisions.md:1923-1924`).
5. A user-visible switch to turn the gates on in an installed build (D1): no owner, no issue found.
6. Wheel and scrolling pick (`cand_wheel`): never exercised in any log.
7. An isolated interactive Dell session (Hyper-V VM, issue #45 comment 22 Oct: "held for Adrian's go"): not provided, so desktop-typing runs share the desktop under the lock (RULE 4, Q12).

### 10.3 Proof journeys required on an installed build

Run each with the packaged renderer (MSIX), the gates set through whatever supported switch is added, a real person's IME settings, and write the log to a file that survives the run (D9). Pass means the stated log lines and on-screen result both exist.

Precondition (RULE 3, RULE 4, section 11): every Dell journey takes `D:\\Claude\\desktop.lock` itself and never asks whether the Dell is free, and aborts on foreground loss. Evidence runs take their source from the gate snapshot, not a new staged copy (RULE 8, RULE 11).

| # | Journey | Pass condition |
|---|---|---|
| J1 | Gates off (shipped default). Type Japanese in a text field, convert, commit; trigger a layout move mid-composition | Typing and commit work; the open list stays at its old place (documents the shipped behaviour). The log must first show a positive known startup line (e.g. `ime_subclass installed=1`); only then is the absence of `tsf_*` lines meaningful. Absence of lines alone is INCONCLUSIVE (installed MSIX logs held no renderer stderr, `renderer.md` 9.7) |
| J2 | `TSF=1`, no UI-less. Same journey | `tsf_associate ... hr=0x00000000`; a `tsf_edit` sequence matching the typed string; composition start/end pairs equal; no `tsf_init_failed`; no IMM-path `ime_replace`/commit evidence for the same text (so TSF, not IMM, handled it); text identical to J1 |
| J3 | `TSF=1`+`UILESS=1`. Type, Space to convert, trigger the layout move | The measured `GetWindowRect` of the `SwiftRightImeCandidates` window (from an outside observer) moves by the caret delta (within 12*scale px) and a screenshot shows the list at the caret; the `tsf_cand show` log rect is a cross-check only (the `SetWindowPos` result is ignored, `cand_popup.rs:674`) |
| J4 | J3 and drag the window by its title bar while the list is open; then send no input | List is next to the caret in a screenshot taken with its QPC time, with NO key, wheel or IME input for 2 s after the drop (fails today, D7) |
| J5 | J3, click row 2 with a real mouse | The field's marked range, read by an EXTERNAL observer (UIA or a screenshot of the field), is empty and the text is committed (the renderer's `tsf_composition event=end` line alone does not count, D5), foreground unchanged, no stray Return in a second app; repeat 20 times (D5). The interposition run is J12 (not part of this row) |
| J6 | NOT an installed-build journey: a fault-injection build (force `CreateWindowExW`, then `CreateHwndRenderTarget`, to fail), run separately from the others | A user-visible fallback or message exists, `tsf_cand show` is not logged (D6) |
| J7 | J3 with 125%/150%/250% scale and on a second monitor at a different scale; move the window between them, then send NO key, wheel or IME event for 2 s | Popup scale and position correct after the move without any list event (D7); no clipped rows |
| J8 | J3 with Chinese, Korean IMEs, the emoji panel and touch keyboard | Native lists still appear and work, or ours appears with all rows (D4) |
| J9 | J3 with Narrator on | A recorded Narrator transcript (speech-to-text on a Japanese model, or a person's written note) where each selection change, spaced more than the AX publish throttle apart (`view.rs:1466`, `publish_ax`; rapid Down presses are coalesced by design and need not each be spoken), yields one utterance containing the candidate text and `N of M`; pass = every change matches, none missing, none repeated ; plus a pointer/touch hit-test over the popup that must reach the list (D52) |
| J10 | 30-minute typing session with J3 | Capped lines still being written at minute 30 (specifically `tsf_lock granted` or `tsf_get_text_ext`; the uncapped `tsf_uiless cand` lines do NOT count, D9); R10 leak under 5 MB/min; no COM/handle growth |
| J11 | First keystroke after 5 minutes idle, TSF on | First two keys shown as marked text without a warm-up (D10) |
| J12 | Installed build, external instrumentation (no test hook): from a second process `PostMessage` the pick message to the render window while a second instrumented app is foreground and the list is open; then, separately, switch foreground between the click's post and handling using an external SendInput timing script | The second app receives zero Return events and the field text is unchanged (D5, D19, D21, D22). If this cannot be done on an installed build, the defects stay unproven |
| J13 | TIP with a page table missing or 10-row pages (or a test TIP) | A click on row N picks candidate N of the page shown (D26, D4) |
| J14 | Force an unmark failure at composition end (fault-injection build, separate from installed journeys) | The store reports it, no marked text remains (D30) |
| J15 | Password and read-only fields with TSF on | The IME is disabled or no candidates are drawn or logged (D32, D31) |
| J16 | Fields with 4,000, 5,000 and 5,000,000 UTF-16 units on the IMM path (gates off) and with TSF on | Text read back equals the field text, or an error is reported (D37, D39) |
| J17 | Alt-Tab away and back mid-composition; Win+Space mid-composition; disable or remove the field mid-composition | The list returns, the composition ends cleanly, the log shows the TIP change (D45, D20) |
| J18 | Convert a long multi-clause sentence and move the target clause with Left/Right | The list sits next to the converting clause (D46) |
| J19 | Occlude the popup with another window, lock/unlock, and (if available) change display scale while the list is open | The popup repaints without a new IME event (D42, D6) |
| J20 | `TSF=1` without UI-less, IME window position | An external observer locates the Microsoft IME's own candidate window (UIA or window enumeration) and compares it with the caret before and after a layout move, or the driver reports the check as NOT-RUN/FAIL instead of passing it from our `GetTextExt` answers (D51) |

### 10.4 Summary of this contract's claims I could not verify

- Whether packaged-app stderr reaches any file.
- Whether the "two clean ime-f7-tsf runs 20/20" in the issue are among the r7* files (the r7b clean runs show `pass=20 fail=0 not_run=1`, probably those).
- What caused the `click-b` failure.
- Any behaviour on Windows 10, Windows 11 ARM, or Windows builds other than the Dell's (OS build not recorded in the logs I read).

## 11. Owner decisions as rules (Adrian's decisions pass, 2026-10-29)

Scope: SwiftRight is not an app (RULE 14); rules that bind apps built on it are recorded as not applicable to this subsystem. Source: `/Volumes/D/scratch/swiftright-decisions-digest.md`, table `docs/contracts/ime-tsf-candidate.md`. Quotes are copied exactly as given in that digest; where the digest says "none (derived)" there is no Adrian wording on record and the rule says "derived from". Decisions by Astra, the lead or Sage are not Adrian's and are in 1.2 only as owner decisions. "CONFLICT with <id>" marks a contract sentence that contradicts a rule; each conflict has a defect row (D47, D49).

### 11.1 Rules

| Rule | Decision id | Rule text | Source (file:line or issue, date) | Adrian's words | Contract effect |
|---|---|---|---|---|---|
| RULE 1 | A2 | Agents decide what they or Astra can resolve and log it in decisions.md; Adrian is asked only for private input, destruction, spend, send, publication, production. | `/Volumes/D/claude/decisions.md:146`, 2026-10-15 | "stop asking me questions a that can be solved either by you or by Astra on codex cli" | Row present in 1.2 ("standing rule: decide, do not ask"). The questions in 11.2 are limited to the reserved categories or to decisions only he can make. No conflict. |
| RULE 2 | A30 | The IME candidate list not following a layout move (#33 accepted limit) is to be revisited later; #45 owns it. | issue #45 body, 2026-10-21 (paraphrase "Adrian wants it revisited later") | none (derived from issue #45 body) | 1.2 and 10.2. No conflict. Default-on remains the lead's decision (Q11). |
| RULE 3 | A3 | Never ask Adrian whether the Dell desktop is free: take `D:\Claude\desktop.lock` by compare-and-set, run, release. | memory `dell-desktop-runs-no-asking.md`, 2026-10-21; cited at `docs/contracts/test-harness.md:20` | "stop asking and just get on with it" | Every Dell journey in 10.3 (J1-J19 that need a desktop) takes the lock and does not ask. Added as a precondition below the journey table. No conflict. |
| RULE 4 | A17b, A18 | Window-targeted input is the default; any Dell windowed run holds the lock; native IME and Narrator runs need an interactive session, a foreground check and abort-on-focus-loss. A second isolated interactive Dell session is to be spiked; until qualified, native-only tests use the shared desktop under the lock. | derived from `docs/sr1-plan.md:36-42` (Adrian, 10 October 2026; paraphrase); issue #45 comment: Hyper-V VM "held for Adrian's go" | none (derived) | The harness already aborts on foreground loss (`input-gate-no-foreground-abort` in every log). 10.2 item 7 records the missing isolated session (Q12). No conflict. |
| RULE 5 | A27 | QA, test, mock and dev-control code is stripped from release builds entirely, never behind a flag. | `/Volumes/D/claude/AGENTS.md` "RightKit first" last bullet; cited at `docs/contracts/renderer.md:27` (no dated verbatim words found) | none (derived from AGENTS.md) | CONFLICT with A27: 4.1 gates `_FOLLOW_MODE`, `_UILESS_PICK`, `_SYSTEM_CARET` (D47). |
| RULE 6 | A22 | Placement by class, never by consumer count: foundation = a mandatory-set row; add-on = any other catalogued capability, RightKit-owned from its first consumer; app-specific = product domain logic only; non-product code "in an app" needs an expiring exception. | `/Volumes/D/claude/decisions.md:1982-1985`, 2026-10-24 | "can you lock this as my decision and then get it done too?" | Not a conflict (SwiftRight is not an app, RULE 14). D48 is an open placement question for the lead. |
| RULE 7 | A28 | Full Mac versus Windows parity table per app. | issue #85 body, 2026-10-22 (status "Not started") | "I want full parity table between Mac and Windows. I want to know exactly where and why my apps differ on both platforms." | Not applicable to SwiftRight itself (RULE 14); it binds apps built on it. The Mac value of this subsystem was never measured; recorded as a gap in 10.2, not as a parity row. |
| RULE 8 | A36 | Do not leave repo copies or stage directories behind on the Dell or Mac: a few rolling stages, clean up when a lane finishes. | memory `cleanup-build-copies.md`, 2026-10-09 (after 54 copies were found) | "delete the files on both machines" | Not a conflict by itself: A36 allows "a few rolling stage dirs"; it is breached only if stages remain after the lane finished (state unknown, D49). |
| RULE 9 | X1 | M22: every app exposes a headless CLI contract, mandatory. | `/Volumes/D/claude/decisions.md:2338-2340`, 2026-10-29 | "Cli for every app, yes." | Not applicable: SwiftRight is not an app (RULE 14); apps built on it carry M22; this subsystem adds no CLI surface. Q1 closed. |
| RULE 10 | X2 | E19: one signing identity per product for every build. | `/Volumes/D/claude/rightkit/docs/GATE-CONTRACT.md:34` and `:206`, 2026-10-29 | "every build has to have the same signing identity" | Binds apps built on SwiftRight, not this subsystem (RULE 14). Only an evidence gap remains (D50). |
| RULE 11 | X5 | No scratch copies: delete all scratch copies of source, stages and builds; no new ones. | derived from the lead brief of 2026-10-29; related Adrian words in A26 and A36 | none (derived) | CONFLICT with X5: section 9 and D3 (D49). |
| RULE 12 | X3 | Apps are separate products per OS; infrastructure products release together. | derived from the lead brief of 2026-10-29 | none (derived) | Q3 answered: SwiftRight is infrastructure and versions with the tuple; this renderer is Windows-only (`lib.rs:9`). |
| RULE 13 | X4 | Publication runs through CI by default; local publication only on Adrian's own words for the named build. | `/Volumes/D/claude/rightkit/docs/GATE-CONTRACT.md:39` (attributed to Adrian, 2026-10-29; paraphrase) | none (derived) | Not applicable: this subsystem publishes nothing. No conflict. |
| RULE 14 | (new) | SwiftRight is not an app; app-scoped RightKit rules (M22 CLI, per-app parity table, E19 per-product signing, A22 ownership as an app) do not bind SwiftRight itself; they bind apps built on it. A contract for SwiftRight is welcome as an advisory reference. | `/Volumes/D/claude/decisions.md:2342`, 2026-10-29 (relayed by the RightKit lead via Pulse chat 78dfb05c-ce0c-49ab-8dba-ded550ee5af9, not independently read from the transcript) | "Swiftright isn't an app and should never have been work through a contract there; though a contract there might be helpful" | Applied: status line, RULE 6, 7, 9, 10, 12; D48, D50. |

Precondition added to 10.3 (RULE 3, RULE 4): every Dell journey takes the desktop lock itself, never asks whether the Dell is free, and aborts on foreground loss.

### 11.2 Decisions needing Adrian

Only Q4 and Q12 are Adrian's (RULE 1: reserved categories, deletion and a system change on the Dell). Each follows: what it is / why my recommendation / evidence for and against.

**Q4. What exactly is a "scratch copy", and how are they deleted on the Dell?**
- What it is: Whether the staged `.work\sr0-ime45\src` trees behind every measurement (D49) are scratch copies and how they may be removed.
- Why my recommendation: A scratch copy is any copy of source, stage tree or build output outside the primary checkout and the gate snapshot; delete by one approved sweep (Recycle Bin from an interactive Dell task), then take sources from the gate snapshot.
- Evidence for and against: For: A36 and X5. Against: A17c forbids deleting over SSH, A26 says no automatic deletes without approval; the harness still needs `.work` trees until the gate snapshot supplies them.

**Q12. Host changes the proofs need: an isolated interactive Dell session (#45, A18).**
- What it is: Hyper-V or another isolated session for desktop-typing proofs (10.2 item 7).
- Why my recommendation: One time-boxed go for the Dell (Hyper-V change and reboot); agents do not create OS accounts.
- Evidence for and against: For: the R7 loop failed repeatedly when the shared desktop was in use (9.4). Against: it is a system change that takes the console from your session.

### 11.3 Closed or decided elsewhere (no longer asked of Adrian)

| Question | Status | Source |
|---|---|---|
| Q1 M22 for SwiftRight | Closed: not applicable, SwiftRight is not an app | RULE 14, `decisions.md:2342` |
| Q2 E19 and staged builds | Not an Adrian question: E19 binds apps (RULE 14); the staged-binary identity is an evidence gap (D50); the lead or Astra may interpret it | RULE 1, RULE 14 |
| Q3 SwiftRight infrastructure | Answered: infrastructure, versions with the ABI tuple (tuple 13 binds renderer, bridge and MSIX, `sr0-freeze.md`) | RULE 12, RULE 14 |
| Q9 A22 ownership | Open placement question for the lead (D48), not a conflict | RULE 6, RULE 14 |
| Q10 env gates in release builds | For the lead or Astra under RULE 1: A27 conflict for the diagnostics (D47); the TSF/own-list opt-in stays env-only until a Settings key is added | RULE 1, RULE 5 |
| Q11 default-on for TSF and own list | Already decided by the lead: stay opt-in (`decisions.md:1920-1924`, "Approved by: lead"); the R7 evidence behind the 1923-1924 entry is weaker than recorded (9.4, D51) | `decisions.md:1920-1924` |
| Q15 parity table | Not applicable to SwiftRight itself (RULE 7, RULE 14) | RULE 14 |
