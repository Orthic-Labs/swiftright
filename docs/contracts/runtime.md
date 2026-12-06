# Runtime contract: SwiftRightRuntime graph and the Combine shim

**Advisory reference, not a governing contract.** Adrian, 2026-10-29 (recorded in /Volumes/D/claude/decisions.md, last entry): "Swiftright isn't an app and should never have been work through a contract there; though a contract there might be helpful". App-scoped rules (M22 headless CLI, per-app parity table, E19 per-product signing, A22 ownership as an app) bind apps built on SwiftRight, not SwiftRight. This document describes what the code does and where it differs from its own stated promises; it is not opened with `legion run open` and gates nothing.

Status: draft, revision 2 after Muse Wonder Full review (verdict FAIL on revision 1), 2026-10-29. Unverified snapshot of the working tree at `git rev-parse HEAD` = `2a338b037cd79cf6c3d77f250793218deab597bd`; no in-repo receipt backs the CI and counter figures in section 9, which were read with `gh run view` and from files named there. Subsystem name: `runtime`.
Scope: `probes/sr0-s/fresh-runtime/Sources/SwiftRightRuntime` (84 files, 20,476 lines: Graph, LayoutEngine, state, Observable/ObservableObject, modifiers, gestures, animation and timeline, scroll, popover, drag and drop) and `packages/SwiftRightCombine` (vendored OpenCombine 0.14.0 exposed as module `Combine`).
Source of each fact: file:line in the working tree, or a named log, receipt or CI run. Statements marked "(inferred)" come from reading code and were not measured. Nothing was built or run for this document; CI and log numbers were read, not produced. Line numbers are `probes/sr0-s/fresh-runtime/Sources/SwiftRightRuntime/` unless a path is given.

## 1. Purpose and the owner's decisions

The runtime is the part of SwiftRight that makes SwiftUI source behave on Windows as it does on macOS. It holds a retained graph of nodes, evaluates view bodies, lays them out, runs animations on a host clock, and hands the host one resolved tree per commit (`CommitRecord`, Graph.swift:1084). The runtime owns semantics, layout, text and font measurement, and on Windows its own rasterizers (`PathRasterizer`, `ContinuousRoundedRasterizer`, `SystemImageRasterProvider`) plus two `import WinSDK` Win32 queries (`NativeWindowsBodyFont.swift:3`, `WindowsSystemImageProvider.swift:3`). The host owns windows, compositing and the renderer ABI. The Combine shim lets `import Combine` compile on Windows and Linux.

What governs it:

| Source | Words |
| --- | --- |
| Adrian, 2026-10-13 (docs/sr1-decisions.md:5) | "carry on" and "you have permission to do whatever it takes to move the project forward" |
| docs/architecture.md:50, AD5 | "Parity is a tested contract with macOS as oracle. Every API in the inventory has a compile fixture, a behavioural fixture recorded on macOS SwiftUI, and a Windows replay. Unsupported APIs fail at Windows compile time; nothing is a silent no-op." |
| docs/architecture.md:150 | Type-checkable APIs that receive unsupported values: "never claim these fail at compile time or silently ignore them." |
| docs/sr1-decisions.md decision 2 | Windows body font is Segoe UI; text cases are judged on semantics, not glyph pixels. |
| docs/sr1-decisions.md C1-C12 | Animation facts measured on macOS 27: layers blend, default spring is 0.5 s, `.logicallyComplete` fires at the animation's logical duration while `.removed` fires only when the node's whole layer chain has finished (Animation.swift:18-20), Mac references pin scale 2.5. |
| State.swift:285-286 comment, docs/sr1-plan.md:35 | A Windows host does not map the OS "Animation effects" setting to reduce motion; "decision 2026-10-10: animations must work with the OS setting off". |
| docs/sr1-decisions.md H6 | Hover and tap rules are "SPECIFIED, not measured": the Mac side has no pointer offscreen, so the Mac host runs a stand-in. |
| Issue #88, closed 2026-10-22 | "SwiftRight must run SwiftUI source as written." Combine and the ObservableObject family are in scope; Pulse uses 307 `@Published`, 16 `ObservableObject`, 15 `@ObservedObject`. |
| docs/sr0-freeze.md, docs/sr1-decisions.md:7 | The ABI 0.6 table and the tuple 13 members are frozen. Additive revisions 0.7 to 0.12 are present in swiftright.h (REVISION 0.7 at :779, 0.8 :911, 0.9 :1202, 0.10 :1270, 0.11 :1319, 0.12 at :321); sr1-decisions.md:7 records approval of 0.7 only, approval of 0.8 to 0.12 is UNKNOWN. The runtime source continues on master under SR1 and later stages. |
| /Volumes/D/claude/decisions.md:1990 (2026-10-24, UI stack decision) | After the SwiftRight pilot reports (SR4 gate: at most 110% of the React/Tauri baseline on startup, memory, wake-ups, shipped bytes), Adrian decides what is next. |

### 1.1 Rules from Adrian's decisions

Sources are the primary files named in each row. A quote is Adrian's exact words as the digest records them; "derived" means no exact words exist and the rule is derived from the named file.

| Rule | Decision | Source (date) | Adrian's quote |
| --- | --- | --- | --- |
| RULE 1 (A1) | SR0 and SR1 are owned by the SwiftRight session under a standing grant; every decision made under it is reversible by Adrian. | docs/sr1-decisions.md:5 (2026-10-13) | "you have permission to do whatever it takes to move the project forward" |
| RULE 2 (A19) | Pulse is SwiftRight's first real consumer (hub first, then the notch); the port queue follows the Pulse notch demand map. | memory first-consumer-pulse-notch.md (2026-10-14); docs/hub-track.md:7 | "the first one can be pulse, it's notch is swift" |
| RULE 3 (A20) | Scope is running any SwiftUI app on Windows: close gaps in the runtime or a shim for all consumers, and present every viable option with a recommendation. | memory scope-is-portability-present-options.md (2026-10-22); issue #88 | "Why would we only care about the forty-seven combines in the notch when we're trying to make SwiftKit portable?" |
| RULE 4 (A17a) | A Windows host does not map the OS animation setting to reduce motion; animations must work with the setting off. | derived from docs/sr1-plan.md:34-35 (Decisions to carry, 10 October 2026) | none (derived) |
| RULE 5 (A15) | SR0 performance bar: no worse than Mac SwiftUI on the same workload for input-to-visible latency and frame-interval p95; missed vblanks are reported, not gated. | docs/sr0-findings.md:488-490 (2026-10-10); docs/architecture.md section 11 rev 2 | "We don't need that zero-missed screen refresh" |
| RULE 6 (A16) | Qualified targets are Windows x64 and macOS arm64 only; Windows arm64 and Intel Mac are unsupported, not deferred. | derived from docs/architecture.md:238 and docs/sr0-status.md:30 ("approved by Adrian", 2026-10-09) | none (derived) |
| RULE 7 (A28) | A full Mac vs Windows parity table per app: a row per stage, feature and behaviour with Mac value, Windows value, differs, why, owner, issue; a row with no number on one platform is a gap, not n/a. | issue #85 body (2026-10-22, status "Not started") | "I want full parity table between Mac and Windows. I want to know exactly where and why my apps differ on both platforms." |
| RULE 8 (A31) | Tauri stays a thin host; after the SwiftRight pilot (Pulse hub, SR4 at most 110% of the React/Tauri baseline) Adrian decides what is next. | /Volumes/D/claude/decisions.md:1987-1991 (2026-10-24) | "I'll see after Swift write is done what we have and what we need to do." |
| RULE 9 (A22) | Place code by class, never by consumer count: foundation = a mandatory-set row; add-on = any other catalogued capability, RightKit-owned from its first consumer; app-specific = product domain logic only; non-product code in an app needs an expiring exception. | /Volumes/D/claude/decisions.md:1982-1985 (2026-10-24) | "can you lock this as my decision and then get it done too?" |
| RULE 10 (X1) | Every app exposes a headless CLI contract, mandatory, no N/A. Applies to apps built on SwiftRight; it imposes nothing on the runtime, because SwiftRight is not an app (decision of 2026-10-29 above). Q1 is closed. | /Volumes/D/claude/decisions.md:2338-2340 (2026-10-29) | "Cli for every app, yes." |
| RULE 11 (X2) | One signing identity per product for every build (gate contract E19). Not applicable to the runtime, which signs nothing; applies to the SliceApp builds that link it. | /Volumes/D/claude/rightkit/docs/GATE-CONTRACT.md:34, :206 (2026-10-29) | "every build has to have the same signing identity" |
| RULE 12 (X3) | Apps are separate products per OS and release independently; infrastructure products do not. | derived from the lead brief of 2026-10-29 | none (derived) |
| RULE 13 (X4) | Publication runs through CI by default; local only on Adrian's own words. The runtime publishes nothing. | derived from GATE-CONTRACT.md:39 (2026-10-29) | none (derived) |
| RULE 14 (X5) | No scratch copies of source, stages or binaries. This contract cites no scratch copy as evidence (the CI log copy was removed in revision 2). | derived from the lead brief of 2026-10-29 | none (derived) |

RULES 7, 9, 10, 11 and 12 to 14 are app-scoped: they bind apps built on SwiftRight, and here are advisory (decision of 2026-10-29). Sentences that contradict RULES 5 or 6, which concern SwiftRight's own targets and performance bar, are marked "CONFLICT with <id>" and are R40 and R44 in 10.1. R41 and R42 are open questions, not conflicts. R43 was withdrawn on 2026-10-29.

Provenance note: decisions.md is the workspace-root file `/Volumes/D/claude/decisions.md` (outside this repository); the Pulse usage counts come from the body of GitHub issue #88 (`gh issue view 88`). Neither is a committed in-repo receipt.

Two of these conflict with the code (see section 10): AD5 "nothing is a silent no-op" against at least 18 accepted-and-ignored surfaces (R7), and docs/architecture.md:149 (Combine-based `ObservableObject`, `StateObject`, `ObservedObject`, `onReceive` "initially outside inventory") against #88, which delivered them.

## 2. Components and boundaries

### 2.1 Who calls whom

```
App SwiftUI source (View, @State, @StateObject ...)
   | builds view values (MainActor)
   v
SwiftRightRuntime.Graph  --commitSink(CommitRecord)-->  Host (SwiftRightHost painter / probe host)
   ^   ^  ^                                                |
   |   |  +-- Graph.tick(now:) display clock               +--> SwiftRightBridge ABI 0.6 --> Rust renderer
   |   +----- input entry points (tapButton, scroll*, textInput, pointer*, performDrop ...)
   +--------- Task / Combine publishers / Observation callbacks (main actor)
```

The runtime has no network or file I/O of its own, except `UserDefaults` through `@AppStorage` (AppStorage.swift:1), Win32 font and symbol queries on Windows, and an stderr line from `openURL` (MarkdownCompatEnv.swift:87). `OpenURLAction.systemOpener` (MarkdownCompatEnv.swift:68) is a static hook a host sets; what it does (open a browser, start a process) is the host's. It uses no RightKit owner. STATUS.md lists RightKit components SwiftRight adopted (release, ci, logs for the renderer trace, build broker, qa) and states "RightKitSwift: not used yet" (rightkit#450). Class: not decided. Open placement question (Q9; A22 is app-scoped): the runtime carries non-product platform code (a vendored OpenCombine, its own path and symbol rasterizers, Win32 font queries, `@AppStorage`) with no RightKit owner, no expiring exception and no `rustright owns` query on record (R41).

### 2.2 Public host surface (the ABI of this subsystem)

Headless `Graph` use exists (the workload harness drives it without a renderer, Bench.swift:85, Soak.swift:28) but is a test mode, not a supported product mode.

There is no wire format. The boundary is Swift API on `Graph` (a `@MainActor` final class, Graph.swift:1121-1122). Hosts must call it on the main actor.

| Direction | Entry | File:line | Notes |
| --- | --- | --- | --- |
| Host to runtime | `Graph(_:measurer:scale:)` | Graph.swift:1221 | `scale` is fixed for the graph's life (`let scale`, :1192). Default measurer `FixedAdvanceTextMeasurer` when none is given. |
| | `rootProposal`, `commitSink`, `imageIntrinsicSize`, `imageFitIntrinsicSize`, `imageFontIntrinsicSize`, `profile`, `keyboardPlatform` (default `.mac`), `tabFocusesAllControls` (default false) | :1194-1217 | Public vars. |
| | `flush()` | :1272 | Normally ends in one commit record, even if nothing changed; see 4.1 for the 0, 1 and 2 cases. |
| | `tick(now:)` | :1634 | Host clock in seconds; no required origin; see 4.2. |
| | `setRootEnvironment(_:)` | :1621 | Marks the root fully dirty; the OS reduce-motion setting is fed here by the host (not by default). |
| | `tearDown()` | :1667 | Runs disappear actions, cancels tasks, emits one commit with nil root, then closes. |
| | Semantic actions: `tapButton` (:1414), `activateToggle` (:1424), `textInput` (:1433), `selectRow` (Selection.swift:182), `navigateList` (:143), `deleteSelection` (:230), `moveFocus` (FocusTraversal.swift:33), `performKeyboardShortcut` (Keyboard.swift:151), `performMenuItem` (Presentation.swift:366), `performPresentationAction` (:382), `dismissPresentation` (:395), `accessibilityActionNames` / `performAccessibilityAction` (AccessoryModifiers.swift:107, 111) | Graph.swift unless named | Host-intended. SR1Gallery uses all of them (Backend.swift:866-1001); SliceApp and pulse-hub use `tapButton`, `moveFocus`, `textInput`. |
| | Test and probe reads: `snapshot()` (:1392), `nodeInstance` (:1398), `ids(ofKind:)` (:1402), `scroll(_:to:)` (:1439, :1452), `scrollOffset` (:1459), `scrollOffsets` (:1468), `scrollListRow` (:1607), `tapTarget` (Gestures.swift:112) | | Test-only or probe-only. `snapshot()` resolves the tree without laying out and without a commit (M14). |
| | `scrollWheel(atX:y:lines:)` (:1531), `scrollContainerID` (:1540), `scrollPage` (:1546), `scrollToEdge` (:1553), `scrollBarPress/Drag/Release` (:1579-1600) | :1531-1600 | Vertical only. |
| | `pointerMoved(toX:y:)` (Gestures.swift:89), `tapGesture(atX:y:)` (Gestures.swift:~120), `invokeTapGesture` (:136), `pointerPressed/Dragged/Released` (Gestures2.swift:199-237), `dropTargetChanged` (DragDrop.swift:78), `performDrop` (:90) | as listed | See 10, R2: no shipped host calls them. |
| Runtime to host | `commitSink(CommitRecord)` | :1084, emit at :2502 | `CommitRecord { sequence, root: ResolvedNode?, focused, animation }`. A nil root is the teardown record. |
| | `ResolvedNode` | :891 | Public immutable tree: id (path string), instance, kind string, frame, pixelFrame, opacity, text, selection, marked range, accessibility, style, shape, image, plus modifier results (rotation, scaleEffect, shadow, clipShape, gradient, slider, scroll ...). |
| Runtime to app | `TaskOwnerToken.isLive/commit(_:)` | :866-884 | Opt-in guard for commits from `.task` bodies. |
| | `Graph.counts()` | :1248 | Table sizes for leak diagnosis; used only by the workload harness (WinBackend.swift:930, Soak.swift:77). |

### 2.3 Node identity

A node id is a path of segments (Graph.swift:29-77): leaf view type (by metatype identity), builder tuple index, `ConditionalContent` branch, `Optional` presence, ForEach key, `.id(_:)` value, or `erased` (AnyView / ViewModifier content). `NodeID` carries an order-sensitive integer digest and compares digest plus segments (:84-105). Rules that matter:

- Same path and same leaf type keep the node, its `@State` and its task. A different leaf type at the same position is a new node.
- A duplicate ForEach id keeps the first row and drops the rest with no message (:1819).
- `Node.instance` is assigned from `instanceCounter` (:1177); the root is instance 0.
- `.id(_:)` with a new value is a new node; its state is not carried over (:34).
- `ResolvedNode.id` is the path string (`Node.idString`, :557); hosts address nodes by it. `instance` is a per-graph creation counter (:1180 area, `instanceCounter`); a removed and reinserted row gets a new number.
- A List keeps removed rows' `@State` in a `RowStateCache` bounded to 64 retired top-level rows, oldest evicted first, marked PROVISIONAL in the source (:455-512). Only List does this (StackSpec.retainsRemovedRowState, LayoutEngine.swift:53, "SR0-O F3"), and only for rows with a keyed (ForEach id) segment: index-only and `.id`-only rows lose their state on removal (Graph.swift:1826, M13).

### 2.4 ModifierSpec (Graph.swift:192-271): 46 cases

Every modifier is a wrapper node whose `NodeKind` is `.modifier(spec)`, so lifecycle follows identity. The resolved record names it by `kindName` (:274-326). Grouped:

| Group | Cases | Read by | Evidence it works against macOS |
| --- | --- | --- | --- |
| Layout | padding, frame, flexibleFrame, fixedSize, layoutPriority, offset, position, alignmentGuide, gridCell | LayoutEngine (computeSize/place) | blocks swiftui.padding-frame 5/5, layout-priority 6/6 (docs/proven-controls.json, statusDate 2026-10-17); offset/position/alignmentGuide/gridCell are issue #36/#68 and have unit tests only |
| Lifecycle | appear, disappear, task, onChange, focus, environment, preference, onPreferenceChange | Graph.evaluate/teardown | swiftui.compat 6/6, task-asyncstream 6/6, focus-state 4/4 |
| Animation | animation, transition, opacity | Animation.swift, Transition.swift | swiftui.animation 7/7, opacity-transition 7/7 |
| Paint effects (layout-neutral) | clipped, rotation, scale, brightness, shadow, clipShape, spinner | host painter reads the resolved fields | clipped/rotation: F-path #35; scale/brightness #39; shadow-v1 and progress cases have pair cases with no passing recorded run (R22) |
| List/row | tag, deletion, movement, listRowSeparator, listRowBackground | List code, host | swiftui.list 13/13, list-row-style 8/8 |
| Presentation | contextMenu, presentation (alert, confirmationDialog), keyboardShortcut | host dialog layer | swiftui.alert 9/9 |
| Accessibility | accessibilityLabel/Value/Hint/Hidden/Element/Traits, accessibilityAction | host UIA mapping | swiftui.accessibility 5/5 |
| Pointer | hover, tap, gesture, drop | pointer entry points (2.2) | specified, not measured (H6); no shipped host wires them (R2) |

Name collisions in `kindName`: `.frame` and `.flexibleFrame` both give `modifier.frame`; `.rotation` and `.spinner` both give `modifier.rotationEffect` (:288-326). A host cannot tell a user rotation from the ProgressView spinner by kind alone (it can by which field is set). `.gridCell` is named `modifier.gridColumnAlignment`.

### 2.5 State machinery

- `StateBox<Value>` (State.swift:11-17): an `@Observable @MainActor` class holding one property's value. Reads inside a body register Observation dependencies; a write notifies the graph. It is keyed by the Mirror label of the property (`"_count"` style) in `Node.storage[key]` (StateCell.bind, State.swift:36-44). A write does not compare old and new: an equal value still invalidates (State.swift:72 `nonmutating set`; (inferred) SwiftUI behaviour on equal writes was not measured here).
- `DynamicPropertyStorage` binders (State.swift:25-27): `State`, `FocusState`, `Environment`, `AppStorage`, `StateObject`, `ObservedObject`, `EnvironmentObject`, `OnReceiveBinder`, `ClockBinder`. `Graph.bindDynamicProperties` (:2048) reflects the node's view with `Mirror` and binds each direct stored property that conforms, before the body runs, only for `.user` nodes (:2130). Whether a type has any is decided once per metatype (`ViewTypes.info`, :133-150). A dynamic property nested inside another struct property is not found (inferred: only `Mirror(reflecting: view).children` is walked).
- `@State` outside a graph (a unit test) uses an unbound fallback box (State.swift:47-52).
- Body skipping: a user node whose new view value is `ViewEquality`-equal to the old and whose inherited environment stamp is unchanged keeps its body (Graph.swift:1887, 1893-1897, ViewEquality.swift). Closures, Bindings and anything not comparable count as different. Dynamic-property fields compare by type only (ViewEquality.swift:27); see R5.
- Environment: `EnvironmentValues` is a type-keyed dictionary (State.swift:256-275). Defaults: colorScheme light, layoutDirection leftToRight, displayScale 1, accessibilityReduceMotion false, labelsHidden false. `Environment.wrappedValue` outside a graph returns the key default.
- Observable objects: `.environment(model)` / `@Environment(Model.self)` (ObservableEnvironment.swift); a missing object calls `fatalError("No Observable object of type ...")` (:41), as SwiftUI traps. The Combine-era family is in ObservableObjectSupport.swift (2.6).

### 2.6 Observable, ObservableObject and Combine

- `@StateObject`: the object is made once per node and lives in `Node.storage`; `ObjectWillChangeLink` subscribes the node to `objectWillChange`. A send marks the node dirty; the flush runs after the property is written (objectWillChange fires before the write). A send off the main thread is hopped with `DispatchQueue.main.async` (ObservableObjectSupport.swift:28-32).
- `@ObservedObject` re-follows whichever object it currently holds (:80-100). `@EnvironmentObject` reads by type; the read `fatalError`s if absent (:112) but binding does not (:121, it returns early), so a missing object traps only when the body reads it.
- `.onReceive(_:perform:)`: subscribes once per node, latest closure runs, delivered on the main actor (:156-176). The first publisher is kept for the node's life: a changed publisher argument is ignored (:166, M6).
- `.environmentObject(_:)` and `.environment(_ object:)` share one environment slot per type (ObservableEnvironment.swift:18, ObservableObjectSupport.swift:130); a type that is both `ObservableObject` and `Observable` is visible through either (M10).
- `SwiftRightRuntime` re-exports `Combine` (`@_exported import Combine`, ObservableObjectSupport.swift:4): Apple's on macOS, SwiftRightCombine on Windows and Linux (probes/sr0-s/fresh-runtime/Package.swift:17: `.when(platforms: [.windows, .linux])`).
- Modules the runtime re-exports to apps: `Combine` (above), `Observation` (State.swift:2) and `Foundation` (Exports.swift:2), as `import SwiftUI` does on a Mac. An app can therefore compile on Windows with imports it would still need on macOS (source-compat leak, architecture.md:119).
- SwiftRightCombine: `Package.swift` builds five targets. `Vendor/OpenCombine` is OpenCombine 0.14.0, revision `8576f0d579b27020beccbccc3ea6844f3ddfc2c2`, MIT (Vendor/README.md). One edit: every `canImport(Combine)` becomes `SWIFTRIGHT_APPLE_COMBINE`, a flag never defined, so Apple-named schedulers and publishers are always compiled (measured 2026-10-22: the Dell build lacked the conformances, the CI build had them and rejected ours as redundant; README text). Our additions: `CombineLatest`, `CombineLatest3`, `Merge`, `Merge3`, `MergeMany` (Sources/Combine/*.swift, 97 and 88 lines). `Combine.swift:8` raises `#error` on Darwin.

## 3. State and authority

| State | Lives in | May change it |
| --- | --- | --- |
| `@State`, `@FocusState`, `@AppStorage` cell, `StateObject` box, `onChange` baseline, `onPreferenceChange` baseline | `Node.storage[label]` (Graph.swift:606); discarded in `releaseContents` (:802) except for List rows kept in the row cache | The app on the main actor. Everything is `@MainActor`; there is no lock. |
| Node tree, dirty set, queued transactions, motion chains, ghosts | `Graph` fields (:1122-1230) | Graph methods only |
| Process-wide transaction frames, weak graph list, deferred completions | `TransactionContext` statics (Animation.swift:548-576) | `withAnimation`, `withTransaction`, graph ticks |
| Spring trajectory and velocity cache | `SpringMath` statics (Springs.swift:125-151) | Animation advance |
| View type facts cache | `ViewTypes.cache` static (Graph.swift:130) | First sight of a view type |
| Expansion context (owner, changed rows, row-build depth, state reads) | `ExpansionContext` statics (Views.swift:577-585); `ObservationScope.depth` (:597) | Graph.evaluate |
| "A spinner exists" flag | `ModifierSpec.spinnersCreated` `nonisolated(unsafe)` static (ProgressViewControl.swift:131); never reset | `noteSpinner()` |
| Persistent app settings | `UserDefaults.standard` via `@AppStorage` | The app; the runtime does not observe outside writes (AppStorage.swift:3-5) |
| Window scale | `Graph.scale`, set at init | Nobody; see R18 |

Authority rules in code: a removed node cannot be committed to by a stale task only if the task goes through `TaskOwnerToken.commit` (Graph.swift:878); a plain state write from a cancelled task is allowed. (inferred, unproven) It is harmless for a removed node because the observation handle is dead, but a captured `Binding` writes the live `StateBox` directly (State.swift:76), and a List row's box can be kept in the row cache and restored on reinsertion (Graph.swift:1854), so a stale write could land on a reinserted row. Journey 9 in 10.3 tests it.

## 4. Lifecycle, timers, limits and gates

### 4.0 Init pass

`Graph.init` evaluates the root synchronously (Graph.swift:1221-1232) before the host can set `commitSink` or `rootProposal`. A `.task` starts during that evaluation (`runAppear` at :2115 calls `startTask`, :2022-2035), before any commit; `onAppear` actions are deferred to the first `flush`. No record is emitted by `init`; the host's first `flush()` emits the first one.

### 4.1 One pass

1. A state write (Observation onChange, `objectWillChange`, `AppStorage`) calls `noteChange` (:2350), marks the node dirty and calls `scheduleFlush` (:2420), which queues one main-actor `Task`. A host that calls `flush()` itself does not wait for that task.
2. `flush` (:1272) drains dirty nodes in rounds, ancestors first (:1357-1375), runs queued `onChange` actions after the update they belong to, runs `onAppear` actions after presenting the first render, settles GeometryReaders, then calls `commit` (:2443): advance motions, lay out, assign opacity, diff targets, apply transactions, `emit`.
3. `emit` (:2502) resolves the whole tree into a new `ResolvedNode` value and calls `commitSink`.
4. Completions run after the commit record is delivered (`TransactionContext.drainDeferred`).

`flush` emits zero, one or two records, not always one. Normally one, even if nothing is dirty (:1271 comment). When `onAppear` actions are pending it commits first to present the first render (:1302) and a second time at the end if those actions dirtied the tree (:1316). After `tearDown` it emits none (`commit` returns on `closed`, :2444). Nested `withAnimation` boundaries also commit segments outside `flush` (`commitSegment`, :2434-2441). Cost is one full layout walk and one full tree resolve per commit (PerformanceTests pin that a scroll-only commit evaluates and measures nothing, not that it resolves nothing).

### 4.2 Graph.tick, the host clock (Graph.swift:1634-1646)

- Input: seconds as `Double`, "no required origin" (:1178-1180). Every probe or product host in the repo that ticks passes `Double(timestampNS) / 1_000_000_000` of the bridge tick timestamp, which the renderer documents as a QPC timestamp (render/README-abi-v0.md:41; hosts at probes/pulse-hub/host/main.swift:210, probes/sr1-win-backend/Sources/SR1Gallery/Backend.swift:394, probes/sr0-b/workload/Sources/WorkloadWin/WinBackend.swift:356, probes/sr0-s/fresh-on-bridge/Sources/FreshOnBridge/BridgeBackend.swift:303). The factory capture hosts can instead take a manual clock (`SWIFTRIGHT_CLOCK`, 4.3).
- It sets `clock`, writes `timelineSource.now`, advances motions with `anchoring: true`, advances spinners, and emits one commit only if a motion or ghost was running or a spinner changed step. It does not evaluate or lay out anything. The write to `timelineSource.now` marks every `TimelineView` and `keyframeAnimator` node dirty through Observation and `scheduleFlush` (:2420) queues a main-actor `Task`; the content is re-evaluated only when `flush()` runs, either that task or the host's own call. A tick-emitted record therefore carries the previous `TimelineView` content. A host must call `tick(now:)` then `flush()` (probes/pulse-hub/host/main.swift:210-211; TimelineViewTests.swift:14-16).
- A motion layer has no start time until the first tick after it was created. That tick is its progress 0. "A flush between ticks never begins, advances or ends a layer" (Animation.swift:16-17). A host that never ticks shows every animated node at its pre-animation presentation and no completion fires.
- Guards: `closed` or no root returns. Nothing guards a non-finite or decreasing `now`; only `spinnerStep` checks `clock.isFinite` (:1649). Springs clamp a gap over 1.0 s to 1/60 s (Animation.swift:355, 918; measured on macOS 27.0.1, CI 39406940815, per the comment).
- Spinner: 12 ticks per 1.0 s period (ProgressViewControl.swift:138-140), stepping by the host clock, commit only when the step changes (:1650-1665).
- The tick cadence belongs to the host. The ABI says: "while on, every presented frame requests one coalesced tick(). Stops by itself when off, when idle and when the window closes" (packages/SwiftRightBridge/Sources/CSwiftRight/swiftright.h:724). Measured on the Dell: 471 ticks, max gap 22.3 ms at 60 Hz (render/README-abi-v0.md:70).

### 4.3 Numeric limits and defaults

| Item | Value | Where |
| --- | --- | --- |
| Evaluation rounds, `flush` and its `drainDirty` calls share one counter | 64, then stop silently | Graph.swift:1277, 1357 |
| Evaluation rounds in `commitSegment`, `commit`'s geometry loop (each restarts at 0) | 64 per call | Graph.swift:2437, 2459-2463 |
| GeometryReader settle passes per commit | 4, then stop silently | Graph.swift:2459 |
| Retired List rows whose state is kept | 64 | Graph.swift:460 |
| Size cache entries per node | 16, then cleared | LayoutEngine.swift:104 |
| Spring trajectory cache | 64 keys, then cleared; per key the arrays grow with the largest `elapsed` asked, with no cap | Springs.swift:130, 139-146 |
| Spring continuation step cap | 3 x 300 x 10 | Springs.swift:116 |
| `ViewEquality` depth | 6, then "different" | ViewEquality.swift:15 |
| Default animation | spring 0.5 s, no bounce; `Animation(name:)` default 0.35 s easeInOut | Animation.swift:46-57 |
| Gap clamp for springs | gaps over 1.0 s advance 1/60 s | Animation.swift:918 |
| Scroll wheel | 10 pt per line for ScrollView; one row height per line for a List (min row extent); page = viewport minus 10 pt | ListStyles.swift:135-138, Graph.swift:1531-1543 |
| `TapGesture` / `SpatialTapGesture` | released inside the view with travel under 10 pt (travel is measured only from `moved` calls); `count` taps within 0.5 s | Gestures2.swift:77-90 |
| `.onTapGesture(count:)` | only `count: 1` fires; any other count never fires | Gestures.swift:9, 128 (R27) |
| Drag gesture | `minimumDistance` 10 pt; predicted end 0.25 s | Gestures2.swift:11-13 |
| Image intrinsic size without a host hook | 24 x 24 pt | Graph.swift:1197 |
| Env var gates | none in the runtime (`getenv` and `ProcessInfo` are absent from the 84 files). The factory host reads `SWIFTRIGHT_CLOCK` / `SWIFTRIGHT_FRAME` for a manual clock (factory/pipeline/sr1-controls/swiftui.gesture/gesture-drag-tap-v1/package/Sources/FactoryProbe/main.swift:36-47). Not product code. | |

## 5. Failure modes

| Failure | What happens | What the user sees |
| --- | --- | --- |
| Missing `.environmentObject` or `.environment(model)` when the body reads it (binding alone does not trap, :121) | `fatalError("No ObservableObject of type X found. A View.environmentObject(_:) for X may be missing as an ancestor of this view.")` (ObservableObjectSupport.swift:112; ObservableEnvironment.swift:41) | Process traps. The shipped Windows host does not catch it. |
| Custom `Layout` without a size or place witness | `preconditionFailure("Layout must implement ...")` (Layout.swift:32, 43) | Process traps |
| State write loop (an `onChange` that keeps changing its own trigger) | The flush stops after 64 rounds and commits what it has; dirty nodes stay dirty until the next write (Graph.swift:1277) | A UI that stops updating. Nothing is logged (R6). SwiftUI would keep going. |
| GeometryReader whose content changes its own size | 4 settle passes per commit, then continues (:2459) | A frame that can lag one pass |
| Duplicate ForEach id | First wins, the others vanish (:1819) | Missing rows, no message |
| `openURL` with no host opener | `stderr`: `openURL: no host opener registered; not opening <url>` (MarkdownCompatEnv.swift:87); returns false | Link does nothing |
| Host stops ticking | Animation layers never start; completions never run (Animation.swift:16) | Frozen pre-animation view |
| Window on a different DPI | `Graph.scale` is fixed; the pulse-hub probe host (a leased probe that requests quit after `leaseNS`, main.swift:212; no shipped Pulse-hub host exists yet) throws `HostDPIDriftUnsupported` and requests quit (probes/pulse-hub/host/main.swift:200) | Probe window closes. The runtime has no scale-change entry point. |
| Off-thread `objectWillChange` | Hopped to `DispatchQueue.main`; relies on the host draining the main queue. On Windows that is `_dispatch_main_queue_callback_4CF` in the bridge drain (Bridge.swift:372-375) | Late update if the host does not drain |
| Closed graph | `flush`, `tick`, `commit` do nothing (`closed`) | none |
| Drop, hover, tap, gesture on a product host | Nothing: no host calls the entry points (R2) | The handler never runs |

Other traps: about 50 primitive views define `var body: Never { fatalError(...) }` (e.g. Views.swift:27); reaching one means a primitive was evaluated as a user view (a runtime bug, not programmer error). Forced casts at Graph.swift:156 and ObservableObjectSupport.swift:165 trap on a type mismatch that the type system should prevent.

Retries and fallbacks: none. The runtime does not retry; a failed `Task` body is the app's.

## 6. Compatibility

No Mac vs Windows parity table exists for the runtime; this section lists differences in prose only. Advisory gap against A28 (RULE 7), which is app-scoped (R42).

- Toolchain: swift-tools-version 6.0, Swift 6 language mode for the runtime, v5 mode for the vendored Combine targets (Package.swift, SwiftRightCombine/Package.swift:23-34). Qualified: Swift 6.4 on macOS 27 arm64 and Windows 11 x64 (RESULT.md; CI `swift-host-tests.yml`: `xcode-27` and `windows-2025`; the Mac job records `swift --version` only, so the Mac toolchain is whatever the runner has, swift-host-tests.yml:37). `platforms: [.macOS(.v14)]` is the only declared floor.
- Linux: declared, not known to compile. CONFLICT with A16 (RULE 6): Linux is not a qualified target, yet the Combine dependency names it. Only the dependency condition names it (probes/sr0-s/fresh-runtime/Package.swift:17) and #88 mentions it. No workflow builds it and the runtime imports `WinSDK` and CoreGraphics shims (R10).
- macOS: the runtime compiles and its tests run there, but macOS apps use real SwiftUI; the Mac build of the runtime is a test and factory-oracle build, not a product.
- Combine ordering: with several subscribers of one `@Published` change, "will" and value events arrive in a different order on Windows than macOS. Same values and counts. Apple does not document the order. Source: packages/SwiftRightCombine/Probe/EXPECTED.md (manual probe, 2026-10-22).
- Pins that break: the Mac Combine and the vendored OpenCombine disagree on nothing the tests cover, but a build that defines `SWIFTRIGHT_APPLE_COMBINE` or removes the vendor edit changes which API exists. `packages/SwiftRightHost/.build/checkouts/OpenCombine` and the tracked `probes/sr0-s/fresh-runtime/Package.resolved` still name a remote OpenCombine pin the manifests no longer use (R13).
- Old builds: the resolved record is a Swift value in-process; there is no serialized form, so no skew. The renderer ABI is separate: the 0.6 table is frozen, additive revisions 0.7 to 0.12 exist (docs/sr0-freeze.md, swiftright.h; approval of 0.8 to 0.12 UNKNOWN) and do not change this subsystem's Swift API.
- Windows OS animation setting is ignored by decision (section 1, State.swift:285-286). macOS supplies its own reduce-motion.
- `ResolvedNode.kind` strings are an API for hosts; renaming one is a break. Two collisions exist (2.4).

## 7. Logging and telemetry

The runtime emits no events. It has no logger. Every silent path is a defect candidate under the owner's "emit structured lifecycle events" rule.

| Output | Where | When |
| --- | --- | --- |
| `print("FACTORY_BODY_FONT_POLICY ...")` to stdout | NativeWindowsBodyFont.swift:145 | Only when `emitLog` is true, Windows body font resolution |
| `openURL: no host opener registered ...` to stderr | MarkdownCompatEnv.swift:87 | An `openURL` the app handler hands to the system with no opener registered |
| `fatalError` / `preconditionFailure` text | ObservableObjectSupport.swift:112, ObservableEnvironment.swift:41, Layout.swift:32,43 | Traps only |
| Counters | `Graph.counts()` (:1248) and `Graph.profile` (`GraphProfile`: flushes, commits, evaluations, per-phase nanoseconds, :1097-1112, off by default) | Pulled by the workload harness; not emitted |

Still silent: flush round cap, geometry pass cap, duplicate ForEach id, row cache eviction, accepted-and-ignored APIs (R7), unhandled drop or hover, a host that never ticks, non-finite tick times, `AppStorage` reads of a key holding another type (the scalar readers use `bool/integer/double(forKey:)`, so a String under an Int key reads as 0 or false, not the default; AppStorage.swift:15-25, M11, inferred), `onReceive` cancellation, Combine `CombineLatest` upstream failure on a late subscriber.

## 8. Settings and defaults

The runtime has no settings file. Its knobs are public properties and environment keys. Defaults are in 4.3 and 2.5. The two behaviour switches a host can flip: `Graph.keyboardPlatform` (default `.mac`) and `tabFocusesAllControls` (default `false`, Graph.swift:1215-1217, models macOS "Keyboard navigation"). `accessibilityReduceMotion` defaults false and nothing sets it on Windows.

## 9. Measured evidence

Real logs and receipts only; unit-test counts are listed because they are the only per-API coverage there is.

| What | Result | Source |
| --- | --- | --- |
| Runtime unit tests at HEAD runtime source | Mac 834 tests, 0 failures (110.3 s). Windows 843 tests, 0 failures (77.5 s). 843 `func test` in 114 test files. The 9-test platform difference is not explained here; treat the counts as run totals, not a coverage claim. No runtime or Combine source change since this run. | CI run 39799078680 (swift-host-tests, headSha `1d6bb3a76`, success); `git log 1d6bb3a76..HEAD -- probes/sr0-s/fresh-runtime packages/SwiftRightCombine` is empty. Reproduce with `gh run view 39799078680 --log`. |
| Last two swiftright-ci runs (RightKit gate only; compiles no runtime or Combine code, so not runtime evidence) | success, `windows-2025` job 56 s | runs 39873080426 (2a338b037), 39871272441 (060c05377) |
| Historical: installed-build workload, tuple 13, 2026-10-19 (200 rows, 60 s runs, 3 runs). Predates #82, #84 and #88, so it says nothing about the SR2 runtime paths. | wrong-node edits 0, stale-owner result commits 0, commits after close 0, commit errors 0, cancellation exercised, interrupted animation exercised; bridge time per committed frame p95 0.88 ms / p99 1.05 ms (n=5219); main-actor enqueue to run p99 9.67 ms; leak slope 2.97 MB/min against limit 5.0; missed vblanks 6 (reported, not gated) | probes/sr0-b/workload/results/r10-20261019-tuple13-renderer1aa8-windows.txt:14-45 |
| Runtime table sizes over a 70 s workload (tuple 12 observed build, run r1) | nodes 2004 flat, memo 998 flat, tasks 199 flat, tethers 606 flat, size-cache 8989 to 9241 (bounded), observation callbacks 805 to 8764 (cumulative) | probes/sr0-b/workload/out/tuple12-source-build-v1/observed-workload-r10-v7-r1/runs/r1/counters.csv |
| Mac vs Windows pair, `observable-object-v1` (StateObject, ObservedObject, EnvironmentObject, `combineLatest` plus `assign(to:)`) | 12 of 12 pairs exact, maxdiff 0, 3 runs per side, stage `f8bdaf302` | factory/pipeline/sr1-controls/swiftui.observable-object/observable-object-v1/runs/20261022-134634/report.json |
| Mac vs Windows pair, `gesture-drag-tap-v1` | First run 3 of 18 exact (15 fail, maxdiff 255); next run 18 of 18 exact, 3 runs per side. The Mac side taps and drags through a stand-in (H5, H6). | runs/20261022-105211 and 20261022-110218 under swiftui.gesture/gesture-drag-tap-v1 |
| Combine probe, macOS vs Windows | Same values and event counts; subscriber order of one `@Published` differs | packages/SwiftRightCombine/Probe/EXPECTED.md |
| Animation facts | Measured on macOS 27.0.1: spring settle by distance and scale (C11), gap clamp 1.0 s vs 1.01 s, completion times (C6) | docs/sr1-decisions.md C1-C12; Animation.swift:354 |
| Stale or non-evidence | `probes/sr0-s/fresh-runtime/out/swift-test-final-*.txt` are 2026-10-10 runs of 8 tests; RESULT.md:14-15 says 9 of 9. They are not the current state. | out/ listing, RESULT.md:14-15 |

The installed signed example `examples/SliceApp` (MSIX, tuple 13) is not evidence for animation, `TimelineView`, hover or gestures: its host never calls `Graph.tick` (BridgeBackend.swift:185-189, comment "nothing else in this host needs ticks") and never calls the pointer entry points.

## 10. Defects, gaps and proof journeys

### 10.1 Defects found

Severity: H breaks a stated promise or loses user input; M wrong or misleading for some apps; L hygiene.

| ID | Sev | Defect | Evidence | Effect |
| --- | --- | --- | --- | --- |
| R1 | M | No enforced timing contract for hosts: animation, `TimelineView` and spinners advance only if the host calls `Graph.tick` with a monotonic clock, and SliceApp (the signed MSIX example) never ticks | Animation.swift:16-17; SliceApp BridgeBackend.swift:185-199 | Any `withAnimation`, transition, `TimelineView`, `ProgressView` spinner or completion in a host that does not tick is frozen. Only probe hosts tick. The owner of the gap is SwiftRightHost, described as "everything an app needs to paint" (packages/SwiftRightHost/Package.swift:4-9) yet with no tick path. |
| R2 | H | CONFLICT with A19 and A20 (RULES 2, 3): the first consumer's hover, tap and drop APIs are the unwired ones. Hover, tap gestures, `DragGesture`, `onDrop` have no caller in any product host. `pointerMoved`, `tapGesture`, `pointerPressed/Dragged/Released`, `performDrop`, `dropTargetChanged`, `invokeTapGesture` are called only by tests and by the factory capture host (FactoryProbe main.swift:198-200). A tap-gesture view publishes a pressable node that `tapButton` rejects, because its kind is `.modifier(.tap)` not `.button` (Graph.swift:1414-1420, guard on `.button`). | grep over packages, probes, examples, 2026-10-29; DragDropTests.swift; Gestures.swift:132-141 | `onHover`, `onTapGesture`, `gesture`, `onDrop` do nothing on a product host. The Pulse notch has 5 `onHover`, 5 `onTapGesture` and 3 `onDrop` uses, all marked "missing" (no gated block) in docs/pulse-notch-demand-map.md:382-392. SwiftRightHost has no pointer wiring either and owns the fix. |
| R3 | M | `TimelineView` treats the host clock as `timeIntervalSinceReferenceDate`: context date = `Date(timeIntervalSinceReferenceDate: now)` (TimelineView.swift:3-4, 93) while hosts pass QPC seconds since boot | TimelineView.swift; host calls in 4.2 | `context.date` is around 2001-01-01 plus uptime. `Date()` comparisons and date formatting inside a `TimelineView` are wrong. `gestureTime()` mixes `clock` with wall time before the first tick (Gestures2.swift:190). |
| R4 | M | Every `TimelineView` is marked dirty on every tick and re-runs at the next flush; the schedule only changes the date it hands over (Graph.swift:1638, TimelineView.swift:10). `tick` itself never evaluates it, so the tick-emitted record shows the previous content (4.2). | code; tests only check date quantization after `tick` then `flush` (TimelineViewTests.swift:8-24) | A once-a-second clock re-runs its body at display rate, one flush behind the clock. `paused` and `minimumInterval` are accepted and ignored (TimelineView.swift:7, 33, 56). |
| R5 | H | `ViewEquality` compares every dynamic-property field by type only (ViewEquality.swift:27). `ObservedObject` is one. A parent that hands a child a different object of the same type gets an "equal" view, the body is skipped and `setView` is not called (Graph.swift:1887-1896), so the child keeps following the old object | code (inferred; no test swaps the object: ObservableObjectTests has 4 tests) | Stale UI when a parent swaps a model. SwiftUI re-running the body is an (unmeasured SwiftUI claim); take the expected value from macOS 27 in journey 3. |
| R6 | M | The 64-round flush cap and the 4-pass geometry cap end silently and leave dirty state | Graph.swift:1277, 1357, 2459 | A feedback loop freezes the view with no message. SwiftUI's own behaviour on such a loop is an (unmeasured SwiftUI claim); ours is silent. |
| R7 | H | At least 18 accepted-and-ignored surfaces contradict AD5 "nothing is a silent no-op". Those that return `self` or store and never read: `textSelection`, `autocorrectionDisabled`, `scrollContentBackground`, `matchedGeometryEffect` (AccessoryModifiers.swift:72-81), `contentShape` (both forms) and `help` (both forms) (HitShapeAndHelp.swift:23-32), `imageScale` (TextAttributes.swift:162), `glassEffect` (both forms, Adapted.swift:26-27), `GestureMask` (M1). Also: `onDrag` starts nothing (DragDrop.swift:7,47); `popover` `attachmentAnchor` ignored, no arrow, no outside-click dismissal (Popover.swift:7); `TimelineView` pause and throttle; `LazyVGrid` `pinnedViews` (LazyGrid.swift:48); `help` tooltip not shown (HitShapeAndHelp.swift:7); `searchable` placement (Searchable.swift:8); `matchedGeometryEffect` not modelled, `mask` with a non-shape not applied (AccessoryModifiers.swift:3-10); `ProgressView.currentValueLabel` always empty (ProgressViewControl.swift:14) | source headers | Apps compile and run differently with no diagnostic. No negative compile fixture exists for any of them. |
| R8 | M | `onDrop(of:)` stores the type list and never checks it; the `NSItemProvider` stand-in answers `hasItemConformingToTypeIdentifier` true for any identifier when it holds anything | DragDrop.swift:19-21 (stand-in), :39 (types stored), :72-76 (`dropTarget` never reads them), :90-94 (`performDrop`) | A text drop is accepted by a view that asked for file URLs. |
| R9 | M | Hover, tap and gesture rules are specified, not measured; the Mac oracle is a stand-in (H5, H6). Proven-controls records on-hover 4 of 4 on that basis | docs/sr1-decisions.md:317-318; docs/proven-controls.json block swiftui.on-hover | "Parity with macOS" for pointer APIs is parity with our own spec. |
| R10 | M | SwiftRightCombine has zero automated tests; the only proof is a manual probe run once on 2026-10-22; Linux is declared and never built; nothing in CI builds `packages/SwiftRightCombine` except as a dependency of the Windows runtime build | packages/SwiftRightCombine (no Tests dir); .github/workflows/*.yml (no Combine job, no Linux runner) | Regressions in `CombineLatest`, `Merge`, schedulers or timers would show only through the one factory case. The workflow's push paths omit `packages/SwiftRightCombine/**` (swift-host-tests.yml:9-15), so a Combine-only change triggers no Windows build. The Mac job never compiles SwiftRightCombine (the dependency is conditional on windows and linux, Package.swift:17) and no step builds it alone, so the vendor edit is exercised only on the Windows runner and only when runtime paths change. |
| R11 | M | `CombineLatest` and `Merge` call `subscriber.receive` outside their lock and ignore demand | Sources/Combine/CombineLatest.swift:6, 20, 34-45; Merge.swift:30-40 | Demand is ignored by design (CombineLatest.swift:6, 20: `request` does nothing), so a bounded `request(.max(n))` is not honoured. Delivery happens after the lock is released, so two upstreams on different threads can reach one subscriber concurrently, violating Combine's serialized-signal rule, and a value can arrive after completion or cancel. The races were not run. |
| R12 | L | The public NOTICE lists SwiftCrossUI and Tinos but not OpenCombine (MIT). The licence file is inside the vendored dir only | NOTICE:1-18; packages/SwiftRightCombine/Vendor/OpenCombine-LICENSE | (inferred) Shipped binaries carry OpenCombine code without a third-party notice at the top level. |
| R13 | L | Tracked `probes/sr0-s/fresh-runtime/Package.resolved` pins remote OpenCombine 0.14.0 `8576f0d` although no manifest references it since the vendor commit `f8bdaf302`; an untracked `packages/SwiftRightHost/Package.resolved` does the same; `.build/checkouts/OpenCombine` exists under SwiftRightHost | the two files; `grep Package.swift` finds no remote OpenCombine | Misleading lock; a clean checkout resolves differently from this tree's record. |
| R14 | M | `@AppStorage` updates only the view that wrote; another view of the same key sees the change when it next evaluates (AppStorage.swift:3-5). Where `UserDefaults.standard` persists on Windows was not measured. | code; AppStorageTests | Two views of one setting can disagree until something re-evaluates them. |
| R15 | M | `onReceive` subscribes inside the body evaluation and runs the action synchronously for publishers that send on subscribe (`CurrentValueSubject`, `Just`); the only test uses `PassthroughSubject` | ObservableObjectSupport.swift:158-170; ObservableObjectTests.swift:62-71 | (inferred) A state write inside body evaluation. That SwiftUI delivers after appear is an (unmeasured SwiftUI claim). Untested. |
| R16 | L | The List row-state cache limit (64) is provisional, "not yet checked against a long-gap or many-row oracle trace"; evicting a row silently drops its `@State` and any `@StateObject` | Graph.swift:455-512 | A row reinserted after 64 other removals starts fresh. |
| R17 | M | Duplicate ForEach ids drop rows with no diagnostic (that SwiftUI warns is an (unmeasured SwiftUI claim)) | Graph.swift:1819 | Missing rows, hard to diagnose. |
| R18 | M | Window scale cannot change: `let scale`, no entry point; the probe host quits on DPI drift | Graph.swift:1192; probes/pulse-hub/host/main.swift:200; docs/sr1-decisions.md:347 (`WM_DPICHANGED` only handled under an explicit render scale) | Moving a window between monitors of different scale ends the probe app. Product behaviour not stated anywhere. |
| R19 | M | No runtime observability: no event for any failure in section 7; counters exist but only the workload harness reads them | section 7 | Field failures cannot be diagnosed from logs. |
| R20 | L | `ScrollView` pointer scrolling is vertical only: `scrollWheel` ignores horizontal-only containers and never chains to an outer container; `ScrollViewReader` is vertical (ScrollViewReader.swift:5) | Graph.swift:1531-1543, 1480-1485 | A horizontal ScrollView does not respond to the wheel. |
| R21 | M | `tick(now:)` has no guard for NaN, infinity, a huge or a backwards clock. `spinnerStep` checks `isFinite` but then converts with `Int(...rounded(.down))`, which traps when the quotient exceeds Int range (Graph.swift:1649-1650); unbounded spring growth from a huge `elapsed` is not shown reachable, because the first tick anchors a layer at 0 and gaps over 1 s are clamped (Animation.swift:16-17, 918) | Graph.swift:1634-1650; Springs.swift:130-150 | (inferred) A bad host clock can trap the process (the `Int` conversion); layers can stall or run backwards. Not run. |
| R22 | M | SR2 additions are barely qualified: `docs/proven-controls.json` statusDate 2026-10-17 predates #82, #84, #88 work and lists no block for gesture, observable-object, timeline, popover, lazy-grid, canvas, shadow or keyframes. Of 23 `sr1-controls` cases only 7 have a `runs/` dir. Pairs are 3 runs per side, not the accepted 20. Recorded runs of `lazy-vgrid-v1` (two runs, 065250 and 070053, each 3 of 3 fail, maxdiff 32) and `shadow-v1` (3 of 3 fail, maxdiff 101) predate the commits that widened their tolerances (`97bb20805`, `d5c9f60b0`) and no later run is recorded; the `d5c9f60b0` message says shadow "agrees to 1 level" but the only recorded run shows maxdiff 101, so that tolerance came from a measurement not in the record. `environment-model`, `progress-determinate`, `list-sidebar`, `textfield-multiline` have none. | docs/proven-controls.json; factory/pipeline/sr1-controls/*/runs/*/report.json | "Proven" is not claimable for these. |
| R23 | L | Several metrics are guesses: FormSection (FormSection.swift:11), Navigation bar (Navigation.swift:23), Picker (PickerControl.swift:14), Sheet scrim and radius (SheetPresentation.swift:11), Popover radius, border and shadow (Popover.swift:7), sidebar List (ListStyles.swift:13) | headers | Visible differences from macOS, unmeasured. |
| R24 | L | Docs contradict code: architecture.md:149 (Combine family "initially outside inventory") vs #88; AccessoryModifiers.swift:11 "Not provided: onDrag / onDrop" vs DragDrop.swift; RESULT.md:14-15 "9 of 9" vs 843 tests | cited lines | Misleading to a reviewer. |
| R25 | L | `kindName` collisions (`frame`, `rotationEffect`) | Graph.swift:288-326 | A host that switches on kind cannot separate the cases without inspecting fields. |
| R26 | L | Process-wide `TransactionContext` ties all graphs together: a completion in one window waits while another window queues a transaction | Animation.swift:548-615 comment | Cross-window latency of completions; by design, not measured. |
| R27 | M | `.onTapGesture(count:)` with any count other than 1 never fires; `tapGesture` then falls through to `openLink`, so a double-tap target over linked text opens the URL on the first tap | Gestures.swift:9, 120-131 | Double-tap handlers dead; unintended link launch. Promote with R2. |
| R28 | M | M1: `GestureMask` is stored in `GestureHook` and never read; `pointerPressed` ignores it | Gestures2.swift:41-46, 199-212 | `.gesture(x, including: .none)` still fires. |
| R29 | M | M2: a tap whose press and release land far apart inside one frame with no `moved` call fires, because travel is measured only in `moved`; non-`.local` coordinate spaces collapse to global; `DragGesture.Value.time` carries the host clock as a reference date (about 2001 plus uptime) | Gestures2.swift:51, 77-90, 124 | Wrong taps from teleporting pointers (touch, remote desktop); wrong named-space points. Time part inferred. |
| R30 | L | M4: `pointerMoved`, `pointerPressed`, `pointerDragged`, `pointerReleased` flush unconditionally; hover actions that change the tree iterate a stale hook snapshot | Gestures.swift:108, 90-100; Gestures2.swift:214 | A commit per mouse move; hover handlers that add or remove hover views see old state. Not measured. |
| R31 | M | M5: `CombineLatest` and `Merge` subscribe upstreams in a loop; a synchronous upstream (`Just`, an immediate failure) delivers before its cancellable is stored, and later upstreams are still subscribed after `done`; the claim that `Optional.none` outputs vanish through `compactMap` is withdrawn: an `Any` that boxes nil is wrapped by `Any?` and likely survives (inferred, needs a test) | CombineLatest.swift:28-45; Merge.swift:23-40 | Leaked subscriptions after failure. Not run. |
| R32 | M | M6: `.onReceive` keeps its first publisher; a changed publisher argument is ignored and only the closure updates | ObservableObjectSupport.swift:158-170 | Possible difference from SwiftUI when a view is re-created with another publisher (unmeasured SwiftUI claim). Inferred. |
| R33 | L | M8: after any spinner is built, every tick walks all nodes, and the flag is never reset | ProgressViewControl.swift:131; Graph.swift:1642, 1654-1660 | A permanent per-tick O(nodes) tax for the process after one `ProgressView`. |
| R34 | L | M9: `TransactionContext.register` appends a weak ref for every Graph; dead ones are purged only inside `begin` (a `withAnimation`); a torn-down graph the host still holds stays settled on every transaction | Animation.swift:578, 586 | Slow growth of the list and cross-window work with no animation traffic. |
| R35 | M | M10: `.environmentObject` and `.environment(_ object:)` share one slot per type | ObservableEnvironment.swift:18; ObservableObjectSupport.swift:130 | A dual-conforming type is readable through either wrapper; that SwiftUI keeps them separate is an (unmeasured SwiftUI claim). |
| R36 | M | M11: `@AppStorage` scalar readers coerce a value of another stored type (a String under an Int key reads 0) instead of using the default | AppStorage.swift:15-25 | Silent wrong value. Inferred from `integer(forKey:)` semantics on corelibs Foundation; not run. |
| R37 | M | M12: `ResolvedNode.replacing`, used for removal ghosts, forwards a subset of fields; `scaleEffect`, `shadow`, `clipShape`, `gradient`, `tint`, `brightness`, `numericRoll`, `verticalField`, button state, accessibility extras reset to defaults | Graph.swift:1028-1037 vs fields at :944-981 | A removed view with a shadow or clip loses it at the start of its removal transition. |
| R38 | L | M13 (precision of 2.3): List state retention covers only keyed rows under a retaining parent | Graph.swift:1826 | Index-only and `.id`-only rows lose state on removal. |
| R39 | L | M14: `snapshot()` resolves without laying out or committing; it also writes `resolveFocus`. Tests and probes that read frames from it can assert stale geometry | Graph.swift:1392-1394, 2545 | Weakens the unit-test evidence in section 9. |
| R40 | M | CONFLICT with A16 (RULE 6): the Combine dependency condition and #88 name Linux; Linux is not a qualified target and nothing builds it | probes/sr0-s/fresh-runtime/Package.swift:17 | A support claim nobody qualified; contradicts "unsupported, not deferred". |
| R41 | L | Open placement question (Q9), not a conflict: SwiftRight is a platform, not an app, so A22 does not bind it. The runtime holds non-product platform code with no recorded RightKit owner: vendored OpenCombine, PathRasterizer, ContinuousRoundedRasterizer, SystemImageRasterProvider, Win32 queries, AppStorage persistence | section 2.1; STATUS.md ("RightKitSwift: not used yet") | Whether the Combine shim and rasterizers move to RightKit add-ons is Adrian's call. See Q9. |
| R42 | L | Advisory gap, not a conflict (A28 is app-scoped): no Mac vs Windows parity table for the runtime; issue #85 is open, "Not started" | issue #85; section 6 | Adrian cannot see where and why the runtime differs; proven-controls.json is block-level only. See Q15. |
| R44 | L | CONFLICT with A15 (RULE 5): no performance bar is stated and the only measured figures (tuple 13) predate SR2 | section 9 | Input-to-visible and frame-interval p95 not tracked for the current runtime. |
| R45 | H | OpenCombine's default `objectWillChange` is not a stable publisher for an object with no `@Published` property: the Mirror walk finds none and returns `installedPublisher ?? ObservableObjectPublisher()`, a fresh publisher on every access (Vendor/OpenCombine/ObservableObject.swift:90, walk at :54-91). `ObjectWillChangeLink.follow` subscribes to one instance (ObservableObjectSupport.swift:26); a model that later calls `objectWillChange.send()` by hand (willSet pattern, computed state) sends on another instance, so the view never updates. A model that declares its own `let objectWillChange = ObservableObjectPublisher()` is unaffected. Every access also walks the class and superclass Mirrors. | Vendor/OpenCombine/ObservableObject.swift:54-91; ObservableObjectSupport.swift:26; no `objectWillChange` in fresh-runtime Tests or in observable-object-v1. Pulse subscribes to `preferences.objectWillChange` and `updater.objectWillChange` (pulse/mac/Notch/Sources/Launcher/LauncherController.swift:120, App/AppDelegate.swift:625). Apple's Combine keeping one stable publisher is an (unmeasured SwiftUI claim). | Silent stale UI for manual-send models, on the first consumer's code path. Source reading only; not run. |

### 10.2 Gaps not fixed (known, accepted or open)

- No horizontal scroll wheel, no scroll chaining (R20).
- Windows reduce-motion is not mapped (decision 2026-10-10).
- Not modelled, by header: custom `Gesture`, `GestureState`, `sequenced`/`simultaneously`/`exclusively`, `LongPressGesture`, multi-touch (Gestures2.swift:14); `TimelineScheduleMode.lowFrequency` (TimelineView.swift:7); `blendDuration` and non-zero spring `initialVelocity` (Springs.swift:17); `Canvas.clip(to:)`, text/image draws, filters (Canvas.swift:6); keyframe `KeyframeTimeline` (Keyframes.swift:12); `navigationDestination(isPresented:)` (Navigation.swift:25); horizontal `ScrollViewReader`.
- Issue #45 (IME candidate follow) is out of scope here; #56 (Observation rewrite of the Mac carve-out) is open and bears on `@Published` use.
- Open GitHub issues for this subsystem: none (`gh issue list`, 2026-10-29). Every defect above is therefore unfiled.

### 10.3 Proof journeys required on installed builds

Each must run on the signed Windows build and, where it has a macOS meaning, on real SwiftUI as oracle. None has a recorded run today.

1. Tick and animation. Vehicle: a signed test app that actually animates (for example SR1Gallery packaged), not SliceApp, which contains no animation, `TimelineView` or `ProgressView`. Precondition: a host that calls `tick(now:)` then `flush()` each display tick. Run `withAnimation { } completion:` for both `.logicallyComplete` and `.removed`, a transition insert and remove, an indeterminate `ProgressView`, and a `TimelineView(.periodic)`. Expect the completion once, the spinner at 12 steps per second. R1's hazard is shown by the same app with the tick removed. The wall-clock `context.date` check needs an API change first (a host epoch offset or a documented clock origin); until then R3 cannot be closed by a journey. Fault that must fail: stop ticking for 2 s; the animation must not complete.
2. Pointer on a product host: BLOCKED on the R2 fix. SwiftRightHost has no tick or pointer path (no `tick(now:` in packages/SwiftRightHost/Sources), so this is a feature prerequisite, not a journey. Once SwiftRightHost wires `pointerMoved`, `tapGesture`, `pointerPressed/Dragged/Released`: hover enter and exit, `onTapGesture`, `DragGesture`, and a press then a far release with no move (must not fire, R29). The OLE drop journey also needs a written contract for mapping an OLE data object to `NSItemProvider` and `UTType` (none in DragDrop.swift:19-44). Fault: a text drop on `onDrop(of: [.fileURL])` must be refused (R8).
3. Model swap: a parent replaces an `@ObservedObject` argument with another instance, then mutates the new one (R5). Expect the child to follow it. Fault: this must fail on current code. Take the expected value from the same SwiftUI source run on macOS 27, not from the author.
4. `onReceive` with `CurrentValueSubject` and `Just`, and a swapped publisher (R32). For `combineLatest` and `merge`, drive two upstreams from two queues at 1 kHz for 10 s into a custom `Subscriber` that requests `.max(1)` (a plain `sink` requests unlimited demand and cannot show R11). Fault: assert no value after completion and serialized receipt. Record the SwiftUI delivery timing on macOS 27 first.
5. Feedback loop: an `onChange` that rewrites its own trigger; expect a message (after the fix) and a bounded UI, not a silent freeze (R6). Record what macOS 27 SwiftUI does with the same loop first.
6. Window moved across monitors of different scale (R18).
7. 200-row workload on the current build with `Graph.counts()` sampled every second to the run log (the harness already does, WinBackend.swift:930), with a churn phase of inserts and removals, and the global caches (`ViewTypes.cacheCount`, spring trajectories, `TransactionContext.graphs`) reported once, not per graph. Fault: a deliberately leaked task must raise the `tasks` counter.
8. Pair runs at the accepted 20 per side for `gesture`, `observable-object`, `lazy-grid`, `shadow`, `progress`, `environment-model`, after tolerances are final, with the scale guard and the comparator fault-injection controls that architecture.md:261 requires, so a seeded wrong value must fail the pair.
9. Stale task: a `.task` writes through a captured `Binding` after cancellation; remove then reinsert the List row; the write must not land on the reinserted row (section 3).
10. Removal transition on a view with `.shadow`, `.clipShape` or `.scaleEffect`: the effect must stay until the fade ends (R37).
11. Manual `objectWillChange.send()`: an `ObservableObject` with no `@Published` property that calls `objectWillChange.send()` before changing a stored property, bound with `@StateObject` and `@ObservedObject`. The view must update after the change. Take the expected value from macOS 27. Fault: the same model with one `@Published` added must also work; the no-`@Published` case must fail on current code (R45).

### 10.4 Decisions needing Adrian

Open questions that touch this contract (Q1 is closed). Format: what it is / why my recommendation / evidence for and against.

**Q1. CLOSED: M22 does not apply to SwiftRight.** Adrian, 2026-10-29: "Swiftright isn't an app and should never have been work through a contract there; though a contract there might be helpful" (decisions.md, last entry; relayed, not read from the transcript). M22 binds apps built on SwiftRight. R43 and the section 2.2 conflict mark are withdrawn.

**Q3. Is SwiftRight an infrastructure product that releases Mac and Windows together, with apps built on it per OS?**
- What it is: how section 6 states versions (X3).
- Why my recommendation: yes; one ABI tuple, Windows-only renderer, the Mac is the oracle.
- Evidence: for, tuple 13 binds renderer, bridge and MSIX (docs/sr0-freeze.md). Against: SliceApp uses one source version for both OSes (docs/contracts/release-packaging.md:66).

**Q9. Open placement question: should SwiftRight's platform code (Combine shim, rasterizers) live in RightKit?**
- What it is: A22 is app-scoped and does not bind SwiftRight (2026-10-29), so R41 is a placement choice, not a conflict.
- Why my recommendation: treat the runtime as the RightKit-adjacent platform owner and file the vendored Combine shim and the rasterizers as add-on candidates under expiring exceptions.
- Evidence: for, A22 says a single-app platform need is a RightKit option and four contracts record "no RightKit owner". Against: SwiftRight is a platform, not an app; G43 pre-dates A22.

**Q13. Do G40 (13 DIP body), G42 (Windows 10 unqualified) and G43 need review?**
- What it is: defaults the runtime's `NativeWindowsBodyFont` and image metrics rest on.
- Why my recommendation: confirm G40 and G42 in one line; handle G43 under Q9.
- Evidence: for, each is "overridable by Adrian" (sr1-decisions.md:133-138). Against: reversible and measured; Windows 10 support ended 14 Oct 2025.

**Q14. Pulse sequencing for the notch carve-out and Observation rewrite (#56, pulse#453).**
- What it is: the order that decides whether `@Published` and Combine stay load-bearing for the first consumer (R2, R10, R11).
- Why my recommendation: Adrian sets the order; the runtime needs no code until then.
- Evidence: for, #56 says it is "waiting on Adrian's sequencing". Against: none.

**Q15. Is the #85 parity table still wanted per app, and does SwiftRight (not an app) keep one?**
- What it is: R42.
- Why my recommendation: yes, one table generated from `proven-controls.json` and the factory pair results, linked from section 6.
- Evidence: for, "I want full parity table between Mac and Windows. I want to know exactly where and why my apps differ on both platforms." (issue #85). Against: pair results already measure per case and a second table can drift unless generated.

### 10.5 What would make this contract true

Fix R45, R2, R5, R3, R27 first (they break promises silently), then give the runtime one event channel (R6, R7, R17, R19) and a Combine test target (R10, R11). Until then sections 2 to 9 describe what the code does, not what AD5 promises.
