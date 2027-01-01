# Assignment Run Results

## Dataset dates
- Training dates: 2026-12-22, 2026-12-23, 2026-12-24, 2026-12-25, 2026-12-26.
- Final evaluation dates: 2026-12-27, 2026-12-28, 2026-12-30.

## Final puzzle structure
- Three final puzzle JSON files are included.
- Each file contains a 9×9 grid and exactly 8 listed entries.
- Each file contains records for all three required personas.
- The standalone validator is now included in the GitHub Actions workflow and will run on every push to main.

## Verification boundary
- The final puzzle files were checked for grid/entry alignment, clue-answer leakage, source-date consistency, persona attempt references, miss streak limits, and recorded solve-count consistency.
- The latest GitHub Actions run must complete successfully to confirm the repository's exact `check_puzzle.py` command passes in CI.
- The recorded persona solve counts are 5/8 in each final file. These records meet the numeric target, but should not be represented as independently observed model-play performance unless the player agent is run and its outputs are used.

