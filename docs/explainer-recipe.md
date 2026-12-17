# Explainer recipe (toon): same quality, fewer tokens

Read this + `docs/real-story-schema.md`. That is enough to write a story: don't read `toon.py`, `real.py`, `kit.py`,
`assemble.py` or asset-forge's `build_kit.py` in full unless something breaks (grep the one function instead).

Measured on `what-if-every-bee-vanished` (2026-12-16, Opus 5.5, API list prices): first version $7.39, feedback round
(studies, new sfx, re-render) $2.85. Output tokens cost 100x a cached read, so writing a file twice is the expensive
mistake; looking at pictures is cheap. Never save by skipping checks.

## Where not to save
Fact checks, test views of every new prop, the full stills sheet, the motion check after the final, detailed models.

## Steps
1. Idea + facts: web searches in one batch. Save open-access papers' first pages for `source` cards from the start
   (the bee video got them in a second round, which cost an extra full render).
2. Props: list `assets/explainer_props/*/meta.json` first and reuse. Only build what the library lacks, on `parts.py`.
3. Write files with the Write tool, one prop per file. Never put a long script in a Bash command: Windows rejects it
   (44k characters, rewritten in full). If a Write is refused, send ONE small file to learn the reason before
   re-sending the big ones.
4. Throwaway test story, all new props on one contact sheet, 2+ angles each. Discard it.
5. Write `story.json` through a small Python generator (helpers for repeated props). For the format, read 2-3 shots of
   an existing story with Python, not the whole file (40-65 KB).
6. `run.py voice` BEFORE stills; time moves, sfx and cards to the word starts in `build/timeline.json`.
7. `run.py stills`, one contact sheet, fix everything in one pass, then `--shots` for the changed shots only.
8. Before the final: show the user the stills sheet, the script and `_sfx_plan` in one message and collect changes, so
   the final is rendered once.
9. `run.py make <story> --final` in the background (~10 min), then the motion check (first 2.4 s, one frame per second).
10. New story = new session (`/clear`): everything in the session is re-read on every step.

## Helper signatures
`assets/explainer_props/parts.py` (import as the other props do; see `bee/build.py` for the header):
- `M(loc, rot, scale)` matrix; `to(normal, loc)`; `move_since(mark, mat)` with mark = `len(k.PARTS)`
- `ell(name, c, r, mat, rot, u, v, mat2, pick)` ellipsoid; `smooth(pts, n)` curve; `round_prof(prof, n)`
- `lathe(name, [(r, z)], mat, c, segs, wob)`; `tube(name, pts, r, mat, segs, r_end)`
- `leaf(name, length, width, mat, at, curl, thick, point, vein, ring)`
- `flower(kind, base, h, lean, face, size, leaves, seed)`

asset-forge `build_kit` as `k` (flat colours only for explainers):
- `k.flat(name, color, rough, metal, glow)`; `k.box(name, size, loc, mat, bevel, rot_z)` (loc is baked into the mesh)
- `k.loft(name, sections, mat, ring, power, bevel, axis)`; `k.horn(name, pts, mat, w, d, up, tip_w, w_end, d_end)`
- `k.eye(name, centre, r, ball, iris, pupil, look, ...)`; `k.ring(name, loc, radius, thick, mat, axis, segs)`
- `k.stud(name, loc, normal, mat, r, h, segs)`; `k.rivet(name, loc, normal, mat, r)`
- `k.seg(n)`, `k.mark()` / `k.turn(since, pivot, rot)`, `k.join_all(name)`, `k.run(build)`
