from __future__ import annotations

import random
from engine.candidates import extract_candidates
from engine.clues import generate_clue
from engine.grid import build_grid, GridError
from learning.adaptive_optimizer import Strategy


class CreatorAgent:
    """Create a same-day, source-backed crossword with exactly eight entries."""
    REQUIRED_TOPICS = ("sports", "entertainment", "current_affairs")
    MAX_GRID_ATTEMPTS = 160

    def __init__(self, strategy: Strategy | None = None):
        self.strategy = strategy or Strategy()

    @staticmethod
    def _overlap(answers: list[str]) -> int:
        return sum(
            len(set(answers[i]) & set(answers[j]))
            for i in range(len(answers)) for j in range(i + 1, len(answers))
        )

    def create(self, articles, puzzle_id: str, news_date: str) -> dict:
        dated = [a for a in articles if a.published_date == news_date and a.url.startswith("http") and a.title.strip()]
        if not dated:
            raise ValueError(f"No valid source articles found for {news_date}")
        candidates = extract_candidates(dated, self.strategy)
        unique = {}
        for c in candidates:
            answer = c.answer.upper()
            if 3 <= len(answer) <= 8 and answer.isalpha():
                unique.setdefault(answer, c)
        pool = list(unique.values())
        groups = {
            topic: sorted((c for c in pool if c.topic == topic),
                          key=lambda c: (-c.familiarity, abs(len(c.answer)-5)))[:40]
            for topic in self.REQUIRED_TOPICS
        }
        if any(not groups[t] for t in self.REQUIRED_TOPICS):
            raise ValueError("Missing source-backed candidates for one or more required topics")

        # Deterministic randomized search avoids sorting hundreds of thousands
        # of combinations. Each proposal has one answer per required topic and
        # five additional distinct source-backed answers.
        rng = random.Random(f"{puzzle_id}:{news_date}:{self.strategy.revision}")
        general = sorted(pool, key=lambda c: (-c.familiarity, abs(len(c.answer)-5)))[:220]
        seen, selected, grid = set(), None, None
        attempts = 0
        for _ in range(2500):
            anchor = [rng.choice(groups[t]) for t in self.REQUIRED_TOPICS]
            used = {c.answer.upper() for c in anchor}
            extras_pool = [c for c in general if c.answer.upper() not in used]
            if len(extras_pool) < 5:
                continue
            extras = rng.sample(extras_pool[:160], 5)
            combo = anchor + extras
            answers = [c.answer.upper() for c in combo]
            signature = tuple(sorted(answers))
            if signature in seen or len(set(answers)) != 8:
                continue
            seen.add(signature)
            if self._overlap(answers) < 28:
                continue
            attempts += 1
            try:
                grid = build_grid(answers)
                selected = combo
                break
            except GridError:
                if attempts >= self.MAX_GRID_ATTEMPTS:
                    break
        if selected is None or grid is None:
            raise GridError(f"No valid layout found after {attempts} grid attempts for {news_date}")

        by_answer = {c.answer.upper(): c for c in selected}
        words, context = [], {}
        for entry in grid.entries():
            c = by_answer[entry["answer"].upper()]
            clue = generate_clue(c.answer, c.evidence, c.clue, self.strategy.clue_directness)
            wid = entry["id"]
            words.append({
                **entry, "clue": clue, "topic": c.topic,
                "source": {"title": c.article.title, "url": c.article.url,
                           "published_date": c.article.published_date}
            })
            context[wid] = {"title": c.article.title, "description": c.article.description,
                            "content": c.article.content, "topic": c.topic}
        return {"puzzle_id": puzzle_id, "news_date": news_date, "grid": grid.rows(),
                "words": words, "plays": [], "_player_context": context}
