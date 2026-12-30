#!/usr/bin/env python3
"""Standalone pure-stdlib verifier for the C(15, 8, 6) <= 273 covering design.

Verifies:
  1. Strict raw-byte UTF-8 LF-only formatting and exact SHA-256 digests of both
     blocks/WIN_15_8_6_273.txt and blocks/C_15_8_6_273_lajolla.txt.
  2. Exact set and line parity between both block files (plus canonical integer
     syntax and fixed-width La Jolla formatting).
  3. Block validity: 273 distinct 8-element subsets of {1, ..., 15}.
  4. Full 6-subset coverage: all C(15, 6) = 5,005 6-subsets covered (0 uncovered).
  5. Inclusion minimality: 0 redundant blocks (273 / 273 essential, private
     6-subsets per block in [4, 20]).
  6. Exact point degree vector and coverage multiplicity histogram.
  7. Strict closed-schema .zenodo.json metadata (including ORCID ISO 7064
     MOD 11-2 checksum) and README.md integrity.
  8. Adversarial negative controls (block deletion, single-point mutation, and
     full --selftest suite active under python3 -O and -OO).
"""

from __future__ import annotations

import argparse
from collections import Counter
import copy
import hashlib
from itertools import combinations
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Sequence, Tuple

V = 15
K = 8
T = 6
EXPECTED_BLOCKS = 273
EXPECTED_SUBSETS = math.comb(V, T)  # 5005
EXPECTED_SHA256 = "bb1149f72b662e24d0da4aef9659410fc52ba9cf857668287626759ccd2a1897"
EXPECTED_LAJOLLA_SHA256 = "d8983be6f3102ba09bfb930e1709776caf7cfb546a90ee680e15f7c3f6ed06eb"
EXPECTED_README_SHA256 = "da4b7a248d889898337d460972ef152fc42116a32ef5fac42739f1555d19eefe"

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

FORBIDDEN_TEXT_CHARS = (
    "\x00",
    "\r",
    "\x0b",
    "\x0c",
    "\x1c",
    "\x1d",
    "\x1e",
    "\x85",
    "\u2028",
    "\u2029",
)
POS_INT_ASCII_RE = re.compile(r"^[1-9][0-9]*$", re.ASCII)
ORCID_ASCII_RE = re.compile(r"^[0-9]{4}-[0-9]{4}-[0-9]{4}-[0-9]{3}[0-9X]$", re.ASCII)

EXPECTED_ZENODO_KEYS = frozenset(
    {"title", "upload_type", "description", "creators", "license", "keywords"}
)
EXPECTED_CREATOR_KEYS = frozenset({"name", "affiliation", "orcid"})
EXPECTED_ZENODO_TITLE = (
    "Covering Design C(15, 8, 6) <= 273: Verified 273-Block Witness and Independent Audit"
)
EXPECTED_ZENODO_DESCRIPTION = (
    "Independently verified 273-block (15, 8, 6) covering design lowering the 2008 "
    "record C(15, 8, 6) <= 281 by 8 blocks, including La Jolla Covering Repository "
    "formatted blocks, standalone verifier, and structural diagnostics."
)
EXPECTED_ZENODO_KEYWORDS = [
    "covering designs",
    "combinatorial designs",
    "C(15,8,6)",
    "La Jolla Covering Repository",
    "discrete mathematics",
]
EXPECTED_CREATOR_NAME = "Lyle, Wayde"
EXPECTED_CREATOR_AFFILIATION = "Independent (Isle of Man)"
EXPECTED_ORCID = "0009-0002-3379-4540"


def _require(condition: bool, message: str) -> None:
    """Always-on runtime invariant guard (never stripped under -O or -OO)."""
    if not condition:
        raise ValueError(message)


def python_flag_args() -> List[str]:
    """Propagate -B and -O/-OO flags to verification subprocesses."""
    flags: List[str] = []
    if sys.dont_write_bytecode:
        flags.append("-B")
    if sys.flags.optimize == 1:
        flags.append("-O")
    elif sys.flags.optimize >= 2:
        flags.append("-OO")
    return flags


def _check_clean_string(text: str, source: str, *, allow_newline: bool) -> None:
    _require(type(text) is str, f"{source}: expected str, got {type(text).__name__}")
    for ch in FORBIDDEN_TEXT_CHARS:
        if ch in text:
            raise ValueError(f"{source}: forbidden control or line-break character {ch!r}")
    if not allow_newline and "\n" in text:
        raise ValueError(f"{source}: unexpected newline in single-line string")
    for idx, ch in enumerate(text):
        code = ord(ch)
        if 0xD800 <= code <= 0xDFFF:
            raise ValueError(f"{source}: unpaired UTF-16 surrogate U+{code:04X} at index {idx}")


def read_utf8_lf_text(path: Path) -> str:
    """Read a strict UTF-8 LF-only text file without BOM, NUL, or non-LF line breaks."""
    _require(path.is_file(), f"{path}: required file does not exist")
    raw = path.read_bytes()
    _require(not raw.startswith(b"\xef\xbb\xbf"), f"{path}: unexpected UTF-8 BOM")
    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise ValueError(f"{path}: invalid UTF-8 bytes: {exc}") from exc
    _check_clean_string(text, str(path), allow_newline=True)
    _require(len(text) > 0, f"{path}: file must not be empty")
    _require(text.endswith("\n"), f"{path}: missing trailing LF newline")
    return text


def write_utf8_lf_text(path: Path, text: str) -> None:
    """Write a strict UTF-8 LF-only text file."""
    _check_clean_string(text, str(path), allow_newline=True)
    _require(text.endswith("\n"), f"{path}: text must end with LF")
    path.write_bytes(text.encode("utf-8", errors="strict"))


def sha256_file(path: Path) -> str:
    _require(path.is_file(), f"{path}: file does not exist")
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _strict_json_constant(token: str, source: str) -> Any:
    raise ValueError(f"{source}: invalid JSON constant {token!r}")


def _strict_json_float(token: str, source: str) -> float:
    _require(not token.startswith("-0") or token not in ("-0.0", "-0e0", "-0E0"), f"{source}: negative zero float not allowed: {token!r}")
    val = float(token)
    _require(math.isfinite(val), f"{source}: non-finite float overflow {token!r}")
    if val == 0.0:
        _require(math.copysign(1.0, val) > 0.0, f"{source}: negative zero float not allowed: {token!r}")
        mantissa = token.lower().split("e", 1)[0].lstrip("+")
        _require(
            all(ch in "0." for ch in mantissa),
            f"{source}: float underflow to 0.0 not allowed: {token!r}",
        )
    return val


def _strict_json_int(token: str, source: str) -> int:
    _require(token != "-0", f"{source}: negative zero integer not allowed: {token!r}")
    return int(token)


def _strict_json_object_pairs(pairs: List[Tuple[str, Any]], source: str) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for key, val in pairs:
        _check_clean_string(key, f"{source} key", allow_newline=False)
        _require(key not in out, f"{source}: duplicate JSON key {key!r}")
        out[key] = val
    return out


def _validate_json_tree(value: Any, source: str) -> None:
    if value is None or type(value) is bool:
        return
    if type(value) is int:
        return
    if type(value) is float:
        _require(math.isfinite(value), f"{source}: non-finite float in JSON tree")
        _require(
            not (value == 0.0 and math.copysign(1.0, value) < 0.0),
            f"{source}: negative zero float in JSON tree",
        )
        return
    if type(value) is str:
        _check_clean_string(value, source, allow_newline=False)
        return
    if type(value) is list:
        for idx, item in enumerate(value):
            _validate_json_tree(item, f"{source}[{idx}]")
        return
    if type(value) is dict:
        for key, item in value.items():
            _check_clean_string(key, f"{source} key", allow_newline=False)
            _validate_json_tree(item, f"{source}.{key}")
        return
    raise ValueError(f"{source}: unsupported JSON value type {type(value).__name__}")


def parse_strict_json_text(raw: str, source: str = "<json>") -> Any:
    """Parse JSON with strict duplicate-key, number, surrogate, and NUL enforcement."""
    _check_clean_string(raw, source, allow_newline=True)
    _require(raw.endswith("\n"), f"{source}: JSON text must end with LF")
    try:
        parsed = json.loads(
            raw,
            parse_constant=lambda tok: _strict_json_constant(tok, source),
            parse_float=lambda tok: _strict_json_float(tok, source),
            parse_int=lambda tok: _strict_json_int(tok, source),
            object_pairs_hook=lambda pairs: _strict_json_object_pairs(pairs, source),
        )
    except json.JSONDecodeError as exc:
        raise ValueError(f"{source}: invalid JSON syntax: {exc}") from exc
    _validate_json_tree(parsed, source)
    return parsed


def load_strict_json(path: Path) -> Any:
    """Read and strictly validate a UTF-8 LF-only JSON file."""
    return parse_strict_json_text(read_utf8_lf_text(path), str(path))


def dump_strict_json(obj: Any, source: str = "<json>") -> str:
    """Serialize JSON strictly with allow_nan=False and trailing LF."""
    _validate_json_tree(obj, source)
    return json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + "\n"


def validate_orcid(orcid: str, source: str = "orcid") -> None:
    """Validate ORCID syntax and ISO 7064 MOD 11-2 checksum."""
    _require(type(orcid) is str, f"{source}: ORCID must be str")
    _require(ORCID_ASCII_RE.match(orcid) is not None, f"{source}: invalid ORCID format {orcid!r}")
    digits = orcid.replace("-", "")
    total = 0
    for ch in digits[:-1]:
        total = (total + int(ch)) * 2
    remainder = total % 11
    result = (12 - remainder) % 11
    expected_check = "X" if result == 10 else str(result)
    _require(
        digits[-1] == expected_check,
        f"{source}: ORCID ISO 7064 MOD 11-2 checksum mismatch for {orcid!r} "
        f"(expected {expected_check!r}, got {digits[-1]!r})",
    )


def validate_zenodo_json(path: Path) -> Dict[str, Any]:
    """Validate .zenodo.json against closed release schema and creator ORCID."""
    data = load_strict_json(path)
    _require(type(data) is dict, f"{path}: top-level JSON must be an object")
    _require(
        set(data.keys()) == EXPECTED_ZENODO_KEYS,
        f"{path}: unexpected top-level keys {sorted(data.keys())}",
    )
    _require(
        data["upload_type"] == "dataset",
        f"{path}: expected upload_type 'dataset', got {data['upload_type']!r}",
    )
    _require(
        data["license"] == "MIT",
        f"{path}: expected license 'MIT', got {data['license']!r}",
    )
    _require(
        data["title"] == EXPECTED_ZENODO_TITLE,
        f"{path}: title mismatch with expected release title",
    )
    _require(
        data["description"] == EXPECTED_ZENODO_DESCRIPTION,
        f"{path}: description mismatch with expected release description",
    )

    creators = data["creators"]
    _require(type(creators) is list and len(creators) == 1, f"{path}: expected exactly 1 creator")
    creator = creators[0]
    _require(type(creator) is dict, f"{path}: creator entry must be an object")
    _require(
        set(creator.keys()) == EXPECTED_CREATOR_KEYS,
        f"{path}: unexpected creator keys {sorted(creator.keys())}",
    )
    _require(
        creator["name"] == EXPECTED_CREATOR_NAME,
        f"{path}: unexpected creator name {creator['name']!r}",
    )
    _require(
        creator["affiliation"] == EXPECTED_CREATOR_AFFILIATION,
        f"{path}: unexpected creator affiliation {creator['affiliation']!r}",
    )
    validate_orcid(creator["orcid"], f"{path}.creators[0].orcid")
    _require(
        creator["orcid"] == EXPECTED_ORCID,
        f"{path}: unexpected ORCID {creator['orcid']!r}",
    )

    keywords = data["keywords"]
    _require(
        type(keywords) is list and len(keywords) == len(EXPECTED_ZENODO_KEYWORDS),
        f"{path}: expected {len(EXPECTED_ZENODO_KEYWORDS)} keywords",
    )
    seen_kw: set[str] = set()
    for idx, kw in enumerate(keywords):
        _require(type(kw) is str and len(kw) > 0 and kw == kw.strip(), f"{path}: invalid keyword[{idx}]")
        _require(kw not in seen_kw, f"{path}: duplicate keyword {kw!r}")
        seen_kw.add(kw)
    _require(
        keywords == EXPECTED_ZENODO_KEYWORDS,
        f"{path}: keywords mismatch with expected release keywords",
    )
    return data


def validate_readme(path: Path) -> str:
    """Validate README.md UTF-8 LF encoding and exact release digest."""
    read_utf8_lf_text(path)
    actual_sha = sha256_file(path)
    _require(
        actual_sha == EXPECTED_README_SHA256,
        f"{path}: README.md SHA-256 mismatch: got {actual_sha}, expected {EXPECTED_README_SHA256}",
    )
    return actual_sha


def _parse_canonical_point(token: str, source: str) -> int:
    _require(
        POS_INT_ASCII_RE.match(token) is not None,
        f"{source}: non-canonical positive integer token {token!r}",
    )
    val = int(token)
    _require(1 <= val <= V, f"{source}: point {val} outside 1..{V}")
    return val


def load_blocks(path: Path, check_lajolla_format: bool = False) -> List[Tuple[int, ...]]:
    """Read and strictly validate a block file in canonical or La Jolla fixed-width format."""
    raw = read_utf8_lf_text(path)
    raw_lines = raw[:-1].split("\n")
    _require(len(raw_lines) > 0, f"{path.name}: no block lines found")

    blocks: List[Tuple[int, ...]] = []
    for idx, line in enumerate(raw_lines, start=1):
        _require(len(line) > 0, f"{path.name}:{idx}: unexpected blank line")
        if check_lajolla_format:
            parts = line.split(" ")
            tokens = [p for p in parts if p != ""]
            vals = [_parse_canonical_point(tok, f"{path.name}:{idx}") for tok in tokens]
            _require(len(vals) == K, f"{path.name}:{idx}: expected {K} points, got {len(vals)}")
            expected_line = "%2d %2d %2d %2d %2d %2d %2d %2d" % tuple(vals)
            _require(
                line == expected_line,
                f"{path.name}:{idx}: format mismatch: {line!r} != {expected_line!r}",
            )
        else:
            tokens = line.split(" ")
            vals = [_parse_canonical_point(tok, f"{path.name}:{idx}") for tok in tokens]
            _require(len(vals) == K, f"{path.name}:{idx}: expected {K} points, got {len(vals)}")
            expected_line = " ".join(str(x) for x in vals)
            _require(
                line == expected_line,
                f"{path.name}:{idx}: non-canonical spacing: {line!r} != {expected_line!r}",
            )

        _require(
            vals == sorted(vals) and len(set(vals)) == K,
            f"{path.name}:{idx}: block is not strictly sorted without duplicates: {vals}",
        )
        blocks.append(tuple(vals))
    return blocks


def count_uncovered(
    blocks: Sequence[Tuple[int, ...]],
    all_t_subsets: Sequence[Tuple[int, ...]],
) -> Tuple[int, Dict[Tuple[int, ...], int]]:
    cov: Dict[Tuple[int, ...], int] = {sub: 0 for sub in all_t_subsets}
    for blk in blocks:
        _require(
            len(blk) == K and all(type(x) is int and 1 <= x <= V for x in blk),
            f"Invalid block tuple: {blk!r}",
        )
        _require(
            list(blk) == sorted(blk) and len(set(blk)) == K,
            f"Block tuple not strictly sorted: {blk!r}",
        )
        for sub in combinations(blk, T):
            cov[sub] += 1
    uncovered = sum(1 for c in cov.values() if c == 0)
    return uncovered, cov


def verify_design(blocks: Sequence[Tuple[int, ...]]) -> Dict[str, Any]:
    """Exhaustively verify all combinatorial invariants of a 273-block C(15,8,6) design."""
    _require(
        len(blocks) == EXPECTED_BLOCKS,
        f"Expected {EXPECTED_BLOCKS} blocks, got {len(blocks)}",
    )
    _require(len(set(blocks)) == EXPECTED_BLOCKS, "Duplicate blocks detected")

    all_6_subsets = list(combinations(range(1, V + 1), T))
    _require(len(all_6_subsets) == EXPECTED_SUBSETS, "Unexpected C(15, 6) subset count")
    uncovered, cov = count_uncovered(blocks, all_6_subsets)
    _require(uncovered == 0, f"Found {uncovered} uncovered 6-subsets")

    hist = dict(sorted(Counter(cov.values()).items()))
    _require(
        hist == EXPECTED_HISTOGRAM,
        f"Coverage histogram mismatch: got {hist}, expected {EXPECTED_HISTOGRAM}",
    )
    _require(sum(hist.values()) == EXPECTED_SUBSETS, "Histogram total mismatch")

    private_counts = [
        sum(1 for sub in combinations(blk, T) if cov[sub] == 1)
        for blk in blocks
    ]
    redundant = sum(1 for p in private_counts if p == 0)
    _require(redundant == 0, f"Found {redundant} redundant blocks")
    priv_range = (min(private_counts), max(private_counts))
    _require(
        priv_range == EXPECTED_PRIVATE_RANGE,
        f"Private 6-subset range mismatch: got {priv_range}, expected {EXPECTED_PRIVATE_RANGE}",
    )

    degrees = [0] * V
    for blk in blocks:
        for pt in blk:
            degrees[pt - 1] += 1
    _require(
        degrees == EXPECTED_POINT_DEGREES,
        f"Point degree vector mismatch: got {degrees}, expected {EXPECTED_POINT_DEGREES}",
    )

    # Adversarial negative controls on the verified blocks (2 / 2 must be rejected)
    dropped_uncovered, _ = count_uncovered(blocks[1:], all_6_subsets)
    _require(
        dropped_uncovered > 0,
        "Negative control 1 failed: dropping 1 block left 0 uncovered",
    )

    b0 = list(blocks[0])
    missing_pts = [p for p in range(1, V + 1) if p not in b0]
    mutated_b0 = tuple(sorted([missing_pts[0]] + b0[1:]))
    mutated_blocks = [mutated_b0] + list(blocks[1:])
    mutated_uncovered, _ = count_uncovered(mutated_blocks, all_6_subsets)
    _require(
        mutated_uncovered > 0,
        "Negative control 2 failed: mutating 1 element left 0 uncovered",
    )

    return {
        "n_blocks": len(blocks),
        "n_subsets": EXPECTED_SUBSETS,
        "uncovered": uncovered,
        "mult_hist": hist,
        "mean_mult": (len(blocks) * math.comb(K, T)) / EXPECTED_SUBSETS,
        "private_counts": private_counts,
        "priv_hist": dict(sorted(Counter(private_counts).items())),
        "priv_min": priv_range[0],
        "priv_max": priv_range[1],
        "priv_mean": sum(private_counts) / len(private_counts),
        "redundant": redundant,
        "degrees": degrees,
        "deg_mean": (len(blocks) * K) / V,
        "dropped_uncovered": dropped_uncovered,
        "mutated_uncovered": mutated_uncovered,
    }


def verify_repository(repo_root: Path, *, verbose: bool = True) -> Dict[str, Any]:
    """Run all witness, parity, combinatorial, metadata, and README checks."""
    primary_path = repo_root / "blocks" / "WIN_15_8_6_273.txt"
    lajolla_path = repo_root / "blocks" / "C_15_8_6_273_lajolla.txt"
    zenodo_path = repo_root / ".zenodo.json"
    readme_path = repo_root / "README.md"

    # 1. Strictly parse both block files and verify exact line & set parity
    blocks = load_blocks(primary_path, check_lajolla_format=False)
    lajolla_blocks = load_blocks(lajolla_path, check_lajolla_format=True)
    _require(blocks == lajolla_blocks, "Line-order parity mismatch between block files")
    _require(set(blocks) == set(lajolla_blocks), "Set parity mismatch between block files")

    # 2. Exhaustive combinatorial verification + built-in negative controls
    stats = verify_design(blocks)

    # 3. Exact cryptographic SHA-256 verification of both block files
    actual_sha = sha256_file(primary_path)
    _require(
        actual_sha == EXPECTED_SHA256,
        f"Primary witness SHA-256 mismatch: got {actual_sha}, expected {EXPECTED_SHA256}",
    )
    actual_lj_sha = sha256_file(lajolla_path)
    _require(
        actual_lj_sha == EXPECTED_LAJOLLA_SHA256,
        f"La Jolla witness SHA-256 mismatch: got {actual_lj_sha}, expected {EXPECTED_LAJOLLA_SHA256}",
    )

    # 4. Strict metadata and README verification
    zenodo = validate_zenodo_json(zenodo_path)
    readme_sha = validate_readme(readme_path)

    if verbose:
        print("C(15, 8, 6) <= 273 INDEPENDENT VERIFICATION: PASS")
        print(f"  Primary file       : {primary_path.name}")
        print(f"  SHA-256            : {actual_sha}")
        print(f"  La Jolla file      : {lajolla_path.name} (exact 273-block parity)")
        print(f"  Blocks             : {stats['n_blocks']} distinct 8-blocks on {{1..{V}}}")
        print(
            f"  6-subsets covered  : {EXPECTED_SUBSETS - stats['uncovered']} / {EXPECTED_SUBSETS} (0 uncovered)"
        )
        print(
            f"  Mean multiplicity  : {stats['mean_mult']:.6f} "
            f"({stats['n_blocks'] * math.comb(K, T)} / {EXPECTED_SUBSETS})"
        )
        print(f"  Multiplicity hist  : {stats['mult_hist']}")
        print(
            f"  Essential blocks   : {stats['n_blocks'] - stats['redundant']} / {stats['n_blocks']} (0 redundant)"
        )
        print(
            f"  Private 6-subsets  : min={stats['priv_min']}, max={stats['priv_max']}, "
            f"mean={stats['priv_mean']:.4f}"
        )
        print(
            f"  Point degrees      : {stats['degrees']} "
            f"(range [{min(stats['degrees'])}, {max(stats['degrees'])}])"
        )
        print(
            f"  Negative control 1 : REJECTED as expected (drop block 0 -> {stats['dropped_uncovered']} uncovered)"
        )
        print(
            f"  Negative control 2 : REJECTED as expected (mutate 1 point -> {stats['mutated_uncovered']} uncovered)"
        )
        print(f"  Metadata & README  : .zenodo.json OK (ORCID {zenodo['creators'][0]['orcid']}), README SHA-256 {readme_sha[:16]}...")

    return {
        "blocks": blocks,
        "stats": stats,
        "primary_sha256": actual_sha,
        "lajolla_sha256": actual_lj_sha,
        "zenodo": zenodo,
        "readme_sha256": readme_sha,
    }


def run_verification(repo_root: Path) -> int:
    verify_repository(repo_root, verbose=True)
    return 0


def _expect_raises(label: str, fn: Any) -> None:
    try:
        fn()
    except ValueError:
        return
    raise ValueError(f"Selftest failed: {label} unexpectedly succeeded")


def run_selftest(repo_root: Path) -> int:
    """Pre-validate shipped baseline cleanly, then verify hostile mutations fail."""
    print("[SELFTEST] Pre-validating clean shipped baseline...")
    baseline = verify_repository(repo_root, verbose=True)
    blocks: List[Tuple[int, ...]] = baseline["blocks"]

    with tempfile.TemporaryDirectory(prefix="cover273_selftest_") as tmp_str:
        tmp = Path(tmp_str)
        primary_raw = read_utf8_lf_text(repo_root / "blocks" / "WIN_15_8_6_273.txt")
        lj_raw = read_utf8_lf_text(repo_root / "blocks" / "C_15_8_6_273_lajolla.txt")
        z_base = load_strict_json(repo_root / ".zenodo.json")

        # 1. Combinatorial mutation controls
        _expect_raises("drop 1 block", lambda: verify_design(blocks[1:]))

        dup_blocks = list(blocks)
        dup_blocks[-1] = dup_blocks[0]
        _expect_raises("duplicate block", lambda: verify_design(dup_blocks))

        b0 = list(blocks[0])
        miss = [p for p in range(1, V + 1) if p not in b0][0]
        mut_blocks = [tuple(sorted([miss] + b0[1:]))] + list(blocks[1:])
        _expect_raises("single-point mutation", lambda: verify_design(mut_blocks))

        # 2. Block file syntax / encoding controls
        p_crlf = tmp / "win_crlf.txt"
        p_crlf.write_bytes(primary_raw.replace("\n", "\r\n").encode("utf-8"))
        _expect_raises("primary CRLF", lambda: load_blocks(p_crlf, check_lajolla_format=False))

        p_bom = tmp / "win_bom.txt"
        p_bom.write_bytes(b"\xef\xbb\xbf" + primary_raw.encode("utf-8"))
        _expect_raises("primary BOM", lambda: load_blocks(p_bom, check_lajolla_format=False))

        p_nul = tmp / "win_nul.txt"
        p_nul.write_bytes((primary_raw[:-1] + "\x00\n").encode("utf-8"))
        _expect_raises("primary NUL", lambda: load_blocks(p_nul, check_lajolla_format=False))

        p_ls = tmp / "win_u2028.txt"
        p_ls.write_bytes(primary_raw.replace("\n", "\u2028", 1).encode("utf-8"))
        _expect_raises("primary U+2028", lambda: load_blocks(p_ls, check_lajolla_format=False))

        p_blank = tmp / "win_blank.txt"
        write_utf8_lf_text(p_blank, primary_raw + "\n")
        _expect_raises("primary blank line", lambda: load_blocks(p_blank, check_lajolla_format=False))

        p_lead0 = tmp / "win_lead0.txt"
        write_utf8_lf_text(p_lead0, "0" + primary_raw)
        _expect_raises("primary leading zero", lambda: load_blocks(p_lead0, check_lajolla_format=False))

        p_plus = tmp / "win_plus.txt"
        write_utf8_lf_text(p_plus, "+" + primary_raw)
        _expect_raises("primary leading plus", lambda: load_blocks(p_plus, check_lajolla_format=False))

        p_unsort = tmp / "win_unsort.txt"
        write_utf8_lf_text(p_unsort, primary_raw.replace("1 2 3 4 5 6 7 8", "2 1 3 4 5 6 7 8", 1))
        _expect_raises("primary unsorted block", lambda: load_blocks(p_unsort, check_lajolla_format=False))

        p_lj_bad = tmp / "lj_bad.txt"
        write_utf8_lf_text(p_lj_bad, lj_raw.replace(" 1  2", "1  2", 1))
        _expect_raises("La Jolla width mismatch", lambda: load_blocks(p_lj_bad, check_lajolla_format=True))

        # 3. Strict JSON controls
        _expect_raises("JSON NaN", lambda: parse_strict_json_text('{"a": NaN}\n'))
        _expect_raises("JSON Infinity", lambda: parse_strict_json_text('{"a": Infinity}\n'))
        _expect_raises("JSON -Infinity", lambda: parse_strict_json_text('{"a": -Infinity}\n'))
        _expect_raises("JSON overflow", lambda: parse_strict_json_text('{"a": 1e999}\n'))
        _expect_raises("JSON underflow", lambda: parse_strict_json_text('{"a": 1e-400}\n'))
        _expect_raises("JSON -0.0", lambda: parse_strict_json_text('{"a": -0.0}\n'))
        _expect_raises("JSON -0", lambda: parse_strict_json_text('{"a": -0}\n'))
        _expect_raises("JSON duplicate key", lambda: parse_strict_json_text('{"a": 1, "a": 2}\n'))
        _expect_raises("JSON surrogate", lambda: parse_strict_json_text('{"a": "\\uD800"}\n'))
        _expect_raises("JSON decoded NUL", lambda: parse_strict_json_text('{"a": "\\u0000"}\n'))

        # 4. .zenodo.json schema and value controls
        z_extra = copy.deepcopy(z_base)
        z_extra["extra"] = "bad"
        p_ze = tmp / "z_extra.json"
        write_utf8_lf_text(p_ze, dump_strict_json(z_extra))
        _expect_raises("Zenodo extra key", lambda: validate_zenodo_json(p_ze))

        z_orcid = copy.deepcopy(z_base)
        z_orcid["creators"][0]["orcid"] = "0009-0002-3379-4541"
        p_zo = tmp / "z_orcid.json"
        write_utf8_lf_text(p_zo, dump_strict_json(z_orcid))
        _expect_raises("Zenodo bad ORCID checksum", lambda: validate_zenodo_json(p_zo))

        z_title = copy.deepcopy(z_base)
        z_title["title"] = z_title["title"].replace("273", "2730", 1)
        p_zt = tmp / "z_title.json"
        write_utf8_lf_text(p_zt, dump_strict_json(z_title))
        _expect_raises("Zenodo altered title", lambda: validate_zenodo_json(p_zt))

        z_desc = copy.deepcopy(z_base)
        z_desc["description"] = z_desc["description"].replace("by 8 blocks", "by 80 blocks", 1)
        p_zd = tmp / "z_desc.json"
        write_utf8_lf_text(p_zd, dump_strict_json(z_desc))
        _expect_raises("Zenodo altered description", lambda: validate_zenodo_json(p_zd))

        # 5. README mutation control
        readme_raw = read_utf8_lf_text(repo_root / "README.md")
        p_rm = tmp / "README.md"
        write_utf8_lf_text(p_rm, readme_raw.replace("273", "272", 1))
        _expect_raises("README altered digest", lambda: validate_readme(p_rm))

        # 6. Subprocess -B and -O/-OO flag propagation check
        cmd = [sys.executable, *python_flag_args(), "-c", "import sys; print(sys.flags.optimize)"]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        _require(proc.returncode == 0, f"Flag propagation probe failed: {proc.stderr}")
        _require(
            proc.stdout.strip() == str(sys.flags.optimize),
            f"Optimize flag mismatch: expected {sys.flags.optimize}, got {proc.stdout.strip()!r}",
        )

    print("[PASS] ALL COVERING DESIGN VERIFIER SELFTESTS PASSED.")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Standalone pure-stdlib verifier for C(15, 8, 6) <= 273."
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=None,
        help="Path to repository root (defaults to parent of verification/).",
    )
    parser.add_argument(
        "--selftest",
        action="store_true",
        help="Pre-validate shipped artifacts cleanly, then run negative-control selftests.",
    )
    args = parser.parse_args(argv)
    repo_root = (
        args.repo_root.resolve()
        if args.repo_root is not None
        else Path(__file__).resolve().parent.parent
    )
    if args.selftest:
        return run_selftest(repo_root)
    return run_verification(repo_root)


if __name__ == "__main__":
    sys.exit(main())
