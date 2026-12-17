# AGENTS.md — surgical-video-editor

Any AI agent editing code or cutting surgical videos in this repository MUST follow [`docs/CHANNEL_STYLE.md`](docs/CHANNEL_STYLE.md) (derived from the surgeon's YouTube channel `@changgungmemorialhospitalk672`).

## Core Rules

1. **Choose the matching `--preset`** in `python -m svedit.highlight_pick`:
   - `technique` (3–7 min), `minor-liver` (4–7 min), `major-liver` (6.5–12 min), `anastomosis` (8–10.5 min, 25s clips), `short` (2–4 min).
2. **Minimalist output (2021–2024 standard)**: single video track + original audio, hard cuts, 1x speed (or `render --speed 1.5` for long reconstruction). No intro card, outro slide, watermark/logo, subtitles/burn-in titles, arrows, transition effects, or background music unless explicitly requested for a conference talk.
3. **Chronological & clean boundaries**: start directly in the operative field (`0:00`, no trocar placement); end on the last meaningful step (cut surface, ICG check, completed anastomosis). Never leave drapes, specimen bag retrieval, or out-of-body frames (`green_check` + `review_sheets every`).
4. **Major vessels (`porta hepatis` / `Glisson` / `hepatic vein`)**:
   - Use `vessel|vid|clip_a|clip_b|cut_a|cut_b|label` (~8–15s clip -> jump cut to ~8–15s transection).
   - **Hem-o-lok clips are white** in these videos — never rely on color detectors; verify every vessel entry with `review_sheets window` (`--step 2`) and `review_sheets vessels`.
5. **Titled technique & anastomoses**: use `keep` (uncut) for the technique named in the title, and `--preset anastomosis` (or `span` 6th column `20`–`35`s) for suturing/reconstruction. Split two-stage operations (e.g., Whipple) into `(Resection)` and `(Reconstruction)`.
6. **Key step first**: before writing a plan, name the procedure's defining step (e.g. TEP/TAPP: hernia sac dissection; HJ: the anastomosis) and mark its full start–end on dense sheets. It must fill ~40–50% of the final cut with 8–10+ clips spread evenly from start to finish — give it its own `span` at 3–5x weight (`cliplen` 15) plus unlabeled `must`s every 2–3 source minutes, and raise `--target` rather than drop it. Check the chapter share before rendering (see `docs/CHANNEL_STYLE.md` §三).
7. **Privacy (PHI) & Git hygiene**: never commit `.mp4`, `.jpg`, `.pds`, or patient files. Before sending contact sheets to a cloud model, inspect whether an older OR capture sidebar (`ID:` / `Name:` / date) or filename contains PHI and mask it if needed.
8. **Verification**: run `python -m svedit.doctor` on new setups and confirm anatomical/step labels with the surgeon before publishing.
