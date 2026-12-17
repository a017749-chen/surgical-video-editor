"""Pick a ~10-min highlight in the surgeon's own style.

Style (measured from the surgeon's PowerDirector project of a 2-h S9 case):
~50 clips of 2-39 s (median ~9 s), all 1x speed, original audio, hard cuts,
no titles, chronological, later operative phase sampled about twice as densely,
ending on the ICG check of the cut surface.

Method: key events seen on the contact sheets are kept as `must`, `keep`, or
paired `vessel` (clip + cut) entries; the rest of the target length is filled by
splitting the weighted operative time into even bins and taking the most active
few seconds of each bin (1 Hz motion from keyframe_prep), skipping drapes,
dark/overexposed frames and `skip` ranges.

plan.txt, one item per line (`#` starts a comment, also at line end):
  span|vid|start|end|weight[|cliplen]
        window to sample; weight = density (e.g. 0.3 prep, 2 transection).
        cliplen (s) = fill-clip length for this window, e.g. 35 for anastomosis /
        suturing so the stitch sequence stays continuous; default --avg (short clips)
  must|vid|start|end|label[|speed]          always kept; a non-empty label becomes a YouTube chapter;
                                              optional speed multiplier (e.g. 1.5 for complete suturing)
  keep|vid|start|end|label[|speed]          same as must, for the key technique named in the title or
                                              complete suturing/repair: one long uncut segment (minutes are fine)
  vessel|vid|clip_a|clip_b|cut_a|cut_b|label  paired clip + cut jump-cut, sharing one chapter
  skip|vid|start|end                          never used (gauze, smoke, lens, out of body)

The surgeon's library: resection steps median ~9 s; anastomosis 20-35 s;
the titled technique kept uncut (e.g. a 6.8-min Glissonean pedicle dissection).

    python -m svedit.highlight_pick work/ plan.txt segments.txt --target 630
    python -m svedit.highlight_pick work/ plan.txt segments.txt --preset major-liver

Presets (--preset, derived from the surgeon's YouTube channel):
  technique     3-7 min  (target 300s, avg 10s)  single approach / vessel control
  minor-liver   4-7 min  (target 360s, avg 10s)  partial / minor hepatectomy
  major-liver   6.5-12m  (target 570s, avg 10s)  major / complex hepatectomy
  anastomosis   8-10.5m  (target 540s, avg 25s, default cliplen 25s)  reconstruction
  short         2-4 min  (target 180s, avg 10s)  minor procedure / short clip

Always review the picks (python -m svedit.review_sheets clips / vessels ...)
and add skips: motion picks camera moves in/out of the body and gauze handling.
"""
import argparse
import csv
import math
import sys
from pathlib import Path

import numpy as np

VESSEL_KEYWORDS = (
    "血管", "靜脈", "動脈", "肝門", "鞘蒂", "脈管", "膽囊管", "夾閉", "切斷", "切割",
    "glisson", "portal", "hepatic vein", "vein", "artery",
    "hem-o-lok", "hemolok", "clip", "stapler", "endo-gia",
)

PRESETS = {
    "technique":   dict(target=300, avg=10, default_clen=None),
    "minor-liver": dict(target=360, avg=10, default_clen=None),
    "major-liver": dict(target=570, avg=10, default_clen=None),
    "anastomosis": dict(target=540, avg=25, default_clen=25),
    "short":       dict(target=180, avg=10, default_clen=None),
}


def is_vessel_label(label: str) -> bool:
    """Return True if label refers to vessel clipping, stapling, or transection."""
    low = label.lower()
    return any(k in low for k in VESSEL_KEYWORDS)


def _parse_speed(raw: str, line: str) -> float | None:
    """Parse optional playback speed multiplier from a plan line."""
    s = raw.strip()
    if not s:
        return None
    try:
        sp = float(s)
    except ValueError as exc:
        raise ValueError(f"invalid speed {s!r}: {line.strip()}") from exc
    if not math.isfinite(sp) or sp <= 0:
        raise ValueError(f"speed must be finite and > 0, got {s!r}: {line.strip()}")
    return sp


def read_plan(path):
    spans, musts, skips, vessels, keeps = [], [], [], [], []
    with open(path, encoding="utf-8-sig") as fh:
        for line in fh:
            p = line.split("#")[0].strip().split("|")   # allows trailing comments
            if not p[0] or p[0].startswith("#"):
                continue
            if p[0] == "span":
                clen = float(p[5]) if len(p) > 5 and p[5] else None
                spans.append((int(p[1]), float(p[2]), float(p[3]), float(p[4]), clen))
            elif p[0] == "must":
                sp = _parse_speed(p[5], line) if len(p) > 5 else None
                musts.append((int(p[1]), float(p[2]), float(p[3]), p[4] if len(p) > 4 else "", sp))
            elif p[0] == "keep":
                sp = _parse_speed(p[5], line) if len(p) > 5 else None
                keeps.append((int(p[1]), float(p[2]), float(p[3]), p[4] if len(p) > 4 else "", sp))
            elif p[0] == "vessel":
                v, ca, cb, xa, xb = int(p[1]), float(p[2]), float(p[3]), float(p[4]), float(p[5])
                if cb <= ca or xb <= xa:
                    raise ValueError(f"invalid vessel range: {line.strip()}")
                vessels.append((v, ca, cb, xa, xb, p[6] if len(p) > 6 else ""))
            elif p[0] == "skip":
                skips.append((int(p[1]), float(p[2]), float(p[3])))
    return spans, musts, skips, vessels, keeps


def motion_scores(work, vids, spans, skips):
    with open(work / "stats.csv", encoding="utf-8-sig") as fh:
        stats = list(csv.DictReader(fh))
    score = {}
    for v in vids:
        raw = np.fromfile(work / f"m{v}.raw", np.uint8).reshape(-1, 45, 80).astype(np.int16)
        m = np.abs(np.diff(raw, axis=0)).mean(axis=(1, 2))
        n = len(m)
        bright = raw.mean(axis=(1, 2))[1:]
        m = np.minimum(m, np.percentile(m, 97))          # camera whips should not dominate
        m = np.convolve(m, np.ones(5) / 5, "same")
        wt = np.zeros(n)
        for vv, a, b, k, _ in spans:
            if vv == v:
                wt[int(a):min(n, int(b))] = k
        for t in np.where((bright > 165) | (bright < 18))[0]:
            wt[max(0, t - 6):t + 6] = 0
        for vv, a, b in skips:
            if vv == v:
                wt[int(a):min(n, int(b))] = 0
        for r in stats:                                  # drapes / out of body / dark
            if int(r["vid"]) != v:
                continue
            t = int(r["t"])
            drape = float(r["green"]) >= 0.3 and float(r["neon"]) < 0.03   # ICG is green too
            if drape or float(r["bright"]) < 25 or float(r["bright"]) > 200:
                wt[max(0, t - 8):t + 8] = 0
        score[v] = m * wt
    return score


def pick(score, spans, musts, target, avg, vessels=(), keeps=(), default_clen=None):
    clips = [
        (item[0], item[1], item[2], item[3], item[4] if len(item) > 4 else None)
        for item in musts
    ]
    clips.extend(
        (item[0], item[1], item[2], item[3], item[4] if len(item) > 4 else None)
        for item in keeps
    )
    for v, a, b, _, _ in clips:
        score[v][max(0, int(a) - 20):int(b) + 20] = 0
    for v, ca, cb, xa, xb, lab in vessels:
        if xa <= cb + 2.0:
            clips.append((v, min(ca, xa), max(cb, xb), lab, None))
        else:
            clips.append((v, ca, cb, lab, None))
            clips.append((v, xa, xb, "", None))
        score[v][max(0, int(min(ca, xa)) - 15):int(max(cb, xb)) + 15] = 0

    total = sum((b - a) / (sp if sp else 1.0) for v, a, b, _, sp in clips)
    weight = sum((b - a) * k for v, a, b, k, _ in spans)
    if spans and weight > 0 and total < target:
        budget = max(avg, target - total)              # seconds left for fill clips
        nfill = max(1, int(budget / avg))
        for v, a0, b0, k, clen in spans:
            eff_clen = clen if clen is not None else default_clen
            # each span gets a share of the budget by weighted length, cut into clips of its own length
            share = (b0 - a0) * k / weight
            nb = max(1, round(share * budget / eff_clen) if eff_clen else round(share * nfill))
            edges = np.linspace(a0, b0, nb + 1)
            s = score[v]
            for i in range(nb):
                lo, hi = int(edges[i]), min(len(s), int(edges[i + 1]))
                if hi - lo < 8 or s[lo:hi].max() <= 0:
                    continue
                t = lo + int(s[lo:hi].argmax())
                if eff_clen:                           # long continuous clip around the peak,
                    L = int(eff_clen)                  # grown only over usable seconds (s > 0)
                    a, b = t, t + 1
                    while a > lo and s[a - 1] > 0 and t - a < L // 3:
                        a -= 1
                    while b < hi and s[b] > 0 and b - a < L:
                        b += 1
                    while a > lo and s[a - 1] > 0 and b - a < L:
                        a -= 1
                    if b - a >= 5:
                        clips.append((v, a, b, "", None))
                        total += b - a
                    continue
                thr = 0.6 * s[t]
                a = b = t
                while a > lo and s[a - 1] > thr and t - a < 5:
                    a -= 1
                while b < hi - 1 and s[b + 1] > thr and b - t < 9:
                    b += 1
                if b - a < 7:
                    a, b = max(lo, t - 4), min(hi - 1, t + 5)
                clips.append((v, a, b + 1, "", None))
                total += b + 1 - a
    clips.sort(key=lambda c: (c[0], c[1]))
    return clips, total


def chapters(clips):
    out, pos = [], 0.0
    for clip in clips:
        a, b, lab = clip[1], clip[2], clip[3]
        sp = clip[4] if len(clip) > 4 and clip[4] else 1.0
        sec = int(round(pos))
        if lab and not (out and (out[-1][1] == lab or sec - out[-1][0] < 10)):
            out.append((sec, lab))
        pos += (float(b) - float(a)) / sp
    if not out or out[0][0] > 0:
        out.insert(0, (0, "手術開始"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("work", type=Path, help="folder from keyframe_prep + contact_sheets")
    ap.add_argument("plan", type=Path)
    ap.add_argument("out", type=Path, help="segments.txt for svedit.render (labels empty = no titles)")
    ap.add_argument("--preset", choices=sorted(PRESETS),
                    help="channel style preset (sets default --target and --avg; explicit flags override)")
    ap.add_argument("--target", type=float, default=None, help="seconds (default 630 = 10.5 min, or preset default)")
    ap.add_argument("--avg", type=float, default=None, help="average fill-clip length in seconds (default 12, or preset default)")
    ap.add_argument("--chapters", type=Path, help="default: chapters.txt next to OUT")
    args = ap.parse_args()

    if args.preset:
        p = PRESETS[args.preset]
        target = p["target"] if args.target is None else args.target
        avg = p["avg"] if args.avg is None else args.avg
        default_clen = p["default_clen"]
    else:
        target = 630.0 if args.target is None else args.target
        avg = 12.0 if args.avg is None else args.avg
        default_clen = None

    spans, musts, skips, vessels, keeps = read_plan(args.plan)
    for v, a, b, lab, *_ in musts:
        if is_vessel_label(lab):
            print(
                f"[warn] single-segment vessel must (verify both clip & cut are included, "
                f"or use vessel|vid|clip_a|clip_b|cut_a|cut_b|label): v{v} {int(a)}-{int(b)} {lab}",
                file=sys.stderr,
            )
    vids = sorted(
        {s[0] for s in spans} | {m[0] for m in musts} | {k[0] for k in keeps} | {vv[0] for vv in vessels}
    )
    score = motion_scores(args.work, vids, spans, skips)
    clips, total = pick(score, spans, musts, target, avg, vessels=vessels, keeps=keeps, default_clen=default_clen)

    with open(args.out, "w", encoding="utf-8") as f:
        for v, a, b, _, sp in clips:
            if sp is not None and abs(sp - 1.0) >= 1e-6:
                f.write(f"{v}|{int(a)}|{int(b)}||{sp:g}\n")
            else:
                f.write(f"{v}|{int(a)}|{int(b)}|\n")
    chap = args.chapters or args.out.with_name("chapters.txt")
    with open(chap, "w", encoding="utf-8") as f:
        for p, lab in chapters(clips):
            f.write(f"{p // 60}:{p % 60:02d} {lab}\n")
    print(f"{len(clips)} clips, {total:.0f} s ({len(musts)} must, {len(keeps)} keep, {len(vessels)} vessel); "
          f"chapters -> {chap}")


if __name__ == "__main__":
    main()
