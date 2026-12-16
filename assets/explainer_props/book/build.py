"""Library explainer prop: hardback journal lying flat, 0.24 m (x) by 0.18 m (y), 0.05 m thick, spine toward -Y.
Story model "variant" 0-3 (env AF_VARIANT) = cover colour. Parts: cover boards with rounded edges, cream page block
with fine page lines on three sides, a spine band, a cover emblem stripe + circle (no text), a ribbon bookmark.
Built with asset-forge's build_kit (imported read-only via AF_KIT)."""
import os
import sys

sys.path.insert(0, os.environ["AF_KIT"])
import build_kit as k  # noqa: E402

V = int(os.environ.get("AF_VARIANT", "0")) % 4
COVER = ["#1f5f99", "#b5442f", "#2f7a5a", "#6a3f8f"][V]


def build():
    k.reset()
    cover, spine = k.flat("b_cover", COVER, rough=0.55), k.flat("b_spine", "#e0b94a", rough=0.4, metal=0.5)
    pages, line = k.flat("b_pages", "#f6f0dc", rough=0.8), k.flat("b_line", "#d6cdb0", rough=0.8)
    ribbon, mark = k.flat("b_ribbon", "#d62828", rough=0.6), k.flat("b_mark", "#f3e7c0", rough=0.5)
    k.box("board_bottom", (0.24, 0.18, 0.006), (0, 0, 0.003), cover, bevel=0.002)
    k.box("board_top", (0.24, 0.18, 0.006), (0, 0, 0.047), cover, bevel=0.002)
    k.box("spine", (0.24, 0.012, 0.050), (0, -0.087, 0.025), cover, bevel=0.004)
    k.box("spine_band1", (0.244, 0.014, 0.006), (0, -0.088, 0.035), spine, bevel=0.0015)
    k.box("spine_band2", (0.244, 0.014, 0.006), (0, -0.088, 0.015), spine, bevel=0.0015)
    k.box("pages", (0.228, 0.168, 0.038), (0.002, 0.004, 0.025), pages, bevel=0.002)
    for i in range(1, 8):                                            # page lines on the fore-edge and ends
        k.box(f"pl{i}", (0.002, 0.169, 0.0012), (0.114, 0.004, 0.006 + i * 0.0045), line, bevel=0.0002)
    k.box("emblem_bar", (0.14, 0.02, 0.002), (0, 0.04, 0.0505), mark, bevel=0.0005)
    k.stud("emblem", (0, -0.01, 0.050), (0, 0, 1), mark, r=0.030, h=0.002, segs=24)
    k.box("ribbon", (0.012, 0.05, 0.0015), (0.07, 0.108, 0.026), ribbon, bevel=0.0004)
    return k.join_all("book")


if __name__ == "__main__":
    k.run(build)
