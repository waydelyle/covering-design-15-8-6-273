# Covering Design C(15, 8, 6) <= 273

An independently verified **273-block** `(15, 8, 6)` covering design lowering the 2008 record `C(15, 8, 6) <= 281` (**J. de Heer and S. Muir, 5 February 2008**) by **8 blocks** (`-2.85%`).

![Diagnostic overview of C(15, 8, 6) <= 273](figures/diagnostic.png)

## Summary of Verified Witness

| Property | Value |
| --- | --- |
| Parameters `(v, k, t)` | `(15, 8, 6)` |
| Number of blocks | **273** (all distinct) |
| Prior record (5 February 2008) | `281` (J. de Heer and S. Muir) |
| Improvement | **-8 blocks** (`281 -> 273`, `-2.85%`) |
| Schonheim lower bound `L(15, 8, 6)` | `222` |
| 6-subsets covered | **5,005 / 5,005** (`0` uncovered) |
| Mean coverage multiplicity | `1.527273` (`7,644 / 5,005`) |
| Multiplicity histogram `{m: count}` | `{1: 3308, 2: 1239, 3: 171, 4: 141, 5: 110, 6: 28, 7: 1, 8: 7}` |
| Inclusion minimality | **273 / 273 essential** (`0` redundant blocks) |
| Private 6-subsets per block (`m = 1`) | Min `4`, max `20`, mean `12.1172` |
| Point degree vector (`1..15`) | `[145, 145, 144, 145, 146, 145, 146, 146, 146, 142, 146, 147, 148, 143, 150]` |
| Point degree range | `[142, 150]` (mean `145.6`) |
| Witness SHA-256 (`blocks/WIN_15_8_6_273.txt`) | `bb1149f72b662e24d0da4aef9659410fc52ba9cf857668287626759ccd2a1897` |

## Record Context & Attribution

- The prior published record `C(15, 8, 6) <= 281` is credited to **J. de Heer and S. Muir (5 February 2008)**.
- This archive records an independently verified 8-block improvement over the live Leaps in Bounds / La Jolla Covering Repository v1.2.1 benchmark and the table published at `dmgordon.org/AI_Results/`.
- Note on external verification: the live La Jolla Covering Repository web frontend (`dmgordon.org/cover`) could not be queried directly due to Cloudflare protection at archival time; this repository includes a clean fixed-width block file ready for direct submission to Dan Gordon's La Jolla Covering Repository (`blocks/C_15_8_6_273_lajolla.txt`).

## Descent Methodology

Starting from a verified 281-block covering design, block count was reduced monotonically across the sequence:

```text
281 -> 280 -> 278 -> 277 -> 276 -> 275 -> 274 -> 273
```

The search combined three complementary combinatorial optimization techniques:

1. **XOR-owner chain DFS**: maintaining incremental ownership tables over uniquely covered (`m = 1`) 6-subsets to perform exact local block deletions and multi-block repair chains without full re-enumeration.
2. **Binary-partition 2-group descent**: decomposing the 15-point ground set into structured binary partitions and executing orbit-preserving block swaps under 2-group actions to compress high-multiplicity overlap clusters.
3. **Sylow-2 / Klein `4 + 4 + 7` subgroup descent with simulated annealing reheats**: imposing Klein four-group and Sylow-2 symmetries across a `4 + 4 + 7` partition of `{1..15}`, followed by symmetry-breaking local search with periodic simulated annealing reheats to escape local minima while preserving full 6-subset coverage.

## Repository Contents

- `blocks/WIN_15_8_6_273.txt`: Canonical 273-block witness (1-indexed, sorted 8-element blocks on `{1..15}`).
- `blocks/C_15_8_6_273_lajolla.txt`: La Jolla Covering Repository (`dmgordon.org/cover`) submission file using fixed-width `"%2d %2d %2d %2d %2d %2d %2d %2d"` formatting with no header or comment lines. Exact set and line parity with `blocks/WIN_15_8_6_273.txt`.
- `verification/verify_covering.py`: Zero-dependency pure-stdlib Python verifier checking SHA-256 integrity, block-file parity, exhaustive coverage of all 5,005 6-subsets, coverage multiplicity histogram, inclusion minimality, point degree vector, and two adversarial negative controls (block deletion and single-point mutation).
- `figures/make_diagnostic.py` & `figures/diagnostic.png`: Reproducible script and publication-grade four-panel structural diagnostic figure generated directly from `blocks/WIN_15_8_6_273.txt`.
- `.zenodo.json`: Academic dataset metadata for Zenodo archival.
- `SHA256SUMS`: Cryptographic checksums for all tracked artifacts.
- `LICENSE`: MIT License (Copyright 2026 Wayde Lyle).

## Independent Verification

Requires Python 3.8+ (standard library only, zero third-party packages):

```bash
python3 verification/verify_covering.py
shasum -a 256 -c SHA256SUMS
```

Expected output confirms:
- Exact SHA-256 match for `blocks/WIN_15_8_6_273.txt`
- Exact 273-block parity with `blocks/C_15_8_6_273_lajolla.txt`
- `5,005 / 5,005` 6-subsets covered (`0` uncovered)
- `273 / 273` essential blocks (`0` redundant, private range `[4, 20]`)
- `2 / 2` adversarial negative controls rejected

## License

Released under the [MIT License](LICENSE).
