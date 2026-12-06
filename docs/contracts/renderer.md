# Renderer contract: swiftright-render (GPUI window, C ABI, frames, input, text, images, lifecycle)

Status: **advisory reference, not a governing contract.** Revised after adversarial review, 2026-10-29. Repo: Orthic-Labs/swiftright (public), branch master, working tree at 2a338b037.
Standing: decisions.md "2026-10-29 SwiftRight is not an app; a contract there may still help" (relayed, not independently read from the transcript): "Swiftright isn't an app and should never have been work through a contract there; though a contract there might be helpful". App-scoped rules (M22 headless CLI, per-app parity table, E19 per-product signing, A22 placement as an app) bind apps built on SwiftRight, not SwiftRight itself. Where this file lists such a rule it is written as an obligation on the consuming app. Build rule for any change here: AGENTS.md "build only through `rightkit-gate` ... from a commit snapshot", owner chat only; no agent builds.
Scope: `render/swiftright-render` (Rust cdylib `swiftright_render.dll`, gpui =0.2.2, Windows x64 only) and the C ABI in `render/swiftright-abi/include/swiftright.h`: bootstrap and version negotiation, the `renderer-0.N-<sha8>` pins, `swr_run` and the window lifecycle, `swr_commit` frame submission and painting, input events, text measurement and DirectWrite faces (`dwr.rs`), images, modals, ticks, the shutdown pump, diagnostics (`SWR_FRAME_LOG` and the stderr lines), DPI and the explicit render scale.
Out of scope, named only: IME and TSF (`tsf.rs`, `cand.rs`, `cand_popup.rs`, and the IME half of `view.rs`, roughly lines 1126-2011: `EntityInputHandler`, `ime_*` callbacks, system caret, `WM_IME_*` handling, `SWIFTRIGHT_IME_*` variables) belong to the IME contract; accessibility (`ax.rs`, the AccessKit adapter, UIA mapping, `EV_AX_ACTION`) belongs to the accessibility contract. The two share one window procedure (`ime_subclass_proc`, view.rs:1905) and one frame path with this contract; the boundary is described in 2.4.
Source of each fact: file:line in the working tree, or a named log. Statements marked "(inferred)" are reasoning from code, not observed. Nothing here was built or run; the Swift host side was skimmed, not audited.

## 1. Purpose and the owner's decisions

The renderer is the Windows half of "one Swift codebase, real SwiftUI on Mac, an owned SwiftUI-semantics runtime on Windows" (docs/architecture.md AD2). Swift owns identity, state, layout and the paint vocabulary; the renderer owns the OS window, the message loop, GPUI painting, text shaping and measurement, hit-testing, the frame clock, modals and the accessibility publication. Public API never leaks GPUI or Rust types (AD6).

Governing decisions (quoted or cited):

| Source | Decision |
|---|---|
| docs/architecture.md:28 | "Published `gpui 0.2.2` alone cannot satisfy this prerequisite"; the chosen set is published gpui 0.2.2 plus accesskit_windows 0.35.1. Cargo.toml pins every crate with `=`. |
| docs/architecture.md:176 | "Exact compatibility is initially required, including Swift callback tables. Validate before exchanging runtime-owned allocations ... mismatch produces deterministic startup diagnostics." |
| docs/architecture.md:170,172 | Drain Swift jobs only where GPUI borrows are released; Rust supplies coalesced on-demand display ticks; "reject new work after shutdown begins". |
| docs/architecture.md:174 | Menus and dialogs are "requested asynchronously, opened after current drain & borrows unwind, then report results through the bounded UI queue". |
| docs/architecture.md:238 (scope revision 1, 2026-10-09, Adrian) | Qualified targets are Windows x64 and macOS arm64 only; "the bridge/renderer may assume x86_64 on Windows". |
| docs/sr1-decisions.md H17 (2026-10-16) and decisions.md "SwiftRight: explicit render scale as a product feature (H17)" | "add a documented, public render-scale parameter on window creation ... One scale source drives size, measurement, text, hit-testing and UIA. It behaves the same in debug and release." Approved by Legion on Sage's recommendation under Adrian's standing authority. |
| docs/sr1-decisions.md H40/H41 (2026-10-18) | Wheel arrives as opt-in `SWR_PTR_WHEEL` (ABI 0.11); one notch is 3 lines (Windows setting). |
| decisions.md "2026-10-19 SwiftRight R10 leak flag: renderer TextCache fix and tuple 13" (Astra) | "Byte-budget TextCache, bypass oversize entries ... 5.0 limit and window unchanged." |
| decisions.md 2026-10-19 #24 | Drop the held IME candidate-follow patch from SR0; SR1 owns the TSF route. (Boundary only.) |
| decisions.md 2026-10-16 (Adrian) | Local Mac/Dell work for iteration is allowed; "long sweeps ..., signing and publication run in GitHub Actions". Rule R-A6 (section 11): iterative local work is allowed; long sweeps, signing and publication run in Actions (render-windows.yml header: public repo, compile and test in Actions). Current workspace rule on top of that: AGENTS.md "Build only through `rightkit-gate` ..., one build per host, from a commit snapshot", by the owner chat only. |
| decisions.md "2026-10-24 UI stack" (line 1988) | "No new UI toolkit (GPUI, gpuix-svelte, egui, ...) is adopted", with the SwiftRight pilot (SR4 gate: at most 110% of the React/Tauri baseline on startup, process-tree memory, wake-ups and shipped bytes) as the revisit point. This renderer is GPUI, so it exists as the pilot exception; the SR4 bar is its exit criterion, and nothing in this file extends GPUI adoption beyond SwiftRight. |
| docs/sr0-freeze.md:1-22 | SR0 frozen 2026-10-20 on tuple 13: ABI 0.6, renderer `1aa8ad22171c...` (source 91400f36e). "ABI 0.6 and the tuple 13 members do not change; product work continues on master under SR1." |
| decisions.md "Strip QA, test, mock & dev-control code from release builds entirely, never behind a flag" (AGENTS.md, RightKit first) | Governs the diagnostic variables in 4.2 and 8. |

RightKit owner lookup (AGENTS.md "RightKit first"): `rustright owns logs`, `owns clipboard`, `owns window` all returned "No matching RustRight capability" on 2026-10-29. Those names may simply not be catalogue names; I do not claim there is no owner. In-tree use of RightKit: `rightkit-logs =0.3.0` (default features off) writes the `SWR_FRAME_LOG` trace (trace.rs:316-322). Everything else here is "none" today. Whether clipboard, cursor, window or logging should become RightKit capabilities is an open placement question for the apps built on SwiftRight, not a rule on SwiftRight itself (decisions.md 2026-10-29; Q9).

## 2. Components and boundaries

### 2.1 Who calls whom

```
Swift app (SwiftRightRuntime / SwiftRightHost)            UI thread = thread that calls swr_run
  SwiftRightBridge (Loader, Negotiation, Bridge, Marshal)
    LoadLibraryW("swiftright_render.dll" | $SWIFTRIGHT_RENDER_DLL)   Loader.swift:13,35
    swr_bootstrap_query[_vNN] -> validate sizes -> swr_get_api[_vNN]
    swr_run(opts, callbacks)   ------ blocks ------>  swiftright_render.dll
                                                        view::run -> gpui Application::run -> launch
  callbacks (UI thread): loop_ready, drain, events_available, tick, window_closed, ime_*
    drain  <- renderer's drain task, on every wake of the host main-queue HANDLE
    swr_commit / swr_measure_text / swr_event_pop / ... called from drain, tick, events_available
                                                        gpui 0.2.2 (DirectX) paints from Rust-owned tree
                                                        AccessKit SubclassingAdapter (ax.rs, other contract)
```

Threads in the renderer: the UI thread (swr_run caller; GPUI runs here); `swr-wake-waiter` (blocks forever on the host's wake HANDLE, rt.rs:337-347); `swr-paint-edge` (DwmFlush loop, started by `pace::init` even when pacing is off if the trace is on, pace.rs:117-145); `swr-post-close-timer` (view.rs:2383-2399); GPUI's own threads; AccessKit callback threads (other contract).

### 2.2 The C ABI

Header `render/swiftright-abi/include/swiftright.h` (1584 lines), two identical regular files (blob 8f18aca7 at `render/swiftright-abi/include/swiftright.h` and `packages/SwiftRightBridge/Sources/CSwiftRight/swiftright.h`, both mode 100644), kept equal by `scripts/check-bridge-header.sh`. Base is "0.6" (`SWR_ABI_MINOR 6`, header:132); every later revision is additive behind a new pair of exports.

| Export family | Rev | Table / struct size | Fn count | Source |
|---|---|---|---|---|
| `swr_bootstrap_query`, `swr_get_api` | 0.6 (legacy view, still answered) | api 136, bootstrap 88 | 16 | lib.rs:58,92; abi.rs:7-8 |
| `_v07` (+ `swr_font_register`, `swr_font_resolve`) | 0.7 bundled fonts | api 152 | 18 | lib.rs:127,168,205,258; abi.rs:10-11 |
| `_v08` (+ `swr_measure_text_v08`, `swr_text_run_faces`, `swr_font_face_metrics`, `swr_system_font_info`) | 0.8 text extension, minimal form | api 184 | 22 | lib.rs:996,1233,1406,1566,1607,1708; abi.rs:13-14 |
| `_v09` | 0.9 slider role, `RUN_POINTER_MOVES` | same 22-fn table | 22 | lib.rs:1020,1227; abi.rs:16 |
| `_v10` | 0.10 explicit render scale, `swr_run_options_v10` = 48 bytes | same table | 22 | lib.rs:1048,1221; abi.rs:18; decision H17 |
| `_v11` | 0.11 `SWR_PTR_WHEEL`, scroll-bar role 16 | same table | 22 | lib.rs:1072,1215; abi.rs:20 |
| `_v12` | 0.12 `SWR_PRIM_PATH`, path clip, `swr_transaction_v12` | same table | 22 | lib.rs:1096,1209; abi.rs:22 |
| `_v13` | 0.13 accessibility extras (hint, value, description, header, link) | same table | 22 | lib.rs:1124,1203; abi.rs:24 |
| `_v14` + `swr_text_run_outline` | 0.14 glyph outlines of a retained run | `ApiV14`, 23 fns; a caller with 184 bytes still gets the 0.8 table | 23 | lib.rs:673,1152,1181; abi.rs:26-27 |

Rules the code enforces:
- Every export contains panics (`guard!`, lib.rs:46-52) and returns `SWR_E_PANIC` (-2). Callbacks run under `call_host` (rt.rs:464-480, `catch_unwind`) with Rust panics caught and counted; a Swift `fatalError` or trap does not unwind into Rust and ends the process, so `host_panics` counts only Rust-side panics in the wrapper (`host_panics`).
- UI-thread-only is the default; thread-safe entry points are `swr_bootstrap_query*`, `swr_get_api*`, `swr_request_quit`, `swr_window_request_close`, `swr_get_stats` (header:55-60; lib.rs:346-366,927-941). `swr_font_face_metrics` and `swr_system_font_info` also run on any thread (no `on_ui_thread` check, lib.rs:1607-1625; header:1167 "Same threading as swr_font_face_metrics").
- Callbacks are non-reentrant (`enter_host`, rt.rs:445-460): a nested callback is refused and counted (`reentry_refused`). Only `events_available` is re-signalled (view.rs:2306-2313). A refused `drain` is ignored (view.rs:2299-2304). A refused `tick` is lost: `TICK_PENDING` is already cleared and `deliver_tick` does not re-arm it (view.rs:2314-2316, 2021-2031) (D23). The header's "drain/tick/events are re-signalled" (header:80) is therefore only true for events.
- Handles are generation-tagged u64 (low 32 slot, high 32 generation); a stale one is `SWR_E_STALE_HANDLE` (-6). Window handle is `(gen << 32) | 1` (rt.rs:224-227).
- Status codes: abi.rs:95-111 (`E_BAD_ARG` -1 ... `E_UNSUPPORTED` -15; `SWR_EMPTY` 1 for an empty event queue).
- Geometry is physical pixels from the client top-left; font size and line height are DIPs; text offsets are UTF-8 bytes unless the field says UTF-16 (header:111-117).

Core calls:

| Call | Contract (code) |
|---|---|
| `swr_run(opts, cb)` lib.rs:298 | Blocks. Needs `struct_size` >= sizeof, `cb.drain` non-null, non-null wake HANDLE, width/height DIP non-zero. Title UTF-8 (default "SwiftRight"). `struct_size >= 48` carries `render_scale`: 0 = none, [0.25, 16] accepted, else `E_BAD_ARG` before any state changes (scale.rs:12-30). A second call, or a call after shutdown, is `E_STATE` (lib.rs:334): the process gets exactly one window, one run. |
| `swr_commit(tx)` lib.rs:394 | UI thread; `E_ABI` if smaller than sizeof; `E_SHUTDOWN` after shutdown began; `E_STALE_HANDLE` for a wrong window generation; version must strictly increase (`E_STALE_VERSION`, tree.rs:525-527); limits 4096 upserts, 4096 removes, 65536 primitives (abi.rs:225-227), 4096 paths, 1<<20 path commands, 1<<21 points (abi.rs:229-231), 4096 AX extras (abi.rs:958). All-or-nothing: decoded and validated before the tree changes. Never calls the host or GPUI; it updates Rust state, stores the snapshot, sets `PRESENT_PENDING`, wakes the drain task. Inside an `ime_*` callback the commit is stored but presented after the callback unwinds (counted `commits_deferred`, lib.rs:497-501). |
| `swr_measure_text` / `_v08` lib.rs:532,1406 | Synchronous, read-only; `\r` and `direction != 0` are `E_UNSUPPORTED`; empty family means "Segoe UI" (lib.rs:581-585); returns a retained run handle (limit 65536 live, `E_TOO_LARGE`, text.rs:15,143) and optional lines; results in physical px at the request's scale. |
| `swr_text_run_cells/outline/faces/release` | Per-character geometry, glyph outlines (two-call convention, lib.rs:673-698), faces used, release. |
| `swr_event_pop` lib.rs:717 | Pops the oldest event whose window is live; `SWR_EMPTY` otherwise. |
| `swr_request_ticks(window, on)` lib.rs:736 | Starts or stops coalesced display ticks (`request_animation_frame` per presented frame). |
| `swr_request_modal(window, req)` lib.rs:758 | MessageBox (1..3 buttons), popup menu (<= 64 items), task dialog (<= 8 buttons). One pending request (`E_QUEUE_FULL`). Result as `EV_MODAL_RESULT`. |
| `swr_image_register/release` lib.rs:852,905 | RGBA8 straight alpha copied into a GPUI `RenderImage` (R and B swapped); limits 8192 px per side, 64 MiB, 4096 live (abi.rs:161-163). |
| `swr_shutdown_complete` lib.rs:944 | Ends the post-close pump; `E_STATE` before close; idempotent. |
| `swr_get_stats` lib.rs:927 | Any thread. 200-byte `swr_stats` (rt.rs:70-96): drain/wake/tick/paint/commit/measure/event/ax/ime/post-close counters and the `live_nodes` gauge (tree nodes + live runs + live images). |
| `swr_window_get_metrics` lib.rs:368 | UI thread. Reads atomics `WIN_W/H/SCALE/ACTIVE`; `active` is written only from `paint_root` (view.rs:1090). |
| `swr_window_request_close`, `swr_request_quit` | Set a flag and wake. Not a veto path: see D9. |

### 2.3 Events (what the renderer actually emits)

| Event | Emitted by | Notes |
|---|---|---|
| `EV_KEY` / `KEY_DOWN` | view.rs:553 (GPUI key-down on the root div) | `text` holds key name (cut to 31 bytes) then `key_char`; capacity 64 (abi.rs:206). `node` = latest focus node. |
| `EV_KEY` / `KEY_UP` | never | constant declared (abi.rs:174), no producer (grep). |
| `EV_POINTER` DOWN/UP | view.rs:574, left button only | handlers are registered for `MouseButton::Left` only (view.rs:717,720). `i1` = click count. |
| `EV_POINTER` MOVE | view.rs:598 | only if the host set `RUN_POINTER_MOVES` (flags bit 0); identical consecutive positions dropped; `i0` bit: left down / left window; pointer-leave sends node 0, x = y = -1. |
| `EV_POINTER` WHEEL | view.rs:650, via the subclass (view.rs:1960) | only if the host set `RUN_POINTER_WHEEL` (flags bit 1); then GPUI does not also get the message. `i0` vertical, `i1` horizontal, 120 per notch. |
| `EV_FOCUS` | never | declared as "window focus: i0 = 1 gained / 0 lost" (header:556); no producer. |
| `EV_MODAL_RESULT` | view.rs:402-456 | `arg` = request id, `action` = kind, `i0` chosen id, `i1` index (-1 dismissed, -2 could not be shown). |
| `EV_WINDOW_METRICS` | view.rs:2103-2128 | pushed when width, height or scale changed, and once more on a DPI change under an explicit scale. |
| `EV_IME`, `EV_AX_ACTION` | IME / accessibility contracts | named only. |

Queue: bounded 256 (rt.rs:232); a full queue drops the new event and counts `events_dropped_full` (rt.rs:244-256); events for a dead window are dropped at pop (`events_dropped_stale`). Hit-testing is by physical px against committed node bounds, topmost `NODE_HIT_TARGET` wins; a disabled node (or one below a disabled one) swallows the press and reports node 0 (tree.rs:105-135). Hit bounds are not intersected with clip rects (tree.rs:122-135) (inferred consequence: a node scrolled out of a clip still hits if the host leaves it a hit target).

### 2.4 Boundaries

- Host: `SwiftRightBridge` (loader, negotiation, marshalling) and `SwiftRightHost` (painters, text measurer) call the ABI; they own layout, state, every control painting rule, focus intent and node ids. Negotiation stops at 0.13 in Swift (`BridgeRevision` has v06..v13, Negotiation.swift:14-23); 0.14 is picked up by name: `GetProcAddress("swr_text_run_outline")` when revision >= 0.13 (Loader.swift:23-28). `swr_bootstrap_query_v14` and `swr_get_api_v14` are exported and have no Swift caller (grep).
- IME/TSF: `swr_run`'s `ime_*` callbacks, `WM_IME_*`, the system caret, TSF store and candidate popup. Shared with this contract: the window subclass (paint pacing, `WM_SWR_PAINT`, `WM_SWR_MODAL`, wheel all live in `ime_subclass_proc`, view.rs:1905-1997) and the commit-inside-IME deferral. If `SetWindowSubclass` fails (logged `ime_subclass installed=false`, view.rs:2008) pacing, modals and wheel handling stop working too (D11).
- Accessibility: `ax.rs`, `SubclassingAdapter`, AX publication throttle. The throttle policy variables (`SWR_AX_OFF`, `SWR_AX_MIN_MS`) are documented here only because they sit in `view.rs`'s present path; their semantics are the accessibility contract's.
- Fonts: bundled fonts are registered by the host (`swr_font_register`); system faces are enumerated by `dwr.rs` over DirectWrite; shaping and painting are always GPUI (decision G17: no own run pipeline).
- RightKit: only `rightkit-logs` (trace file). No clipboard, cursor, window, notification or logging-schema owner is used by the renderer.

## 3. State and authority

| State | Where | Who may change it |
|---|---|---|
| Node tree, runs, images, text cache | `thread_local UI` (view.rs:170-179): `Tree`, `RunSlab` (65536), `Slab<TrackedImage>` (4096), `TextCache` | UI thread only, through `with_ui`, which returns `E_BUSY` on a nested borrow instead of panicking (view.rs:181-186). |
| Committed AX snapshot | `ax::lock_ax()` shared mutex | `swr_commit` (UI thread) writes; AccessKit callback threads read. |
| Run flags | atomics in rt.rs:158-215: `UI_THREAD`, `RUN_STARTED`, `SHUTDOWN`, `LIVE_WINDOW`, `IME_NODE`, `FOCUS_NODE`, `SNAPSHOT`, `QUIT/CLOSE_REQUESTED`, `ANIMATING`, `PRESENT_PENDING`, `POST_CLOSE_*`, `WIN_*` | Any thread for the request flags; the drain task owns the lifecycle transitions. |
| Event queue and wake signal | rt.rs:232-330 (mutex-guarded deque, pending counter + one stored waker) | `push_event` from any thread; pop on the UI thread. |
| Render scale override S and GPUI scale G | scale.rs:19-24 (atomics); set once in `swr_run` | Host chooses S at run; G follows the display. |
| Registered bundled fonts | `font::REGISTRY`; bytes `Box::leak`ed for the process (lib.rs:236); max 64 faces, 32 MiB each (font.rs:16, abi.rs:84) | Host via `swr_font_register`. GPUI 0.2.2 cannot remove a font, so registration is permanent. |
| DirectWrite font set | thread-local `Dw`, built on first use, never refreshed (dwr.rs:25-60) | Nobody; see D15. |
| Pending modal | `MODAL: Mutex<Option<ModalPending>>` (view.rs:208) | `swr_request_modal` fills; drain task or the posted message takes. |
| Trace buffers | static `Mutex<Vec>` preallocated (trace.rs:154-165) | Spans/edges/memory samples from several threads; written once at shutdown. |

Authority rules: the Swift host is the single writer of the scene; the renderer never lays out controls (docs/architecture.md:164). The renderer decides only paint, hit-test, text geometry, the frame clock and the OS window. Release builds and debug builds behave the same (H17).

## 4. Lifecycle and every timer, limit and env gate

### 4.1 Lifecycle

1. Host loads the DLL, validates, gets the table (2.2).
2. `swr_run` (UI thread): sets per-monitor-v2 DPI awareness (`SetProcessDpiAwarenessContext(-4)`, result logged, view.rs:2477-2478); stores the host callbacks; starts `swr-wake-waiter`; runs `Application::run` (view.rs:2488).
3. `launch` (view.rs:2163): computes the requested logical size (`dip * S / G` with an override, else `dip`), opens the window hidden (`show: false`), `WindowBackgroundAppearance::Opaque`, installs the subclass, `pace::init`, attaches the AccessKit adapter, focuses and activates; reads the client rect and DPI from Win32 for the first metrics (GPUI reports 0x0 at scale 1 while hidden); logs `window hwnd=... style=... exstyle=... background=Opaque`.
4. The drain task (view.rs:2271-2378) calls `settle_client_metrics` then `loop_ready(ctx, window)`; then loops on `WaitSignal`: host `drain`; `events_available` if events are queued; one `tick` if a tick is pending; `present()` if a commit or kick is pending (AX publish + `window.refresh()`); quit/close handling; modal start. Frames are painted from `WM_PAINT` (GPUI's vblank paint or the paced one, 4.2).
5. Close: `swr_request_quit` or `swr_window_request_close` sets `SHUTDOWN`, stops ticks, removes the window. A user close (X button) reaches GPUI first; `on_window_closed` sets `WINDOW_CLOSED` (view.rs:2267-2270). The drain task then clears `LIVE_WINDOW`, raises `POST_CLOSE_ACTIVE`, arms the 5 s timer, calls `window_closed`, releases tree, runs and images, clears events (view.rs:2348-2373).
6. Post-close pump: drain (and `events_available`) keep running on wake until `swr_shutdown_complete` or 5000 ms. GPUI posts `WM_QUIT` when the last window closes, so `finish_post_close` finishes the phase on the UI thread if `Application::run` returned first (view.rs:2425-2468). `swr_run` then prints the shutdown lines, dumps the trace, and returns `SWR_OK` (or `E_PLATFORM` if the window failed to open, view.rs:2551-2555).

### 4.2 Timers, limits, gates (all values from code; the Default column is what ships if nothing is set)

| Item | Value / default | Where |
|---|---|---|
| Post-close bound | 5000 ms, counted in `post_close_timeouts` | abi.rs:211; view.rs:2385-2395 |
| AX publication interval `SWR_AX_MIN_MS` | 100 ms; 0 = every commit; unparsable or negative value silently becomes 100 / 0 | view.rs:467,501-503 |
| `SWR_AX_OFF` | unset (publish); `1` = never publish | view.rs:501 |
| Paint pacing `SWR_PAINT_PHASE_MS` | 0 = off (GPUI's own WM_PAINT); unparsable value silently becomes 0; a stale edge clock (> 6 periods) or a pending paint older than 4 periods passes through | pace.rs:23-27,117-125 |
| `SWR_FRAME_LOG` | unset = no trace. Set = trace file written once at shutdown | trace.rs:226 |
| `SWR_MEM_DEEP` | unset; `1` with the trace: heap and address-space walk every 5th memory sample | trace.rs:234 |
| `SWR_MODAL_LEGACY_SPAWN` | unset (posted `WM_SWR_MODAL`); `1` = old spawn path forced. The same spawn path is also the production fallback whenever `PostMessageW` fails or `MAIN_HWND` is null (view.rs:2333-2341; D28) | view.rs:221-228 |
| Trace caps | 150,000 spans, 20,000 edges, 4,096 memory samples; records past the cap are silently dropped | trace.rs:154-156 |
| Event queue | 256 | rt.rs:232 |
| Text runs / cache | 65,536 live runs; cache 512 entries and 8 MiB; an entry over 2 MiB is not cached; when full the whole cache is cleared | text.rs:15-22,338-348 |
| Images | 8192 px per side, 64 MiB, 4096 live handles | abi.rs:161-163 |
| Fonts | 32 MiB per file, 64 faces, family name 64 | abi.rs:84-85; font.rs:16 |
| Render scale | 0.25 to 16; 0 = none | scale.rs:12-15 |
| Max lines (`SWR_M08_MAX_LINES`) | 1..1000 | abi.rs:46 |
| Modal items | menu 64, dialog 8, ids non-zero, unique, <= i32::MAX | abi.rs:219-220; lib.rs:812-826 |
| Host wake | waiter blocks on the HANDLE with INFINITE timeout; any wait result other than 0 stops it | rt.rs:337-347 |
| DPI awareness | per-monitor-v2 set by the renderer if the process has none | view.rs:2477 |
| Host-side | `SWIFTRIGHT_RENDER_DLL` overrides the DLL path; default name `swiftright_render.dll` | Loader.swift:13,35 |
| IME-owned (named, not specified here) | `SWIFTRIGHT_IME_TSF`, `_UILESS`, `_UILESS_PICK`, `_FOLLOW_MODE`, `_SYSTEM_CARET` | tsf.rs:82,89,862,1403; view.rs:1816 |

Frame model (facts): every presented frame repaints the whole tree; the window is cleared with an opaque white quad (`rgba(0xFFFFFFFF)`, view.rs:1068) before the host's primitives; ticks come from `request_animation_frame` while `ANIMATING` and carry a QPC-derived timestamp (view.rs:1105-1111; 2021-2035).

## 5. Failure modes

The renderer never shows UI text of its own except the modal dialogs the host asked for. Everything else is a status code to the host, a stderr line, or silence.

| Failure | What happens / what the user sees | Retry or fallback |
|---|---|---|
| DLL missing or on a bad path | Host prints `SWR_STARTUP_ERROR: renderer not found <path>` (win32 2, 3, 126), exit code 78, no window (Loader.swift:37-39; SliceApp WindowsBootstrap.swift:10-24) | none |
| Win32 127 | `SWR_STARTUP_ERROR: renderer load failed <path> (win32 error 127, procedure not found; the host must embed the ComCtl v6 manifest dependency: comctl32 TaskDialogIndirect)` | fix the manifest |
| Wrong architecture | `... (win32 error 193, wrong architecture)` | none |
| Other load error | `... (win32 error N)` | none |
| Missing / half-exported versioned symbols | `SWR_STARTUP_ERROR: missing symbol swr_get_api_vNN (swr_bootstrap_query_vNN present)` (or the reverse); a 0.8..0.13 table with a null entry: `SWR_STARTUP_ERROR: 0.8 function table has a null entry`; a host that requires a newer revision: `SWR_STARTUP_ERROR: renderer is ABI X (no swr_bootstrap_query_vNN), host requires Y` (Negotiation.swift:34-80) | the host falls back to the highest fully exported revision at or above its `minimum` (0.9 to 0.8 to 0.7 to 0.6, recursively); never below `minimum` |
| Size/arch mismatch | `SWR_STARTUP_ERROR: abi mismatch expected 0.N got a.b`, `arch mismatch expected x86_64 got X`, `pointer width mismatch ...`, `<name> table size mismatch expected E got G`, `function count mismatch ...` (Bridge.swift:125-154) | none |
| Render scale invalid | host: `SWR_STARTUP_ERROR: render scale S is outside 0.25 to 16` or `renderer is ABI R, an explicit render scale needs 0.10` (Bridge.swift:206-209); renderer: `E_BAD_ARG` | none |
| `swr_run` bad options | `E_BAD_ARG`; non-UTF-8 title `E_BAD_ARG`; second call `E_STATE` | none |
| `open_window` fails | stderr `[swiftright-render] open_window failed: <err>`, `cx.quit()`, `swr_run` returns `E_PLATFORM` (-5) (view.rs:2194-2198, 2551) | none; the process cannot call `swr_run` again (D8) |
| Waiter thread cannot start | `swr_run` returns `E_PLATFORM` after setting `RUN_STARTED` (view.rs:2480-2486) | none |
| Wake HANDLE closed or invalid | waiter prints `[swiftright-render] WaitForSingleObject returned 0x..; waiter stopped` and exits; later host wakes never reach the drain task (rt.rs:340-344) | none (D12) |
| Commit / measure / modal / image after shutdown | `E_SHUTDOWN` (-13); tick or modal after the window is gone `E_STALE_HANDLE` | host rejects late jobs |
| Commit with stale version / forged generation | `E_STALE_VERSION`, `E_STALE_HANDLE`; counted `commits_rejected`; tree unchanged | host re-sends |
| Commit over a limit | `E_TOO_LARGE`; bad primitive or handle `E_BAD_ARG`/`E_STALE_HANDLE`; PATH primitive in a transaction smaller than 0.12 refused | host re-sends |
| Nested UI borrow | `E_BUSY` (-9) | host retries after unwinding |
| Callback nested | callback refused, `reentry_refused` +1; only `events_available` is re-signalled; a refused drain is ignored and a refused tick is lost (rt.rs:469-472; view.rs:2299-2316) | events only (D23) |
| Host callback Rust panic | caught, `host_panics` +1, loop continues (rt.rs:478-480) | none |
| Host callback trap (Swift `fatalError`, a Rust-foreign exception) | does not unwind into Rust; the process terminates (inferred from how `catch_unwind` works) | none |
| Event queue full | new event dropped, `events_dropped_full` +1, no stderr line, not in the shutdown summary line | none (D18) |
| Modal request while one is pending | `E_QUEUE_FULL` (-7) | host retries |
| Modal cannot be shown | event with `i1 = -2`; `TaskDialogIndirect` failure prints `[swiftright-render] TaskDialogIndirect hr=0x..` (view.rs:383) | host decides |
| Modal pending when closing | dropped without a result event (view.rs:2336-2345) | none |
| Modal panics on the posted path | stderr `[swiftright-render] modal panicked (path=posted)`; no result event (view.rs:253-255) | none |
| Text: unknown font | `swr_measure_text` shapes through GPUI's fallback; `swr_font_face_metrics` returns `SWR_OK` with `FACE_FOUND` clear | host maps the family |
| Text: `\r`, RTL | `E_UNSUPPORTED` | host strips or rejects |
| Text: renderer not ready | `E_NOT_READY` (-3) before the window exists | call from `loop_ready` or later |
| Font register: bad file, over 32 MiB, too many faces | `E_BAD_ARG` / `E_TOO_LARGE` / `E_STATE` | none |
| Image: oversize | `E_TOO_LARGE`; bad stride `E_BAD_ARG` | none |
| Paint error inside GPUI (text, image, path) | silently ignored (`let _ = ...`, view.rs:931, 948; `gpui_path` returning None skips the path) | none (D14) |
| Trace write fails | stderr `[swiftright-render] trace write failed: <path>: <err>`; otherwise `trace written: <path>` | none |
| DirectWrite init fails | `dwr` returns None; callers answer `E_PLATFORM` or an empty family, no log | none |

## 6. Compatibility

- Platform: Windows x64 only. The crate is `#![cfg(windows)]` (lib.rs:9), so it is not compiled on Mac or Linux; the Mac Swift packages build but `Bridge.load` throws `unsupportedPlatform` (Loader.swift:200-205). arm64 Windows and Intel Mac are "unsupported, not deferred" (architecture.md:238).
- Exact ABI identity: major and minor of the legacy view must match; every `*_size` is checked before any other symbol is resolved. A new renderer keeps answering the old exports at their old sizes, so an old host runs on it; a new host on an old renderer either falls back or is refused with a typed `SWR_STARTUP_ERROR` (Negotiation.swift).
- Version pins: the factory's `RENDERERS` table in `factory/tools/ci_pair.py:52-90` lists 12 pins, e.g. `renderer-0.14-3e84cb29` = render-windows CI run 39618133063 on commit 3e84cb293, sha256 `85e40b8c154afb6f8e61b5e9f2f67e3120d3fb891c19da7964d2444b88afd4cd` (ci_pair.py:89) (113 renderer tests pass per the table comment). The label is `renderer-<ABI minor>-<first 8 of the CI commit>`. The DLL itself carries no version resource (no `build.rs`; Cargo.toml `version = "0.0.3"` has not changed through 0.9..0.14), so a binary is identified by its sha256 only. `factory/tools/pair.py` default is the older `renderer-0.7-baseline-22ad719b` (factory/tools/pair.py:18).
- Freeze: SR0 froze ABI 0.6 and renderer `1aa8ad22...` (docs/sr0-freeze.md:1-22). Every later revision is additive and has not been re-qualified by the R10 workload or R9 native receipts (see 9 and D4).
- Dependency coupling: gpui =0.2.2 fixes `windows 0.61.3`, `windows-core 0.61.2`, `lyon_tessellation =1.0.22`, `image =0.25.10`; the `windows` feature list in Cargo.toml must stay a superset of what gpui enables and what tsf/cand/dwr use. AccessKit =0.25.1 / accesskit_windows =0.35.1. `Cargo.lock` is built with `--locked` in CI.
- Host requirement: the host executable needs the ComCtl v6 manifest dependency; the DLL imports `comctl32!TaskDialogIndirect` (README-abi-v0.md, Loader.swift:41). Host should declare per-monitor-v2 DPI in its manifest; the renderer only calls the fallback.
- GPUI facts the contract leans on: it posts `WM_QUIT` when the last window closes (view.rs:2436-2446, citing gpui platform/windows/platform.rs:718-720); runs foreground tasks in snapshots (render/swiftright-render/README.md, Modal06 stall); `Window::paint_glyph`, `paint_image`, `paint_path` are public (decisions G14).
- Docs that disagree with the code are listed in D17.

## 7. Logging and telemetry

All renderer diagnostics are `eprintln!` (plain stderr) except the trace file. There is no log level, no structured event, no file of its own, no rotation (other than the trace roll). Lines, in order of occurrence:

| Event | Line (prefix `[swiftright-render]`) | Cap |
|---|---|---|
| Start | `SetProcessDpiAwarenessContext(PER_MONITOR_AWARE_V2) -> N` | once |
| Subclass | `ime_subclass installed=<0/1>`; `tsf_enabled env=SWIFTRIGHT_IME_TSF` (IME) | once |
| Pacing | `paint pacing off (SWR_PAINT_PHASE_MS=0)` (printed whenever the phase is 0, including variable unset or unparsable: D31) / `paint pacing on: paint N us after each DWM composition edge` / `paint pacing off (edge thread did not start)` / `... (no high-resolution timer)` | once |
| Window | `requested=WxHdip expected=WxHpx initial-client=WxHpx scale=S`; `render-scale override=O display-scale=G (...)`; `window hwnd=... style=... exstyle=... (WS_EX_*) scale=S client=WxHpx background=Opaque` | once |
| Modal path | `modal start path: posted (WM_SWR_MODAL)` or `spawn (...)` | once |
| Ready | `ready metrics requested=...dip ready-client=...px scale=S changed_since_initial=<bool>`; `render-scale ready: client ... expected ... matches=<bool>` | once |
| AX policy | `ax publication policy: off=<bool> min_interval_ms=<n>` (printed only when off or interval > 0) | once |
| AX trailing | `ax trailing re-throttled snapshot=.. published=.. retry_ns=.. n=..` | first 64, then every 64th |
| Modal | `modal id=.. kind=<menu|dialog|message> path=<posted|spawn> waker_none=.. queued_ms=.. elapsed_ms=.. wakes_during=.. drain_calls_during=.. i0=.. i1=..`; `TaskDialogIndirect hr=0x..`; `modal panicked (path=posted)` | per modal |
| Failure | `open_window failed: ..`; `WaitForSingleObject returned 0x..; waiter stopped`; `trace write failed: ..` | |
| Shutdown | `shutdown paints=.. paints_while_inactive=.. drains=.. ticks_delivered=.. events_pushed=.. reentry_refused=.. post_close_drains=.. post_close_timeouts=..`; `phases commit[..] tree_commit[..] paint_root[..] present[..] host_tick[..] host_drain[..] frame[..] ime_cb[..] paint_start_after_edge[..] pacing[...]`; `memory rust_live_bytes=.. rust_allocs=.. private_bytes=.. working_set=.. ax_publishes=.. ax_throttled=.. ax_rethrottled=..`; `trace written: <path>` | once, at the end |
| IME/TSF/candidate lines (`ime_msg`, `ime_replace`, `tsf_*`, `ime_sys_caret`) | IME contract | |

Trace file (`SWR_FRAME_LOG=<path>`, format in trace.rs:1-17): lines `E,edge_qpc,post_qpc`, `S,kind,t0,t1`, `M,qpc,rust_live,rust_allocs,private,working_set`, deep `H/V/R`; all QPC ticks, header `# swr-trace qpc_hz=`. Written once at the end through `rightkit_logs::RotatingTextWriter` with a 1-byte threshold so the previous run rolls to `<name>.1` (trace.rs:316-322).

Counters readable by the host at any time through `swr_get_stats` (rt.rs:70-96): `drain_calls, reentry_refused, thread_violations, host_panics, wake_signals, ticks_requested/delivered, paints, commits_accepted/rejected/deferred, measure_calls, measure_cache_hits, events_pushed, events_dropped_full/_stale, ax_actions_enqueued/rejected, ime_calls, ime_busy_rejected, selftest_reentry_detected, live_nodes, post_close_drains, post_close_timeouts`.

Still silent (no line, no counter, or no host-visible signal):
- paint errors (text, image, path) and a path that fails to tessellate;
- DirectWrite initialisation failure and a failed font `describe`;
- the trace buffer filling up and dropping records;
- `events_dropped_full` (counter only, not in any stderr line);
- invalid `SWR_AX_MIN_MS` / `SWR_PAINT_PHASE_MS` values;
- a pending modal dropped at close; a modal posted to a window whose subclass failed;
- `SetProcessDpiAwarenessContext` is logged, but a DPI change at run time is not (only the metrics event);
- a keystroke or pointer event lost to a full queue.

## 8. Settings and defaults

| Setting | Where | Default |
|---|---|---|
| Window title, size (DIP) | `swr_run_options` | title "SwiftRight" if empty; width and height required |
| `RUN_POINTER_MOVES` (flags bit 0) | `swr_run_options.flags` | off: no `PTR_MOVE` events |
| `RUN_POINTER_WHEEL` (flags bit 1) | same | off: GPUI handles the wheel; no `PTR_WHEEL` |
| `render_scale` | `swr_run_options_v10` (struct 48 bytes) | 0 = none: scale follows the window DPI |
| Background | fixed | opaque; white quad every frame |
| Environment variables | 4.2 | all unset: no pacing, AX at 100 ms, no trace, posted modals |
| Swift host `HostWindowOptions` | HostWindow.swift:15-29 | `pointerMoves` false, `renderScale` nil, `pointerWheel` false |
| SliceApp window | WindowsBootstrap.swift | title "SliceApp", 640x480 DIP, no scale, no wheel flag set in that call |

There is no user-visible settings surface for the renderer; the variables are process environment only. Per AGENTS.md ("strip QA, test, mock & dev-control code from release builds entirely, never behind a flag") the six `SWR_*` variables and `SWIFTRIGHT_RENDER_DLL` are a standing question for a shipped build (D13, D14).

## 9. Measured evidence

Important limit first: every log below is a harness or probe run on the Dell (or a CI runner), not an installed product, except 9.7. No renderer log from an installed product exists in the repository (9.7), and none exists for any renderer newer than ABI 0.6 on the Dell workload gates.

9.1 Smoke on the frozen renderer. `probes/sr0-s/fresh-on-bridge/out/tuple13-qualification-run/smoke-normal.txt` (renderer `1aa8ad22`): `shutdown paints=1564 paints_while_inactive=173 drains=1576 ticks_delivered=1562 events_pushed=8 reentry_refused=0 post_close_drains=1 post_close_timeouts=0`; `commit[n=8 mean_us=14 max_us=48]`, `paint_root[n=1564 mean_us=46 max_us=3635]`, `host_drain[n=1575 mean_us=6 max_us=2434]`, `frame[n=1562 mean_us=544 max_us=4281]`; `memory rust_live_bytes=1164873 ... private_bytes=195403776 ... ax_publishes=4 ax_throttled=1`. The same log shows the hidden-window early sample: `initial-client=2560x1396px scale=2.5` for `requested=640x480dip expected=1600x1200px`, then `ready metrics ... ready-client=1600x1200px scale=2.5 changed_since_initial=false`. The flag compares with the last published metrics, not the initial sample, so it cannot see this (D24). 886 `ready metrics` lines across `probes/`: every one `false`, none `true`.

9.2 Workload and leak gate on the frozen renderer. `probes/sr0-b/workload/results/r10-20261019-tuple13-renderer1aa8-windows.txt`: leak slope 2.9682 MB/min (limit 5.0, raw 3.570, trace 0.602), bridge time per committed frame p95 0.8804 ms and p99 1.0495 ms (limits 2.0 and 4.0), main-actor enqueue to execute p99 9.6665 ms (limit 16.7), `renderer commits rejected: 0`, `renderer live nodes after teardown: 0`, `host panics / thread violations / reentry / dropped events: 0`. docs/perf-watch.md (2026-10-21): missed vblanks 6 (runs 6, 0, 0) = WARN; leak 2.97 / 2.51 / 2.62; cold-dialog p95 49.97 ms with the tuple 09 data (no tuple 13 cold-open exists). Prior failure: tuple 12 leak 4.42 / 3.62 / 5.17 MB/min, root cause TextCache bounded by count not bytes (decisions.md 2026-10-19).

9.3 Modal stall A/B. `examples/BridgeGeoModal/evidence/modalfix-legacy-run02-stderr.log`, `-run04-stderr.log`: legacy spawn path, first modal `waker_none=true ... elapsed_ms=1305.53 wakes_during=655 drain_calls_during=0` (and 1280.85 / 641 / 0): the host main queue did not drain for the whole modal. `modal07-run01-stderr.log` (posted path): `waker_none=false queued_ms=0.02 elapsed_ms=1622.74 wakes_during=888 drain_calls_during=939`. render README states the stall hit 2 of 20 Modal06 runs before the fix.

9.4 Post-close pump. Of 167 shutdown lines under `probes/sr0-b/native-interaction/out`, 30 end by the 5 s timeout (`post_close_timeouts=1`); of 645 in `probes/sr0-s/fresh-on-bridge/out/matrix-10`, 5; of 320 in `tuple13-cross20-sbx1`, 0. In `tuple13-qualification-run`, `smoke-timeout.txt` is the deliberate no-shutdown case. Why the 30 and 5 time out is not recorded (inferred: those harness hosts never call `swr_shutdown_complete`; SliceApp's Windows backend does, BridgeBackend.swift). An exit that waits the full 5 s is a user-visible delay if a product host ever skips the call.

9.5 Scrolling and wheel (ABI 0.11). docs/sr1-decisions.md H41: Windows one notch = 3 lines, 72 pt on a List and 30 pt on a ScrollView, scroll-bar drags within 0.8 pt of the Mac (CI runs 39062962549, 39067109741, 39065161413; renderer `renderer-0.11-ffd1abe2`).

9.6 Pacing. README-abi-v0.md: on the Dell hybrid laptop, pacing at 2.5 ms measured 21-30 missed vblanks per 60 s against 5 unpaced (`probes/sr0-b/workload/results/ITERATION.md`); pacing therefore ships off.

9.7 Installed build. `qualification/clean-machine/windows/w08-tier2-signed-20261014-0.2.156/*/receipts/slice-app.log`: 17 files from signed MSIX launches (`C:\Program Files\WindowsApps\OrthicLabs.SliceApp_0.1.0.0_x64__...\SliceApp.exe`), 32 lines in total, every one a `slice-app: log opened ...` banner, zero `[swiftright-render]` lines. The renderer prints at least five startup lines on every run (9.1). So on the installed build every renderer diagnostic in section 7 is lost (D1). Some of these launches were scripted failure scenarios (failed launch, mutex); the receipt for the `healthy` run still holds only the banner. Cause not isolated (see D1).

9.8 CI. render-windows (`.github/workflows/render-windows.yml`): run 39618133063 success on 3e84cb293 (ABI 0.14 pin); on master after it: 39822838787 success (e868fc646), 39822328656 failure (7dbd411d2), 39820264234 success, 39818858838 success, 39818045598 failure (f6d7a9c02), 39814059820 success. The workflow runs unit tests and builds the DLL; it runs no window, no Win32 integration and no packaged launch.

9.9 Not measured anywhere I could find: renderer behaviour on a mixed-DPI multi-monitor move with no override; a minimised or occluded window's `active` value; right-button or middle-button input; text fidelity at scale other than 2.5 outside CI's Hyper-V runner (H17 records the runner's 1024x768 limit).

## 10. Defects, gaps and proof journeys

### 10.1 Defects

| # | Defect | Evidence | Effect |
|---|---|---|---|
| D1 | Every renderer diagnostic is stderr-only, and on the installed build none reached the log. SliceApp redirects stdio to `%LOCALAPPDATA%\SliceApp\slice-app.log` (WindowsLog.swift:11-45), but 17 installed-build logs hold only banners. Cause undetermined. Most likely (inferred): the stderr `_wfreopen_s` onto the file stdout already holds fails, because the CRT holds the file exclusively (sr0-findings.md L8, line 312; line 227). Unlikely (inferred): Rust std ignoring `SetStdHandle`, since Rust std on Windows reads the handle on each write; its writes to an invalid handle are dropped silently, so `eprintln!` loss is silent by design. The evidence is old: build 0.2.156, 2026-10-14, before tuple 13 and before ABI 0.10; it still applies because `WindowsLog.swift` is unchanged since 075195162 (2026-10-10, per the reviewer; not re-checked). The redirect also lives in the example app, not in SwiftRightHost or the bridge. | 9.7; WindowsLog.swift:55-78; renderer eprintln calls | A user's field failure (no window, wrong scale, modal stall, post-close timeout) leaves no renderer evidence. No installed-build proof exists for any renderer claim. |
| D2 | The only durable telemetry (`SWR_FRAME_LOG`) is written once at the end and capped silently. A crash, kill or hang loses it; after 150,000 spans (about 8 minutes at 5 spans per frame, inferred) or 4,096 memory samples (about 68 minutes) it stops recording with no marker. It is also env-only. | trace.rs:154-165, 294-322; pace.rs:117-145 | Long runs and exactly the runs that die produce no trace. |
| D3 | Pin reproducibility. `RENDERERS` has 12 labels; only 6 DLLs are committed under `factory/renderers/` (0.9, four 0.10, `0.11-ffd1abe2`). The other six, including `renderer-0.14-3e84cb29`, rest on CI artifacts with `retention-days: 14`; the 0.14 artifact expires 2026-11-04T14:38:41Z. | ci_pair.py:52-90; `ls factory/renderers`; `gh api .../runs/39618133063/artifacts` (expired false); render-windows.yml `retention-days: 14` | After 2026-11-04 the 0.14 pin cannot be fetched by label, and the pinned binary cannot be rebuilt bit-identically on demand (reproducibility is unverified). |
| D4 | Qualification stops at ABI 0.6. The frozen tuple 13 renderer is 0.6. R10 workload, R9 native, cold-open and package receipts were not rerun for 0.7 to 0.14. Ten commits after the 0.14 pin (TSF store, candidate popup) are in source but in no pinned DLL. The IME renderer is cited only as `e44077e0` (commit messages 50f8d48de, 4eaf7be61, 341f78fcc, 86b6febbb; decisions.md lines 1921 and 1924). It is not a git revision and not a `RENDERERS` label; it is probably the prefix of the sha256 of a locally built DLL (inferred). The full DLL hash of the renderer actually tested on the Dell must be recorded. | docs/sr0-freeze.md:1-22; docs/perf-watch.md ("no tuple 13 cold-open"); `git log 3e84cb293..HEAD -- render` = 10 commits; `git log --all --grep=e44077e0` | The renderer a product ships (0.10 to 0.14) has CI unit tests and factory pairs behind it, not the perf, leak or native gates the freeze relied on. |
| D5 | Declared events never sent: `SWR_EV_FOCUS` and `SWR_KEY_UP`. `swr_window_metrics.active` is written only inside `paint_root` (view.rs:1090), so it can lag a focus change until the next paint (inferred). | abi.rs:167,174; grep; view.rs:1090 | Host cannot learn window focus loss or key release. Anything needing key-up (held keys, shortcuts that act on release) or "blur" must be faked. |
| D6 | Only the left mouse button is forwarded; right, middle and extra buttons never reach the host; no pointer capture API. The Pulse notch has a middle-click wheel (docs/pulse-notch-demand-map.md J06). | view.rs:717,720; demand map line 78 | Context menus, middle-click behaviours and any drag that ends outside the window cannot be built on this ABI. |
| D7 | No clipboard, no cursor-shape, no window-title update after start, no second window, no minimum size, no activation or minimise control. grep of the crate and header finds none; docs/architecture.md:210 leaves clipboard to "an ownership lookup" that has not been done. | grep `clipboard\|cursor` (only `GetCursorPos` for menus, view.rs:57); decisions.md has no renderer clipboard row | Text fields show the arrow cursor; copy and paste in a SwiftUI app on Windows has no path through this renderer; the first consumer (Pulse notch) needs both (inferred from demand map J05, J08). |
| D8 | One window and one run per process: `RUN_STARTED` is set before anything can fail and never cleared (lib.rs:334); failure paths (`open_window`, waiter spawn) leave the process unable to retry. | lib.rs:334; view.rs:2194-2198, 2480-2486 | A failed first open is permanent until the process restarts. Pulse's multi-window notch (docs/pulse-notch-demand-map.md) cannot be one process. |
| D9 | No close veto. A user close, `swr_window_request_close` and `swr_request_quit` all end the window; the host learns only from `window_closed` after teardown begins. There is no "close requested" event. | view.rs:2297-2301, 2316-2330; header | "Unsaved changes?" cannot be asked before the window goes (the host's only option is an after-the-fact modal, which the pump rejects). |
| D10 | Modal can nest: `queue_modal` rejects only a second pending request; once the first is taken (running) a second is accepted and the posted message is dispatched by the first modal's own pump. No running-modal guard. | view.rs:268-277, 246-259 | A host that asks twice in a row gets a modal inside a modal (inferred from code; not observed). |
| D11 | `SetWindowSubclass` failure is logged but not surfaced: pacing, wheel and `WM_SWR_MODAL` all depend on it. `post_modal_start` only checks that `PostMessageW` succeeded, so the modal is posted, never handled, and no result event is sent (inferred). | view.rs:2002-2011, 231-243 | A modal request can hang with no result and no error. |
| D12 | The wake waiter thread never joins and dies silently on any wait result other than 0 (one stderr line). After that the host main queue stops draining unless an unrelated signal arrives. | rt.rs:337-347; view.rs:2480 | A host that closes or replaces its wake HANDLE stalls the whole Swift side with no status. |
| D13 (**CONFLICT with A27**) | Six diagnostic environment variables are read in every build, including a shipped one: they change pacing, AX publication, modal start path and write a trace to any path. This conflicts with the workspace rule to strip dev-control code from release builds, and H17's "nothing is gated by build configuration, environment variable or name" was a statement about the scale only. | 4.2; AGENTS.md "RightKit first" | A user or other process that sets `SWR_AX_OFF=1` silently disables accessibility publication in a shipped app. |
| D14 | Paint and shaping errors are swallowed: `let _ = wl.paint(...)`, `let _ = w.paint_image(...)`, `gpui_path` returning None, DirectWrite init failure. No counter, no line. | view.rs:931, 948, 808-858; dwr.rs:33-52 | Missing glyphs, images or paths cannot be told apart from a host bug. |
| D15 | DirectWrite face data is a snapshot: the system font collection and each family's face list are cached per thread on first use and never invalidated, including an empty answer ("an absent family stays absent"). | dwr.rs:25-64 | A font installed while the app runs (or between a miss and a retry) is invisible to `swr_font_face_metrics` and face identification until restart. It also builds one `Dw` per calling thread (those two exports are not UI-thread-bound). |
| D16 | Cache and slab behaviour under load: the text cache clears completely at 512 entries or 8 MiB (not LRU), and `Slab::insert` scans linearly for a free slot (text.rs:134-147). With up to 65,536 live runs that is a quadratic cost for a host that leaks handles; the `live_nodes` gauge is the only hint. | text.rs:15-22, 134-147, 338-348; decisions.md R10 incident | A big list rebuilds shaping in a burst when the cache clears; a leaked run handle becomes a CPU problem before it is a memory problem (inferred). |
| D17 | Stale or contradictory documents. `render/README-abi-v0.md` is titled revision 0.6 and lists as deferred things that are implemented (PATH, pointer-move, wheel, scroll bar); its line 9 says the header copy in the Swift package is a symlink (it is a separate regular file, kept equal by `scripts/check-bridge-header.sh`); its "Build" block and `render/swiftright-render/README.md:11-13` say `rightkit remote windows cargo build` and `... cargo test`, which is stale against the current rule (AGENTS.md: build only through `rightkit-gate` from a commit snapshot, owner chat only) and against R-A6 (iterative local, long sweeps in Actions; render-windows.yml header). `swiftright.h` opens as "revision 0.6" with 0.7 to 0.14 at the end. The README table lists `SWR_MODAL_LEGACY_SPAWN`, `SWR_AX_*`, `SWR_FRAME_LOG`, `SWR_MEM_DEEP` but not `SWR_PAINT_PHASE_MS` in the first README and omits `SWIFTRIGHT_IME_*`. | the files named | Reviewers and new agents plan against the wrong ABI and the wrong build path. |
| D18 | Events are dropped when the queue (256) is full, key and pointer included, with only a counter and no line, and the shutdown summary does not print the counter. | rt.rs:244-256; view.rs:2501-2503 | A stalled host loses keystrokes with no trace in the field. |
| D19 | The default renderer DLL is resolved by bare name through the Windows search order, and `SWIFTRIGHT_RENDER_DLL` replaces the path in any build. Loader reads the environment twice (Loader.swift:35 and :22-27). | Loader.swift:13,22,35 | A planted DLL in the working directory or an inherited variable loads attacker code into the app (inferred risk; not tested). |
| D20 | Post-close timeouts occur in the field of harness runs (30 of 167 native-interaction logs, 5 of 645 matrix-10) and nothing records why. | 9.4 | An app whose close handler does not call `swr_shutdown_complete` waits 5 s before exit. |
| D21 | Background is a hard-coded opaque white quad (`rgba(0xFFFFFFFF)`) before the host paints. A host that paints a transparent or dark root shows white on any gap and during first present. | view.rs:1068 | Dark-mode screens can flash white. Not observed. |
| D22 | `hwnd_of` and some launch code use `expect`/`panic!` inside a GPUI callback (view.rs:2013-2019); the `guard!` that contains panics is at the `swr_run` entry only, so a panic there most likely unwinds out of `swr_run` and is returned as `E_PANIC` (inferred); it leaves `RUN_STARTED`, the host table and the waiter thread live, so the D8 one-shot applies with a less specific status. | view.rs:2013-2019; lib.rs:46-52 | A rare platform failure returns `E_PANIC` with partial state and no retry. |
| D23 | A refused `tick` callback is lost. `TICK_PENDING` is cleared before `deliver_tick`; when `call_host` refuses (nested), nothing re-arms it, and a refused `drain` is ignored too. The header says drain/tick/events are re-signalled. | view.rs:2299-2316, 2021-2031; rt.rs:464-472; header:80 | One animation frame can stall per refusal until the next paint requests a tick (inferred); header promise is false for tick and drain. |
| D24 | The `changed_since_initial` flag in the `ready metrics` line is dead: `settle_client_metrics` compares with the last published metrics, not the initial sample, so it cannot detect the hidden-window early sample it was added for. | view.rs:2150-2161; smoke-normal.txt: `initial-client=2560x1396px` then `ready-client=1600x1200px ... changed_since_initial=false`; 886 of 886 `ready metrics` lines under `probes/` read `false` | The diagnostic reads clean when the early sample was wrong. |
| D25 | Bundled-font bytes leak on every failed registration: `Box::leak` runs before `with_ui` can return `E_NOT_READY` or `E_BUSY` and before `add_fonts` can return `E_PLATFORM`; failed calls do not count toward the 64-face cap. | lib.rs:235 and the returns after it | A host that retries a failing registration leaks up to 32 MiB per call. |
| D26 | **CONFLICT with A27 (advisory).** Test and diagnostic code runs in release builds by default, beyond the env variables in D13: the `swr_selftest_reentry` export (the bridge calls it on the first drain, Bridge.swift:372), the `CountingAlloc` global allocator (lib.rs:39, atomics on every allocation) and the always-on phase timers (rt.rs). The crate has no `[features]` section, so a qa feature has to be created first. | lib.rs:39; Bridge.swift:372; Cargo.toml | Dev-control code ships in every product built on the renderer. |
| D27 | One lost `WM_SWR_MODAL` disables modals for good: if the subclass is missing or the post is otherwise lost, `MODAL_POSTED` stays true and nothing takes `MODAL`, so every later `swr_request_modal` returns `E_QUEUE_FULL`. Extends D11. | view.rs:231-243, 268-277 | No dialog or menu again until restart (inferred from code; not observed). |
| D28 | The legacy spawn path (the Modal06 stall, 9.3) is still a production fallback when `PostMessageW` fails or `MAIN_HWND` is null; 4.2 no longer calls it diagnostic-only. | view.rs:2333-2341 | The known stall can return in the failure case. |
| D29 | No `WM_QUERYENDSESSION` / `WM_ENDSESSION` handling anywhere in `src`; on logoff, shutdown or an update restart the host gets no `window_closed` or pump. Not in section 5 before this revision. | `grep` of render/swiftright-render/src finds none | App state is not saved on session end (inferred). |
| D30 | The 0.14 export is taken by name with no size or identity check (against architecture.md:176), and `Loader.load` calls `LoadLibraryW` a second time and re-reads the environment variable for it (an extra module reference, never freed: inferred). | Loader.swift:20-27 | Identity validation covers 0.13 views only; the outline entry is trusted. |
| D31 | The log line `paint pacing off (SWR_PAINT_PHASE_MS=0)` prints when the variable is unset or invalid, not only when it is `0`. | pace.rs:118-125 | The log misreports the configuration. |

### 10.2 Gaps not fixed (decided or not, none addressed here)

- No version resource and no runtime `swr_version`/git-sha export, so a running DLL cannot say which pin it is (D3, 6).
- The Swift bridge does not negotiate 0.14 and the `_v14` exports have no consumer; a future 0.15 will need either a negotiation change or another name-based probe.
- GPU device loss or driver reset is not covered anywhere: not in failure modes, not measured, and I did not verify whether gpui 0.2.2 recovers (not verified; no claim either way).
- No renderer-side telemetry reaches a durable, host-independent file (D1, D2).
- No installed-product proof for DPI, render scale, modal, wheel, images or paths on any ABI above 0.6.
- IME and accessibility behaviour is not specified here; their contracts must define what a commit during `ime_*` and what a throttled AX publication promise the host (named boundary, 2.4).
- Clipboard, cursor, close request, multi-window, key-up, window focus events, right/middle buttons: all absent (D5 to D9); none is a settled "no", the owner has not decided.

### 10.3 Proof journeys required on installed builds

Each must run on the signed MSIX or equivalent installed layout, not the harness, and keep the renderer's output.

| # | Journey | Pass condition |
|---|---|---|
| J1 | Launch installed app from Start menu on the Dell; read `slice-app.log` | At least the startup lines of section 7 (DPI, subclass, window, ready metrics) are present between this launch's banner and the next banner (renderer lines carry no pid). Installed build, observable from the log. Fixes or confirms D1. |
| J2 | Same launch at 100%, 150%, 200% and 250% display scale, no override | `window.scale` equals `dpi/96` for each; client size matches `dip * scale`; a click lands on the node under the cursor (pointer DOWN `x, y` match). |
| J3 | Drag the window between a 100% and a 200% monitor | `EV_WINDOW_METRICS` with the new size and scale; text re-measures; no stale run used. |
| J4 | Close by X on the installed build (observable: exit time, the shutdown line in the log). QA build only: `swr_window_request_close`, quit, and a variant that skips `swr_shutdown_complete` | Installed: process exits in under 1 s with `post_close_timeouts=0`. QA build: 1 only in the deliberate skip case; D9, D20 recorded. |
| J5 | Installed: open a menu and a dialog through the app's own UI while ticks run. QA build: request a second modal while the first is open | Installed: `drain_calls_during` > 0 in each `modal id=` line. QA build: second modal outcome recorded (D10, D27). |
| J6 | Wheel: List and ScrollView with `RUN_POINTER_WHEEL` | one notch = 3 lines (72 pt List, 30 pt ScrollView, H41 numbers). |
| J7 | Installed: type 10,000 characters, keep the window 10 minutes, read the shutdown line. QA build (adds `swr_get_stats` and `SWR_FRAME_LOG` readouts) for the counters | `live_nodes` stable, `events_dropped_full` 0, memory slope within the R10 gate; the TextCache clear count is observable (it is not today). |
| J8 | QA build only (needs a host that stops popping events): fill the event queue, host stops popping for 2 s while keys are typed | `events_dropped_full` > 0 is visible in the log (D18). |
| J9 | Register a bundled font, install a new system font during the run, measure with it | New system family appears (or the contract says restart required; D15). |
| J10 | Kill the process mid-run with `SWR_FRAME_LOG` set | A partial trace exists (it does not today; D2). |
| J11 | Installed build: set `SWR_AX_OFF=1` in the user environment before launch (no code change needed) | The app ignores it, or the contract states that it does not (D13). |
| J12 | Run the release-candidate DLL (the next one, carrying the 10 post-pin commits including TSF and the candidate popup) through R9, R10, cold-open and package | Receipts name its full sha256; a new `renderer-<minor>-<sha8>` pin is recorded in `ci_pair.py`; closes D4. Qualifying the old 0.14 pin alone does not. |
| J13 | Kill the process during a session end (log off with the app open) on the installed build | The host's state survives or the contract records that it does not (D29). |

Journeys that need `swr_window_request_close`, a skipped `swr_shutdown_complete`, a second modal, a stalled event pop, or `swr_get_stats` / `SWR_FRAME_LOG` readouts cannot run on a release build without adding controls that A27 forbids there; they run on a QA build (an MSIX built with a qa feature, which D26 says does not exist yet) in the installed layout.

## 11. Adrian's decisions as rules

Source: `/Volumes/D/scratch/swiftright-decisions-digest.md` (2026-10-29), renderer table. Quotes are exact as given there; "derived" rules have no recorded words.

| Rule | Rule text | Source | Adrian's quote | Contract effect |
|---|---|---|---|---|
| R-A1 | SR0/SR1 are owned by the SwiftRight session under a standing grant; every decision under it is reversible by Adrian. | docs/sr1-decisions.md:5 (2026-10-13) | "you have permission to do whatever it takes to move the project forward" | none |
| R-A6 | Local Mac/Dell work is allowed for iteration (unit tests, single-case reruns); long sweeps, signing and publication run in GitHub Actions. | /Volumes/D/claude/decisions.md:201 (2026-10-16); .rightkit-local-build.json (83056d3c6) | "ok, then lets do local builds for now, as long as they're iterative and quick." | Section 1 row rewritten; build path in D17 (also governed by the `rightkit-gate` rule in the header) |
| R-A12 | ABI 0.6 freezes on tuple 13 because it is qualified. | issue #22 comment (2026-10-20); docs/sr0-freeze.md:3; PENDING.md:17 | "why would we not freeze it if it's qualified?" | none |
| R-A16 | Qualified targets are Windows x64 and macOS arm64 only; others unsupported, not deferred. | derived: docs/architecture.md:238, docs/sr0-status.md:30 (approved by Adrian 2026-10-09, no verbatim words) | none (derived) | none |
| R-A22 | Placement by class, never by consumer count; a single-app platform need is a RightKit option; non-product code needs an expiring exception. | /Volumes/D/claude/decisions.md:1982-1985 (2026-10-24) | "can you lock this as my decision and then get it done too?" | Binds apps built on SwiftRight, not SwiftRight itself (decisions.md 2026-10-29). Placement of clipboard, cursor, window and logging is an open question (Q9), not a defect |
| R-A27 | QA, test, mock and dev-control code is stripped from release builds entirely, never behind a flag. | /Volumes/D/claude/AGENTS.md "RightKit first" (no dated words found) | none (derived) | Advisory conflicts: D13 and D26 (the crate has no `[features]`; Q10). The shipped diagnostics matter because every app built on the renderer carries them |
| R-A15 | SR0 performance bar: no worse than Mac SwiftUI for input-to-visible latency and frame p95; missed vblanks are reported, not gated. | docs/sr0-findings.md:488-490 (2026-10-10); docs/architecture.md section 11 | "We don't need that zero-missed screen refresh" | 9.2 reports missed vblanks (6, WARN) as information: consistent. The latency bar itself is absent from 9.2 (gap, not conflict) |
| R-A28 | Full Mac vs Windows parity table per app: a row per stage, feature and behaviour; a row with no number on one platform is a gap. | issue #85 body (2026-10-22); template bogusyogi/heardright#300 | "I want full parity table between Mac and Windows. I want to know exactly where and why my apps differ on both platforms." | Per app. SwiftRight is not an app, so section 6 owes no table; each app built on it owes one (Q15) |
| R-X1 | M22: every app exposes a headless CLI contract, mandatory; shape in /Volumes/D/scratch/pulse-cli-trace/SHAPE.md. | /Volumes/D/claude/decisions.md:2338-2340 (2026-10-29) | "Cli for every app, yes." | Q1 closed: M22 is not applicable to SwiftRight itself (decisions.md 2026-10-29). Rule on apps built on SwiftRight (derived from this decision and from `swr_run` needing a window and a message loop; no windowless mode, lib.rs:298): the app's CLI path must never call `Bridge.load` or `swr_run`, so it never loads `swiftright_render.dll`. The Loader is explicit (`LoadLibraryW`, Loader.swift:30-34), so this is achievable; nothing states or tests it yet, and the obligation belongs in each app's contract |
| R-X2 | One signing identity per product for every build (E19). | /Volumes/D/claude/rightkit/docs/GATE-CONTRACT.md:34, :206 (2026-10-29) | "every build has to have the same signing identity" | Per product: binds apps built on SwiftRight. The DLL ships inside a signed app; whether a standalone pinned DLL used only by CI is covered is Q2. Not a defect of this file |
| R-X3 | Apps are separate products per OS; infrastructure products release together. | derived: lead brief 2026-10-29 | none (derived) | The renderer is Windows-only infrastructure; section 6 consistent (Q3) |
| R-X4 | Publication through CI by default; local only on Adrian's own words for a named build. | GATE-CONTRACT.md:39 (paraphrase, 2026-10-29) | none (derived) | The renderer is not published; pins are CI artifacts |
| R-X5 | No scratch copies of source, stages or builds. | derived: lead brief 2026-10-29; related words in A26, A36 | none (derived) | none |

### Decisions needing Adrian

Only open questions that touch this contract; numbers are the digest's. Q11 (#45 TSF default) touches only the IME contract and is not decided here.

**Q1. CLOSED.** M22 does not apply to SwiftRight itself (decisions.md 2026-10-29, "SwiftRight is not an app"). What remains is a rule on each app built on SwiftRight: its CLI path must never load the renderer (see R-X1).

**Q2. Does E19 cover unsigned CI candidates and standalone pinned DLLs?**
- What it is: E19 is a per-product rule (GATE-CONTRACT.md:34); this asks only whether a standalone pinned DLL used by CI counts.
- Why my recommendation: E19 covers installed or permission-holding builds; a DLL inside a signed product is covered by the product signature; a CI-only pinned DLL is exempt.
- Evidence: for: GATE-CONTRACT.md:206 refuses "an unsigned or ad-hoc build". Against: runner intermediates hold no grants and signing each needs Azure OIDC on every job.

**Q3. Is the renderer infrastructure that releases as one, with apps per OS?**
- What it is: whether a renderer pin versions independently of any app's Mac release.
- Why my recommendation: yes; one ABI tuple, Windows-only renderer, the Mac side is the native oracle.
- Evidence: for: tuple 13 binds renderer, bridge and MSIX (sr0-freeze.md). Against: SliceApp uses one source version for both OSes (release-packaging.md:66).

**Q8. Do N=20 pair sweeps run locally or in Actions?**
- What it is: the build and test lane for renderer changes, on top of the `rightkit-gate` rule (owner chat only, commit snapshot).
- Why my recommendation: keep Actions for N=20 and regressions; local for single-case and iterative checks.
- Evidence: for local: Adrian's rule on CI and #83, as summarised in the digest. Against: the Mac is reserved while he works; the Actions display cannot reach 240 dpi (H17).

**Q9. Placement of the clipboard, cursor, window and logging gaps (D1, D5 to D9).**
- What it is: an open placement question, not a defect. A22 binds apps; SwiftRight is not an app (decisions.md 2026-10-29), so the question is where an app built on SwiftRight gets these capabilities.
- Why my recommendation: for any app that needs them, ask RightKit for an add-on option first; hand-written renderer code only under an expiring exception.
- Evidence: for: A22 "a single-app platform need is a RightKit option"; four contracts record "no RightKit owner". Against: SwiftRight is a platform, not an app; a RightKit owner needs a RightKit change; my own owner lookup returned no match and may have used wrong names.

**Q10. Are the shipped env gates acceptable in release builds?**
- What it is: D13 and D26: the six `SWR_*` variables, `SWIFTRIGHT_RENDER_DLL`, the self-test export, the counting allocator and the phase timers.
- Why my recommendation: keep user-facing options (render scale) as documented settings; move diagnostics behind a qa feature per A27. The crate has no `[features]` section, so the feature has to be created first, and everything listed in D13 and D26 moves under it.
- Evidence: for: A27 and D13. Against: they are the only way to get a trace from a harness run today; removal needs a replacement.

**Q15. Is the #85 parity table wanted per app built on SwiftRight?**
- What it is: whether each app built on SwiftRight keeps a generated Mac/Windows table; SwiftRight itself owes none.
- Why my recommendation: yes, one table generated from `proven-controls.json` and factory pair results, linked from section 6.
- Evidence: for: "I want full parity table between Mac and Windows." Against: factory pairs already measure per case; a second table can drift unless generated.

## Summary

- Contract path: /Volumes/D/claude/swiftright/docs/contracts/renderer.md
- Defects listed: 31 (D1 to D31), plus seven listed gaps and 13 proof journeys. (Earlier drafts said 22, then 26; the old D23 to D26 rows were rules or open questions, not defects, and were removed.) This file is an advisory reference, not a governing contract.
- Three worst: D1 (installed builds lose all renderer diagnostics: 17 installed-build logs, 32 lines, 0 renderer lines), D4 (qualification ends at ABI 0.6; the shipped 0.10 to 0.14 renderer has no perf, leak or native receipts, and the IME renderer label e44077e0 is unresolved), D3 (the `renderer-0.14-3e84cb29` pin rests on a CI artifact that expires 2026-11-04, and 6 of 12 pins have no committed DLL).
- Next worst class: missing platform surface (D5 to D9: no key-up, no focus event, left button only, no clipboard or cursor, no close veto, one window per process).
- Boundaries named, not specified: IME/TSF/candidate popup and accessibility.
- Not run: no build, test or Windows execution; Swift host files skimmed only.
