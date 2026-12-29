#!/usr/bin/env python3
"""Standalone pure-stdlib verifier for the C(15, 8, 6) <= 273 covering design.

Verifies:
  1. SHA-256 checksum of blocks/WIN_15_8_6_273.txt.
  2. Exact set and line parity between blocks/WIN_15_8_6_273.txt and
     blocks/C_15_8_6_273_lajolla.txt (plus fixed-width La Jolla formatting).
  3. Block validity: 273 distinct 8-element subsets of {1, ..., 15}.
  4. Full 6-subset coverage: all C(15, 6) = 5,005 6-subsets covered (0 uncovered).
  5. Inclusion minimality: 0 redundant blocks (273 / 273 essential, private
     6-subsets per block in [4, 20]).
  6. Exact point degree vector and coverage multiplicity histogram.
  7. Two adversarial negative controls (dropping 1 block; mutating 1 element
     in 1 block) both rejected with uncovered 6-subsets.
"""

from __future__ import annotations

import hashlib
import math
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

V = 15
K = 8
T = 6
EXPECTED_BLOCKS = 273
EXPECTED_SUBSETS = math.comb(V, T)  # 5005
EXPECTED_SHA256 = "bb1149f72b662e24d0da4aef9659410fc52ba9cf857668287626759ccd2a1897"
EXPECTED_POINT_DEGREES = [
    145, 145, 144, 145, 146,
    145, 146, 146, 146, 142,
    146, 147, 148, 143, 150,
]
EXPECTED_HISTOGRAM = {
    1: 3308,
    2: 1239,
    3: 171,
    4: 141,
    5: 110,
    6: 28,
    7: 1,
    8: 7,
}
EXPECTED_PRIVATE_RANGE = (4, 20)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_blocks(path: Path, check_lajolla_format: bool = False) -> List[Tuple[int, ...]]:
    blocks: List[Tuple[int, ...]] = []
    raw_lines = path.read_text(encoding="utf-8").splitlines()
    for idx, line in enumerate(raw_lines, start=1):
        if check_lajolla_format:
            if not line:
                raise ValueError(f"{path.name}:{idx}: unexpected blank line")
            parts = line.split()
            vals = [int(x) for x in parts]
            expected_line = "%2d %2d %2d %2d %2d %2d %2d %2d" % tuple(vals)
            if line != expected_line:
                raise ValueError(
                    f"{path.name}:{idx}: format mismatch: {line!r} != {expected_line!r}"
                )
        else:
            if not line.strip():
                continue
            vals = [int(x) for x in line.split()]
        if len(vals) != K:
            raise ValueError(f"{path.name}:{idx}: expected {K} points, got {len(vals)}")
        if vals != sorted(vals) or len(set(vals)) != K:
            raise ValueError(f"{path.name}:{idx}: block is not strictly sorted: {vals}")
        if vals[0] < 1 or vals[-1] > V:
            raise ValueError(f"{path.name}:{idx}: point outside 1..{V}: {vals}")
        blocks.append(tuple(vals))
    return blocks


def count_uncovered(
    blocks: Sequence[Tuple[int, ...]],
    all_t_subsets: Sequence[Tuple[int, ...]],
) -> Tuple[int, Dict[Tuple[int, ...], int]]:
    cov: Dict[Tuple[int, ...], int] = {sub: 0 for sub in all_t_subsets}
    for blk in blocks:
        for sub in combinations(blk, T):
            cov[sub] += 1
    uncovered = sum(1 for c in cov.values() if c == 0)
    return uncovered, cov


def run_verification(repo_root: Path) -> int:
    primary_path = repo_root / "blocks" / "WIN_15_8_6_273.txt"
    lajolla_path = repo_root / "blocks" / "C_15_8_6_273_lajolla.txt"

    # 1. Exact SHA-256 check
    actual_sha = sha256_file(primary_path)
    assert actual_sha == EXPECTED_SHA256, (
        f"SHA-256 mismatch: got {actual_sha}, expected {EXPECTED_SHA256}"
    )

    # 2. Load both block files and verify exact parity
    blocks = load_blocks(primary_path, check_lajolla_format=False)
    lajolla_blocks = load_blocks(lajolla_path, check_lajolla_format=True)
    assert len(blocks) == EXPECTED_BLOCKS, f"Expected {EXPECTED_BLOCKS} blocks, got {len(blocks)}"
    assert len(set(blocks)) == EXPECTED_BLOCKS, "Duplicate blocks detected"
    assert blocks == lajolla_blocks, "Line-order parity mismatch between block files"
    assert set(blocks) == set(lajolla_blocks), "Set parity mismatch between block files"

    # 3. Exhaustive 6-subset coverage check
    all_6_subsets = list(combinations(range(1, V + 1), T))
    assert len(all_6_subsets) == EXPECTED_SUBSETS
    uncovered, cov = count_uncovered(blocks, all_6_subsets)
    assert uncovered == 0, f"Found {uncovered} uncovered 6-subsets"

    # 4. Exact coverage multiplicity histogram
    hist = dict(sorted(Counter(cov.values()).items()))
    assert hist == EXPECTED_HISTOGRAM, (
        f"Coverage histogram mismatch: got {hist}, expected {EXPECTED_HISTOGRAM}"
    )
    assert sum(hist.values()) == EXPECTED_SUBSETS

    # 5. Inclusion minimality: private 6-subsets per block
    private_counts = [
        sum(1 for sub in combinations(blk, T) if cov[sub] == 1)
        for blk in blocks
    ]
    redundant = sum(1 for p in private_counts if p == 0)
    assert redundant == 0, f"Found {redundant} redundant blocks"
    priv_range = (min(private_counts), max(private_counts))
    assert priv_range == EXPECTED_PRIVATE_RANGE, (
        f"Private 6-subset range mismatch: got {priv_range}, expected {EXPECTED_PRIVATE_RANGE}"
    )

    # 6. Exact point degree vector
    degrees = [0] * V
    for blk in blocks:
        for pt in blk:
            degrees[pt - 1] += 1
    assert degrees == EXPECTED_POINT_DEGREES, (
        f"Point degree vector mismatch: got {degrees}, expected {EXPECTED_POINT_DEGREES}"
    )

    # 7. Adversarial negative controls (2 / 2 must be rejected)
    # Control 1: Drop 1 block (block 0) -> must leave uncovered 6-subsets
    dropped_blocks = blocks[1:]
    dropped_uncovered, _ = count_uncovered(dropped_blocks, all_6_subsets)
    assert dropped_uncovered > 0, "Negative control 1 failed: dropping 1 block left 0 uncovered"

    # Control 2: Mutate 1 element in 1 block (replace lowest element of block 0 with lowest missing point)
    b0 = list(blocks[0])
    missing_pts = [p for p in range(1, V + 1) if p not in b0]
    mutated_b0 = tuple(sorted([missing_pts[0]] + b0[1:]))
    mutated_blocks = [mutated_b0] + list(blocks[1:])
    mutated_uncovered, _ = count_uncovered(mutated_blocks, all_6_subsets)
    assert mutated_uncovered > 0, "Negative control 2 failed: mutating 1 element left 0 uncovered"

    # Print verification receipt
    mean_cov = (len(blocks) * math.comb(K, T)) / EXPECTED_SUBSETS
    print("C(15, 8, 6) <= 273 INDEPENDENT VERIFICATION: PASS")
    print(f"  Primary file       : {primary_path.name}")
    print(f"  SHA-256            : {actual_sha}")
    print(f"  La Jolla file      : {lajolla_path.name} (exact 273-block parity)")
    print(f"  Blocks             : {len(blocks)} distinct 8-blocks on {{1..{V}}}")
    print(f"  6-subsets covered  : {EXPECTED_SUBSETS - uncovered} / {EXPECTED_SUBSETS} (0 uncovered)")
    print(f"  Mean multiplicity  : {mean_cov:.6f} ({len(blocks) * math.comb(K, T)} / {EXPECTED_SUBSETS})")
    print(f"  Multiplicity hist  : {hist}")
    print(f"  Essential blocks   : {len(blocks) - redundant} / {len(blocks)} (0 redundant)")
    print(f"  Private 6-subsets  : min={priv_range[0]}, max={priv_range[1]}, mean={sum(private_counts)/len(private_counts):.4f}")
    print(f"  Point degrees      : {degrees} (range [{min(degrees)}, {max(degrees)}])")
    print(f"  Negative control 1 : REJECTED as expected (drop block 0 -> {dropped_uncovered} uncovered)")
    print(f"  Negative control 2 : REJECTED as expected (mutate 1 point -> {mutated_uncovered} uncovered)")
    return 0


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    return run_verification(repo_root)


if __name__ == "__main__":
    sys.exit(main())
