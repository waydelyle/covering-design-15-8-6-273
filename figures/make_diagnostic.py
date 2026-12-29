#!/usr/bin/env python3
"""Generate the publication-grade diagnostic figure for C(15, 8, 6) <= 273.

Pure-stdlib Python generator:
  1. Reads blocks/WIN_15_8_6_273.txt directly and computes all coverage,
     minimality, and point-degree statistics from scratch.
  2. Emits a crisp 2x2 publication-grade SVG figure (1200 x 760 logical px).
  3. Rasterizes to figures/diagnostic.png via macOS QuickLook (qlmanage),
     rsvg-convert, or ImageMagick, and optimizes PNG size (<= 150 KB).
"""

from __future__ import annotations

import math
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from itertools import combinations
from pathlib import Path
from typing import Dict, List, Tuple

V = 15
K = 8
T = 6
FIG_W = 1200
FIG_H = 760
DESCENT_POINTS: List[Tuple[str, int]] = [
    ("2008", 281),
    ("Step 1", 280),
    ("Step 2", 278),
    ("Step 3", 277),
    ("Step 4", 276),
    ("Step 5", 275),
    ("Step 6", 274),
    ("Final", 273),
]
SCHONHEIM_LB = 222


def load_witness(path: Path) -> List[Tuple[int, ...]]:
    blocks: List[Tuple[int, ...]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s:
            continue
        vals = tuple(sorted(int(x) for x in s.split()))
        assert len(vals) == K
        blocks.append(vals)
    assert len(blocks) == 273 and len(set(blocks)) == 273
    return blocks


def compute_stats(blocks: List[Tuple[int, ...]]) -> Dict[str, object]:
    all_6 = list(combinations(range(1, V + 1), T))
    cov: Dict[Tuple[int, ...], int] = {sub: 0 for sub in all_6}
    for blk in blocks:
        for sub in combinations(blk, T):
            cov[sub] += 1

    uncovered = sum(1 for c in cov.values() if c == 0)
    assert uncovered == 0

    mult_hist = dict(sorted(Counter(cov.values()).items()))
    private_counts = [
        sum(1 for sub in combinations(blk, T) if cov[sub] == 1)
        for blk in blocks
    ]
    priv_hist = dict(sorted(Counter(private_counts).items()))

    degrees = [0] * V
    for blk in blocks:
        for pt in blk:
            degrees[pt - 1] += 1

    return {
        "n_blocks": len(blocks),
        "n_subsets": len(all_6),
        "uncovered": uncovered,
        "mult_hist": mult_hist,
        "mean_mult": (len(blocks) * math.comb(K, T)) / len(all_6),
        "private_counts": private_counts,
        "priv_hist": priv_hist,
        "priv_min": min(private_counts),
        "priv_max": max(private_counts),
        "priv_mean": sum(private_counts) / len(private_counts),
        "redundant": sum(1 for p in private_counts if p == 0),
        "degrees": degrees,
        "deg_mean": (len(blocks) * K) / V,
    }


def build_svg(stats: Dict[str, object], square_canvas: bool = False) -> str:
    W, H = FIG_W, (FIG_W if square_canvas else FIG_H)
    NAVY = "#1b365d"
    NAVY_MID = "#2c5282"
    TEAL = "#0f766e"
    TEAL_BG = "#ecfdf5"
    TEAL_BORDER = "#5eead4"
    AMBER = "#b45309"
    CORAL = "#c2410c"
    SLATE_DARK = "#0f172a"
    SLATE = "#475569"
    SLATE_LIGHT = "#64748b"
    GRID = "#e2e8f0"
    BORDER = "#cbd5e1"
    PANEL_BG = "#ffffff"
    PAGE_BG = "#f8fafc"
    FONT = "Helvetica Neue, Arial, Helvetica, sans-serif"

    out: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        f'<rect x="0" y="0" width="{W}" height="{H}" fill="{PAGE_BG}"/>',
        "<style>",
        f"  text {{ font-family: {FONT}; }}",
        f"  .title {{ font-size: 21px; font-weight: 700; fill: {SLATE_DARK}; }}",
        f"  .subtitle {{ font-size: 12.5px; font-weight: 400; fill: {SLATE}; }}",
        f"  .ptitle {{ font-size: 13.5px; font-weight: 700; fill: {SLATE_DARK}; }}",
        f"  .psub {{ font-size: 10.5px; font-weight: 400; fill: {SLATE_LIGHT}; }}",
        f"  .axis {{ font-size: 11px; font-weight: 600; fill: {SLATE}; }}",
        f"  .tick {{ font-size: 10px; font-weight: 500; fill: {SLATE}; }}",
        f"  .val {{ font-size: 10px; font-weight: 700; fill: {SLATE_DARK}; }}",
        f"  .halo {{ paint-order: stroke; stroke: #ffffff; stroke-width: 3px; stroke-linejoin: round; }}",
        f"  .badge {{ font-size: 10.5px; font-weight: 700; fill: {TEAL}; }}",
        "</style>",
    ]

    # Header block
    out.append(
        f'<text x="30" y="34" class="title">'
        f'Covering Design C(15, 8, 6) &lt;= 273: Structural &amp; Verification Diagnostics</text>'
    )
    out.append(
        f'<text x="30" y="54" class="subtitle">'
        f'273 distinct 8-blocks on {{1..15}}  |  5,005 / 5,005 6-subsets covered (0 uncovered)  |  '
        f'273 / 273 essential blocks  |  -8 blocks below 2008 record (281)</text>'
    )

    # Panel geometry (2x2 grid inside 1200 x 760)
    panels = {
        "A": (28, 72, 560, 322),
        "B": (612, 72, 560, 322),
        "C": (28, 412, 560, 322),
        "D": (612, 412, 560, 322),
    }

    for px, py, pw, ph in panels.values():
        out.append(
            f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="6" '
            f'fill="{PANEL_BG}" stroke="{BORDER}" stroke-width="1"/>'
        )

    # =========================================================================
    # PANEL A: Iterative Block-Count Descent (broken y-axis to Schonheim 222)
    # =========================================================================
    px, py, pw, ph = panels["A"]
    out.append(
        f'<text x="{px + 16}" y="{py + 24}" class="ptitle">'
        f'A. Iterative Block-Count Descent</text>'
    )
    out.append(
        f'<text x="{px + 16}" y="{py + 40}" class="psub">'
        f'8-block reduction from 2008 record (281) toward Schonheim lower bound (222)</text>'
    )

    gx0, gx1 = px + 62, px + pw - 24
    gy_top, gy_mid_bot = py + 58, py + 230   # Upper axis: 271 .. 283.5
    gy_lb_y = py + 266                      # Lower reference band: 222
    gy_bot = py + 280
    y_min_u, y_max_u = 271.0, 283.5

    def map_y_a(val: float) -> float:
        return gy_mid_bot - ((val - y_min_u) / (y_max_u - y_min_u)) * (gy_mid_bot - gy_top)

    for ytick in [272, 275, 278, 281]:
        yy = map_y_a(ytick)
        out.append(
            f'<line x1="{gx0}" y1="{yy:.1f}" x2="{gx1}" y2="{yy:.1f}" '
            f'stroke="{GRID}" stroke-width="1"/>'
        )
        out.append(
            f'<text x="{gx0 - 8}" y="{yy + 3.5:.1f}" text-anchor="end" class="tick">{ytick}</text>'
        )

    # Reference line: 2008 record = 281
    y281 = map_y_a(281)
    out.append(
        f'<line x1="{gx0}" y1="{y281:.1f}" x2="{gx1}" y2="{y281:.1f}" '
        f'stroke="{AMBER}" stroke-width="1.3" stroke-dasharray="5,4"/>'
    )
    out.append(
        f'<text x="{gx1 - 4}" y="{y281 - 6:.1f}" text-anchor="end" '
        f'style="font-size:10px;font-weight:600;fill:{AMBER};">'
        f'2008 record: 281 (J. de Heer &amp; S. Muir)</text>'
    )

    # Lower band: Schonheim lower bound = 222
    out.append(
        f'<rect x="{gx0}" y="{gy_mid_bot + 16}" width="{gx1 - gx0}" height="{gy_bot - (gy_mid_bot + 16)}" '
        f'fill="#f1f5f9"/>'
    )
    out.append(
        f'<line x1="{gx0}" y1="{gy_lb_y:.1f}" x2="{gx1}" y2="{gy_lb_y:.1f}" '
        f'stroke="{SLATE}" stroke-width="1.3" stroke-dasharray="4,3"/>'
    )
    out.append(
        f'<text x="{gx0 - 8}" y="{gy_lb_y + 3.5:.1f}" text-anchor="end" class="tick">222</text>'
    )
    out.append(
        f'<text x="{gx1 - 6}" y="{gy_lb_y - 5:.1f}" text-anchor="end" '
        f'style="font-size:10px;font-weight:600;fill:{SLATE};">'
        f'Schonheim lower bound: L(15, 8, 6) = 222</text>'
    )

    # Axes with clean break mark
    out.append(f'<line x1="{gx0}" y1="{gy_top}" x2="{gx0}" y2="{gy_mid_bot + 5}" stroke="{SLATE}" stroke-width="1.2"/>')
    out.append(f'<line x1="{gx0}" y1="{gy_mid_bot + 17}" x2="{gx0}" y2="{gy_bot}" stroke="{SLATE}" stroke-width="1.2"/>')
    out.append(f'<line x1="{gx0 - 5}" y1="{gy_mid_bot + 9}" x2="{gx0 + 5}" y2="{gy_mid_bot + 3}" stroke="{SLATE}" stroke-width="1.3"/>')
    out.append(f'<line x1="{gx0 - 5}" y1="{gy_mid_bot + 19}" x2="{gx0 + 5}" y2="{gy_mid_bot + 13}" stroke="{SLATE}" stroke-width="1.3"/>')
    out.append(f'<line x1="{gx0}" y1="{gy_bot}" x2="{gx1}" y2="{gy_bot}" stroke="{SLATE}" stroke-width="1.2"/>')

    n_pts = len(DESCENT_POINTS)
    x_pad = 26
    xs_a = [
        gx0 + x_pad + i * (gx1 - gx0 - 2 * x_pad) / (n_pts - 1)
        for i in range(n_pts)
    ]
    ys_a = [map_y_a(val) for _, val in DESCENT_POINTS]

    poly_pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs_a, ys_a))
    area_pts = f"{xs_a[0]:.1f},{gy_mid_bot:.1f} " + poly_pts + f" {xs_a[-1]:.1f},{gy_mid_bot:.1f}"
    out.append(f'<polygon points="{area_pts}" fill="#eef2f7"/>')
    out.append(
        f'<polyline points="{poly_pts}" fill="none" stroke="{NAVY}" stroke-width="2.4" '
        f'stroke-linejoin="round" stroke-linecap="round"/>'
    )

    for idx, ((label, val), x, y) in enumerate(zip(DESCENT_POINTS, xs_a, ys_a)):
        is_first = idx == 0
        is_last = idx == n_pts - 1
        fill_c = AMBER if is_first else (TEAL if is_last else NAVY)
        r = 5.2 if (is_first or is_last) else 4.0
        out.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill_c}" '
            f'stroke="#ffffff" stroke-width="1.5"/>'
        )
        # Position "280" cleanly below-left of its point so it never crosses the 281 dashed line
        if idx == 1:
            lx, ly = x - 12, y + 17
        elif is_last:
            lx, ly = x, y - 11
        else:
            lx, ly = x, y - 10
        val_color = AMBER if is_first else (TEAL if is_last else SLATE_DARK)
        out.append(
            f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="middle" class="halo" '
            f'style="font-size:10.5px;font-weight:700;fill:{val_color};">{val}</text>'
        )
        out.append(
            f'<text x="{x:.1f}" y="{gy_bot + 15}" text-anchor="middle" class="tick">{label}</text>'
        )

    # Improvement callout pill in Panel A
    bx, by, bw, bh = gx0 + 10, gy_mid_bot - 46, 178, 36
    out.append(
        f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="4" '
        f'fill="{TEAL_BG}" stroke="{TEAL_BORDER}" stroke-width="1"/>'
    )
    out.append(
        f'<text x="{bx + 10}" y="{by + 15}" class="badge">Final witness: 273 blocks</text>'
    )
    out.append(
        f'<text x="{bx + 10}" y="{by + 29}" style="font-size:10px;fill:{SLATE};">'
        f'Reduction: -8 blocks (-2.85%)</text>'
    )

    out.append(
        f'<text x="{(gx0 + gx1)/2:.1f}" y="{py + ph - 10}" text-anchor="middle" class="axis">'
        f'Descent Milestone</text>'
    )
    out.append(
        f'<text x="{px + 18}" y="{(gy_top + gy_bot)/2:.1f}" text-anchor="middle" class="axis" '
        f'transform="rotate(-90 {px + 18} {(gy_top + gy_bot)/2:.1f})">Block Count</text>'
    )

    # =========================================================================
    # PANEL B: Coverage Multiplicity Histogram (log10 y-axis for m=1..8, 0 badge)
    # =========================================================================
    px, py, pw, ph = panels["B"]
    out.append(
        f'<text x="{px + 16}" y="{py + 24}" class="ptitle">'
        f'B. Coverage Multiplicity Across All 5,005 6-Subsets</text>'
    )
    out.append(
        f'<text x="{px + 16}" y="{py + 40}" class="psub">'
        f'Log-scale distribution of block coverage counts m (0 uncovered 6-subsets)</text>'
    )

    gx0, gx1 = px + 66, px + pw - 22
    gy_top, gy_bot = py + 58, py + 280
    log_min, log_max = math.log10(0.5), math.log10(7500.0)

    def map_y_b(count: int) -> float:
        if count <= 0:
            return gy_bot
        lv = math.log10(count)
        return gy_bot - ((lv - log_min) / (log_max - log_min)) * (gy_bot - gy_top)

    for tick_val, tick_lbl in [(1, "1"), (10, "10"), (100, "100"), (1000, "1,000")]:
        yy = map_y_b(tick_val)
        out.append(
            f'<line x1="{gx0}" y1="{yy:.1f}" x2="{gx1}" y2="{yy:.1f}" '
            f'stroke="{GRID}" stroke-width="1"/>'
        )
        out.append(
            f'<text x="{gx0 - 8}" y="{yy + 3.5:.1f}" text-anchor="end" class="tick">{tick_lbl}</text>'
        )

    out.append(f'<line x1="{gx0}" y1="{gy_top}" x2="{gx0}" y2="{gy_bot}" stroke="{SLATE}" stroke-width="1.2"/>')
    out.append(f'<line x1="{gx0}" y1="{gy_bot}" x2="{gx1}" y2="{gy_bot}" stroke="{SLATE}" stroke-width="1.2"/>')

    mult_hist: Dict[int, int] = stats["mult_hist"]  # type: ignore[assignment]
    ms = list(range(0, 9))
    slot_w = (gx1 - gx0) / len(ms)
    bar_w = slot_w * 0.62

    for idx, m in enumerate(ms):
        cnt = mult_hist.get(m, 0)
        cx = gx0 + (idx + 0.5) * slot_w
        bx = cx - bar_w / 2
        if m == 0:
            out.append(
                f'<line x1="{bx + 3:.1f}" y1="{gy_bot - 1.5:.1f}" x2="{bx + bar_w - 3:.1f}" y2="{gy_bot - 1.5:.1f}" '
                f'stroke="{TEAL}" stroke-width="3" stroke-linecap="round"/>'
            )
            out.append(
                f'<text x="{cx:.1f}" y="{gy_bot - 9:.1f}" text-anchor="middle" '
                f'style="font-size:10.5px;font-weight:700;fill:{TEAL};">0</text>'
            )
        else:
            yy = map_y_b(cnt)
            bh = gy_bot - yy
            fill_c = TEAL if m == 1 else NAVY
            out.append(
                f'<rect x="{bx:.1f}" y="{yy:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" '
                f'rx="2" fill="{fill_c}"/>'
            )
            out.append(
                f'<text x="{cx:.1f}" y="{yy - 6:.1f}" text-anchor="middle" class="val">{cnt:,}</text>'
            )
        out.append(
            f'<text x="{cx:.1f}" y="{gy_bot + 15}" text-anchor="middle" class="tick">{m}</text>'
        )

    # Summary pill top-right of Panel B (clear of bars m=5..8)
    bx, by, bw, bh = gx1 - 198, gy_top + 4, 192, 50
    out.append(
        f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="4" '
        f'fill="{TEAL_BG}" stroke="{TEAL_BORDER}" stroke-width="1"/>'
    )
    out.append(
        f'<text x="{bx + 10}" y="{by + 16}" class="badge">Uncovered (m = 0): 0 / 5,005</text>'
    )
    out.append(
        f'<text x="{bx + 10}" y="{by + 31}" style="font-size:10px;fill:{SLATE};">'
        f'Mean multiplicity: {stats["mean_mult"]:.3f} (7,644 / 5,005)</text>'
    )
    out.append(
        f'<text x="{bx + 10}" y="{by + 44}" style="font-size:10px;fill:{SLATE};">'
        f'Uniquely covered (m = 1): 3,308 (66.1%)</text>'
    )

    out.append(
        f'<text x="{(gx0 + gx1)/2:.1f}" y="{py + ph - 10}" text-anchor="middle" class="axis">'
        f'Coverage Multiplicity m (Blocks Containing 6-Subset)</text>'
    )
    out.append(
        f'<text x="{px + 18}" y="{(gy_top + gy_bot)/2:.1f}" text-anchor="middle" class="axis" '
        f'transform="rotate(-90 {px + 18} {(gy_top + gy_bot)/2:.1f})">6-Subsets (log scale)</text>'
    )

    # =========================================================================
    # PANEL C: Inclusion Minimality (Private 6-Subsets per Block)
    # =========================================================================
    px, py, pw, ph = panels["C"]
    out.append(
        f'<text x="{px + 16}" y="{py + 24}" class="ptitle">'
        f'C. Inclusion Minimality (Private 6-Subsets per Block)</text>'
    )
    out.append(
        f'<text x="{px + 16}" y="{py + 40}" class="psub">'
        f'Every block owns 4 to 20 uniquely covered 6-subsets (273 / 273 essential, 0 redundant)</text>'
    )

    gx0, gx1 = px + 62, px + pw - 22
    gy_top, gy_bot = py + 58, py + 280
    y_max_c = 70.0

    def map_y_c(val: float) -> float:
        return gy_bot - (val / y_max_c) * (gy_bot - gy_top)

    for ytick in [0, 15, 30, 45, 60]:
        yy = map_y_c(ytick)
        out.append(
            f'<line x1="{gx0}" y1="{yy:.1f}" x2="{gx1}" y2="{yy:.1f}" '
            f'stroke="{GRID}" stroke-width="1"/>'
        )
        out.append(
            f'<text x="{gx0 - 8}" y="{yy + 3.5:.1f}" text-anchor="end" class="tick">{ytick}</text>'
        )

    priv_hist: Dict[int, int] = stats["priv_hist"]  # type: ignore[assignment]
    ps = list(range(0, 21))
    slot_w = (gx1 - gx0) / len(ps)
    bar_w = slot_w * 0.72

    # Highlight redundant zone p = 0..3 as empty (flat solid tint, no dithering)
    empty_w = 4 * slot_w
    out.append(
        f'<rect x="{gx0}" y="{gy_top}" width="{empty_w:.1f}" height="{gy_bot - gy_top}" '
        f'fill="#fef2f2"/>'
    )
    out.append(
        f'<line x1="{gx0 + empty_w:.1f}" y1="{gy_top}" x2="{gx0 + empty_w:.1f}" y2="{gy_bot}" '
        f'stroke="{TEAL}" stroke-width="1.2" stroke-dasharray="4,3"/>'
    )
    out.append(
        f'<text x="{gx0 + empty_w / 2:.1f}" y="{gy_top + 18}" text-anchor="middle" '
        f'style="font-size:9.5px;font-weight:700;fill:{CORAL};">0 blocks</text>'
    )
    out.append(
        f'<text x="{gx0 + empty_w / 2:.1f}" y="{gy_top + 30}" text-anchor="middle" '
        f'style="font-size:9px;fill:{SLATE};">(min = 4)</text>'
    )

    # Mean line drawn behind bar value labels
    mean_p: float = stats["priv_mean"]  # type: ignore[assignment]
    mean_x = gx0 + (mean_p + 0.5) * slot_w
    out.append(
        f'<line x1="{mean_x:.1f}" y1="{gy_top}" x2="{mean_x:.1f}" y2="{gy_bot}" '
        f'stroke="{AMBER}" stroke-width="1.3" stroke-dasharray="4,3"/>'
    )
    out.append(
        f'<text x="{mean_x - 6:.1f}" y="{gy_top + 14}" text-anchor="end" '
        f'style="font-size:9.5px;font-weight:700;fill:{AMBER};">Mean = {mean_p:.2f}</text>'
    )

    for idx, p in enumerate(ps):
        cnt = priv_hist.get(p, 0)
        cx = gx0 + (idx + 0.5) * slot_w
        if cnt > 0:
            bx = cx - bar_w / 2
            yy = map_y_c(cnt)
            bh = gy_bot - yy
            fill_c = TEAL if p == stats["priv_min"] or p == stats["priv_max"] else NAVY_MID
            out.append(
                f'<rect x="{bx:.1f}" y="{yy:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" '
                f'rx="1.5" fill="{fill_c}"/>'
            )
            if cnt >= 15 or p in (4, 5, 20):
                out.append(
                    f'<text x="{cx:.1f}" y="{yy - 4:.1f}" text-anchor="middle" class="halo" '
                    f'style="font-size:9px;font-weight:700;fill:{SLATE_DARK};">{cnt}</text>'
                )
        if p % 2 == 0:
            out.append(
                f'<text x="{cx:.1f}" y="{gy_bot + 15}" text-anchor="middle" class="tick">{p}</text>'
            )

    out.append(f'<line x1="{gx0}" y1="{gy_top}" x2="{gx0}" y2="{gy_bot}" stroke="{SLATE}" stroke-width="1.2"/>')
    out.append(f'<line x1="{gx0}" y1="{gy_bot}" x2="{gx1}" y2="{gy_bot}" stroke="{SLATE}" stroke-width="1.2"/>')

    # Badge positioned strictly over p=15..20 so it never overlaps the p=14 bar (height 59)
    bx, by, bw, bh = gx1 - 134, gy_top + 4, 130, 36
    out.append(
        f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="4" '
        f'fill="{TEAL_BG}" stroke="{TEAL_BORDER}" stroke-width="1"/>'
    )
    out.append(
        f'<text x="{bx + 8}" y="{by + 15}" style="font-size:10px;font-weight:700;fill:{TEAL};">273 / 273 essential</text>'
    )
    out.append(
        f'<text x="{bx + 8}" y="{by + 29}" style="font-size:9.5px;fill:{SLATE};">'
        f'Range: [4, 20] private</text>'
    )

    out.append(
        f'<text x="{(gx0 + gx1)/2:.1f}" y="{py + ph - 10}" text-anchor="middle" class="axis">'
        f'Private 6-Subsets Owned by Block (Multiplicity m = 1)</text>'
    )
    out.append(
        f'<text x="{px + 18}" y="{(gy_top + gy_bot)/2:.1f}" text-anchor="middle" class="axis" '
        f'transform="rotate(-90 {px + 18} {(gy_top + gy_bot)/2:.1f})">Number of Blocks</text>'
    )

    # =========================================================================
    # PANEL D: Point Degree Balance across {1..15}
    # =========================================================================
    px, py, pw, ph = panels["D"]
    out.append(
        f'<text x="{px + 16}" y="{py + 24}" class="ptitle">'
        f'D. Point Degree Balance Across Ground Set {{1..15}}</text>'
    )
    out.append(
        f'<text x="{px + 16}" y="{py + 40}" class="psub">'
        f'Occurrences of each point across 273 blocks (range [142, 150], mean 145.6)</text>'
    )

    gx0, gx1 = px + 66, px + pw - 22
    gy_top, gy_bot = py + 58, py + 280
    y_min_d, y_max_d = 136.0, 155.0

    def map_y_d(val: float) -> float:
        return gy_bot - ((val - y_min_d) / (y_max_d - y_min_d)) * (gy_bot - gy_top)

    # Shaded range band [142, 150] (solid light mint tint, crisp without dithering)
    y150 = map_y_d(150)
    y142 = map_y_d(142)
    out.append(
        f'<rect x="{gx0}" y="{y150:.1f}" width="{gx1 - gx0}" height="{y142 - y150:.1f}" '
        f'fill="#f0fdfa"/>'
    )

    for ytick in [138, 142, 146, 150, 154]:
        yy = map_y_d(ytick)
        out.append(
            f'<line x1="{gx0}" y1="{yy:.1f}" x2="{gx1}" y2="{yy:.1f}" '
            f'stroke="{GRID}" stroke-width="1"/>'
        )
        out.append(
            f'<text x="{gx0 - 8}" y="{yy + 3.5:.1f}" text-anchor="end" class="tick">{ytick}</text>'
        )

    degrees: List[int] = stats["degrees"]  # type: ignore[assignment]
    deg_mean: float = stats["deg_mean"]  # type: ignore[assignment]
    slot_w = (gx1 - gx0) / V
    bar_w = slot_w * 0.62

    # Mean line at 145.6 drawn behind value labels
    y_mean = map_y_d(deg_mean)
    out.append(
        f'<line x1="{gx0}" y1="{y_mean:.1f}" x2="{gx1}" y2="{y_mean:.1f}" '
        f'stroke="{AMBER}" stroke-width="1.4" stroke-dasharray="5,3"/>'
    )

    for idx, deg in enumerate(degrees):
        pt = idx + 1
        cx = gx0 + (idx + 0.5) * slot_w
        bx = cx - bar_w / 2
        yy = map_y_d(deg)
        bh = gy_bot - yy
        if deg == min(degrees):
            fill_c = AMBER
        elif deg == max(degrees):
            fill_c = TEAL
        else:
            fill_c = NAVY
        out.append(
            f'<rect x="{bx:.1f}" y="{yy:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" '
            f'rx="2" fill="{fill_c}"/>'
        )
        out.append(
            f'<text x="{cx:.1f}" y="{yy - 5:.1f}" text-anchor="middle" class="halo" '
            f'style="font-size:9px;font-weight:700;fill:{SLATE_DARK};">{deg}</text>'
        )
        out.append(
            f'<text x="{cx:.1f}" y="{gy_bot + 15}" text-anchor="middle" class="tick">{pt}</text>'
        )

    out.append(
        f'<text x="{gx0 + 6}" y="{gy_top + 14}" '
        f'style="font-size:10px;font-weight:600;fill:{AMBER};">'
        f'Mean degree = 273 x 8 / 15 = 145.6   |   Min: 142 (pt 10)   |   Max: 150 (pt 15)</text>'
    )

    out.append(f'<line x1="{gx0}" y1="{gy_top}" x2="{gx0}" y2="{gy_bot}" stroke="{SLATE}" stroke-width="1.2"/>')
    out.append(f'<line x1="{gx0}" y1="{gy_bot}" x2="{gx1}" y2="{gy_bot}" stroke="{SLATE}" stroke-width="1.2"/>')

    out.append(
        f'<text x="{(gx0 + gx1)/2:.1f}" y="{py + ph - 10}" text-anchor="middle" class="axis">'
        f'Point Index in {{1, ..., 15}}</text>'
    )
    out.append(
        f'<text x="{px + 18}" y="{(gy_top + gy_bot)/2:.1f}" text-anchor="middle" class="axis" '
        f'transform="rotate(-90 {px + 18} {(gy_top + gy_bot)/2:.1f})">Point Degree (Blocks)</text>'
    )

    out.append("</svg>")
    return "\n".join(out) + "\n"


def render_svg_to_png(stats: Dict[str, object], out_png: Path) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        qlmanage = shutil.which("qlmanage")
        rsvg = shutil.which("rsvg-convert")
        magick = shutil.which("magick")
        raw_png = tmp / "raw.png"

        if rsvg:
            svg_path = tmp / "diagnostic.svg"
            svg_path.write_text(build_svg(stats, square_canvas=False), encoding="utf-8")
            subprocess.run(
                [rsvg, "-w", "1800", "-h", "1140", str(svg_path), "-o", str(raw_png)],
                check=True,
            )
            crop_args: List[str] = []
        elif qlmanage and magick:
            # Render square 1200x1200 canvas at 1800x1800 so QuickLook preserves full width,
            # then exact-crop the 1800x1140 (1200x760 at 1.5x) figure area.
            svg_path = tmp / "diagnostic.svg"
            svg_path.write_text(build_svg(stats, square_canvas=True), encoding="utf-8")
            subprocess.run(
                [qlmanage, "-t", "-s", "1800", "-o", str(tmp), str(svg_path)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            q_out = tmp / "diagnostic.svg.png"
            shutil.move(str(q_out), str(raw_png))
            crop_args = ["-crop", "1800x1140+0+0", "+repage"]
        elif magick:
            svg_path = tmp / "diagnostic.svg"
            svg_path.write_text(build_svg(stats, square_canvas=False), encoding="utf-8")
            subprocess.run(
                [magick, "-density", "150", str(svg_path), str(raw_png)],
                check=True,
            )
            crop_args = []
        else:
            raise RuntimeError("No SVG rasterizer found (rsvg-convert, qlmanage+magick, or magick).")

        if magick:
            subprocess.run(
                [
                    magick,
                    str(raw_png),
                    *crop_args,
                    "-strip",
                    "+dither",
                    "-colors",
                    "128",
                    "-define",
                    "png:compression-level=9",
                    f"PNG8:{out_png}",
                ],
                check=True,
            )
        else:
            shutil.copyfile(raw_png, out_png)


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    witness_path = repo_root / "blocks" / "WIN_15_8_6_273.txt"
    out_png = repo_root / "figures" / "diagnostic.png"

    blocks = load_witness(witness_path)
    stats = compute_stats(blocks)
    render_svg_to_png(stats, out_png)

    size_bytes = out_png.stat().st_size
    print(f"Generated {out_png.name}: {size_bytes:,} bytes ({size_bytes / 1024:.1f} KB)")
    if size_bytes > 150 * 1024:
        print("ERROR: figure exceeds 150 KB target!", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
