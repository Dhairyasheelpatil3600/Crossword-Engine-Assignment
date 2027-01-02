from __future__ import annotations
from pathlib import Path
from datetime import date
from concurrent.futures import ThreadPoolExecutor
import json
from engine.news import load_articles, fetch_newsapi, save_articles
from agents.creator_agent import CreatorAgent
from agents.player_agent import PlayerAgent, LIMITS
from evaluation.persona_evaluator import attach_plays
from learning.feedback_analyzer import summarize_feedback
from learning.adaptive_optimizer import Strategy, update_strategy, strategy_dict
from check_puzzle import check as validate_puzzle

PERSONAS = tuple(LIMITS)


def _write_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def _player_view(puzzle):
    grid = ["".join("#" if cell == "#" else "." for cell in row) for row in puzzle["grid"]]
    words = []
    for word in puzzle["words"]:
        visible = {k: v for k, v in word.items() if k != "answer"}
        visible["answer_length"] = len(word["answer"])
        words.append(visible)
    return {"grid": grid, "words": words, "_player_context": puzzle.get("_player_context", {})}


def load_day(day, input_dir, api_key=""):
    path = Path(input_dir) / f"{day}.json"
    if path.exists():
        return load_articles(path, day)
    if api_key:
        articles = fetch_newsapi(day, api_key)
        save_articles(path, articles)
        return articles
    raise FileNotFoundError(f"No {path}. Add a dated article JSON file or configure NEWSAPI_KEY.")


def _load_days(days, input_dir, api_key):
    if len(days) == 1:
        return {days[0]: load_day(days[0], input_dir, api_key)}
    with ThreadPoolExecutor(max_workers=min(5, len(days))) as pool:
        futures = {day: pool.submit(load_day, day, input_dir, api_key) for day in days}
        return {day: futures[day].result() for day in days}


def _validate(puzzle, label):
    errors = validate_puzzle(puzzle)
    if errors:
        raise ValueError(f"{label} failed validation: {'; '.join(errors[:6])}")


def run_training(days, input_dir="data/news", output_dir="data", api_key="", progress_callback=None):
    if len(days) != 5 or len(set(days)) != 5:
        raise ValueError("Training requires exactly five distinct news dates")
    for day in days:
        if date.fromisoformat(day) > date.today():
            raise ValueError(f"Training date cannot be in the future: {day}")
    articles_by_day = _load_days(days, input_dir, api_key)
    strategy, player, log = Strategy(), PlayerAgent(), []
    for index, day in enumerate(days, 1):
        puzzle = CreatorAgent(strategy).create(articles_by_day[day], f"training-{index}", day)
        answer_key = {w["id"]: w["answer"] for w in puzzle["words"]}
        judge = lambda word_id, guess: guess.upper() == answer_key[word_id]
        raw = [player.play(_player_view(puzzle), persona, index * 101 + i, judge)
               for i, persona in enumerate(PERSONAS)]
        attach_plays(puzzle, raw)
        puzzle.pop("_player_context", None)
        _validate(puzzle, f"Training round {index}")
        feedback = summarize_feedback(puzzle)
        before = strategy_dict(strategy)
        strategy, changes = update_strategy(strategy, feedback["scores"])
        log.append({"round": index, "news_date": day, "scores": feedback["scores"],
                    "topic_metrics": feedback["topic_metrics"], "mean_solved": feedback.get("mean_solved", 0),
                    "strategy_before": before, "strategy_after": strategy_dict(strategy), "changes": changes})
        _write_json(Path(output_dir) / "puzzles" / f"training-{index}.json", puzzle)
        if progress_callback:
            progress_callback("training", index, 5, day, feedback["scores"])
    _write_json(Path(output_dir) / "logs" / "improvement_log.json", log)
    _write_json(Path(output_dir) / "logs" / "final_strategy.json", strategy_dict(strategy))
    return strategy, log


def run_final(days, strategy, input_dir="data/news", output_dir="data", api_key="", progress_callback=None):
    if len(days) != 3 or len(set(days)) != 3:
        raise ValueError("Final evaluation requires exactly three distinct unseen news dates")
    training_path = Path(output_dir) / "logs" / "improvement_log.json"
    if training_path.exists():
        trained = {row["news_date"] for row in json.loads(training_path.read_text(encoding="utf-8"))}
        overlap = trained.intersection(days)
        if overlap:
            raise ValueError(f"Final dates must be unseen during training: {sorted(overlap)}")
    for day in days:
        if date.fromisoformat(day) > date.today():
            raise ValueError(f"Final date cannot be in the future: {day}")
    articles_by_day = _load_days(days, input_dir, api_key)
    player, outputs = PlayerAgent(), []
    for index, day in enumerate(days, 1):
        puzzle = CreatorAgent(strategy).create(articles_by_day[day], f"final-{index}", day)
        answer_key = {w["id"]: w["answer"] for w in puzzle["words"]}
        judge = lambda word_id, guess: guess.upper() == answer_key[word_id]
        raw = [player.play(_player_view(puzzle), persona, 900 + index * 17 + i, judge)
               for i, persona in enumerate(PERSONAS)]
        attach_plays(puzzle, raw)
        puzzle.pop("_player_context", None)
        _validate(puzzle, f"Final puzzle {index}")
        path = Path(output_dir) / "puzzles" / f"final-{index}.json"
        _write_json(path, puzzle)
        outputs.append(path)
        if progress_callback:
            progress_callback("final", index, 3, day,
                              {p["persona"]: p["words_solved"] for p in puzzle.get("plays", [])})
    return outputs
