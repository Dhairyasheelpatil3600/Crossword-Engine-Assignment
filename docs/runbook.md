# Running the assignment pipeline

## Required inputs

The training pipeline requires five distinct dates. The final evaluation requires three additional dates that do not overlap training. Every selected answer must be supported by an article published on that exact date.

NewsAPI historical access is controlled by the API account's plan. If the API rejects a date, export genuine articles for that date into `data/news/YYYY-MM-DD.json`; do not relabel articles from another day. Each article needs `title`, `url`, `published_date`, and a topic (`sports`, `entertainment`, `current_affairs`, or `other`). Description and content are recommended because they improve clue and player evidence.

## Windows setup

1. Create a private `.env` file in the repository root. Add `NEWSAPI_KEY=your_key`. Never commit `.env`.
2. Install dependencies: `python -m pip install -r requirements.txt`.
3. Run the tests: `python -m unittest discover -s tests -v`.
4. Run five training dates:
   ```powershell
   python main.py train --days YYYY-MM-DD YYYY-MM-DD YYYY-MM-DD YYYY-MM-DD YYYY-MM-DD
   ```
5. Run three unseen final dates:
   ```powershell
   python main.py final --days YYYY-MM-DD YYYY-MM-DD YYYY-MM-DD
   ```
6. Validate all final files:
   ```powershell
   python main.py validate data/puzzles/final-1.json data/puzzles/final-2.json data/puzzles/final-3.json
   ```

The creator now filters out articles from other dates and uses a bounded search budget so an unsuitable candidate pool fails with a clear error instead of running indefinitely. A bounded failure means the date's source pool still needs more suitable, same-day candidates; it is not permission to weaken source-date checks.

## Generated submission artifacts

A successful training run writes `data/puzzles/training-1.json` through `training-5.json`, `data/logs/improvement_log.json`, and `data/logs/final_strategy.json`. A successful final run writes `data/puzzles/final-1.json` through `final-3.json`. Keep these generated JSON files with the submission. The final puzzle JSONs must pass `check_puzzle.py`.
