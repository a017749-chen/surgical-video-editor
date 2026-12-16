"""Read the clip list out of a CyberLink PowerDirector project (.pds).

Use it to learn a surgeon's own cut (clip lengths, speed, order) or to reuse
their picks as `must` clips. Times in .pds are 100-ns units; the timeline
project may be HTML-escaped inside the outer XML. Only video file names are
printed, never the full source paths (they can contain patient names).

    python -m svedit.pds_clips project.pds                 # summary + clip table
    python -m svedit.pds_clips project.pds -o ref.segments.txt
Video numbers follow the sorted names of the files the clips use (ch1_video_01 -> 1, ...).
"""
import argparse
import html
import re
import statistics
from pathlib import PureWindowsPath

ATTR = re.compile(r'(\w+)="([^"]*)"')


def read_clips(path):
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        text = fh.read()
    if "&lt;" in text:
        text = html.unescape(text)
    srcs = {}
    for tag in re.findall(r"<VIDEOOBJECT\b([^>]*)>", text):
        a = dict(ATTR.findall(tag))
        if "ID" in a and "SRC" in a:
            srcs[a["ID"]] = PureWindowsPath(a["SRC"]).name
    tags = [dict(ATTR.findall(t)) for t in re.findall(r"<CLIP\b([^>]*)>", text)]
    tags = [a for a in tags if "MEDIASTART" in a and a.get("IDREF") in srcs]
    names = sorted({srcs[a["IDREF"]] for a in tags})   # library also holds sample media
    seen, clips = set(), []
    for a in tags:
        key = (a["START"], a["MEDIASTART"], a["IDREF"])
        if key in seen:                       # projects often store the track twice
            continue
        seen.add(key)
        name = srcs[a["IDREF"]]
        start, stop = int(a["START"]) / 1e7, int(a["STOP"]) / 1e7
        ms, me = int(a["MEDIASTART"]) / 1e7, int(a["MEDIASTOP"]) / 1e7
        clips.append(dict(vid=names.index(name) + 1, name=name, start=start, stop=stop,
                          ms=ms, me=me, speed=(me - ms) / (stop - start) if stop > start else 0))
    clips.sort(key=lambda c: c["start"])
    return clips, names


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pds")
    ap.add_argument("-o", "--out", help="write vid|start|end| segments")
    args = ap.parse_args()
    clips, names = read_clips(args.pds)
    if not clips:
        raise SystemExit("no clips found")
    durs = [c["stop"] - c["start"] for c in clips]
    print("videos:", ", ".join(f"{i}={n}" for i, n in enumerate(names, 1)))
    print(f"{len(clips)} clips, total {sum(durs) / 60:.1f} min, length {min(durs):.1f}-{max(durs):.1f} s "
          f"(median {statistics.median(durs):.1f}), speed {min(c['speed'] for c in clips):.2f}-"
          f"{max(c['speed'] for c in clips):.2f}x")
    for c in clips:
        print(f"{c['start'] / 60:6.2f} min  v{c['vid']} {c['ms']:8.1f}-{c['me']:8.1f}  ({c['stop'] - c['start']:.1f} s)")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            for c in clips:
                f.write(f"{c['vid']}|{c['ms']:.1f}|{c['me']:.1f}|\n")


if __name__ == "__main__":
    main()
