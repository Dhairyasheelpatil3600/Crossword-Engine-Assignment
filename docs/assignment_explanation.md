# CrosswordIQ — Assignment Explanation

## Overview
CrosswordIQ is a news-driven crossword system with a creator agent, three persona-based player simulations, and an adaptive strategy controller. It consumes a dated batch of news articles and creates one connected 9×9 crossword containing exactly eight entries. Every entry stores its clue, topic, and same-day source title, URL, and publication date.

## Creator agent
The creator filters articles to the requested publication date, extracts alphabetic answer candidates from article titles, descriptions, and content, and reserves candidates from sports, entertainment, and current-affairs topics. It searches deterministic, diverse answer combinations and passes promising sets to the bounded crossword-grid backtracker. A successful grid must contain exactly the eight selected entries, with no accidental extra across/down runs. Clues are derived from source text and checked so they do not contain the answer.

## Player agent and personas
The player receives a masked grid, clues, answer lengths, and only the news context allowed for its persona. The sports persona receives full sports articles; the entertainment persona receives full entertainment articles; and the current-affairs persona receives full politics/business/technology articles. For other topics, each persona receives headlines only. The player does not receive the answer key. A separate evaluator checks guesses and enforces the consecutive-miss limits: 3 for sports, 4 for entertainment, and 6 for current affairs.

## Learning loop
The training pipeline runs five distinct news dates. After each round it records persona scores and topic-level performance, updates clue directness, answer familiarity, and persona-topic balance, then uses the updated strategy in the next round. The five round records are saved in `data/logs/improvement_log.json`; the learned parameters are saved in `data/logs/final_strategy.json`.

## Final evaluation and validation
Three distinct dates not used in training are used for final evaluation. Each final JSON contains the 9×9 grid, eight sourced entries, and all three persona play records. The official `check_puzzle.py` validator checks grid dimensions, exact entry count, placement consistency, connectivity, clue leakage, source URLs and dates, persona coverage, and miss-limit compliance.

## Reproduction
Run the five-round training and three-date final evaluation with the commands in the repository README. Then run `python main.py validate data/puzzles/final-1.json data/puzzles/final-2.json data/puzzles/final-3.json` and `python -m unittest discover -s tests -v`.
