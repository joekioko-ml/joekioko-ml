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
    ("projects.svg.j2", "projects.svg"),
    ("footer.svg.j2", "footer.svg"),
)


def _wave_height(nx: float, ny: float, phase: float) -> float:
    """Compute a smooth dual-harmonic wave height with radial falloff."""
    radial_dist = math.hypot(nx - 0.5, ny - 0.5)
    envelope = math.exp(-1.4 * radial_dist * radial_dist)
    primary = math.sin(nx * math.tau * 1.45 - phase) * math.cos(ny * math.tau * 0.9 + phase * 0.5)
    secondary = 0.45 * math.sin((nx + ny) * math.tau * 1.15 - phase * 1.0)
    return (primary + secondary) * envelope


def _project_isometric(
    x: float,
    y: float,
    z: float,
    origin_x: float,
    origin_y: float,
    scale_x: float,
    scale_y: float,
    scale_z: float,
    cos_a: float,
    sin_a: float,
) -> tuple[float, float]:
    """Project 3D surface coordinates into 2D isometric screen space."""
    iso_x = (x - y) * cos_a
    iso_y = (x + y) * sin_a
    screen_x = origin_x + iso_x * scale_x
    screen_y = origin_y + iso_y * scale_y - z * scale_z
    return (round(screen_x, 1), round(screen_y, 1))


def _points_to_path(points: list[tuple[float, float]]) -> str:
    """Convert an ordered sequence of (x, y) coordinates into an SVG path string."""
    if not points:
        return ""
    head = f"M{points[0][0]:.1f},{points[0][1]:.1f}"
    tail = " ".join(f"L{x:.1f},{y:.1f}" for x, y in points[1:])
    return f"{head} {tail}" if tail else head


def build_isometric_wave(
    cols: int = 14,
    rows: int = 10,
    origin_x: float = 676.0,
    origin_y: float = 118.0,
    scale_x: float = 14.4,
    scale_y: float = 8.2,
    scale_z: float = 17.0,
    iso_angle_deg: float = 30.0,
    phase_steps: int = 4,
    phase_offset: float = 0.0,
) -> dict[str, Any]:
    """Generate parametric 3D isometric wireframe wave geometry for header.svg.j2."""
    angle = math.radians(iso_angle_deg)
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)

    phases = [phase_offset + (math.tau * step / phase_steps) for step in range(phase_steps)]
    half_cols = (cols - 1) / 2.0
    half_rows = (rows - 1) / 2.0

    def sample_grid(phase: float) -> list[list[tuple[float, float, float]]]:
        grid: list[list[tuple[float, float, float]]] = []
        for r in range(rows):
            ny = r / max(rows - 1, 1)
            row_pts: list[tuple[float, float, float]] = []
            for c in range(cols):
                nx = c / max(cols - 1, 1)
                x = c - half_cols
                y = r - half_rows
                z = _wave_height(nx, ny, phase)
                sx, sy = _project_isometric(
                    x, y, z, origin_x, origin_y, scale_x, scale_y, scale_z, cos_a, sin_a
                )
                row_pts.append((sx, sy, z))
            grid.append(row_pts)
        return grid

    grids = [sample_grid(p) for p in phases]

    # Longitudinal wireframe lines (varying column across each row)
    u_lines: list[dict[str, Any]] = []
    for r in range(rows):
        paths = [_points_to_path([(p[0], p[1]) for p in g[r]]) for g in grids]
        closed_loop = paths + [paths[0]]
        depth = r / max(rows - 1, 1)
        u_lines.append(
            {
                "index": r,
                "d": paths[0],
                "d_values": ";".join(closed_loop),
                "depth": round(depth, 3),
                "opacity": round(0.18 + 0.52 * depth, 3),
                "stroke_width": round(0.8 + 0.45 * depth, 2),
            }
        )

    # Transverse wireframe lines (varying row along each column)
    v_lines: list[dict[str, Any]] = []
    for c in range(cols):
        paths = [_points_to_path([(g[r][c][0], g[r][c][1]) for r in range(rows)]) for g in grids]
        closed_loop = paths + [paths[0]]
        depth = c / max(cols - 1, 1)
        v_lines.append(
            {
                "index": c,
                "d": paths[0],
                "d_values": ";".join(closed_loop),
                "depth": round(depth, 3),
                "opacity": round(0.14 + 0.36 * (1.0 - abs(depth - 0.5) * 1.4), 3),
                "stroke_width": round(0.75 + 0.25 * depth, 2),
            }
        )

    # Highlighted intersection nodes on a clean sub-lattice for subtle motion
    nodes: list[dict[str, Any]] = []
    for r in range(1, rows - 1, 2):
        for c in range(1, cols - 1, 3):
            sx0, sy0, z0 = grids[0][r][c]
            cx_frames = [g[r][c][0] for g in grids] + [sx0]
            cy_frames = [g[r][c][1] for g in grids] + [sy0]
            z_norm = max(0.0, min(1.0, (z0 + 1.45) / 2.9))
            nodes.append(
                {
                    "cx": sx0,
                    "cy": sy0,
                    "cx_values": ";".join(f"{val:.1f}" for val in cx_frames),
                    "cy_values": ";".join(f"{val:.1f}" for val in cy_frames),
                    "r": round(1.5 + 1.1 * z_norm, 2),
                    "opacity": round(0.35 + 0.55 * z_norm, 3),
                    "z_norm": round(z_norm, 3),
                }
            )

    return {
        "u_lines": u_lines,
        "v_lines": v_lines,
        "nodes": nodes,
        "meta": {
            "cols": cols,
            "rows": rows,
            "origin_x": origin_x,
            "origin_y": origin_y,
            "phase_steps": phase_steps,
        },
    }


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
    """Render all configured SVG templates into profile-readme/assets/."""
    profile = load_profile()
    env = create_jinja_env()
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)

    last_build = datetime.now(timezone.utc).strftime("%Y-%m-%d UTC")
    wave = build_isometric_wave()

    context: dict[str, Any] = {
        **profile,
        "profile": profile,
        "last_build": last_build,
        "wave": wave,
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
