#!/usr/bin/env python3
"""Paired Mac/Windows capture + exact-RGB compare.  python3 pair.py <case-dir> --runs N --stage <name> [--renderer <dll>] [--sandbox]
<case-dir>/package (Windows SwiftPM host, product FactoryProbe) and <case-dir>/mac-source (Mac host sources).
--stage names the ONE product tree every case builds against (factory/tools/stage-product.py: runtime + bridge + SwiftRightHost from a single
commit); the package's @@PRODUCT_STAGE@@ token is replaced with it at zip time. --renderer is the DLL the host loads (default: the 0.7 baseline),
passed to the host per run through SWIFTRIGHT_RENDER_DLL, so the pinned renderer under inputs\renderer is never overwritten or required.
Output: <case-dir>/runs/<ts>/{windows,mac}/*.png, report.json, build.json (stage + renderer identity), diff-NN.png, *.log"""
import argparse, json, math, re, shutil, subprocess, sys, time, zipfile, io
from pathlib import Path
from PIL import Image, ImageChops
sys.path.insert(0, str(Path(__file__).resolve().parent)); import cache_paths   # the one place Mac build/run paths are chosen

TOOLS = Path(__file__).resolve().parent / "pair"
WIN_ROOT = r"D:\Claude\swiftright\.factory-work"
SSH = ["ssh", "-o", "BatchMode=yes", "win"]
EXE_REL = r"scratch\x86_64-unknown-windows-msvc\release\FactoryProbe.exe"
STAGE_ROOT = rf"{WIN_ROOT}\product-stage"
DEFAULT_RENDERER = rf"{WIN_ROOT}\inputs\renderer-0.7-baseline-22ad719b\swiftright_render.dll"
ALLOWED_SCALES = (1.0, 1.25, 1.5, 2.0, 2.5)   # <case>/pair.json "captureScale" (issues #61/#63); absent = 2.5
CAPTURE_SCALE = 2.5   # the DEFAULT density (a case's pair.json captureScale overrides it per case through apply_gate_config, which sets this global; the capture is 320x240 pt, i.e. 320*S x 240*S px; pixel rects in pair.json are in that capture); the density both sides capture at (the Windows Graph's scale; every Mac host gets --scale 2.5) and the scale every Mac host pins its window and displayScale to (decision C12)


def case_scale(case):
    """The case's capture scale: pair.json "captureScale" (one of ALLOWED_SCALES) or the 2.5 default."""
    pj = case / "pair.json"
    s = float(json.loads(pj.read_text()).get("captureScale", 2.5)) if pj.is_file() else 2.5
    assert s in ALLOWED_SCALES, f"captureScale {s} not in {ALLOWED_SCALES}"
    return s


def stamp_scale(text, scale):
    """Windows package sources: the token @@CAPTURE_SCALE@@ (a case host that needs a non-default scale writes `let factoryRenderScale: Float = @@CAPTURE_SCALE@@`) becomes the case's scale literal. Text without the token is returned unchanged (default cases stay byte-identical)."""
    return text.replace("@@CAPTURE_SCALE@@", repr(float(scale))) if "@@CAPTURE_SCALE@@" in text else text


def sh(cmd, log=None, check=True, timeout=None):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if log:
        Path(log).write_text(f"$ {' '.join(map(str, cmd))}\n--stdout--\n{r.stdout}\n--stderr--\n{r.stderr}\nexit={r.returncode}\n")
    if check and r.returncode:
        sys.exit(f"FAILED ({r.returncode}): {' '.join(map(str, cmd))[:200]}\n{(r.stdout + r.stderr)[-1500:]}")
    return r


def win(ps, **kw):
    return sh(SSH + [ps], **kw)


def windows(case, name, runs, out, shared=False, sandbox=False, stage=None, renderer=DEFAULT_RENDERER, steps=None, clock=None):
    wdir = out / "windows"; wdir.mkdir(parents=True, exist_ok=True)
    host = rf"{WIN_ROOT}\hosts\{name}"; tools = rf"{WIN_ROOT}\pair-tools"
    pkg = rf"{host}\package"; exe = rf"{pkg}\{EXE_REL}"; ts = out.name
    # tools + package zip
    win(f'powershell -NoProfile -Command "New-Item -ItemType Directory -Force {tools},{host} | Out-Null"')
    sh(["scp", "-q", *map(str, TOOLS.glob("*.ps1")), f"win:{tools.replace(chr(92), '/')}/"])
    zp = out / "package.zip"
    stage_dir = rf"{STAGE_ROOT}\{stage}"
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted((case / "package").rglob("*")):
            if f.is_file() and "scratch" not in f.relative_to(case / "package").parts:
                if f.name == "Package.swift":
                    z.writestr(f.relative_to(case / "package").as_posix(), f.read_text().replace("@@PRODUCT_STAGE@@", stage_dir.replace("\\", "\\\\")))
                elif f.suffix == ".swift" and b"@@CAPTURE_SCALE@@" in f.read_bytes():
                    z.writestr(f.relative_to(case / "package").as_posix(), stamp_scale(f.read_text(), case_scale(case)))
                else:
                    z.write(f, f.relative_to(case / "package").as_posix())
    wzip = rf"{host}\package-{ts}.zip"
    sh(["scp", "-q", str(zp), f"win:{wzip.replace(chr(92), '/')}"])
    zp.unlink()
    win(f"powershell -NoProfile -ExecutionPolicy Bypass -File {tools}\\prep.ps1 -Zip {wzip} -Pkg {pkg} -Tag {ts} -Stage {stage_dir} -Renderer {renderer}", log=out / "windows-extract.log")
    write_build_info(out, case, stage, stage_dir, renderer)
    t = time.time()
    r = win(f'powershell -NoProfile -ExecutionPolicy Bypass -File {tools}\\build.ps1 -Pkg {pkg}', log=out / "windows-build.log", check=False)
    sh(["scp", "-q", f"win:{pkg.replace(chr(92), '/')}/build.log", str(out / "windows-swift-build.log")], check=False)
    if r.returncode:
        sys.exit(f"Windows build failed ({r.returncode}); see {out}/windows-swift-build.log")
    print(f"windows build ok {time.time() - t:.0f}s", flush=True)
    if sandbox:
        # capture inside the long-lived minimised Windows Sandbox (factory/tools/sandbox): no window on the Dell desktop; the host-built exe is read through the mapped folder
        sys.path.insert(0, str(Path(__file__).resolve().parent / "sandbox"))
        import client as sbx
        sbx.sync_capture_tool(TOOLS)
        if clock is not None:
            # F1: manual clock; the host replays Graph.tick(now:) at the case's times, one PNG per step (native-NN-fKK.png) + HOST_GEOMETRY in host-NN-fKK.stdout.txt
            jid, st, res = sbx.clock(exe, runs, wdir, clock, renderer=renderer)
        elif steps is not None:
            # F2: interaction job (key/char/click/ime/invoke steps, then a UIA dump of every window the host owns + PrintWindow); lands uia-NN.json beside native-NN.png
            jid, st, res = sbx.interact(exe, runs, wdir, steps, renderer=renderer)
        else:
            jid, st, res = sbx.capture(exe, runs, wdir, renderer=renderer)
        (out / "windows-session.log").write_text(json.dumps(dict(job=jid, status=st, result=res), indent=1))
        if st.get("state") != "done" or "done" not in res:
            sys.exit(f"Sandbox capture failed ({st.get('state')}): {res.get('error')}; see {out}/windows-session.log")
        done = json.loads((wdir / "done.json").read_text(encoding="utf-8-sig"))
        bad = [d for d in done if d["status"] != "ok"]
        print(f"windows capture (sandbox: {'; '.join(res.get('video') or [])}) {len(done) - len(bad)}/{runs} ok" + (f" first error: {bad[0]}" if bad else ""), flush=True)
        return
    # capture (session.ps1 owns the lock and always writes 'free')
    wout = rf"{host}\captures\{ts}"
    r = win(f'powershell -NoProfile -ExecutionPolicy Bypass -File {tools}\\session.ps1 -Exe {exe} -Out {wout} -Runs {runs}' + (f' -Shared -Case {name}' if shared else ''),
            log=out / "windows-session.log", check=False, timeout=runs * 90 + 2400)
    sh(["scp", "-q", "-r", f"win:{wout.replace(chr(92), '/')}/*", str(wdir)], check=False)
    if r.returncode:
        sys.exit(f"Windows capture failed ({r.returncode}); see {out}/windows-session.log")
    done = json.loads((wdir / "done.json").read_text(encoding="utf-8-sig"))
    bad = [d for d in done if d["status"] != "ok"]
    print(f"windows capture {len(done) - len(bad)}/{runs} ok" + (f" first error: {bad[0]}" if bad else ""), flush=True)


def write_build_info(out, case, stage, stage_dir, renderer):
    """Identity of what was built and captured: the staged product (commit, tree hash, dirty) and the renderer DLL (sha256)."""
    r = win(f'Get-Content {stage_dir}\\STAGE.json -Raw; "---"; (Get-FileHash {renderer} -Algorithm SHA256).Hash.ToLower()')
    meta_txt, _, sha = r.stdout.partition("---")
    meta = json.loads(meta_txt)
    info = dict(stage=meta, renderer=dict(path=renderer, sha256=sha.strip()), case=str(case))
    (out / "build.json").write_text(json.dumps(info, indent=1))
    print(f"build: stage {meta['name']} ({meta['mode']}{', DIRTY' if meta.get('dirty') else ''}) renderer sha256 {sha.strip()[:12]}", flush=True)


def uses_swiftpm(case):
    """A Mac host is a SwiftPM package only with target sources in Sources/MacHost; other layouts that ship a Package.swift are compiled with swiftc (#100)."""
    return (case / "mac-source/Package.swift").is_file() and (case / "mac-source/Sources/MacHost").is_dir()


def mac(case, name, runs, out, clock=None, strict=False):
    mdir = out / "mac"; mdir.mkdir(parents=True, exist_ok=True)
    cache_paths.preflight("pair.py Mac capture")
    lane = f"pair-{name}-{out.name}"                       # one lane per invocation: finishing it cannot disturb another run
    build = cache_paths.build_root("pair")                  # /Volumes/D: shared swiftc module cache (compiled there, never executed from there)
    cache = cache_paths.run_root(lane)                     # internal, capped: only the host executable launched below
    (build / "mc").mkdir(parents=True, exist_ok=True); (cache / "bin").mkdir(exist_ok=True)
    srcs = sorted(str(p) for p in (case / "mac-source/Sources").rglob("*.swift"))
    if any("AXDump." in Path(p).read_text() for p in srcs):
        srcs.append(str(Path(__file__).resolve().parent / "mac-ax-dump/AXDump.swift"))   # F3: in-process accessibility dump (no AX client API, no TCC)
    if any("AlertHooks." in Path(p).read_text() for p in srcs):
        srcs.append(str(Path(__file__).resolve().parent / "mac-ax-dump/AlertHooks.swift"))   # block 17: observe SwiftUI alerts without presenting them
    if any("ScalePin." in Path(p).read_text() for p in srcs):
        srcs.append(str(Path(__file__).resolve().parent / "mac-scale-pin/ScalePin.swift"))   # decision C12: the window/displayScale pin and its MAC_ENV report
    pj = case / "pair.json"
    mac_launch = json.loads(pj.read_text()).get("macLaunch", "") if pj.is_file() else ""   # "open": start the host as a real app through LaunchServices (issue #79)
    mac_args = json.loads(pj.read_text()).get("macArgs", []) if pj.is_file() else []   # extra host arguments for the case (e.g. ["--press", "1"])
    mac_args = [a.replace("{repo}", str(Path(__file__).resolve().parents[2])) for a in mac_args]   # "{repo}" makes a resource path independent of the working directory (CI, Dell, Mac)
    if uses_swiftpm(case):
        # A case whose Mac host needs SwiftPM dependencies (issue #68: swift-markdown-ui) ships mac-source/Package.swift (executable target MacHost, path Sources/MacHost).
        # The case sources and the shared tool sources picked above are copied into one package tree under the build root and built there; the executable goes to the run root as `host`.
        pdir = build / "macpkg" / name
        shutil.copytree(case / "mac-source", pdir, dirs_exist_ok=True)
        for s in srcs:
            if not Path(s).resolve().is_relative_to((case / "mac-source/Sources").resolve()):
                shutil.copyfile(s, pdir / "Sources/MacHost" / Path(s).name)
        sh(["/usr/bin/xcrun", "swift", "build", "-c", "release", "--package-path", str(pdir), "--scratch-path", str(build / "macpkg-scratch" / name),
            "-Xswiftc", "-module-cache-path", "-Xswiftc", str(build / "mc")], log=out / "mac-build.log", timeout=3600)
        shutil.copyfile(build / "macpkg-scratch" / name / "release/MacHost", cache / "bin/host"); (cache / "bin/host").chmod(0o755)
    else:
        sh(["/usr/bin/xcrun", "swiftc", "-parse-as-library", "-O", "-module-cache-path", str(build / "mc"),
            "-o", str(cache / "bin/host"), *srcs], log=out / "mac-build.log")
    # the host only accepts scratch roots under a prefix hard-coded in its source
    m = re.search(r'scratchPrefix\s*=\s*"([^"]+)"', "\n".join(Path(s).read_text() for s in srcs))
    base = Path(m.group(1)) if m else cache / "scratch"
    allsrc = "\n".join(Path(s).read_text() for s in srcs if "mac-scale-pin" not in s)   # the case's own flags: ScalePin.swift also parses --scale, which must not make an observe-mode host receive it
    png_mode = 'value("--png")' in allsrc          # older rounded-style host: --plain --scale S --png FILE
    scale_flag = ['"--scale"' in allsrc]
    ax_mode = '"--ax"' in allsrc                    # host writes the in-process accessibility dump when given --ax FILE
    for i in range(1, runs + 1):
        if clock is not None:
            # F1: one host run per run index, one PNG per clock step (mac/run-NN-fKK.png); MAC_FRAME lines (SwiftUI's own animation evaluation at each step) land in mac-run-NN.log
            sh([str(cache / "bin/host"), "--scale", str(CAPTURE_SCALE), "--clock", ",".join(repr(t) for t in clock), "--out", str(mdir), "--prefix", f"run-{i:02d}"],
               log=out / f"mac-run-{i:02d}.log", timeout=120 + 20 * len(clock))
            continue
        if png_mode:
            host_args = ["--plain", "--scale", str(CAPTURE_SCALE), "--png", str(mdir / f"run-{i:02d}.png"), *(["--ax", str(mdir / f"ax-{i:02d}.json")] if ax_mode else []), *mac_args]
            if mac_launch == "open":
                # issue #79: a focus ring and a caret draw only for the ACTIVE app's key window; a process started by a subprocess never becomes active. LaunchServices does: wrap the host in a
                # minimal ad-hoc-signed .app and start it with `open -n -W` (waits until it quits; stdout and stderr go to the run log).
                app = cache / "bin/PairHost.app"; (app / "Contents/MacOS").mkdir(parents=True, exist_ok=True)
                shutil.copyfile(cache / "bin/host", app / "Contents/MacOS/host"); (app / "Contents/MacOS/host").chmod(0o755)
                (app / "Contents/Info.plist").write_text('<?xml version="1.0" encoding="UTF-8"?><!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd"><plist version="1.0"><dict>'
                    '<key>CFBundleExecutable</key><string>host</string><key>CFBundleIdentifier</key><string>com.orthiclabs.swiftright.pairhost</string><key>CFBundleName</key><string>PairHost</string>'
                    '<key>CFBundlePackageType</key><string>APPL</string><key>NSPrincipalClass</key><string>NSApplication</string><key>LSMinimumSystemVersion</key><string>14.0</string></dict></plist>')
                sh(["/usr/bin/codesign", "--force", "--sign", "-", str(app)], log=out / f"mac-sign-{i:02d}.log")
                err = out / f"mac-run-{i:02d}.err"
                # the host may ask this (parent) process for a window-server capture: a `<png>.req` file naming the window number; the parent has the Screen Recording grant the launched app lacks
                import threading
                stop = threading.Event()
                def serve_captures():
                    while not stop.is_set():
                        for req in mdir.glob("*.req"):
                            try:
                                num = req.read_text().strip(); target = Path(str(req)[:-4]); req.unlink()
                                subprocess.run(["/usr/sbin/screencapture", "-l", num, "-x", "-o", str(target)], timeout=30)
                            except Exception as e:
                                print(f"screencapture request failed: {e}", flush=True)
                        stop.wait(0.2)
                watcher = threading.Thread(target=serve_captures, daemon=True); watcher.start()
                try:
                    sh(["/usr/bin/open", "-n", "-W", "-a", str(app), "--stdout", str(out / f"mac-run-{i:02d}.log"), "--stderr", str(err), "--args", *host_args], log=out / f"mac-open-{i:02d}.log", timeout=180)
                finally:
                    stop.set(); watcher.join(timeout=5)
                if err.is_file() and err.stat().st_size:
                    with open(out / f"mac-run-{i:02d}.log", "a") as lg: lg.write(err.read_text())
                continue
            sh([str(cache / "bin/host"), *host_args], log=out / f"mac-run-{i:02d}.log", timeout=120)
            continue
        scratch = base / f"pair-{out.name}-{i:02d}"
        sh([str(cache / "bin/host"), "--observe", *(["--scale", str(CAPTURE_SCALE)] if scale_flag[0] else []), "--scratch-root", str(scratch)],
           log=out / f"mac-run-{i:02d}.log", timeout=120)
        shutil.move(str(scratch / "client.png"), mdir / f"run-{i:02d}.png")
    mac_provenance(out)
    print(f"mac capture {runs}/{runs} ok", flush=True)
    ok = scale_guard(out, runs, strict)
    cache_paths.finish_lane(lane, ok=ok)                   # success: run root moved to /Volumes/D/scratch/swiftright/swiftright-cache-moved; failure keeps it for diagnosis
    return ok


def mac_provenance(out):
    """Bind the Mac reference to the OS it was captured on (a SwiftUI release can change animation behaviour, and the attached screens change displayScale): sw_vers, the Xcode toolchain and the clock host's MAC_ENV line go to build.json under "mac"."""
    def run(*c):
        try: return subprocess.run(c, capture_output=True, text=True, timeout=30).stdout.strip()
        except Exception: return ""
    info = dict(osVersion=run("/usr/bin/sw_vers", "-productVersion"), osBuild=run("/usr/bin/sw_vers", "-buildVersion"),
                swiftc=(run("/usr/bin/xcrun", "swiftc", "--version").splitlines() or [""])[0])
    for lg in sorted(out.glob("mac-run-*.log")):
        m = re.search(r"^MAC_ENV (.*)$", lg.read_text(errors="replace"), re.M)
        if m: info["clockHost"] = m.group(1); break
    bj = out / "build.json"
    d = json.loads(bj.read_text()) if bj.is_file() else {}
    d["mac"] = info
    bj.write_text(json.dumps(d, indent=1))


def scale_guard(out, runs, strict=False, quiet=False):
    """Decision C12: a Mac reference must not depend on the attached screen. Every run's host prints a MAC_ENV line (factory/tools/mac-scale-pin/ScalePin.swift) with the pinned display scale, the
    window's backing scale ("none" for an ImageRenderer host) and the displayScale SwiftUI gives a view in that window; each must equal CAPTURE_SCALE. Recorded in build.json mac.scaleGuard.
    status MISMATCH (a host reported another scale) always fails the run; UNREPORTED (a host that prints no MAC_ENV, i.e. not yet pinned) fails only with strict (--scale-guard strict). Returns True when the run may pass."""
    want, rows, bad, silent = CAPTURE_SCALE, [], [], []
    for i in range(1, runs + 1):
        lg = out / f"mac-run-{i:02d}.log"
        m = re.search(r"^MAC_ENV (.*)$", lg.read_text(errors="replace"), re.M) if lg.is_file() else None
        if not m:
            silent.append(i); continue
        kv = dict(re.findall(r"(\w+)=(\S+)", m.group(1)))
        try:
            pinned, eff = float(kv["pinnedDisplayScale"]), float(kv["effectiveDisplayScale"])
            backing = kv["windowBackingScale"]; b = None if backing == "none" else float(backing)
        except (KeyError, ValueError):
            bad.append(dict(run=i, line=m.group(1)[:300], why="unparsable")); continue
        rows.append((pinned, backing, eff, kv.get("screens", "")))
        if pinned != want or eff != want or (b is not None and b != want):
            bad.append(dict(run=i, pinnedDisplayScale=pinned, windowBackingScale=backing, effectiveDisplayScale=eff, screens=kv.get("screens", "")))
    status = "MISMATCH" if bad else "UNREPORTED" if silent else "OK"
    info = dict(captureScale=want, status=status, runs=runs, reported=len(rows), distinct=sorted({(r[0], r[1], r[2]) for r in rows}), screens=sorted({r[3] for r in rows}),
                mismatches=bad[:10], unreportedRuns=silent[:10])
    bj = out / "build.json"
    d = json.loads(bj.read_text()) if bj.is_file() else {}
    d.setdefault("mac", {})["scaleGuard"] = json.loads(json.dumps(info))
    bj.write_text(json.dumps(d, indent=1))
    ok = status == "OK" or (status == "UNREPORTED" and not strict)
    if not quiet:
        print(f"mac scale guard: {status} (capture scale {want}, {len(rows)}/{runs} runs reported; screens {info['screens']})" + ("" if ok else "  FAIL"), flush=True)
        for b in bad[:3]: print(f"  scale guard FAIL run {b['run']}: {b}", flush=True)
    return ok


def load_exclusions(case, cli):
    """Named text exclusion rects (px, [x0,y0,x1,y1) in the 800x600 capture). Source: <case>/pair.json {"excludeRects":[{"name":..,"rect":[..]}]} and/or --exclude-text-bbox x0,y0,x1,y1 (repeatable)."""
    ex = []
    pj = case / "pair.json"
    if pj.is_file():
        for e in json.loads(pj.read_text()).get("excludeRects", []):
            ex.append(dict(name=e["name"], rect=tuple(e["rect"])))
    for i, c in enumerate(cli or []):
        ex.append(dict(name=f"cli-text-{i + 1}", rect=tuple(int(v) for v in c.split(","))))
    return ex


def load_clock(case, cli):
    """F1 manual clock: --frames 0,0.1,0.25 (seconds) or <case>/pair.json {"clock":[..]}; None = plain single-frame case. Windows replays Graph.tick(now:) at these times, the Mac host moves its manual clock to them."""
    if cli:
        return [float(t) for t in cli.split(",")]
    pj = case / "pair.json"
    if pj.is_file():
        c = json.loads(pj.read_text()).get("clock")
        return [float(t) for t in c] if c else None
    return None


def load_steps(case, cli):
    """Interaction steps: --steps <file.json> (a list, or {"steps":[..]}) or <case>/pair.json {"steps":[..]}; None = plain capture. Step vocabulary: factory/tools/sandbox/guest/job-interact.ps1."""
    if cli:
        v = json.loads(Path(cli).read_text())
        return v["steps"] if isinstance(v, dict) else v
    pj = case / "pair.json"
    if pj.is_file():
        return json.loads(pj.read_text()).get("steps")
    return None


def ink_bbox(img, rect):
    """bbox (capture px) of pixels inside rect whose colour is not one of the 3 dominant frame colours (background and flat fills): glyph/AA ink."""
    flat = {c for _, c in sorted(img.getcolors(1 << 20), reverse=True)[:3]}
    pts = [(x, y) for y in range(rect[1], rect[3]) for x in range(rect[0], rect[2]) if img.getpixel((x, y)) not in flat]
    return None if not pts else (min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts) + 1, max(p[1] for p in pts) + 1)


def npx(d):
    w, h = d.size
    return w * h - ImageChops.lighter(ImageChops.lighter(*d.split()[:2]), d.split()[2]).histogram()[0]


def edge_band(im):
    """L mask (255 = in band): pixels within 1 px of an edge in the Mac image (3x3 neighbourhood not uniform in any channel, dilated by 1; sr1-decisions #5)."""
    from PIL import ImageFilter
    e = None
    for c in im.split():
        m = ImageChops.difference(c.filter(ImageFilter.MaxFilter(3)), c.filter(ImageFilter.MinFilter(3)))
        e = m if e is None else ImageChops.lighter(e, m)
    return e.point(lambda v: 255 if v else 0).filter(ImageFilter.MaxFilter(3))


EDGE_AA = 32   # <case>/pair.json "edgeAATolerance": {"levels": N, "reason": "..."}: the most a pixel inside the 1 px edge band may differ (decision 5: 32). A larger value is measured and carries its reason; it never loosens the out-of-band exact gate.
HAZE = 0   # <case>/pair.json "hazeTolerance": out-of-band differences up to this many levels (a faint soft shadow, 8-bit rounding) do not fail the edge gate; reported as hazeMax
EDGE_OVER = 32   # the level above which a band pixel counts as "over" for the statistical limits (F-path gate, sr1-decisions 20 Oct)
LAST_REPORT = None
EDGE_STATS = None   # <case>/pair.json "edgeAATolerance": {"maxOverPixels": n, "maxOverFraction": f, "maxMeanAbs": m} on top of `levels`; None = the gate is unchanged
DASH_GEOM = None   # <case>/pair.json "dashGeometry": {"center": [x, y], "radius": px, "maxAngleDeg": deg}; None = no dash check
EXPECT_FAIL = False   # <case>/pair.json "expectFail": a negative control; the run passes only when the pixel gate fails
STAT_KEYS = ("maxOverPixels", "maxOverFraction", "maxMeanAbs")


def edge_gate(im, iw, exclusions=()):
    """Verdict exact | edge-aa<=32 | fail, with counts (exact = no difference outside the excluded rects; compare() relabels that exact-with-exclusions when an excluded region differs). Pixels in excluded rects are ignored."""
    a, b, c = ImageChops.difference(im, iw).split()
    d = ImageChops.lighter(ImageChops.lighter(a, b), c)
    for e in exclusions:
        d.paste(0, e["rect"])
    band = edge_band(im)
    black = Image.new("L", d.size, 0)
    inb, outb = Image.composite(d, black, band), Image.composite(black, d, band)
    cnt = lambda x: x.size[0] * x.size[1] - x.histogram()[0]
    ti, to = cnt(inb), cnt(outb); mi, mo = inb.getextrema()[1], outb.getextrema()[1]
    if EDGE_STATS is None:
        verdict = "exact" if ti + to == 0 else ("edge-aa<=32" if (to == 0 or mo <= HAZE) and mi <= EDGE_AA else "fail")
        return dict(verdict=verdict, totalDiff=ti + to, inBandDiff=ti, outOfBandDiff=to, maxInBand=mi, maxOutOfBand=mo,
                    bandPixels=cnt(band))
    # Statistical band limits (only when pair.json names them): a band pixel above EDGE_OVER is "over"; `levels` stays the per-pixel ceiling.
    nb = cnt(band)
    over = cnt(inb.point(lambda v: 255 if v > EDGE_OVER else 0))
    total = sum(i * c for i, c in enumerate(inb.histogram()))
    overFraction = over / nb if nb else 0.0
    meanAbs = total / nb if nb else 0.0
    stats_ok = all([
        "maxOverPixels" not in EDGE_STATS or over <= EDGE_STATS["maxOverPixels"],
        "maxOverFraction" not in EDGE_STATS or overFraction <= EDGE_STATS["maxOverFraction"],
        "maxMeanAbs" not in EDGE_STATS or meanAbs <= EDGE_STATS["maxMeanAbs"],
    ])
    verdict = "exact" if ti + to == 0 else ("edge-aa-stats" if (to == 0 or mo <= HAZE) and mi <= EDGE_AA and stats_ok else "fail")
    return dict(verdict=verdict, totalDiff=ti + to, inBandDiff=ti, outOfBandDiff=to, maxInBand=mi, maxOutOfBand=mo,
                bandPixels=nb, overPixels=over, overFraction=round(overFraction, 6), meanAbs=round(meanAbs, 4))


def dash_edges(img, center, radius, step_deg=0.1):
    """Dash edges along the circle (center px, radius px): ink = 255 - min(R,G,B) sampled at the nearest pixel every step_deg, thresholded at 128 (cyclic from 0 deg).
    Returns [(angle_deg, "rise"|"fall")] in angle order; a sample off the capture raises ValueError."""
    cx, cy = center
    n = round(360 / step_deg)
    on = []
    for k in range(n):
        t = math.radians(k * step_deg)
        x, y = int(round(cx + radius * math.cos(t))), int(round(cy + radius * math.sin(t)))
        if not (0 <= x < img.size[0] and 0 <= y < img.size[1]):
            raise ValueError(f"dashGeometry circle leaves the capture at {(x, y)}")
        on.append(255 - min(img.getpixel((x, y))) >= 128)
    edges = []
    for k in range(n):
        if on[k - 1] != on[k]:
            edges.append((round(k * step_deg, 3), "rise" if on[k] else "fall"))
    return edges


def dash_check(im, iw, cfg):
    """dashGeometry gate: both images have the same number of dash edges (and at least one dash), kinds match pairwise, and each matched edge angle differs by at most maxAngleDeg."""
    center, radius, tol = cfg["center"], float(cfg["radius"]), float(cfg["maxAngleDeg"])
    a, b = dash_edges(im, center, radius), dash_edges(iw, center, radius)
    res = dict(macEdges=len(a), winEdges=len(b), maxAngleDeg=tol, ok=False)
    if not a or len(a) != len(b):
        return dict(res, reason="dash edge count differs" if a or b else "no dash found")
    # The circle is cyclic: an edge that crosses 0 deg rotates one list against the other, so pair the edges at the cyclic
    # offset (with matching kinds) that gives the smallest worst angle.
    best = None
    for s in range(len(b)):
        bb = b[s:] + b[:s]
        if any(x[1] != y[1] for x, y in zip(a, bb)):
            continue
        worst = max(abs((x[0] - y[0] + 180) % 360 - 180) for x, y in zip(a, bb))
        best = worst if best is None else min(best, worst)
    if best is None:
        return dict(res, reason="dash edge kinds differ")
    return dict(res, worstAngleDeg=round(best, 3), ok=best <= tol)


def load_phases(case):
    """E1: <case>/pair.json {"phaseShots":["a","b"]} - labelled `shot` steps whose PNGs (mac/run-NN-<label>.png, windows/native-NN-<label>.png) are pixel-compared like the final capture, with the same exclusions."""
    pj = case / "pair.json"
    return [str(x) for x in json.loads(pj.read_text()).get("phaseShots", [])] if pj.is_file() else []


def apply_gate_config(case):
    """Sets the per-case gate globals from <case>/pair.json (main() and ci_pair.set_globals call this; compare() reads the globals)."""
    global HAZE, EDGE_AA, EDGE_STATS, DASH_GEOM, EXPECT_FAIL, CAPTURE_SCALE
    CAPTURE_SCALE = case_scale(case)
    pj = json.loads((case / "pair.json").read_text()) if (case / "pair.json").is_file() else {}
    HAZE = int(pj.get("hazeTolerance", 0))
    et = pj.get("edgeAATolerance")
    EDGE_AA = int(et["levels"]) if et and "levels" in et else 32
    if et:
        assert et.get("reason"), "edgeAATolerance needs a reason (decision 5: a tolerance is measured and named)"
    stats = {k: et[k] for k in STAT_KEYS if et and k in et}
    for k, v in stats.items():
        assert isinstance(v, (int, float)) and v >= 0, f"edgeAATolerance.{k} must be a non-negative number"
    EDGE_STATS = stats or None
    DASH_GEOM = pj.get("dashGeometry")
    if DASH_GEOM is not None:
        assert set(DASH_GEOM) == {"center", "radius", "maxAngleDeg"} and len(DASH_GEOM["center"]) == 2, "dashGeometry needs center [x,y], radius and maxAngleDeg"
    EXPECT_FAIL = bool(pj.get("expectFail", False))


def compare(out, runs, exclusions=(), frames=0, phases=()):
    """exact = pixel-identical outside the named exclusion rects. Excluded regions are reported separately
    (diff pixel count, ink bbox on each side); they never gate. Without exclusions this is the plain full-frame exact diff."""
    rows, first = [], None
    # frames > 0 (F1 manual clock): every run has one capture per clock step, run-NN-fKK.png / native-NN-fKK.png; each (run, frame) is one pair
    items = [(i, k) for i in range(1, runs + 1) for k in (list(range(frames)) if frames else [None]) + list(phases)]
    for i, k in items:
        sfx = "" if k is None else (f"-f{k:02d}" if isinstance(k, int) else f"-{k}")
        a, b = out / f"mac/run-{i:02d}{sfx}.png", out / f"windows/native-{i:02d}{sfx}.png"
        fr = {} if k is None else (dict(frame=k) if isinstance(k, int) else dict(phase=k))
        if not (a.is_file() and b.is_file()):
            rows.append(dict(run=i, **fr, error="missing capture")); continue
        im, iw = Image.open(a).convert("RGB"), Image.open(b).convert("RGB")
        if im.size != iw.size or im.size != (round(320 * CAPTURE_SCALE), round(240 * CAPTURE_SCALE)):
            rows.append(dict(run=i, **fr, error=f"size mac={im.size} win={iw.size}")); continue
        full = ImageChops.difference(im, iw)
        gated = full.copy()
        for e in exclusions:
            gated.paste((0, 0, 0), e["rect"])
        bbox = gated.getbbox()
        g = edge_gate(im, iw, exclusions)
        full_px = npx(full)
        # "exact" means pixel-identical over the whole frame. Identical outside named excluded regions while the regions differ is
        # reported as exact-with-exclusions (never as exact); the regions are named in every report line and in report.json.
        verdict = g["verdict"]
        dg = dash_check(im, iw, DASH_GEOM) if DASH_GEOM else None
        if dg is not None and not dg["ok"]:
            verdict = "fail"
        if exclusions and verdict == "exact" and full_px > 0:
            verdict = "exact-with-exclusions"
        row = dict(run=i, **fr, verdict=verdict, gate=g, exact=full_px == 0, differentPixels=npx(gated), maxdiff=max(max(e) for e in gated.getextrema()), diffbbox=bbox)
        if dg is not None:
            row["dashGeometry"] = dg
        if exclusions:
            row["fullFrameDifferentPixels"] = full_px
            row["excluded"] = []
            for e in exclusions:
                r = e["rect"]
                row["excluded"].append(dict(name=e["name"], rect=list(r), diffPixels=npx(full.crop(r)) , macInkBBox=ink_bbox(im, r), winInkBBox=ink_bbox(iw, r)))
        rows.append(row)
        if bbox and first is None:
            first = i; ImageChops.invert(gated).save(out / f"diff-{i:02d}{sfx}.png")
    passing = ("exact", "exact-with-exclusions", "edge-aa<=32", "edge-aa-stats")
    ok = [r for r in rows if r.get("verdict") in passing]
    bad = [r for r in rows if r.get("verdict") not in passing]
    nex = sum(1 for r in rows if r.get("verdict") == "exact")
    nexw = sum(1 for r in rows if r.get("verdict") == "exact-with-exclusions")
    worst = max((r.get("maxdiff", 0) for r in rows), default=0)
    bbox = next((r.get("diffbbox") for r in bad if r.get("diffbbox")), None)
    rep = dict(edgeAAToleranceLevels=EDGE_AA, pairs=len(items), frames=frames or None, exact=nex, exactWithExclusions=nexw, edgeAA=len(ok) - nex - nexw, fail=len(bad), maxdiff=worst, diffbbox=bbox, rows=rows)
    if (out / "build.json").is_file():
        rep["build"] = json.loads((out / "build.json").read_text())
    if exclusions:
        rep["gate"] = "exact outside excluded regions"
        rep["excludedRegions"] = [dict(name=e["name"], rect=list(e["rect"])) for e in exclusions]
    (out / "report.json").write_text(json.dumps(rep, indent=1))
    global LAST_REPORT
    LAST_REPORT = rep   # read by ci_pair for negative controls (every row must be a valid capture that fails the gate)
    for r in rows:
        if "gate" in r:
            g = r["gate"]; print(f"  run {r['run']:02d}{'' if 'frame' not in r else ' f%02d' % r['frame']}{'' if 'phase' not in r else ' ' + r['phase']} {r['verdict']} total={g['totalDiff']} in-band={g['inBandDiff']} out-of-band={g['outOfBandDiff']} max-in-band={g['maxInBand']} max-out-of-band={g['maxOutOfBand']}")
    names = ", ".join(e["name"] + str(list(e["rect"])) for e in exclusions)
    print(f"pairs={len(items)} exact={nex} exact-with-exclusions={nexw}" + (f" (excluding: {names})" if exclusions else "") + f" edge-aa<=32={len(ok) - nex - nexw} fail={len(bad)} maxdiff={worst} diffbbox={bbox}" + (f" (edge-AA tolerance {EDGE_AA} levels, named in pair.json)" if EDGE_AA != 32 else ""))
    return len(ok) == len(items)


def semantic_gate(case, out):
    """Cases whose pair.json declares a semantic gate (imageFrame: Image(systemName:) frame/ink/tint; textGate: glyph-region ink bbox) run its report tool; "textOriginGate" adds the text-origin gate (pair_textorigin_report.py), "imeGate" the IME marked/selected range gate (pair_ime_report.py), and "textColourGate" beside a deciding gate that is not the text-colour one (a text gate case also gates its ink colour).
    Returns None when the case declares none, else whether the semantic gate passed."""
    pj = case / "pair.json"
    if not pj.is_file():
        return None
    cfg = json.loads(pj.read_text())
    tool = "pair_list_report.py" if "listGate" in cfg else "pair_semantic_report.py" if "semanticGate" in cfg else "pair_clock_report.py" if "clockGate" in cfg else "pair_image_report.py" if "imageFrame" in cfg else "pair_control_report.py" if "controlGate" in cfg else "pair_button_report.py" if "buttonGate" in cfg else "pair_textcolour_report.py" if "textColourGate" in cfg else "pair_text_report.py" if "textGate" in cfg else "pair_blocks_report.py" if "blockGate" in cfg else None
    results = []
    for t in [tool] + (["pair_textorigin_report.py"] if "textOriginGate" in cfg else []) + (["pair_ime_report.py"] if "imeGate" in cfg else []) + (["pair_textcolour_report.py"] if "textColourGate" in cfg and tool != "pair_textcolour_report.py" else []) + (["pair_text_report.py"] if "textGate" in cfg and tool != "pair_text_report.py" else []) + (["symbol-metrics/pair_symbols_report.py"] if "symbolGate" in cfg else []) + (["pair_alpha_report.py"] if "alphaGate" in cfg else []) + (["pair_semantic_report.py"] if "semanticGate" in cfg and tool != "pair_semantic_report.py" else []) + (["pair_scroll_report.py"] if "scrollGate" in cfg else []):   # a listGate case that also declares a semanticGate (controls-b, block 39) runs both; the text-origin (sr1-decisions #12) and IME marked-range (#15) gates run beside whichever gate decides; "scrollGate" (issue #31, pair_scroll_report.py) decides the swiftui.scroll cases, whose pixels are report-only
        if not t:
            continue
        r = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / t), str(case), str(out)], capture_output=True, text=True)
        print(r.stdout + r.stderr, end="")
        results.append(r.returncode == 0)
    return all(results) if results else None


def semantic_decides(case):
    """Cases whose pixels differ by design inside regions the exclusions cannot name (Image(systemName:) glyphs; a labelled control whose x follows the label's width): the semantic gate alone decides."""
    cfg = json.loads((case / "pair.json").read_text())
    return "clockGate" in cfg or "imageFrame" in cfg or "controlGate" in cfg or cfg.get("semanticGate", {}).get("pixels") == "report-only" or "buttonGate" in cfg or "symbolGate" in cfg or "alphaGate" in cfg or "blockGate" in cfg or "scrollGate" in cfg   # round 5 block 29: the symbol gate (frame, ink box, tint, exact outside the cells) decides; glyph shapes are reported


def recorded_scale_guard(out, strict):
    """--recompare: the guard result recorded in build.json at capture time (a run captured before decision C12 has none: reported as unrecorded, failing only with strict)."""
    bj = out / "build.json"
    g = (json.loads(bj.read_text()).get("mac", {}).get("scaleGuard") if bj.is_file() else None)
    if g is None:
        print("mac scale guard: not recorded (captured before decision C12)" + ("  FAIL" if strict else ""))
        return not strict
    ok = g["status"] == "OK" or (g["status"] == "UNREPORTED" and not strict)
    print(f"mac scale guard: {g['status']} (recorded; capture scale {g['captureScale']})" + ("" if ok else "  FAIL"))
    return ok


def _exit(code):
    """expectFail (negative control): the run passes exactly when the gate fails. A crash is never a pass."""
    if EXPECT_FAIL:
        code = 1 if code == 0 else 0
    sys.exit(code)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("case"); ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--stage", help="name of the staged product tree (factory/tools/stage-product.py prints it); required for Windows builds")
    ap.add_argument("--renderer", default=DEFAULT_RENDERER, help="renderer DLL (Windows path) the host loads, per run via SWIFTRIGHT_RENDER_DLL (--sandbox only)")
    ap.add_argument("--shared", action="store_true", help="PrintWindow capture without the exclusive desktop lock (background, no activation, no input); default unchanged"); ap.add_argument("--sandbox", action="store_true", help="run the Windows capture inside the long-lived minimised Windows Sandbox (factory/tools/sandbox); the build still runs on the Dell host over SSH; default unchanged"); ap.add_argument("--skip-mac", action="store_true"); ap.add_argument("--skip-windows", action="store_true")
    ap.add_argument("--exclude-text-bbox", action="append", metavar="X0,Y0,X1,Y1", help="named-in-report text region excluded from the pixel gate (repeatable); also <case>/pair.json excludeRects")
    ap.add_argument("--steps", metavar="FILE.json", help="F2: interaction steps for the Sandbox run (key/char/click/ime/invoke/wait/dump/shot); default: <case>/pair.json \"steps\" if present")
    ap.add_argument("--frames", metavar="T0,T1,..", help="F1: manual-clock times in seconds (one capture pair per step per run); default: <case>/pair.json \"clock\" if present")
    ap.add_argument("--recompare", metavar="RUN_DIR", help="re-evaluate an existing runs/<ts> dir with the gate, no capture")
    ap.add_argument("--out", help="reuse an existing runs/<ts> dir for the skipped side")
    ap.add_argument("--scale-guard", choices=["strict", "default"], default="default", help="decision C12: a Mac host that reports a scale other than the capture scale always fails the run; strict also fails a host that reports none (not yet pinned)")
    a = ap.parse_args()
    case = Path(a.case).resolve(); name = case.name
    apply_gate_config(case)
    if a.recompare:
        out = Path(a.recompare).resolve(); clock = load_clock(case, a.frames)
        n = len({q.name[:6] for q in (out / "mac").glob("run-*.png")})
        ok = compare(out, n, load_exclusions(case, a.exclude_text_bbox), len(clock or []), load_phases(case))
        sem = semantic_gate(case, out)
        sg = recorded_scale_guard(out, a.scale_guard == "strict")
        _exit(0 if (sg and (ok if sem is None else sem and (ok or semantic_decides(case)))) else 1)
    clock = load_clock(case, a.frames)
    out = Path(a.out) if a.out else case / "runs" / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    if not a.skip_windows:
        if not a.stage: sys.exit("--stage <name> is required (python3 factory/tools/stage-product.py)")
        if a.renderer != DEFAULT_RENDERER and not a.sandbox: sys.exit("--renderer needs --sandbox (the Dell-desktop session path does not pass it to the host)")
        steps = load_steps(case, a.steps)
        if steps is not None and not a.sandbox: sys.exit("--steps (and pair.json steps) need --sandbox")
        if clock is not None and not a.sandbox: sys.exit("--frames (and pair.json clock) need --sandbox")
        windows(case, name, a.runs, out, a.shared, a.sandbox, a.stage, a.renderer, steps, clock)
    guard = True if a.skip_mac else mac(case, name, a.runs, out, clock, a.scale_guard == "strict")
    print(f"out={out}")
    ok = compare(out, a.runs, load_exclusions(case, a.exclude_text_bbox), len(clock or []), load_phases(case)) and guard   # a failed scale guard fails the run whatever the pixels say
    sem = semantic_gate(case, out)
    if sem is None:
        _exit(0 if ok else 1)
    # An Image(systemName:) case differs from the Mac inside the glyph region by design (substitute provider): its semantic gate decides.
    image = semantic_decides(case)
    _exit(0 if guard and sem and (ok or image) else 1)


if __name__ == "__main__":
    main()
