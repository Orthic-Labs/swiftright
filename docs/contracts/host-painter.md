# Host painter contract: resolved tree to renderer frames

**Advisory reference, not a governing contract.** Adrian, 2026-10-29: "SwiftRight isn't an app and should never have been work through a contract there; though a contract there might be helpful". This document records how the host painter behaves and what is wrong with it. It does not gate releases, and app-gate rules (headless CLI, per-OS release, RightKit placement, signing and publication gates) bind apps built on SwiftRight, not SwiftRight itself. Whether this document has any standing beyond reference is left open by his words.

Status: revision 3, 2026-10-29 (revision 1 failed Muse Wonder Full review, revision 2 was PASS-WITH-FIXES from an independent Oracle review; each finding was re-checked against source and is answered in section 12). Repo HEAD at the time of reading: `2a338b037`. No issue is filed for this contract.
Scope: `packages/SwiftRightHost` (`ResolvedNodePainter`, `ShadowRaster`, text measuring and painting, hit testing, the other painters it calls), how it gets resolved nodes from the runtime (`probes/sr0-s/fresh-runtime`), and how it hands transactions to `packages/SwiftRightBridge` and the renderer `render/swiftright-render`. The renderer's own paint, IME, UIA and window code is only described at the boundary.
Source of each fact: file:line in the working tree, or a named log, CI run id or decision. Statements marked "(inferred)" are read from code and were not observed running.
Written read-only. Nothing was built or run for this document.
In this document `H/` is `packages/SwiftRightHost/Sources/SwiftRightHost/`, `B/` is `packages/SwiftRightBridge/Sources/SwiftRightBridge/`, `R/` is `probes/sr0-s/fresh-runtime/Sources/SwiftRightRuntime/`, `RS/` is `render/swiftright-render/src/`, `CH` is `probes/pulse-hub/host/main.swift`.

## 1. Purpose and the owner's decisions

SwiftRightHost is "the product-side glue between the fresh runtime (resolved tree) and SwiftRightBridge (ABI paint)" (`packages/SwiftRightHost/Package.swift:5`). It paints what SwiftUI source resolves to, so a plain SwiftUI-source app gets the behaviour with no per-case adapter: shapes, `Image(systemName:)`, text measurement, controls drawn from Mac measurements, hit flags and accessibility semantics.

| Decision | Text (the decision text unless marked as Adrian's words) | Where |
|---|---|---|
| Scope | Adrian, 2026-10-29 (Adrian's words): "SwiftRight isn't an app and should never have been work through a contract there; though a contract there might be helpful". Recorded as settled: M22 (headless CLI), per-OS release and RightKit app placement apply to apps built on SwiftRight, not to SwiftRight; stripping dev-only switches from release builds still applies because that code ships inside apps | coordinator message, 2026-10-29 |
| Authority | "carry on" and "you have permission to do whatever it takes to move the project forward" (Adrian's words, 2026-10-13, SR0 and SR1 handed to the swiftright session) | docs/sr1-decisions.md:5 |
| Body font | "The Windows default body font is Segoe UI, not a copy of the Mac font ... Exact glyph pixels for `Font.body` therefore cannot match. Text cases are judged on semantics" | docs/sr1-decisions.md, 2026-10-13 item 2 |
| Symbols | "SF Symbols are not redistributed; the Windows provider maps them onto Segoe Fluent Icons" | same, item 3 |
| Body size | G40: 13 DIP, point for point with the Mac, Mac line metrics from the F1 table (overridable) | docs/sr1-decisions.md:135 |
| Windows 10 | G42: Windows 11 is the qualified target; Windows 10 gets static-Segoe mapping, unqualified | docs/sr1-decisions.md:137 |
| Image decoding owner | G43: "SwiftRight owns image decoding (WIC on Windows, ImageIO on the Mac, behind `SwiftRightImageIO`). No RightKit owner exists" ; the full text continues "; creating one needs Adrian's approval of a RightKit change". A lead default made 2026-10-15, "overridable by Adrian", not Adrian's words. Whether the decoder moves to a shared owner is G43's own open question (note under D27), not an app-gate conflict | docs/sr1-decisions.md:138 |
| Paths | 2026-10-20: "Vector paths ... are built and rasterised on the host in Swift and drawn through the existing `SWR_PRIM_IMAGE`; no ABI change"; ABI 0.12 deferred behind a measured trigger "raster + registerImage above 2 ms per animated ring frame on the Dell" (0.12 has since shipped, `Bridge.supportsPaths`, B/Bridge.swift:80) | docs/sr1-decisions.md:504 |
| Explicit render scale | H17: render scale S is one source for layout, text, hit testing and UIA | docs/sr1-decisions.md:337-349 |
| UI stack | Decision text (decisions.md:1987-1991, approved by Adrian, no verbatim words for this part): "hubs and every HTML surface stay React in the OS webview behind Tauri 2 ... Revisit: after the SwiftRight pilot (Pulse hub, SR4 gate at most 110% of the React/Tauri baseline on startup, process-tree memory, wake-ups and shipped bytes) reports, Adrian decides what is next." Adrian's own words, quoted at :1991: "I'll see after Swift write is done what we have and what we need to do." (2026-10-24) | /Volumes/D/claude/decisions.md, 2026-10-24 UI stack |
| Notch rewrite | Decision text written by the lead, approved by Adrian in Q&A on 2026-10-22; no verbatim words of his are recorded: "The Pulse lead produces the best shape with pros and cons in `docs/architecture/2026-10-22-polling-audit/swiftright-split-plan.md` before any code." (pulse#453) | decisions.md:1880-1881 |
| Visible failure | "Failures of the product paint path. Every one is visible to the host; nothing falls back silently." | H/HostPaint.swift:5 |
| Measurement failure | "a measurement that cannot be made is recorded in `failures` (and returns zero size) and the painter's run lookup then fails visibly: nothing is substituted" | H/BridgeTextMeasurer.swift:322-323 |

The last two rows are the design stance behind D1 and D2: errors are visible to a host, but no host in the repository handles them as a product would (section 10). Several paths below are in fact silent (section 7), which contradicts "nothing falls back silently".

## 2. Components and boundaries

### 2.1 Who calls whom

```
app SwiftUI source
  -> fresh-runtime Graph (flush)          probes/sr0-s/fresh-runtime
       commitSink(CommitRecord{root: ResolvedNode?, focused, ...})   R/Graph.swift:1084, 1195, 2517
  -> host closure (capture host today)    CH:152
  -> ResolvedNodePainter.commit(root:...) H/ResolvedNodePainter.swift:326   (or the manual path, 2.2)
       walk(): emit() per node -> NodeUpsert[] + removes
       needs: BridgeTextMeasurer (TextRunSource), SystemImageRegistry, ImageRegistering (= Bridge)
  -> submit closure -> BridgeWindow.commit(Transaction)    B/Bridge.swift:563
       split into <=4096 upserts / 4096 removes / 65536 primitives, send(): C marshalling
  -> swr_commit (renderer, Rust)          RS/tree.rs:513 commit_full
  <- renderer events (pointer, key, ime, axAction, modalResult, windowMetrics) -> host -> HostTextInput / HostButtonPointer / HostScrollBarPointer / PresentationCoordinator -> Graph
```

All painter code is `@MainActor`. The renderer requires the UI thread for commit, measure and image calls (ABI header threading rules; render/README-abi-v0.md "Loop"). Scales are fixed per object: `Graph.scale` is `let` (R/Graph.swift:1192), `BridgeTextMeasurer.scale` is `let` (H/BridgeTextMeasurer.swift:327), `ResolvedNodePainter.baseScale` is `let` (H/ResolvedNodePainter.swift:39). A display scale change needs all three rebuilt.

### 2.2 Interfaces

| Interface | Direction | Shape | File |
|---|---|---|---|
| `Graph.commitSink` | runtime to host | `CommitRecord`: `sequence`, `root: ResolvedNode?` (nil only at `tearDown`), `focused: String?`, `animation` | R/Graph.swift:1084-1091 |
| `ResolvedNode` | runtime to painter | struct spanning R/Graph.swift:891-982: `id` (path string), `instance`, `kind`, `text`, `frame` (points), `pixelFrame` (px, snapped), `opacity` (presented, :904), style, shape, shadow, image, scroll, accessibility metadata | R/Graph.swift:891 |
| `TextMeasurer` | painter side to runtime | `measure(TextMeasureRequest) -> TextMeasurement`, synchronous, called by layout | H/BridgeTextMeasurer.swift:452 |
| `TextRunSource` | painter to measurer | `run`, `naturalRun`, `fragmentRun`, `cells`, `runOverflows`, `outline` | H/BridgeTextMeasurer.swift:56-81 |
| `ImageRegistering` | painter to bridge | `registerImage(width,height,rgba,stride) -> ImageHandle`, `release` | H/HostPaint.swift:137 |
| `commit(root:version:previousLive:background:place:focused:submit:)` | host to painter | returns `Committed{live, runtimeIDs, nodeCount}`; the only path that sets the focused field, the shadow placement shift (`commitShift`) and `scrollerLayouts` | H/ResolvedNodePainter.swift:326-342, 340, 489 |
| Manual path `beginCommit()`, `emit(_:id:bounds:)`, `endCommit(committed:)` | host to painter | public and documented at :26-33; builds no transaction, never sets `focusedFieldID` (internal `var`, :141), never updates `scrollerLayouts`, leaves `commitShift` at zero; effectively test-only (inferred: the in-repo callers are tests) | H/ResolvedNodePainter.swift:26-33, 187-205, 532 |
| `NodeUpsert` | painter to bridge | id = `instance + 1`; parent; order; flags (`hitTarget`, `focusable`, `editable`); bounds; primitives; semantic | H/ResolvedNodePainter.swift:439 |
| Primitives | painter to renderer | emitted: `rect`, `text(run,x,y)`, `image(handle,rect)`, `clipPush/Pop`, `clipPath`, `pathShape`, `underline` (TextField, H/TextFieldPainter.swift:177, 244). Declared and not emitted by the painter: `.path` (renderer refuses it), `translatePush/Pop` | B/Types.swift:116-132 |
| Transaction | bridge to renderer | versioned; removes first, then upserts; chunked; struct sizes by revision (base, v09 88 B, v12 128 B, v13 144 B) | B/Bridge.swift:563-650 |
| Events | renderer to host | bounded queue of 256, overflow drops the new event and counts it | render/README-abi-v0.md "Events" |

Bridge id space (painter): node id = `instance + 1`; scroller child `id | 1<<62` (H/ResolvedNodePainter.swift:155); link child `id | 1<<61 | (run+1)<<40` (:157). Image handle keys use `id | (tag << 48)`: continuous-shape bands use the raw band number (:835), clip-masked rect `0x200 + index*2 + k` (:602), rotated text `0x300 + index` (:1030), clipped text `0x400 + index` (:1046), TextField focus ring `0x500` (H/TextFieldPainter.swift:134). The tag ranges overlap for large `index` (D17).

Semantic identifier: the runtime id path is longer than the renderer's 256-byte limit (`SWR_IDENTIFIER_MAX`, swiftright.h:135; RS/tree.rs:320). The bridge replaces a longer id with its first 180 bytes, `~` and a 16-digit FNV-1a hash of the whole (`SemanticIdentifier.fit`, B/Marshal.swift:366-384, called at :121). Hub ids reach 816 bytes (hub logs, `maxIdentifierBytes=816`).

### 2.3 Painters the walk delegates to and what each emits

| Kind | Painter | Emits |
|---|---|---|
| Text | inline `emitContent` (H/ResolvedNodePainter.swift:746), `emitStyledText` (:634), `emitNumericRoll` (:722) | shaped runs from `BridgeTextMeasurer`; styled text also rects (backgrounds, underlines) |
| Rectangle, RoundedRectangle, Circle, Capsule, Path | `ShapePainter.plan` | ABI rect, renderer path (`usesRendererPaths`, rev 0.12), or one or more host bitmaps (bands) |
| Toggle (switch, checkbox) and Slider | `TogglePainter`, `SliderPainter` + artwork | one bitmap |
| Button | `ButtonPainter.plan` (H/ButtonPainter.swift:59-88) | bordered or prominent: one bitmap; plain or borderless: no image, or only a focus-ring image when focused; empty frame: no image |
| TextField | `emitTextField` (H/TextFieldPainter.swift:111) | bezel image, optional focus-ring image, text run(s), clip pair, selection rects, caret rect, `underline` rects |
| List | `ListPainter.primitives` (H/ListPainter.swift:87) plus per-row highlight (flat rect or rounded bitmap) | rects for background and separators, row highlights |
| Scroller | `ScrollerPainter.primitives` (H/ScrollerPainter.swift:55), a child node | rects, clipped to the container |
| Gradient | `GradientRaster` (<= 4,194,304 px) | one bitmap |
| Shadow | `ShadowRaster` (3.3) | one bitmap beneath the subtree |
| `.clipShape` | `ClipMask` | alpha mask multiplied into host bitmaps; row bands or renderer `clipPath` for text and bitmaps |
| Image | `SystemImageRegistry` (60 symbols), pixel path with `ImageResampler`, `RotatedRaster` | image handles |
| Alerts | `PresentationCoordinator` through the renderer's modal dialog | `SWR_MODAL_DIALOG` |

### 2.4 RightKit owner

None. `Package.swift` depends only on `fresh-runtime` and `SwiftRightBridge` (Package.swift:18-19) and G43 records that no RightKit owner exists for image decoding. Adrian's 2026-10-29 statement settles that SwiftRight is platform infrastructure, so A22's app-exception mechanism does not apply to it (14.0). Apps built on it remain subject to A22. Whether the image decoder moves to a shared owner stays G43's open question (note D27). `rustright owns` was not run (read-only brief); no ownership check is recorded for text shaping, raster or hit flags (inferred).

## 3. State and authority

### 3.1 State, by owner

| State | Held by | Lifetime | Who may change it |
|---|---|---|---|
| Resolved tree | runtime `Graph` | per flush | the runtime only |
| `shapeImages`, `pixelImages`, `lastPixelKey`, pending sets | `ResolvedNodePainter` (H/ResolvedNodePainter.swift:124-136) | until replaced by a later committed tree, or `releaseAll` | `commit`/`endCommit` |
| `scale`, `brightness`, `clipMasks`, `paintStretch`, `textScaleFactor` | painter, per node during `walk`, reset by `defer` (:377) | one node | `walk` |
| `fieldLayouts`, `scrollerLayouts`, `accessibilityExtras` | painter; `fieldLayouts` and `accessibilityExtras` replaced by `endCommit(true)` (:192-193), `scrollerLayouts` by `commit` only (:489) | until next commit | `commit` |
| `focusedFieldID` | internal `var`, set only inside `commit` (:141, :338) | window | `commit(focused:)` |
| `usesRendererPaths`, `listIsActive`, `isLiveResizing`, `publishesAccessibilityExtras` | public vars (:76, 144, 135, 185), all default false | window | the host |
| `publishesScrollBars` | public `let`, set only by `init` (:160) | window | construction |
| `retained`, `coloured`, `firstBaselines`, `runColors`, `failures` | `BridgeTextMeasurer` (H/BridgeTextMeasurer.swift:332-341) | `releaseAll` clears `retained`, `coloured`, `firstBaselines` only (:597-603); `failures` and `runColors` are never cleared | measurer |
| `handles` (system images) | `SystemImageRegistry` (H/SystemImages.swift:129), keyed by symbol, tint, size, font, weight | until `releaseAll`; never evicted | registry |
| Button, Checkbox, Switch, ListHighlight, TextField bezel, Slider artwork rasters | static caches (H/ButtonArtwork.swift:11, CheckboxArtwork.swift:13, SwitchArtwork.swift:21, ListHighlightArtwork.swift:10, TextFieldArtwork.swift:22, SliderArtwork.swift:50) | process; only the Slider cache is trimmed (cleared at > 64, :68); the others never evict | artwork |
| Pressed/held Button, scroll-bar drag | `HostButtonPointer.held`, `HostScrollBarPointer.dragging` | press to release | pointer methods |
| Active dialogs | `PresentationCoordinator.active` (H/PresentationCoordinator.swift:69) | until an answer arrives | coordinator |
| Renderer tree, image slab, run slab | renderer (Rust) | until commit/removal/window close | `swr_commit`, release calls |
| `live` id set, `runtimeIDs` map | the host (capture host: CH:83-84, 177-179) | host | host |

### 3.2 Authority

- The runtime decides layout and frames; the painter never changes a frame (it translates by `place` and maps through `.scaleEffect`).
- The painter decides pixels, flags and semantics; the renderer validates and presents.
- The painter owns the images it registers. A committed renderer node keeps its own reference, so releasing after commit does not blank the frame (render/README-abi-v0.md rev 0.6 (c)). Every release result is discarded (D12).
- Hit target flags are the painter's; hit resolution is the renderer's for events and the runtime's for Button, tap, hover, drag, drop and links (3.4).

### 3.3 ShadowRaster

`modifier.shadow` is the modifier node's own primitive, so it paints beneath the subtree (H/ResolvedNodePainter.swift:900-908). `ShadowRaster.render` (H/ShadowRaster.swift:10):

- Leaves that cast: Rectangle, RoundedRectangle, Circle, Capsule, Path (through `PathShapeRaster.render`, fill or stroke, :23), and Color, Gradient, Image as their snapped frame. Other kinds recurse into children. Text and bitmap alpha cast nothing (:7), and the comment's "counted" is false: no counter exists.
- Union of layer alphas, separable Gaussian blur with sigma = `max(0, radius) * scale` (:38) and kernel half-width `ceil(3*sigma)`, tinted, offset by `round(x*scale), round(y*scale)`.
- Fitted to macOS 27 at 1x radius 4 and 8; unit test tolerances 8 and 10 levels (H/../Tests/SwiftRightHostTests/ShadowPainterTests.swift:37, 49), unit tests at scale 1 only.
- Returns nil with no log when `layers` is empty (:37), the canvas exceeds 8192 px (:43) or all alpha is 0 (:84). `PathShapeRaster.render` can throw through it (:23), which aborts the commit.
- Not cached: rasterised and registered at every commit that reaches the node.

### 3.4 Hit testing: more than three systems

| System | Decides | Space and tie-break | Clip | `.scaleEffect` | File |
|---|---|---|---|---|---|
| Renderer `Tree::hit` | pointer event `node`, press, key target | physical px, painter bounds, paint order, topmost `hitTarget`; a disabled node or descendant swallows the press (node 0) | not honoured (bounds are not intersected with the clip: H/ResolvedNodePainter.swift:433 vs :437, :440) | honoured (painter maps bounds, :367) | RS/tree.rs:122-137 |
| Runtime `buttonID` | Button press highlight | logical points, runtime `frame`, enabled Buttons only, smallest area wins | no | no | R/ButtonStates.swift:33 |
| Runtime `tapTarget`, `tapGesture` | tap gesture; falls through to link runs | frame shifted by an inner `.offset` (R/Gestures.swift:74), deepest wins, last at equal depth | no | no | R/Gestures.swift:112-130 |
| Runtime `pointerMoved` | `.onHover` | same frame rule | no | no | R/Gestures.swift:89 |
| Runtime `pointerPressed` and drag gestures | `.gesture` modifiers | gesture frame | no | no | R/Gestures2.swift:199 |
| Runtime `dropTarget` | drop targets | node frame, deepest wins | no | no | R/DragDrop.swift:72 |
| Runtime `linkTarget` | link runs of styled Text | deepest Text with a link run there | no | no | R/StyledText.swift:550 |
| Runtime `innermostScrollContainer` | wheel and page keys | container frame, deepest wins | n/a | no | R/Graph.swift:1512 |
| `HostScrollBarPointer` | scroll bar press and drag | painter `scrollerLayouts` strips in px, smallest strip wins | strip only | strip is mapped | H/HostWindow.swift:120-153 |

Only the first is aware of painter geometry; the runtime systems all use unclipped, unscaled frames and break ties differently. `allowsHitTesting(false)` removes `hitTarget` in the painter (:611) and is checked by the runtime lookups. `contentShape` and `help` are accepted and ignored; the hit area is the frame (R/HitShapeAndHelp.swift:3-8). Node kinds carrying `hitTarget`: Toggle, SliderControl, `modifier.onTapGesture`, Button, List row (H/ResolvedNodePainter.swift:852, 864, 871, 885, 978) and enabled TextField (H/TextFieldPainter.swift:197). Text, Image and shapes never do.

## 4. Lifecycle, timers, limits, env gates

### 4.1 Lifecycle of one commit

1. Runtime flush calls `commitSink(record)`.
2. Host calls `painter.commit(...)`: `beginCommit` clears pending sets (:187), then `walk` the whole tree depth first, calling `emit` per node. A thrown error aborts here; `defer endCommit(false)` releases the images made for this attempt and keeps the previous ones (:342, :199-202).
3. `submit` runs the bridge commit (B/Bridge.swift:563). The painter is not re-entrancy safe: a nested `commit` from inside `submit` would clear the shared pending sets while the outer `defer` is pending (inferred, :187, :342; `@MainActor` does not stop synchronous re-entry).
4. On success `endCommit(true)` makes pending images current and releases old handles; `scrollerLayouts` is replaced (:190-198, :489).
5. The host keeps `committed.live`. The painter removes `previousLive - current`, which holds every descendant id, not only top-most ones (:487).
6. Window close: host runs `measurer.releaseAll()`, `painter.releaseAll()`, `systemImages.releaseAll()`, then `bridge.shutdownComplete()` (CH:219-221). Handles are stale after close, so these releases fail harmlessly (render/README-abi-v0.md 0.5 (b)).

Every commit is the whole tree. Raster and registration per node follow the route table:

| Route | Raster | Renderer image |
|---|---|---|
| Pixel images (`Image(decorative:)`) | cached by `PixelKey`, reused across commits (H/ResolvedNodePainter.swift:1136-1152) | handle reused |
| System symbols | cached by `HandleKey` (H/SystemImages.swift:309-315) | handle reused |
| Button, Checkbox, Switch, ListHighlight, TextField bezel, Slider artwork | host raster cached per size/state (artwork caches in 3.1) | registered again every commit: `registerImage` copies the bytes into the renderer (B/Bridge.swift:517-529) |
| Continuous and path shapes, Gradient, Shadow, clip-masked and rotated content, rotated text | re-rastered every commit | registered every commit |

### 4.2 Limits

| Limit | Value | Where | On exceeding |
|---|---|---|---|
| Upserts per transaction | 4096 | RS/abi.rs:225; B/Bridge.swift:572 | bridge splits into consecutive transactions (parents before children) |
| Removes per transaction | 4096 | RS/abi.rs:226 | split |
| Primitives per transaction | 65536 | RS/abi.rs:227 | split between nodes; one node with more than 65536 primitives cannot be split (B/Bridge.swift:588-594) and is refused `SWR_E_TOO_LARGE` |
| Version numbers | each chunk takes one; `lastVersion` advances per accepted chunk (B/Bridge.swift:658) and the next commit uses `max(t.version, lastVersion+1)` | B/Bridge.swift:575-577 | the host's own counter can lag the bridge's |
| Image side | 8192 px | RS/abi.rs:161 | `SWR_E_TOO_LARGE`; commit throws |
| Image bytes | 64 MiB | RS/abi.rs:162 | same |
| Live images | 4096 (old and new handles coexist during a commit) | RS/abi.rs:163 | same |
| Live text runs | 65536 | RS/text.rs:15 | measure fails |
| Semantic identifier | 256 bytes | RS/abi.rs:208 | host hashes (B/Marshal.swift:366) |
| Node parent chain | 256 hops, production check RS/tree.rs:677 (the second check at :817 is inside `#[cfg(test)] reference_commit`, :754-763) | RS/tree.rs:671-680 | a missing parent returns `SWR_E_NOT_FOUND` (:671), depth > 256 returns `SWR_E_BAD_ARG` (:677); commit rolled back |
| Retained text measurements | 8192 requests, plus 8192 coloured runs | H/BridgeTextMeasurer.swift:341 | measure returns zero size, `failures` grows, later paint throws |
| `lineLimit` native | 1...1000 | H/BridgeTextMeasurer.swift:186 | host-side prefix search, <= 128 evaluations, <= 4096 characters (:222-226) |
| Mac font metric scales | 1, 1.25, 1.5, 2.5 (`measuredScales`) | H/SystemFontMapping.swift:189-194 | `unsupportedScale` |
| Gradient frame | 4,194,304 px | H/GradientRaster.swift:23 | `unsupportedNode` |
| Continuous shape raster | work 2,000,000 px per band, one image <= 16 MiB, bands up to 64,000,000 px total | H/ShapePainter.swift:345-349; R/ContinuousRoundedRasterizer.swift:26-32 | `continuousShapeRasterInput(3)` |
| System symbol raster | 4096 px a side, 16 MiB | H/SystemImages.swift:249, 255 | `targetSizeInvalid` / `invalidDescriptor` |
| Pixel image destination | 8192 px a side or 64 MiB | H/ResolvedNodePainter.swift:1127 | registers the source, renderer scales it |
| Shadow canvas | 8192 px a side | H/ShadowRaster.swift:43 | no shadow, no log |
| Rotated image | 8192 px a side after rotation | H/RotatedRaster.swift:23 | no primitive, no log (D14) |
| Capture host lease | 10 s default, `--factory-capture-lease-seconds=N` | CH:88-91, 212 | `requestQuit` |

### 4.3 Env gates

Painter and measurer read no environment. In the package: `SWIFTRIGHT_IMAGE_DECODER` (`system` or `wic` selects WIC/ImageIO, default pure-Swift PNG/ICO; read once when the static initialises, H/ImageDecoder.swift:33) and `SWIFTRIGHT_WIC_INTENT` (0..3; unset uses `ImageCodecWIC.defaultIntent`; read on every colour transform, H/ImageCodecWIC.swift:244). CONFLICT with A27 (R5; this still applies to SwiftRight because the code ships inside apps) for the selector `SWIFTRIGHT_IMAGE_DECODER` if it is dev control, and for the diagnostic renderer gates below, which are read in every build (D28; Q10). Renderer gates the host depends on: `SWR_AX_MIN_MS` (default 100 ms, RS/view.rs:502), `SWR_AX_OFF` (:501), `SWR_PAINT_PHASE_MS` (default 0, RS/pace.rs:120), `SWR_FRAME_LOG` (RS/trace.rs:226), `SWR_MEM_DEEP` (:234), `SWR_MODAL_LEGACY_SPAWN` (RS/view.rs:223), `SWIFTRIGHT_IME_TSF` (default off, RS/tsf.rs:82; decisions.md 2026-10-23), `SWIFTRIGHT_IME_UILESS` (RS/tsf.rs:89), `SWIFTRIGHT_IME_UILESS_PICK` (:862), `SWIFTRIGHT_IME_FOLLOW_MODE` (value `recreate`, :1403), `SWIFTRIGHT_IME_SYSTEM_CARET` (RS/view.rs:1816), and `SWIFTRIGHT_RENDER_DLL` (capture hosts, CH:40). The default renderer path in the capture host is hard-coded to `D:\Claude\swiftright\.factory-work\inputs\renderer\swiftright_render.dll` (CH:40).

## 5. Failure modes

"The user" means whoever runs the app. No product host exists, so the only observed user-facing behaviour is the capture host's (D3). Every row below (the `AXTextRunError` family is not reachable from the painter: H/ has no `makeAXTextRuns` call) aborts the whole `commit` unless stated; the exact text is the Swift error description.

| Failure | Trigger | Exact text | Retry or fallback |
|---|---|---|---|
| Unpainted kind | `TextEditor`, `Menu` (H/ResolvedNodePainter.swift:520, 953) | `HostPaint: unsupported node kind 'TextEditor'` | none; capture host `fail()` then `requestQuit` (CH:150) |
| No measurer or registry | `text` nil, or `systemImages` nil (:636, 664, 723, 749, 945, 1087; H/TextFieldPainter.swift:112, 205) | `HostPaint: unsupported node kind 'Text (no text measurer)'`, `'Text runs (no text measurer)'`, `'TextField (no text measurer)'`, `'Image (no system image registry)'` | none; a construction error |
| Gradient | no metadata (:917); frame over 4,194,304 px (:923) | `HostPaint: unsupported node kind 'Gradient (no gradient metadata)'`, `'Gradient (frame over 4194304 pixels)'` | none |
| Colour or shape metadata | missing colour (:911); shape without geometry/paint, stroke without finite width, non-finite scaled stroke (H/ShapePainter.swift:100-107) | `HostPaint: Color node without resolved colour metadata`, `HostPaint: shape node without resolved geometry/paint`, `HostPaint: stroke without a finite non-negative line width`, `HostPaint: scaled stroke width is not finite` | none |
| Raster input | path or continuous raster inputs out of range, zero-size continuous shape beyond the skip, too many bands (H/ShapePainter.swift:204-349) | `HostPaint: path shape raster input invalid (N)`, `HostPaint: continuous shape raster input invalid (N)` (a zero-area continuous shape returns no primitive instead, :827-831) | none |
| Symbol not in table | `Image(systemName:)` outside the 60-symbol table (`symbols=60` in 64 hub logs) | `HostPaint: Image(systemName:) contract mismatch (symbol 'x' is not in the table)` | none |
| Symbol layout not measured | not `resizable().scaledToFit()`, no measured resizable or font-sized layout, weight outside regular/semibold/bold, empty frame | `... contract mismatch (only resizable().scaledToFit() or font-sized symbols are painted)`, `(symbol 'x' has no measured resizable layout)`, `(symbol 'x' has no measured font-sized layout)`, `(symbol font 'id' is not measured ...)`, `(empty frame)` (:984-1006, 1075, 1122) | none |
| Pixel image | tiled or cap-inset (:1119); opacity outside 0...1 (:1078, 1123) | `... contract mismatch (pixel images paint stretched only (no tiling, no cap insets))`, `HostPaint: fill opacity outside 0...1` | none |
| Substitute font absent | Segoe Fluent Icons missing (Windows 10) | a `SystemImageError` from H/SystemImages.swift:63-86 (inferred to abort) | none; Windows 10 unqualified (G42) |
| Toggle | style other than switch/checkbox (H/TogglePainter.swift:20); opacity != 1 or a foreground style (:22); empty control (:24) | `HostPaint: Toggle style '...' has no artwork yet (only the switch and checkbox styles are painted)`, `HostPaint: Toggle with a foreground style or opacity is not painted yet` | none |
| Slider | no metadata or empty control (H/SliderArtwork.swift:184, 188); opacity != 1 or foreground style (:185) | `HostPaint: Slider node without resolved value, bounds or an empty control`, `HostPaint: Slider with a foreground style or opacity is not painted yet` | none |
| Button | bordered or prominent (a bodied look) at opacity != 1 (H/ButtonPainter.swift:62); a foreground style on the bordered look (:63). An empty frame does NOT throw: it returns no image (:78). Plain and borderless fade through their label colour | `HostPaint: Button with a foreground style, opacity or an empty frame is not painted yet` (the text is wrong about the empty frame, H/HostPaint.swift:49) | none |
| List | style other than automatic, inset, plain, sidebar; a `listRowBackground` that is not a Color or a Rectangle filled with a Color (H/ListPainter.swift:98) | `HostPaint: List style '...' has no artwork yet (...)`, `HostPaint: unsupported node kind 'listRowBackground (only a Color or a Rectangle filled with a Color is drawn)'` | none |
| No matching measured run | resolved bounds match no retained measurement beyond 1 px (`RetainedRunChoice.choose`, H/BridgeTextMeasurer.swift:298; also thrown at H/TextFieldPainter.swift:155, H/ResolvedNodePainter.swift:697, 734) | `HostPaint: no measured run matches the resolved bounds of 'text'` | none |
| Ambiguous measured run | several different measurements fit | `HostPaint: several different measured runs match 'text'` | none |
| Measurement refused | unsupported font, scale != measurer scale, cache bound, bundled font missing, size > 512, unmeasured scale | measure returns size 0, appends to `failures`, logs nothing; `failures` entries read `measure 'text' fontID=...: TextMeasure: ...` | none; capture host reads `failures.first` at the next commit and quits (CH:154) |
| RGBA fill out of range | a colour component outside 0...1 (H/HostPaint.swift:73) | `HostPaint: RGBA fill component outside 0...1` | none |
| System image raster | `SystemImageError` from `handle(for:)`: `invalidDescriptor` (also whenever the table's parity string is not `substitute-provider-unverified`, H/SystemImages.swift:254, a latent trap, D32), `invalidTarget`, `deviceContextUnavailable`, `fontUnavailable`, `fontSelectionFailed`, `metricsUnavailable`, `glyphUnavailable`, `glyphBufferInvalid`, `emptyCoverage`, `rasterCompositionFailed`, `providerEntryMissing(name)`, `glyphEncodingInvalid(glyph)`, `targetSizeInvalid` (H/SystemImages.swift:5-37, 72-78, 249-258) | `SystemImage: <case>` (for example `SystemImage: fontUnavailable`, `SystemImage: providerEntryMissing(star)`) | none |
| Image registration refused | short buffer or `swr_image_register` refusal (B/Bridge.swift:518-525) | `SWR failure SWR_E_TOO_LARGE (-8) in swr_image_register` or `SWR failure SWR_E_BAD_ARG (-1) in swr_image_register (buffer shorter than N bytes)` | none |
| Semantic colour unknown | name outside the table (H/HostPaint.swift:111-129) | `HostPaint: unsupported semantic fill 'name'` | none (the runtime only produces the listed names, R/Controls.swift:420-433) |
| Shadow raster throws | `PathShapeRaster.render` inside `ShadowRaster` (H/ShadowRaster.swift:23) | `HostPaint: path shape raster input invalid (N)` | none |
| Transaction refused | `SWR_E_TOO_LARGE`, `SWR_E_BAD_ARG` (depth), `SWR_E_NOT_FOUND`; `SWR_E_STALE_VERSION` is reachable only if the renderer's version moves outside this bridge, because the bridge forces `max(t.version, lastVersion+1)` (B/Bridge.swift:576) | `SWR failure SWR_E_TOO_LARGE (-8) in swr_commit v12` | the renderer rolls back its own transaction (RS/tree.rs:688-704); the next commit is a full tree and succeeds if the cause was transient |
| Split commit fails after the first chunk | a later chunk refused | as above | the renderer keeps accepted chunks (each chunk is its own `swr_commit`, B/Bridge.swift:568); the painter and host treat the whole commit as failed (D8). The bridge's doc comment "All-or-nothing" (B/Bridge.swift:562) is false for split commits and callers will read it as atomic; "presented together" (:567) is about presentation after the callback, not about the tree. Fixing both comments is part of D8 |
| Dialog `present` throws | `try present(...)` in `sync` after `active[id]` is set (H/PresentationCoordinator.swift:69-77) | the thrown error | none: the node is considered open and is never presented again (D18) |
| Dialog failure | TaskDialog could not be shown | `HOST_DIALOG_FAILED id=N` (:82) | the presentation is dismissed; no retry |
| Disabled dialog action | answer maps to a disabled runtime action | none: `performPresentationAction` returns false without dismissing (R/Presentation.swift:387) and the coordinator ignores the result (:86) | the binding stays true; the dialog is not reopened until the node changes (inferred; D19) |
| Silent drops | see section 7 | none | none |

Non-aborting limitations: rotation of non-shape content without outlines paints unrotated and logs once per kind (`rotationEffect limitation: <kind> is painted unrotated (the host rotates shapes only; the renderer transform is translation only)`, :616); `.scaleEffect` over wrapped text or an unmeasured font keeps the measured size and increments `scaleTextLimitationCount` with no log (:653, 778).

The user sees no text from this package. A paint error is a Swift error value returned to the host.

## 6. Compatibility

| Axis | Contract |
|---|---|
| Renderer flags | The painter has opt-in flags the host must derive from the bridge: `usesRendererPaths` (rev 0.12), `publishesScrollBars` (0.11), `publishesAccessibilityExtras` (0.13). Text extension and `maxLines` need 0.8, pointer wheel 0.11. Setting a flag against a renderer without the revision is not safe: `usesRendererPaths = true` on an older renderer emits a primitive with an invalid path index that the renderer refuses with `SWR_E_BAD_ARG` (B/Marshal.swift:72-75). "Nothing throws" holds only when every flag is derived from `Bridge` and the host requests no 0.10 render scale and no 0.7 font registration: a requested render scale throws below 0.10 (B/Bridge.swift:198-206) and `registerFont` throws below 0.7 (B/BundledFonts.swift:62-66). A host that forgets a flag stays on the older route with no log (the capture host sets paths and extras and not scroll bars, CH:122-123) |
| Revision 0.14 | not a negotiated revision: `BridgeRevision` ends at `.v13` (B/Negotiation.swift:12-20). Text outlines are found by sniffing the export `swr_text_run_outline` after loading (B/Loader.swift:18-24; B/Bridge.swift:86-92). A host can test `supportsTextOutlines` but cannot require or log "ABI 0.14" through `revision` |
| ABI doc | `render/README-abi-v0.md` is headed "revision 0.6" and "NOT FROZEN"; revisions 0.7 to 0.14 are documented in `swiftright.h` sections and `render/swiftright-render/README.md` (0.8 only) (D21) |
| Renderer pins in the evidence | the 64 hub runs with `HOST_TX` lines used renderer `renderer-0.7-baseline-22ad719b`, ABI 0.6 (12) or 0.7 (52), on 2026-10-15 and 16. Since then 0.8 text, 0.9 slider, 0.10 scale, 0.11 wheel and scroll bar, 0.12 paths, 0.13 extras, 0.14 outlines |
| OS | Windows 11 qualified; Windows 10 unqualified (G42). The Mac builds and tests the package (`platforms: .macOS(.v14)`), but `Bridge.load` throws `unsupportedPlatform` there and `WindowsGlyphRasterizer` is `#if os(Windows)` (H/SystemImages.swift:62). No Linux |
| Toolchain | `swiftLanguageModes: [.v5]`; Windows CI installs Swift 6.4.0 by pinned sha256 (swift-host-tests.yml) |
| Fonts | on a 0.8 renderer the families are looked up with `swr_system_font_info`; if that call fails, or on a 0.7 renderer, Windows 11 is assumed (H/BridgeTextMeasurer.swift:346-352, silent). The Mac metric table is measured at scales 1, 1.25, 1.5 and 2.5 only; another scale throws `unsupportedScale` (H/SystemFontMapping.swift:189-194) |
| Runtime and host skew | one source tree, staged together (`factory/tools/stage-product.py`); not versioned independently (Package.swift:11). CONFLICT with X5 (R10, derived from the lead brief; a workspace rule, not an app gate): a staged copy of the tree is a scratch copy, and the capture host's default renderer path is a staged copy under `.factory-work\inputs` (D30) |
| Parity table | none exists for this subsystem (D29). Per A28 (R6) the table is per app; SwiftRight supplies per-feature rows from `proven-controls.json` and the factory pair results (Q15) |

## 7. Logging and telemetry

Every component takes a `log: (String) -> Void` (painter H/ResolvedNodePainter.swift:163, measurer H/BridgeTextMeasurer.swift:344, registry, coordinator) defaulting to `print` (stdout). A host can supply a no-op, so a sink exists; there is no level, no filter and no rate limit, and the default prints.

| Event | Source | When |
|---|---|---|
| `TEXT_MEASURE text=... fontID=... family=... widthPX=... lines=...` | H/BridgeTextMeasurer.swift:466 | first measurement of each distinct request; carries the full raw text |
| `TEXT_RETAINED_RUN`, `TEXT_COLOURED_RUN` | :502, :519 | each retained-run lookup of a plain Text (every paint) and each first coloured shaping; raw text |
| `TEXT_MAX_LINES`, `TEXT_SINGLE_LINE`, `TEXT_ELLIPSIS_ONLY` | :427, :442, :447 | line-limit paths |
| `FONT_ADAPTED kind=... requested=... applied=... reason=...` | H/SystemFontMapping.swift:20 via H/BridgeTextMeasurer.swift:333 | once per distinct adaptation |
| `SYSTEM_FONTS segoeUIVariable=...` | H/BridgeTextMeasurer.swift:350 | measurer init |
| `SYSTEM_IMAGE_PROVIDER_POLICY ...symbols=60` | H/SystemImages.swift:140 | registry init |
| `SYSTEM_IMAGE name=...` | H/SystemImages.swift:316 | first raster of a (symbol, tint, size) |
| `SYSTEM_IMAGE_FRAME name=... xPX=...` | H/ResolvedNodePainter.swift:1011 | every commit, every symbol image |
| `PIXEL_IMAGE id=... registered=... transient=...` | :1154 | every commit, every pixel image |
| `ROTATED_IMAGE ...` | :1108 | every commit, every rotated image |
| `rotationEffect limitation: ...` | :616 | once per node kind per painter |
| `HOST_DIALOG_REQUEST ... title=...`, `HOST_DIALOG_ANSWER`, `HOST_DIALOG_FAILED` | H/PresentationCoordinator.swift:72-87 | alert lifecycle; the dialog title is logged |
| `HOST_*` lines (`HOST_TX`, `HOST_COMMIT`, `HOST_GRAPH_FLUSHED`, `HOST_RENDER_ERROR`...) | the capture host, not the package (CH) | |

Still silent (user-visible effect in brackets):

- Measurement failure and the cache bound: only the `failures` array, which no package code reads (text vanishes, then a throw).
- `systemFontInfo()` failing on a 0.8 renderer: `try?` falls back to assuming Windows 11 (H/BridgeTextMeasurer.swift:348; wrong families on a machine without them).
- Native `maxLines` refused by the renderer: `try? native(r)` falls back to the host prefix search (:200; different truncation point, only the later `TEXT_SINGLE_LINE` hints at it).
- Glyph outline failure returns nil (:415) and character-cell failure returns `[]` (:590): rotated or clipped text falls back to the renderer's rectangular clip; carets and selections lose geometry.
- Unknown symbol intrinsic size returns zero (H/SystemImages.swift:157): the image lays out as nothing before the paint throws.
- Tint parse failure yields a nil tint (H/AccentTint.swift:19): a tinted control draws in the default accent.
- Shadow with a canvas over 8192 px, an empty layer list or no alpha; shadow ignoring Text and controls.
- A rotated image over 8192 px after rotation (:1100).
- `scaleTextLimitationCount` and `brightnessImageLimitationCount` increments (counters only).
- Renderer-path versus bitmap choice for shapes (`rendererPathCount`, no log).
- A host leaving a flag at false.
- Accessibility modifiers the ABI cannot carry before 0.13 (hint etc.): recorded in `accessibilityExtras`, not logged (:253-268).
- Hit-test outcomes of every runtime lookup.
- Release failures: every `release` result is discarded (D12).
- Per-commit paint time, raster time, image bytes registered, live image count. `Graph.profile` (`GraphProfile`, R/Graph.swift:1097-1109, 1212) exists and its sink time includes the painter, and one consumer pattern exists: `probes/sr0-b/workload/Sources/WorkloadWin/Bench.swift:334-345, 526` sets and reads `graph.profile`. No capture host or product host reads it, so the painter's share of the sink time is not reported anywhere; the Bench pattern is reusable for D5 timing and J8.

Privacy: default logs write the full raw text of every Text (`text=` fields) and the dialog title, unescaped, to stdout. A newline inside a string splits one record into several, so a log can be forged (D16).

## 8. Settings and defaults

There is no settings file. Values a host sets:

| Setting | Default | Where |
|---|---|---|
| `HostWindowOptions.title/width/height` | required | H/HostWindow.swift:5-31 |
| `pointerMoves` | false | H/HostWindow.swift:13, 24 |
| `renderScale` | nil (window DPI) | :19, 24 |
| `pointerWheel` | false | :22, 24 |
| `ResolvedNodePainter.usesRendererPaths` | false | H/ResolvedNodePainter.swift:76 |
| `publishesScrollBars` (init) | false | :160 |
| `publishesAccessibilityExtras` | false | :185 |
| `listIsActive` | false | :144 |
| `isLiveResizing` | false; nothing outside tests sets it | :135 |
| `BridgeTextMeasurer.textColor` | `0x272727ff` | H/BridgeTextMeasurer.swift:344 |
| body font | 13 DIP Mac metric table (G40); `BodyFontProfile` legacy | H/BridgeTextMeasurer.swift:5-31 |
| `ImageDecoder.backend` | `.swift` ("until the lead decides", H/ImageDecoder.swift:31) | env `SWIFTRIGHT_IMAGE_DECODER` |
| light/dark | per node `style.colorScheme`; dark table `HostPaint.darkSemantic` | H/HostPaint.swift:89 |

## 9. Measured evidence

No installed product is built on this package (D3). The measurements are capture-host runs and CI. They show the painter on real Windows, not an installed build, and none is a soak.

### 9.1 Pulse hub on the capture host (docs/pulse-hub-windows/host-logs; Windows Sandbox/Dell; 2026-10-15 and 16; renderer 0.7 baseline)

The directory has 156 text files; 64 of them are runs with `HOST_TX` lines, 870 `HOST_TX` lines in all. Maxima by column, each from a different transaction:

| Maximum | Value | Where |
|---|---|---|
| upserts (limit 4096, 81 %) | 3334 | `round6/20261015-221309-interact-89981/host-02.stdout.txt:599` (also host-01.stdout.txt:599) |
| primitives (limit 65536) | 2161 | same line (3334 upserts, 2161 primitives, 82 image primitives) |
| removes | 56 | `round6/20261016-005438-interact-78135/host-01.stdout.txt:669` (2597 upserts, 56 removes, 1561 primitives, 241 image primitives) |
| image primitives | 241 | same line |

- 3334 nodes is identical in every commit of that run (full-tree upsert at each commit). These logs predate the painter changes for ABI 0.8 to 0.14, so the counts describe an older painter, not HEAD. The "81 %" headroom does not make the split path hypothetical: the bridge's own comment says the hub's Monitor and General sections have "4700+ nodes" (B/Bridge.swift:565), so the hub already takes the non-atomic split path of D8.
- Longest identifier 816 bytes against the 256 limit, handled by the hash.
- First `graph.flush()` (layout, measuring, paint and commit together): 64 runs, min 1.47 s, median 5.19 s, max 11.81 s (`HOST_GRAPH_FLUSHED seconds=`).
- Text: up to 249 `TEXT_MEASURE` and 142 `TEXT_COLOURED_RUN` lines in one 10 s run (`round6/20261016-004722-interact-42310/host-01.stdout.txt`). docs/pulse-hub-windows-port.md R9 records up to 910 measurements in a hub section and a bound of 256 that stopped monitor, appearance and general (raised to 8192 in df6f5ac85, 2026-10-15).
- Log volume: `round9-apps/apps-dark-host.stdout.txt` is 113,222 bytes for 13 commits (234 `SYSTEM_IMAGE_FRAME` and 78 `PIXEL_IMAGE` lines), about 8.7 KB per commit.
- `SYSTEM_IMAGE_PROVIDER_POLICY ... symbols=60 ... parity=substitute-provider-unverified` in 64 logs. `FONT_ADAPTED` in 64 logs: width condensed, weight heavy(800), `kern=1`, baseline first; 17 for weight medium(500).
- Qualification: these runs are not pure painter output. P9 has been in the capture host since 37a2eb8e8 (2026-10-15), before every logged run (the file changed again on 2026-10-21, 4847678a6 and 7bebe246e, so CH line numbers are today's). The capture host rewrites every opaque black rect with no border and no radius to alpha 1 inside `submit` (CH:168-170, "PROBE P9 ... cause not isolated") and logs `HOST_TX_RECTS faintAlpha=N opaqueBlack=N` (CH:175-176). Decision G1 (docs/sr1-decisions.md:245) says R12 does not reproduce on the unpatched path, yet the probe filter is still in the file the logs come from. Every hub pixel and count above is post-rewrite (D20).

### 9.2 CI

- swift-host-tests run 39799078680 (headSha `1d6bb3a76`, 2026-10-22): swift-mac, swift-windows and python-tests success. 438 `func test` in `packages/SwiftRightHost/Tests`. `git diff 1d6bb3a76 HEAD -- packages/SwiftRightHost` is empty and so is `git diff fd0912368 1d6bb3a76 -- packages/SwiftRightHost`, so the package at HEAD is the tree that run tested.
- Mac versus Windows pair runs (factory-pairs; `factory/pipeline/consolidation/results.jsonl` holds n=3 in 988 rows, n=20 in 474, n=1 in 7, n=5 in 3): truncation-mode-v1 run 39748845897 success (head, middle, tail within 1 px, 051637069); its results.jsonl rows are n=3 at stage 7e952c059 (passing) after three failing n=3 rows (d9baa3a9e, dfcf5f362, fd0912368), and its latest row (c9662fac3) is n=1; button-pressed-v1 run 39700355764 success, 21 pairs; it has no results.jsonl row, and its N=3 comes only from the reason text of pair.json:128; edge tolerance "measured max doubled" (button-pressed-v1/pair.json:128); shadow-v1 (results.jsonl: n=3, exit 1, stage 023a08777) run 39742566365 conclusion failure (job `compare`), 3 identical runs, tolerance fitted afterwards from that same pair ("measured plus margin", shadow-v1/pair.json): out-of-band max 1 level, 12 pixels differ by up to 101 on one column of the circle's edge. No later passing shadow run is in the run list, and N is 3 for shadow-v1, not 20. The pair cases run at capture scale 2.5 (H17); the unit tests run at scale 1.

### 9.3 Not measured anywhere

Per-commit host time on the Dell, raster and registration cost of any control, shadow cost at 2.5x on a large frame, memory growth of the measurer over time, `swr_stats.live_nodes` against the painter's expected count, installed-build behaviour of the painter, any soak. The R10 soak ("Swift side clean, app-only 0.09 MB/min", decisions.md 2026-10-19) ran SliceApp, which paints itself and imports only the runtime and the bridge (examples/SliceApp/Sources/SliceApp/Windows/BridgeBackend.swift:1-60), so it says nothing about this package.

## 10. Defects found, gaps, proof journeys

### 10.1 Defects

| # | Defect | Evidence | Effect |
|---|---|---|---|
| D1 | Text measurements are retained without eviction until the window closes and refused after 8192. Coloured variants (alpha baked into the run) have their own 8192 bound. After the bound every new text measures to zero size, nothing is logged, and the later paint throws `measuredRunGeometryMismatch`. The bound has no test; only the error description is tested. | H/BridgeTextMeasurer.swift:339-341, 459, 476, 512, 597-603 (releaseAll is the only removal); Tests/TextTests.swift:84; only probes read `failures` (CH:154); R9 shows the bound was already hit at 256 | A long-lived app with live text (clock, counters) stops painting after about 8192 distinct requests; a fading text adds up to 255 coloured runs per base colour (inferred). Upper bound, by arithmetic: the retained key includes the text (H/BridgeTextMeasurer.swift:489), so a clock with seconds adds at least one request per second and reaches 8192 in at most 8192 s (about 2 h 17 min), sooner with extra width proposals; J1 (8 h) is therefore expected to FAIL on today's code at about 2.3 h. Worst defect: a guaranteed stop for any app with live text (CONFLICT with A20, R2: framed as "the notch use case" only; see D31) |
| D2 | One node the painter cannot draw aborts the whole frame. No per-node fallback, placeholder or skip. Refusal families are listed in section 5 (unpainted kinds, symbols outside 60 or not measured, Toggle and Slider opacity or style, bordered/prominent Button at opacity != 1, List styles and `listRowBackground`, gradient and pixel-image limits, run-geometry mismatch). The failed commit leaves the previous frame on screen while the runtime state moves on. | H/ResolvedNodePainter.swift:486-487, 520, 953; H/ButtonPainter.swift:62-63; H/TogglePainter.swift:20-24; H/SliderArtwork.swift:185; H/ListPainter.swift:98 | A fade over a Toggle, Slider or bordered Button, or one new icon name, freezes the UI. Input still routes to the old hit targets (inferred). Plain and borderless Buttons do not throw on fade |
| D3 | No product host exists. Every consumer is a factory capture-host template (25 `CaptureHost.template.swift` files, 11 for Windows) that quits on any error and on a 10 s lease. `HostWindowOptions` has no consumer outside its tests. `HostTextInput`, `HostButtonPointer`, `HostScrollBarPointer`, `PresentationCoordinator` are wired only in per-block templates. `isLiveResizing` is never set. No host applies a DPI change (`HostDPIDriftUnsupported`). | `find factory -name CaptureHost.template.swift`; CH:150, 154, 200, 212 | The first real app composes the pieces itself with no recorded policy for paint errors, resize, DPI, focus or lifecycle; `isLiveResizing` is dead, so every window drag re-resamples every image |
| D4 | Hit testing is nine unreconciled lookups (3.4). The renderer's bounds ignore clips; every runtime lookup ignores clips and `.scaleEffect`; tie-breaks differ (topmost, smallest area, deepest, last). A control scrolled out of a `ScrollView` or `List` viewport keeps its hit area (inferred; no test). `contentShape` does nothing. | H/ResolvedNodePainter.swift:433-440; RS/tree.rs:122-137; R/ButtonStates.swift:33; R/Gestures.swift:74-130; R/Gestures2.swift:199; R/DragDrop.swift:72; R/StyledText.swift:550; R/HitShapeAndHelp.swift:3-8; AllowsHitTestingPainterTests.swift is the only hit-flag test of this kind | Clicks on content outside a scroll viewport can fire clipped controls; a scaled control is hit in different places by the highlight, the action and the event |
| D5 | Re-raster and re-register cost is per commit and unmeasured. Shapes, gradients, shadows, clip-masked and rotated content are re-rastered every commit. Control artwork rasters are cached but the bytes are copied into the renderer again every commit. Symbols and pixel images reuse handles. The renderer holds old and new handles at once, so a screen with more than 2048 per-commit images passes the 4096-image limit. Shadow cost is about `W*H*(2*ceil(3*sigma)+1)*2` Swift float operations with no radius cap; a canvas over 8192 px silently drops the shadow and one over 64 MiB throws `SWR_E_TOO_LARGE`. | H/ResolvedNodePainter.swift:845-848, 856-859, 875-880, 905-907, 928-930, 1136-1152; H/ShadowRaster.swift:38-71; RS/abi.rs:161-163; B/Bridge.swift:517-529 | Animated or repeatedly committed screens pay raster and upload per node per frame; no timing exists (9.3). The 2 ms trigger recorded for ABI 0.12 was never measured for the other bitmap routes |
| D6 | Per-commit logging is unconditional and goes to stdout. `SYSTEM_IMAGE_FRAME`, `PIXEL_IMAGE` and `ROTATED_IMAGE` print for every image on every commit. | H/ResolvedNodePainter.swift:1011, 1154, 1108; 113,222 bytes for 13 commits in round9 logs | About 0.5 MB/s at 60 commits a second (arithmetic on the measured 8.7 KB per commit, not measured at 60 Hz); no level or filter, only a supplied sink |
| D7 | The painter sends every descendant id as a remove, not top-most ids only. | H/ResolvedNodePainter.swift:487; the renderer removes descendants itself (RS/tree.rs:563-571) | Removes count against the 4096 limit and cost chunks when a large subtree leaves. Wasteful, not wrong |
| D8 | (Raised priority: the hub already takes this path, 9.1.) A split commit is not atomic in the renderer tree. After a failed later chunk the earlier upsert chunks stay in the renderer while the host keeps the old `live` set, so nodes in those chunks that the next tree drops are never in `previousLive - current` and are never removed: orphan nodes keep painting and keep their hit targets. The removes-only first chunk (B/Bridge.swift:583-587) is also applied before the failure. The doc comment "All-or-nothing" (:562) is false and should be corrected. Chunks go as separate `swr_commit` calls, each consuming a version number; if a later chunk fails, the renderer keeps earlier chunks while the painter releases the new images and the host keeps the old `live` set. A single node with more than 65536 primitives cannot be split at all. The only test covers the pure split. | B/Bridge.swift:562-594, 658; H/ResolvedNodePainter.swift:342, 488; Tests TransactionSplitTests.swift | Orphan, still hit-testable renderer nodes after a failed large commit (inferred from the code; the first chunk is certain, the orphan behaviour needs the J5 fault test) |
| D9 | An Image (SF symbol or transparent PNG) casts a filled rectangle of its whole snapped frame, so `.shadow` on an icon draws a box where the Mac follows the glyph alpha (H/ShadowRaster.swift:28-31); shadow uses each leaf's own opacity and unions overlapping translucent leaves by max, not by compositing (:13, 26, 31; inferred). Shadow is thinly proved: one pair case at N=3, tolerance fitted from the same data, workflow failed and was never re-run green; unit tests only at scale 1. It ignores `.scaleEffect`, rotation and clip above its leaves (inferred: leaves use `n.pixelFrame` placed only by the commit shift, H/ShadowRaster.swift:18-21), and a Text, Button, Toggle or TextField casts nothing. The comment claims Text is "counted"; no counter exists. | H/ShadowRaster.swift:7, 14-21; shadow-v1/pair.json; gh run 39742566365; ShadowPainterTests.swift | A shadow behind text or under a scaled view differs from the Mac and is not reported |
| D10 | `HostPaintError.unsupportedTextPaintStyle` is never thrown and its message ("Text with opacity is not painted yet") is false. `unsupportedButtonPaintStyle`'s message ("... or an empty frame ...") is also false: an empty frame returns no image (H/ButtonPainter.swift:78). | H/HostPaint.swift:14, 23, 37, 49 | Misleading errors |
| D11 | Retained-run lookup scans the whole retained dictionary with string compares, twice per Text per commit (`run` and `runOverflows`). | H/BridgeTextMeasurer.swift:489, 502, 553-556 | Cost grows with distinct strings (up to 8192 times the text node count). Unmeasured (inferred) |
| D12 | Every release result is discarded. `Bridge.release` returns false for a stale handle; the painter, measurer and registry ignore it. | B/Bridge.swift:508-533; H/ResolvedNodePainter.swift:194; H/BridgeTextMeasurer.swift:597-602; H/SystemImages.swift | Leaks toward 4096 images or 65536 runs are invisible until `SWR_E_TOO_LARGE` |
| D13 | The symbol table is 60 symbols on a substitute provider, parity "unverified". Handles are keyed by tint and size and never evicted; the artwork rasters of Button, Checkbox, Switch, ListHighlight and TextField bezel also never evict, and the Slider cache is cleared whole at > 64. | `symbols=60 ... substitute-provider-unverified` in 64 logs; H/SystemImages.swift:129, 254; artwork cache lines in 3.1 | Most SF Symbols raise D2. Animated tints or sizes grow the caches and the image slab without bound (inferred) |
| D14 | A rotated image over 8192 px after rotation returns nil and the painter emits no primitive with no counter or log. | H/RotatedRaster.swift:23; H/ResolvedNodePainter.swift:1100-1102 | The image disappears silently |
| D15 | `failures` and `runColors` survive `releaseAll`; the capture host quits permanently on `failures.first`; a stale `runColors` entry can recolour a reused run handle (inferred). `HostTextInput.trace` grows by one string per input event with no bound. | H/BridgeTextMeasurer.swift:332, 409, 414, 597-603; H/HostTextInput.swift:23, 61-141; CH:154 | Small leaks and sticky failures in a long-lived process |
| D16 | Default logs write the full raw Text content and the dialog title, unescaped, to stdout, so sensitive text lands in logs and a newline in a string forges log lines. | H/BridgeTextMeasurer.swift:466, 502, 519; H/PresentationCoordinator.swift:72 | Privacy and log-integrity exposure |
| D17 | Image-key tag ranges overlap for large indexes: `0x200 + index*2 + k` reaches 0x300 at index 128, `0x300 + index` reaches 0x400 at index 256 and 0x500 at 512, and the TextField ring uses 0x500. A collision releases another primitive's handle. The raw band key alias reported by review is not reachable: bands are at most 32 (64,000,000 / 2,000,000), far below 0x200. | H/ResolvedNodePainter.swift:602, 835, 1030, 1046; H/TextFieldPainter.swift:134; H/ShapePainter.swift:345-349 | Low probability (needs >=128 primitives under a clip mask or >=256 text primitives under a rotation); an unreleased or wrongly released handle (inferred) |
| D18 | `PresentationCoordinator.sync` stores `active[id]` before `try present`. If `present` throws, the request stays active and the node is never presented again. | H/PresentationCoordinator.swift:69-77 | An alert silently never appears after one failed present |
| D19 | Disabled dialog buttons are sent as enabled (`disabled: false`), and the coordinator ignores a false result from `performPresentationAction`, which refuses a disabled action without dismissing. | H/PresentationCoordinator.swift:70, 86; R/Presentation.swift:387 | A click on a disabled button closes the native dialog with no effect and no reopen (inferred) |
| D20 | The hub evidence passes through the capture host's P9 rewrite of opaque black rects to alpha 1 while G1 says the underlying R12 does not reproduce. P9 was present from 37a2eb8e8, before every logged run, and is still in the file. | CH:168-170; docs/sr1-decisions.md:245; docs/pulse-hub-windows-port.md R12 | Hub counts and pictures are not raw painter output; a real regression of R12 would be masked |
| D21 | Docs lag the code: `render/README-abi-v0.md` says revision 0.6 and "NOT FROZEN"; 0.7 to 0.14 have notes only in the header and a 0.8 section in the render README. No document lists the painter's flags with the revision each needs (this contract is the first). | render/README-abi-v0.md:1-3; swiftright.h revision sections | A host author cannot tell which flags to set |
| D22 | Deep resolved trees fail in the renderer: a parent chain over 256 hops returns `SWR_E_BAD_ARG` and the painter's `walk` is recursive with no depth guard. Every modifier is a node. Review also noted the test-only twin at RS/tree.rs:817 is not production. | RS/tree.rs:677; H/ResolvedNodePainter.swift:343, 452 | A deeply nested screen refuses to commit with an error that does not name the node. Real depth unmeasured |
| D23 | The image decoder default is the Swift PNG/ICO decoder while G43 says SwiftRight owns decoding with WIC and ImageIO. The default is a recorded decision pending the lead: G30 keeps `.swift` "until the lead decides after review" (docs/sr1-decisions.md:223). `ImageDecoder.backend` is a `public static var`, so a host can also set it in code (H/ImageDecoder.swift:32). | H/ImageDecoder.swift:28-35; docs/sr1-decisions.md:138, 223 | Colour management, EXIF and format coverage depend on the env var or on a host setting it; no host does |
| D24 | Editable TextFields publish no AX text runs and no selection. The semantic node is built with `runs: []` and `selection: nil`, while the bridge states every editable node needs at least one run for UIA TextPattern. Only SliceApp's own backend builds runs. | H/TextFieldPainter.swift:195-197; B/Types.swift:188, 208-214; B/Marshal.swift:259-264 | A painter-built TextField has no UIA TextPattern or text selection (inferred from the bridge's own note; not observed) |
| D25 | Vertical-axis TextFields write no `fieldLayouts` entry; the single-line (:166) and empty (:190) branches do, the wrapped branch (:148) does not. IME `caretBounds` returns nil for them. The file documents click-to-caret as "not delivered". | H/TextFieldPainter.swift:148, 166, 190, 203; H/HostTextInput.swift:81-85 | No candidate-window anchoring or caret placement in a wrapped field |
| D26 | The painter has two public entry paths, `commit` and the manual `beginCommit`/`emit`/`endCommit`, with different behaviour (focus, shadow placement, scroller layouts). The documented one is the manual path. | H/ResolvedNodePainter.swift:26-33, 141, 187-205, 340, 489 | A host following the class comment gets no focus ring, scroll bars or placed shadows (inferred) |
| D27 | Ownership note under G43 (no longer an A22 conflict: Adrian's 2026-10-29 statement makes SwiftRight platform infrastructure, so A22's app-exception mechanism does not bind it). G43 ("SwiftRight owns image decoding ... creating one needs Adrian's approval of a RightKit change") was a 2026-10-15 lead default made under the since-superseded 2-consumer rule; whether the decoder, text shaping and raster move to a shared owner is G43's own open question, and apps built on SwiftRight remain subject to A22 for their own code. | docs/sr1-decisions.md:138; /Volumes/D/claude/decisions.md:1982-1985; H/ImageDecoder.swift:28-35; Package.swift:18-19 | Foundation code held outside its owner without the required exception; image decoding behaviour depends on an undecided default (D23) |
| D28 | CONFLICT with A27 (R5): dev-control and diagnostic switches are shipped as environment variables read in release builds, not stripped. In the package: `SWIFTRIGHT_IMAGE_DECODER`, `SWIFTRIGHT_WIC_INTENT` (documented as a "Diagnostic override for the I1 measurement", H/ImageCodecWIC.swift:241-243). In the renderer: `SWR_FRAME_LOG`, `SWR_MEM_DEEP`, `SWR_AX_OFF`, `SWR_PAINT_PHASE_MS`, `SWR_MODAL_LEGACY_SPAWN`, `SWIFTRIGHT_IME_UILESS_PICK`, `_FOLLOW_MODE`, `SWIFTRIGHT_RENDER_DLL`. The painter's default `print` logs are also always on (D6). | section 4.3; H/ImageDecoder.swift:33; H/ImageCodecWIC.swift:244; RS/view.rs:223, 501; RS/trace.rs:226, 234; RS/tsf.rs:862, 1403 | The release build carries dev control that A27 says must not exist behind a flag; this still applies to SwiftRight because the code ships inside apps. Whether the decoder selector and the IME gates are product options is Q10 |
| D29 | Gap against A28 (R6), re-scoped: the parity table belongs to each app, and SwiftRight's part is to supply per-feature rows (`proven-controls.json`, factory pair results). No such rows exist for this subsystem; section 6 has no per-feature Mac and Windows values, and a row with no number on one platform is a gap, not n/a. Issue #85 is "Not started". | digest row A28 (issue #85, 2026-10-22); section 6 | Adrian cannot see "exactly where and why my apps differ"; the host's adapted behaviours (Segoe UI, 60 substitute symbols, rotation limits, shadow ignoring scale) are spread over the contract |
| D30 | CONFLICT with X5 (R10, derived): the contract treats a staged copy of the product tree as the normal path (`factory/tools/stage-product.py`, 25 capture-host templates stamping per-case packages) and the capture host's default renderer is `D:\Claude\swiftright\.factory-work\inputs\renderer\swiftright_render.dll` (CH:40). Copies of source, stages and builds are scratch copies under X5. | CH:40; factory/pipeline/pilot-delivery-five-v1/shared-windows-host/README.md; Package.swift:11 | The section 9 evidence comes from staged copies, and the rule forbids new ones; migration to gate-snapshot builds is undecided (Q4) |
| D31 | CONFLICT with A20 (R2; scope is portability, so it applies to SwiftRight): the contract frames the unfixed gaps by the first consumer. "Pulse notch (pulse#453) is the first intended consumer" (10.2) and D1's effect named the notch. A20 sets scope as running any SwiftUI app on Windows, closing gaps in the runtime for all consumers. D1, D2, D4, D5 and D13 are portability gaps for every app. | section 10.2; digest row A20 (issue #88) | Priorities could be set by notch needs instead of portability |

| D32 | Latent trap: symbol rasterisation requires the table's parity string to stay `substitute-provider-unverified` (H/SystemImages.swift:254). If anyone verifies parity and updates the table policy, every `Image(systemName:)` throws `invalidDescriptor` and D2 takes down the whole UI. | H/SystemImages.swift:254 | A table update intended as an improvement aborts every frame with a symbol |

### 10.2 Gaps not fixed (owner decision needed or not yet filed)

- No product host owns policy for paint error, measurement failure, resize, DPI move, renderer flag negotiation, lifecycle. Pulse notch (pulse#453) is the first intended consumer; its design is a Pulse document and does not name the host painter.
- No frame budget or per-commit time. The SR4 gate (110 % of the Tauri baseline on startup, memory, wake-ups, bytes) cannot be answered for the painter without D5 numbers.
- No incremental commit: the whole tree is upserted every time.
- No ownership check recorded for the capabilities in this package; platform infrastructure per 14.0, with G43 still open (D27).
- Windows 10 and the image-decoder owner are open (G42, G43, D23).

### 10.3 Proof journeys

Two groups. The first can be proven now in swift-host-tests CI with the existing fakes (`FakeImages`, `FakeRuns`, `BridgeWindow.makeForTesting`, B/Bridge.swift:558) and a small fault seam; they should be filed as issues. The second needs a real Windows build. Each needs the named seam and a pre-registered threshold.

**Unit-provable now**

| # | Journey | Seam needed | Oracle and threshold |
|---|---|---|---|
| U1 | Fill the measurer to its bound with distinct strings and paint the next one | public count accessor for `retained` and `coloured` (private today, H/BridgeTextMeasurer.swift:339-340) | expected result today: FAIL at 8192 (zero size, then `measuredRunGeometryMismatch`); passes only with eviction (D1) |
| U2 | Inject a refused later chunk after a 5000-node transaction | a fault seam in `BridgeWindow.send` for chunk N and a fake renderer tree | the fake renderer's node set equals the host's `live` set after the failure; today expected FAIL (D8) |
| U3 | Emit more than 128 primitives under a clip mask and more than 256 text primitives under a rotation | fake `ImageRegistering` that records handle reuse | no handle is released twice or leaked (D17) |
| U4 | `PresentationCoordinator.sync` with a throwing `present`, then a second sync | a throwing closure | the dialog is presented again (D18); today expected FAIL |
| U5 | Dialog answer for a disabled action | fake graph with a disabled action | the dialog does not close with no effect, or is not offered as enabled (D19) |
| U6 | Painter-built wrapped TextField, then `HostTextInput.caretBounds` | none | a layout exists for wrapped fields (D25); expected FAIL |
| U7 | Fade a view containing each control kind | none | per-control result recorded: Toggle, Slider and bordered/prominent Button throw today; plain and borderless must not (D2) |
| U8 | Shadow on `Image(systemName:)` | fake images, read the shadow bitmap | shadow alpha follows the glyph, not a rectangle (D9); expected FAIL |

**Installed build**

| # | Journey | Seam needed | Oracle and threshold |
|---|---|---|---|
| J1 | 8 h run of an app with a once-a-second text and a fading view | process private bytes sampled each minute; commit count recorded | bounded by a stated cap; zero `measurementCacheBound`. Expected result on today's code: FAIL at about 2.3 h (D1 arithmetic) |
| J3 | Scroll a List so a Button leaves the viewport; press where it was drawn; repeat under `.scaleEffect`; test tap, hover, drag, drop and link | none | the clipped control does not fire; each lookup agrees with the renderer's `node` on the same point (D4) |
| J4 | Shadow with radius 20 on a 4K-scale frame at 2.5x, and one over 8192 px | pixel readback; commit timer | shadow pixels present (a silent drop fails) and commit time within a budget the owner sets (D5, D9) |
| J6 | Move the window across displays of different DPI; resize with images shown | the host rebuilds Graph, measurer and painter, because all three scales are immutable (R/Graph.swift:1192; H/BridgeTextMeasurer.swift:327; H/ResolvedNodePainter.swift:39) | no stale scale in text, hit or raster; `isLiveResizing` used or removed (D3) |
| J7 | A symbol outside the table, a TextEditor, a Menu, a `listRowBackground` view | none | the documented fallback happens and is visible (D2, D13) |
| J8 | 10 min at a measured commit rate (report the achieved count) | log byte counter; the `graph.profile` pattern of Bench.swift:334-345 | log bytes per second under a stated limit; painter share of sink time reported (D5, D6) |
| J9 | Type in a TextField through `HostTextInput` with the Japanese IME, TSF off and on (`SWIFTRIGHT_IME_TSF`, `_UILESS`, `_FOLLOW_MODE`, `_SYSTEM_CARET` each stated) | a UIA TextPattern read | composition, caret and candidate anchor follow `fieldLayouts`; a painter-built field exposes runs and selection (D24, D25) |
| J10 | Shadow, scaled-shadow, clipped-shadow and `Image(systemName:)`-shadow cases at N=20 on factory-pairs at the existing capture scale 2.5 (shadow-v1 already runs at 2.5), then one installed-build capture | tolerance chosen before the run, not fitted on it | gate passes; the installed capture matches the pair (D9) |

## 11. Summary

Contract: `/Volumes/D/claude/swiftright/docs/contracts/host-painter.md`. The package, the runtime hand-off and the bridge are coherent on the paper path (full-tree commit, chunked transactions, image ownership), but 32 defects are recorded and no installed build exists to measure them.

## 12. Review answers (Muse Wonder Full, revision 1)

All 20 findings and all 10 missed defects were re-checked against current source.

| Review item | Verdict | Answer |
|---|---|---|
| F1 font scales | accepted | 4.2, 6 now say 1, 1.25, 1.5, 2.5 (H/SystemFontMapping.swift:189-194) |
| F2 re-raster and caches | accepted | 4.1 splits the routes; 3.1 lists all artwork caches; D5, D13 corrected |
| F3 composite hub maxima | accepted | 9.1 lists each maximum with its own line; 64 runs vs 156 files defined |
| F4 P9 rewrite | accepted | 9.1 qualified; D20 added |
| F5 Button | accepted | empty frame removed from throw list; D2 and J2 limited to bordered/prominent; D10 covers the false message |
| F6 hit testing | accepted | 3.4 expanded to nine lookups with ties, offset, clip, scale; J3 widened |
| F7 shadow | accepted | citations fixed; throw row added (section 5) |
| F8 depth | accepted | only RS/tree.rs:677 is production; :817 is test-only; `E_NOT_FOUND` added |
| F9 split commit | accepted | single-node limit, version consumption and presentation-versus-tree distinction added (4.2, section 5, D8) |
| F10 "nothing throws" | accepted | section 6 rewritten |
| F11 0.14 not negotiated | accepted | section 6 |
| F12 env gates | accepted | section 4.3; WIC intent read per transform |
| F13 throw families | accepted | section 5 rebuilt from every `throw` reachable from `commit`/`emit` (grep of H/ResolvedNodePainter.swift, ShapePainter, ListPainter, TextFieldPainter, TogglePainter, SliderArtwork, HostPaint) |
| F14 silent paths | accepted | section 7 |
| F15 logging and privacy | accepted | section 7, D6, D16 |
| F16 manual API and access | accepted | 2.2, 3.1, 4.1, D26 |
| F17 painter outputs | accepted | 2.2, 2.3 |
| F18 CI selectivity | accepted | 9.2 gives N and tolerance provenance; "HEAD passed" is now backed by empty package diffs between the tested sha and HEAD |
| F19 journeys | accepted | 10.3 rewritten with seams, oracles and pre-registered thresholds; J10 notes the pair already runs at 2.5 |
| F20 citation rot | accepted | every file:line was regenerated with grep this revision |
| Missed 1 to 9 | accepted | D24, D25, D18, D19, D12, D15, D13, D14, 4.1 re-entrancy |
| Missed 10 key aliasing | partly disputed | the 0x500 tag and tag-range overlap are real (D17); the raw band-key alias is unreachable because bands are capped at 32 by the 64,000,000 / 2,000,000 limits (H/ShapePainter.swift:345-349) |


## 13. Rules from Adrian's decisions

Source: `/Volumes/D/scratch/swiftright-decisions-digest.md`, 2026-10-29, host-painter table. Quotes are exactly as that digest records them; a rule marked "derived from" has no recorded words of his. Decisions by Astra, the lead or Sage are not listed here as his.

| Rule | Decision | Rule text | Source (date) | Adrian's words |
|---|---|---|---|---|
| R1 | A1 | SR0 and SR1 belong to the SwiftRight session under a standing grant; every decision made under it is reversible by Adrian. G40, G42 and the other defaults were made under it (Q13). | docs/sr1-decisions.md:5 (2026-10-13) | "you have permission to do whatever it takes to move the project forward" |
| R2 | A20 | The scope is running any SwiftUI app on Windows. A gap in the host painter or runtime is closed for all consumers, not only the notch; every viable option is presented with a recommendation. | memory scope-is-portability-present-options.md (2026-10-22), primary; issue #88 is CLOSED and is cited only as context | "Why would we only care about the forty-seven combines in the notch when we're trying to make SwiftKit portable?" |
| R3 | A31 | Decision text written by the lead and approved by Adrian (decisions.md:1987-1991): Tauri stays a thin replaceable host. After the SwiftRight pilot (Pulse hub, SR4 gate at most 110 % of the React/Tauri baseline) Adrian decides what is next. | /Volumes/D/claude/decisions.md:1987-1991 (2026-10-24) | Adrian's words at decisions.md:1991: "I'll see after Swift write is done what we have and what we need to do." |
| R4 | A22 | (Binds apps built on SwiftRight, not SwiftRight itself, per Adrian 2026-10-29.) Placement by class, never by consumer count: foundation = a mandatory-set row; add-on = any other catalogued capability, owned by the shared platform from its first consumer; app-specific = product domain logic only; non-product code in an app needs an expiring exception. | /Volumes/D/claude/decisions.md:1982-1985 (2026-10-24) | "can you lock this as my decision and then get it done too?" |
| R5 | A27 | QA, test, mock and dev-control code is stripped from release builds entirely, never behind a flag. | /Volumes/D/claude/AGENTS.md "RightKit first" last bullet (no dated verbatim words) | none (derived from AGENTS.md) |
| R6 | A28 | A full Mac versus Windows parity table per app: a row per stage, feature and behaviour with Mac value, Windows value, differs, why, owner, issue. A row with no number on one platform is a gap, not n/a. | issue #85 body (2026-10-22, status "Not started") | "I want full parity table between Mac and Windows. I want to know exactly where and why my apps differ on both platforms." |
| R7 | A16 | Qualified targets are Windows x64 and macOS arm64 only; Windows arm64 and Intel Mac are unsupported, not deferred. Section 6 agrees (Windows 11 qualified, no Linux). | docs/architecture.md:238; docs/sr0-status.md:30 (2026-10-09, "approved by Adrian") | none (derived from those two lines) |
| R8 | X1 | Every app exposes a headless CLI contract; no N/A. Applies to apps built on SwiftRight, not to SwiftRight itself (Adrian, 2026-10-29, settled). Derived for this contract: the painter's protocols (`ImageRegistering`, `TextRunSource`) already let it run without a window, but every host composes it with a renderer DLL, so an app's engine CLI must not need the renderer. | /Volumes/D/claude/decisions.md:2338-2340 (2026-10-29); SHAPE.md sections 0, 4-7 | "Cli for every app, yes." |
| R9 | X2 | One signing identity per product for every build (E19); an unsigned or ad-hoc build is refused. A gate-contract rule for apps; it does not bind SwiftRight's own capture-host binaries unless Adrian says so (Q2). | GATE-CONTRACT.md:34, :206 (2026-10-29) | "every build has to have the same signing identity" |
| R10 | X3, X5 | X3: apps are separate products per OS and release independently; infrastructure products do not (SwiftRight is infrastructure, settled 2026-10-29). X5: no scratch copies; delete existing ones. | derived from the lead brief of 2026-10-29 (X5 also from A26 and A36) | none (derived) |
| R11 | X4 | Publication runs through CI by default; local publication only on Adrian's own words for the named build. A gate-contract rule for apps; nothing in this contract publishes. | GATE-CONTRACT.md:39 (paraphrase) | none (derived) |

## 14. Decisions needing Adrian

Only the open questions of the digest that touch this contract. Format: what it is / why my recommendation / evidence for and against.

**14.0 Settled by Adrian, 2026-10-29 (Q1, Q3, Q9).** His words: "SwiftRight isn't an app and should never have been work through a contract there; though a contract there might be helpful". Recorded as: Q1 (M22 headless CLI) applies to apps built on SwiftRight, not to SwiftRight; Q3 (per-OS release) SwiftRight is infrastructure and releases as one; Q9 (RightKit placement, A22) does not bind SwiftRight's own code, while apps built on it stay bound. Stripping dev-only switches from release builds (A27) still applies, because that code ships inside apps (D28). Not settled by this: G43's decoder-owner question and whether this document has any standing beyond reference.

**14.2 Q2: does E19 cover unsigned CI candidates and harness binaries?** (narrowed by 14.0: a gate rule for apps)
- What it is: whether the capture host and the staged renderer DLL behind the section 9 evidence must be signed under one identity.
- Why my recommendation: E19 covers every build that is installed or granted a permission; capture-host binaries that hold no grant stay exempt.
- Evidence for and against: for, GATE-CONTRACT.md:206 refuses unsigned builds outright; against, CI-runner and capture builds hold no grants and signing every intermediate needs Azure OIDC.

**14.3 Q10: are shipped diagnostic and feature env gates acceptable in release builds?**
- What it is: D28, the decoder selector, the WIC intent override and the renderer gates in 4.3.
- Why my recommendation: keep user-facing options as documented settings and move diagnostics behind the qa feature, per A27.
- Evidence for and against: for, A27 says never behind a flag; against, the IME gates are the only way to enable TSF in an installed build today, and the decoder selector may be a product option rather than dev control.

**14.4 Q13: which standing-grant defaults need Adrian's review?**
- What it is: G40 (13 DIP body), G42 (Windows 10 unqualified) and G43 (image owner), all cited in section 1.
- Why my recommendation: confirm G40 and G42 in one line; G43 stays its own open question (Q9 is settled, 14.0).
- Evidence for and against: for, each is marked overridable and an override reopens blocks; against, they are reversible and measured, and Windows 10 is past end of support.

**14.5 Q14: Pulse sequencing for the notch carve-out and Observation rewrite (#56, pulse#453).**
- What it is: the order in which the notch becomes the first consumer of this package.
- Why my recommendation: Adrian sets the order; the painter needs no code until a product host exists (D3).
- Evidence for and against: for, the #56 comment of 2026-10-22 says it waits on his sequencing; against, nothing, but D1 and D3 must be settled before a long-lived notch can run.

**14.6 Q15: is the #85 parity table still wanted per app, and what rows does SwiftRight supply?** (re-scoped by 14.0)
- What it is: D29, the missing per-feature Mac and Windows rows for the host painter, which an app's parity table would consume.
- Why my recommendation: yes, rows generated from `proven-controls.json` and factory pair results, linked from section 6; the per-app table is the app's.
- Evidence for and against: for, R6 is his explicit ask and #85 is "Not started"; against, the factory pairs already measure per case and a hand-kept table can drift.

**14.7 Q4: what is a scratch copy, and how are they deleted?**
- What it is: whether staged product trees and the capture host's staged renderer DLL (D30) are scratch copies under X5.
- Why my recommendation: a scratch copy is any copy of source, stage tree or build output outside the primary checkout and the gate snapshot; one Adrian-approved sweep deletes them and the gate snapshot replaces them.
- Evidence for and against: for, A26 and A36 forbid extra stage trees and X5 says delete; against, A17c forbids deleting over SSH, A26 forbids automatic deletes, and the harness still needs its `.work` trees until the gate snapshot supplies them.


## 15. Review answers (independent Oracle review, revision 2: PASS-WITH-FIXES)

| Item | Verdict | Answer |
|---|---|---|
| 1 attribution (notch and UI-stack rows) | accepted | Column renamed; both rows say decision text approved by Adrian, no verbatim words; only decisions.md:1991 is his quote (section 1, R3) |
| 2 false n claim | accepted | 9.2 rewritten with the results.jsonl counts and per-case rows; button-pressed-v1 has no row |
| 3 section 5 not exhaustive | accepted | rows added for `invalidRGBAFill`, the `SystemImageError` family and `swr_image_register` refusals; `AXTextRunError` is not reachable from the painter |
| 4 "All-or-nothing" comment | accepted | cited at B/Bridge.swift:562 as false; :567 for "presented together"; part of D8 |
| 5 split path is real | accepted | 9.1 and D8 (priority raised; orphan nodes stated) |
| 6 citations | accepted | :5, R/Graph.swift:1192, B/Bridge.swift:658, HostWindow :13/:19/:22, SystemImages :255 |
| 7 D23 and G43 clause | accepted | D23 cites G30 and the public `backend` var; the G43 clause restored |
| 8 `Graph.profile` | accepted | Bench.swift:334-345, 526 named in section 7 |
| 9 D1 bound | accepted | 8192 s upper bound; J1 expected FAIL at about 2.3 h |
| 10 journeys | accepted | split into U1-U8 (unit-provable now) and the installed group |
| 11 Adrian's statement | accepted | advisory header, section 1 row, 14.0 settled block (Q1, Q3, Q9), R8-R11 narrowed, D27 downgraded to a note, D29 re-scoped; D28 kept (code ships in apps) |
| 12 D20 wording | accepted | P9 present since 37a2eb8e8; logs predate ABI 0.8-0.14 painter changes |
| M1, M2 shadow of Image, opacity union | accepted | in D9; U8 and J10 |
| M3 parity-string trap | accepted | D32 |
| M4 orphan nodes | accepted | D8 |
| M5 `SWR_E_STALE_VERSION` | accepted | section 5 row corrected |
| M6 #88 closed | accepted | R2 cites the memory note as primary |
| Disputed | none | each finding was re-checked against source before editing |
