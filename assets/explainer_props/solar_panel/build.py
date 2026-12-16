"""Library explainer prop: solar panel on a post with a concrete foot, faces -Y, 2.4 m tall.
Parts: foot, post, frame, blue cell face with grid lines, a small yellow sun-sensor knob.
Built with asset-forge's build_kit (imported read-only via AF_KIT)."""
import os
import sys

sys.path.insert(0, os.environ["AF_KIT"])
import build_kit as k  # noqa: E402


def build():
    k.reset()
    cell = k.flat("solar_cell", "#1b3f7a", rough=0.2, metal=0.2)
    line = k.flat("solar_line", "#9fb8d8", rough=0.3)
    frame = k.flat("solar_frame", "#cfd5da", rough=0.35, metal=0.5)
    base = k.flat("solar_base", "#8f949a", rough=0.85)
    k.box("foot", (1.0, 0.8, 0.12), (0, 0.15, 0.06), base, bevel=0.02)
    k.box("post", (0.14, 0.14, 1.0), (0, 0.15, 0.62), frame, bevel=0.02)
    k.box("frame", (2.0, 0.10, 1.28), (0, 0, 1.78), frame, bevel=0.03)
    k.box("face", (1.9, 0.02, 1.18), (0, -0.056, 1.78), cell, bevel=0.005)
    for i in range(1, 6):
        k.box(f"vline{i}", (0.015, 0.012, 1.18), (-0.95 + i * 0.3167, -0.068, 1.78), line, bevel=0.002)
    for i in range(1, 4):
        k.box(f"hline{i}", (1.9, 0.012, 0.015), (0, -0.068, 1.19 + i * 0.295), line, bevel=0.002)
    return k.join_all("solar_panel")


if __name__ == "__main__":
    k.run(build)
