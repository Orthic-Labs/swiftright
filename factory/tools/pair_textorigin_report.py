#!/usr/bin/env python3
"""Text-origin gate for a paired Mac/Windows run of a bezeled TextField case (sr1-decisions #12).

  pair_textorigin_report.py <case-dir> <run-dir>     -> <run-dir>/textorigin-report.json, one line per (run, field), exit 0 when every one passes

Glyph shapes stay excluded (decision 2: Segoe UI vs SF), but WHERE the text starts is gated, on the final frame of every run, for each field rect:
  1. first ink x: the leftmost column holding a pixel more than 32/255 darker than the darkest background colour present (the field fill, and the selection
     highlight when one is drawn: the AA band of decision 5), caret columns removed. Mac and Windows must agree within "firstInkTolerancePx" (default 0).
     A non-zero tolerance is a named, measured value in pair.json with its reason ("firstInkToleranceReason"), never a default.
     H34: "firstInkMinPx" and "firstInkMaxPx" give a signed range for Windows minus Mac instead (absent: the symmetric tolerance); the row prints the signed delta and the range.
  2. selection: present on one side and not the other fails. When both draw one: the colour must be identical (the Mac's NSColor.selectedTextBackgroundColor
     over white, (179,215,255)) and the start x (the leftmost column of >= 10 pixels of that exact colour) must be equal within "selectionStartTolerancePx"
     (default 0). The selection's end x and height follow the glyph advances and the line height (Segoe vs SF) and are reported, not gated.
  3. caret: the Mac draws no caret in a window that is never on a display, so its insertion point is read from the field editor (MAC_FACT caretXpx in
     mac-run-NN.log: firstRect of an empty range at the selection, capture px). With "caret": "macFact" the centre of the Windows caret (the columns in the
     exact caret colour, the accent) must equal it within "caretTolerancePx" (default 0), for a caret at the text origin (an empty focused field: no glyph advance in it).
     Without "caret" the Windows caret column is reported only.
  4. vertical (sr1-decisions #14): the same ink, measured down the page. firstInkY is the topmost and baseline the lowest ink row of the
     FIRST GLYPH (the run of consecutive ink columns that starts at the first ink column). Taking the first glyph keeps the measure independent of what follows it: a
     marked-text underline, a taller letter later in the text, or a different right-hand clip (decision 12) never moves it.
     Windows draws the body font at 12 pt and the Mac at 13 pt (decision 2), so glyph height differs; the line is centred on both sides, so the top sits lower and the
     baseline higher on Windows by a measured, bounded amount. Gated: |firstInkY delta| <= "firstInkYTolerancePx", |baseline delta| <= "baselineTolerancePx" and the
     distance of the mid-point of (firstInkY, baseline) <= "inkCentreYTolerancePx", each default 0, a non-zero value carrying "yToleranceReason" (measured over every
     committed run; an unlisted tolerance is 0).
pair.json:  "textOriginGate": {"fields": [[x0,y0,x1,y1], ...]   // field FRAMES in capture px (the 1 pt border is drawn outside them)
                               "firstInkTolerancePx": 0, "firstInkToleranceReason": "...", "selectionStartTolerancePx": 0, "requireInk": true,
                               "caret": "macFact", "caretTolerancePx": 0,
                               "firstInkYTolerancePx": 2, "baselineTolerancePx": 2, "inkCentreYTolerancePx": 0.5, "yToleranceReason": "..."}"""
import json, re, sys
from collections import Counter
from pathlib import Path
from PIL import Image

CARET = (0, 122, 255)    # TextFieldColors.caret, the accent (#80)
INTERIOR = 3             # side margin of a bezeled field's scan: the focus ring reaches 1 pt (2.5 px at the capture scale) inside the frame (#80, #101)
INK_MARGIN = 32          # decision 5: 32/255 anti-aliasing band


def lum(p):
    return (299 * p[0] + 587 * p[1] + 114 * p[2]) / 1000


def analyse(im, frame, margin=INTERIOR):
    x0, y0, x1, y1 = frame
    # the interior without the rounded corners: `margin` px in from the sides (INTERIOR for a bezeled field, which skips the bezel and the focus ring; 0 for a plain
    # field, "scanInteriorPx" in pair.json), 10 px in from the top and bottom (corner radius 15 px)
    rx0, ry0, rx1, ry1 = x0 + margin, y0 + 10, x1 - margin, y1 - 10
    px = im.load()
    pts = [(x, y, px[x, y]) for y in range(ry0, ry1) for x in range(rx0, rx1)]
    bg = Counter(p for _, _, p in pts).most_common(1)[0][0]
    # selection highlight: saturated light blue (the colour itself is gated, so detect by hue, not value)
    sel_px = [(x, y, p) for x, y, p in pts if p != CARET and p[2] >= 230 and p[2] - p[0] >= 50 and p[0] <= 200]
    sel = None
    if len(sel_px) >= 50:
        colour = Counter(p for _, _, p in sel_px).most_common(1)[0][0]
        cols = Counter(x for x, _, p in sel_px if p == colour)
        full = sorted(x for x, n in cols.items() if n >= 10)
        if full:
            xs = [x for x, _, p in sel_px if p == colour]
            ys = [y for _, y, p in sel_px if p == colour]
            sel = dict(colour=list(colour), startX=full[0], endX=max(full), y0=min(ys), y1=max(ys) + 1, pixels=len(xs))
    # caret columns (exact caret colour, tall): reported, removed from the ink
    caret_cols = Counter(x for x, _, p in pts if p == CARET)
    caret_x = sorted(x for x, n in caret_cols.items() if n >= 18)
    thr = min([lum(bg)] + ([lum(tuple(sel["colour"]))] if sel else [])) - INK_MARGIN
    inkpts = [(x, y) for x, y, p in pts if lum(p) <= thr and x not in caret_x]
    ink = [x for x, _ in inkpts]
    first_y = base_y = None
    if inkpts:
        cols = sorted(set(ink))
        run = {cols[0]}
        for c in cols[1:]:
            if c != max(run) + 1:
                break
            run.add(c)
        first_y = min(y for x, y in inkpts if x in run)
        base_y = max(y for x, y in inkpts if x in run)
    return dict(background=list(bg), firstInkX=min(ink) if ink else None, firstInkY=first_y, baselineY=base_y, selection=sel, caretX=caret_x or None)


def caret_centre(cols):
    """The painter centres the caret on the insertion boundary, so its centre is what the Mac insertion point is compared with."""
    return (cols[0] + cols[-1] + 1) / 2 if cols else None


def signed_range(cfg, sym, lo_key, hi_key):
    """H34 (sr1-decisions): the allowed [lo, hi] of a Windows-minus-Mac delta. Absent keys give the symmetric tolerance sym (default 0), so a case without them is gated as before."""
    return int(cfg.get(lo_key, -sym)), int(cfg.get(hi_key, sym))


def gate(mac, win, cfg):
    tol_ink = int(cfg.get("firstInkTolerancePx", 0))
    lo_ink, hi_ink = signed_range(cfg, tol_ink, "firstInkMinPx", "firstInkMaxPx")
    tol_sel = int(cfg.get("selectionStartTolerancePx", 0))
    why = []
    if mac["firstInkX"] is None or win["firstInkX"] is None:
        if cfg.get("requireInk", True) or (mac["firstInkX"] is None) != (win["firstInkX"] is None):
            why.append(f"no ink: mac={mac['firstInkX']} win={win['firstInkX']}")
    else:
        d = win["firstInkX"] - mac["firstInkX"]
        if not lo_ink <= d <= hi_ink:
            why.append(f"first ink x differs by {d} px (mac {mac['firstInkX']}, win {win['firstInkX']}, allowed {lo_ink}..{hi_ink} px)")
    if mac.get("firstInkY") is not None and win.get("firstInkY") is not None:
        tol_y, tol_b, tol_c = (float(cfg.get(k, 0)) for k in ("firstInkYTolerancePx", "baselineTolerancePx", "inkCentreYTolerancePx"))
        dy = win["firstInkY"] - mac["firstInkY"]
        db = win["baselineY"] - mac["baselineY"]
        dc = (dy + db) / 2
        if abs(dy) > tol_y:
            why.append(f"first ink y differs by {dy} px (mac {mac['firstInkY']}, win {win['firstInkY']}, tolerance {tol_y:g})")
        if abs(db) > tol_b:
            why.append(f"baseline differs by {db} px (mac {mac['baselineY']}, win {win['baselineY']}, tolerance {tol_b:g})")
        if abs(dc) > tol_c:
            why.append(f"ink vertical centre differs by {dc:g} px (first ink y {dy}, baseline {db}, tolerance {tol_c:g})")
    ms, ws = mac["selection"], win["selection"]
    if (ms is None) != (ws is None):
        why.append(f"selection drawn on {'mac' if ms else 'windows'} only")
    elif ms:
        if ms["colour"] != ws["colour"]:
            why.append(f"selection colour mac {tuple(ms['colour'])} != windows {tuple(ws['colour'])}")
        if abs(ms["startX"] - ws["startX"]) > tol_sel:
            why.append(f"selection start x mac {ms['startX']} != windows {ws['startX']} (tolerance {tol_sel})")
    return why


def mac_caret_px(out, n):
    """The last MAC_FACT caretXpx of mac-run-NN.log (the insertion point after the final step), or None."""
    log = out / f"mac-run-{n}.log"
    vals = [float(m) for m in re.findall(r"MAC_FACT .*? caretXpx=([0-9.\-]+)", log.read_text(errors="replace"))] if log.is_file() else []
    return vals[-1] if vals else None


def main():
    case, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    cfg = json.loads((case / "pair.json").read_text())["textOriginGate"]
    margin = int(cfg.get("scanInteriorPx", INTERIOR))   # the side margin of the scanned interior (see analyse)
    rows, bad = [], 0
    for mac_png in sorted((out / "mac").glob("run-[0-9][0-9].png")):
        n = mac_png.stem.split("-")[1]
        win_png = out / "windows" / f"native-{n}.png"
        if not win_png.is_file():
            rows.append(dict(run=int(n), ok=False, why=["missing windows capture"])); bad += 1; continue
        im, iw = Image.open(mac_png).convert("RGB"), Image.open(win_png).convert("RGB")
        for k, frame in enumerate(cfg["fields"]):
            m, w = analyse(im, frame, margin), analyse(iw, frame, margin)
            why = gate(m, w, cfg)
            if k == 0 and cfg.get("caret") == "macFact":
                mc, wc = mac_caret_px(out, n), caret_centre(w["caretX"])
                m["caretXpx"] = mc
                if mc is None or wc is None:
                    why.append(f"caret: mac insertion point {mc}, windows caret column {wc}")
                elif abs(wc - mc) > float(cfg.get("caretTolerancePx", 0)):
                    why.append(f"caret x mac {mc:.2f} != windows caret centre {wc} (tolerance {cfg.get('caretTolerancePx', 0)} px)")
            d_ink = (w["firstInkX"] - m["firstInkX"]) if m["firstInkX"] is not None and w["firstInkX"] is not None else None
            rows.append(dict(run=int(n), field=k, frame=frame, ok=not why, why=why, mac=m, windows=w, firstInkDeltaWinMinusMacPx=d_ink, firstInkRangePx=list(signed_range(cfg, int(cfg.get("firstInkTolerancePx", 0)), "firstInkMinPx", "firstInkMaxPx")), scanInteriorPx=margin))
            bad += bool(why)
    rep = dict(gate="text origin (first ink x, first ink y, baseline, selection colour and start x)", yTolerancesPx=dict(firstInkY=cfg.get("firstInkYTolerancePx", 0), baseline=cfg.get("baselineTolerancePx", 0), inkCentreY=cfg.get("inkCentreYTolerancePx", 0)), yToleranceReason=cfg.get("yToleranceReason"), firstInkTolerancePx=cfg.get("firstInkTolerancePx", 0),
               firstInkToleranceReason=cfg.get("firstInkToleranceReason"), firstInkRangePx=list(signed_range(cfg, int(cfg.get("firstInkTolerancePx", 0)), "firstInkMinPx", "firstInkMaxPx")), scanInteriorPx=margin, selectionStartTolerancePx=cfg.get("selectionStartTolerancePx", 0),
               checks=len(rows), fail=bad, rows=rows)
    (out / "textorigin-report.json").write_text(json.dumps(rep, indent=1))
    for r in rows[:3] + [r for r in rows[3:] if not r["ok"]]:
        if "mac" not in r:
            print(f"  textorigin run {r['run']:02d}: FAIL {r['why']}"); continue
        m, w = r["mac"], r["windows"]
        sm, sw = m["selection"], w["selection"]
        print(f"  textorigin run {r['run']:02d} field {r['field']}: {'ok' if r['ok'] else 'FAIL ' + '; '.join(r['why'])} first-ink mac={m['firstInkX']} win={w['firstInkX']} y(top/baseline) mac={m['firstInkY']}/{m['baselineY']} win={w['firstInkY']}/{w['baselineY']}"
              + (f" selection mac x={sm['startX']} {tuple(sm['colour'])} win x={sw['startX']} {tuple(sw['colour'])}" if sm and sw else "") + (f" first-ink delta win-mac={r['firstInkDeltaWinMinusMacPx']:+d} range={r['firstInkRangePx']} scan={r['scanInteriorPx']}" if r["firstInkDeltaWinMinusMacPx"] is not None else "") + (f" caret win x={w['caretX']}" if w["caretX"] else "") + (f" caret mac insertion x={m['caretXpx']}" if m.get("caretXpx") is not None else ""))
    d = Counter((r["windows"]["firstInkX"] - r["mac"]["firstInkX"]) for r in rows if "mac" in r and r["mac"]["firstInkX"] is not None and r["windows"]["firstInkX"] is not None)
    print(f"textorigin checks={len(rows)} pass={len(rows) - bad} fail={bad} first-ink delta (win-mac px): {dict(sorted(d.items()))} allowed range {rows[0]['firstInkRangePx'] if rows else None} scanInteriorPx={margin}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
