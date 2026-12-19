#!/usr/bin/env python3
"""Compile static animated GitHub Profile SVGs from JSON data and Jinja2 templates."""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT_DIR / "data" / "profile.json"
TEMPLATES_DIR = ROOT_DIR / "templates"
ASSETS_DIR = ROOT_DIR / "assets"

TEMPLATES: tuple[tuple[str, str], ...] = (
    ("header.svg.j2", "header.svg"),
    ("wave-footer.svg.j2", "wave-footer.svg"),
)


def _sine_curve_points(
    x_start: float,
    x_end: float,
    steps: int,
    baseline_y: float,
    amplitude: float,
    wavelength: float,
    phase_rad: float,
    harmonic_amp: float = 0.0,
    harmonic_mult: float = 2.0,
    harmonic_phase: float = 0.0,
) -> list[tuple[float, float]]:
    """Sample a smooth sine wave (with optional second harmonic) across [x_start, x_end]."""
    points: list[tuple[float, float]] = []
    span = x_end - x_start
    for i in range(steps + 1):
        x = x_start + (span * i / steps)
        theta = (math.tau * x / wavelength) + phase_rad
        y = baseline_y + amplitude * math.sin(theta)
        if harmonic_amp:
            y += harmonic_amp * math.sin(theta * harmonic_mult + harmonic_phase)
        points.append((round(x, 1), round(y, 1)))
    return points


def _points_to_line_path(points: list[tuple[float, float]]) -> str:
    """Convert ordered (x, y) coordinates into an open SVG line path."""
    if not points:
        return ""
    head = f"M{points[0][0]:.1f},{points[0][1]:.1f}"
    tail = " ".join(f"L{x:.1f},{y:.1f}" for x, y in points[1:])
    return f"{head} {tail}" if tail else head


def _points_to_area_path(points: list[tuple[float, float]], bottom_y: float) -> str:
    """Convert ordered (x, y) coordinates into a closed SVG area path down to bottom_y."""
    if not points:
        return ""
    line = _points_to_line_path(points)
    return f"{line} L{points[-1][0]:.1f},{bottom_y:.1f} L{points[0][0]:.1f},{bottom_y:.1f} Z"


def build_header_waves() -> list[dict[str, Any]]:
    """Build subtle accent sine lines for the bottom of assets/header.svg (840x165)."""
    configs = [
        {"baseline_y": 144.0, "amp": 5.5, "wavelength": 420.0, "phase": 0.0, "opacity": 0.55, "width": 1.4, "delay": 0.0},
        {"baseline_y": 147.0, "amp": 4.2, "wavelength": 280.0, "phase": 1.4, "opacity": 0.40, "width": 1.1, "delay": 1.1},
        {"baseline_y": 150.0, "amp": 3.0, "wavelength": 420.0, "phase": 2.8, "opacity": 0.30, "width": 0.9, "delay": 2.2},
    ]
    lines: list[dict[str, Any]] = []
    for idx, cfg in enumerate(configs):
        pts = _sine_curve_points(
            x_start=0.0,
            x_end=840.0,
            steps=96,
            baseline_y=cfg["baseline_y"],
            amplitude=cfg["amp"],
            wavelength=cfg["wavelength"],
            phase_rad=cfg["phase"],
        )
        lines.append(
            {
                "index": idx,
                "d": _points_to_line_path(pts),
                "opacity": cfg["opacity"],
                "stroke_width": cfg["width"],
                "delay": cfg["delay"],
            }
        )
    return lines


def build_footer_waves() -> list[dict[str, Any]]:
    """Build seamless multi-layer filled sine waves for assets/wave-footer.svg (840x110).

    Each wave spans [-840, 1680] with exact period divisors of 840 so CSS translateX
    drifting loops seamlessly with zero edge gaps.
    """
    configs = [
        {
            "id": "wave-layer-back",
            "baseline_y": 46.0,
            "amp": 16.0,
            "wavelength": 840.0,
            "phase": 0.4,
            "harmonic_amp": 5.0,
            "harmonic_mult": 2.0,
            "harmonic_phase": 1.1,
            "opacity": 0.34,
            "duration": 18.0,
            "grad_id": "wave-grad-1",
            "direction": "drift-left",
        },
        {
            "id": "wave-layer-mid",
            "baseline_y": 58.0,
            "amp": 14.0,
            "wavelength": 420.0,
            "phase": 1.8,
            "harmonic_amp": 4.0,
            "harmonic_mult": 2.0,
            "harmonic_phase": 0.3,
            "opacity": 0.52,
            "duration": 13.0,
            "grad_id": "wave-grad-2",
            "direction": "drift-right",
        },
        {
            "id": "wave-layer-front",
            "baseline_y": 72.0,
            "amp": 11.0,
            "wavelength": 420.0,
            "phase": 3.4,
            "harmonic_amp": 3.2,
            "harmonic_mult": 3.0,
            "harmonic_phase": 2.2,
            "opacity": 0.78,
            "duration": 10.5,
            "grad_id": "wave-grad-3",
            "direction": "drift-left",
        },
    ]
    layers: list[dict[str, Any]] = []
    for cfg in configs:
        pts = _sine_curve_points(
            x_start=-840.0,
            x_end=1680.0,
            steps=240,
            baseline_y=cfg["baseline_y"],
            amplitude=cfg["amp"],
            wavelength=cfg["wavelength"],
            phase_rad=cfg["phase"],
            harmonic_amp=cfg["harmonic_amp"],
            harmonic_mult=cfg["harmonic_mult"],
            harmonic_phase=cfg["harmonic_phase"],
        )
        layers.append(
            {
                "id": cfg["id"],
                "area_d": _points_to_area_path(pts, bottom_y=112.0),
                "line_d": _points_to_line_path(pts),
                "opacity": cfg["opacity"],
                "duration": cfg["duration"],
                "grad_id": cfg["grad_id"],
                "direction": cfg["direction"],
                "shift_px": int(cfg["wavelength"]),
            }
        )
    return layers


def load_profile(data_path: Path = DATA_FILE) -> dict[str, Any]:
    """Load profile metadata from profile.json."""
    with data_path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def create_jinja_env(templates_dir: Path = TEMPLATES_DIR) -> Environment:
    """Create the Jinja2 environment with autoescaping enabled."""
    return Environment(
        loader=FileSystemLoader(str(templates_dir)),
        autoescape=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )


def generate_all() -> list[Path]:
    """Render all configured SVG templates into assets/."""
    profile = load_profile()
    env = create_jinja_env()
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    last_build = datetime.now(timezone.utc).strftime("%Y-%m-%d UTC")

    context: dict[str, Any] = {
        **profile,
        "profile": profile,
        "last_build": last_build,
        "header_waves": build_header_waves(),
        "footer_waves": build_footer_waves(),
    }

    written: list[Path] = []
    for template_name, output_name in TEMPLATES:
        template = env.get_template(template_name)
        rendered = template.render(**context)
        output_path = ASSETS_DIR / output_name
        output_path.write_text(rendered, encoding="utf-8")
        written.append(output_path)

    return written


def main() -> None:
    outputs = generate_all()
    for path in outputs:
        print(f"Generated {path.relative_to(ROOT_DIR)}")


if __name__ == "__main__":
    main()
