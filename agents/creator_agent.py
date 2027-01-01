from __future__ import annotations

from itertools import combinations, product

from engine.candidates import extract_candidates
from engine.clues import generate_clue
from engine.grid import build_grid, GridError
from learning.adaptive_optimizer import Strategy


class CreatorAgent:
    """Build a dated, source-backed eight-entry puzzle with bounded search."""

    REQUIRED_TOPICS = ("sports", "entertainment", "current_affairs")
    MAX_GRID_ATTEMPTS = 320

    def __init__(self, strategy: Strategy | None = None):
        self.strategy = strategy or Strategy()

    @staticmethod
    def _compatibility(answer: str, others: list[str]) -> int:
        # A quick upper-bound signal: words sharing more distinct letters
        # generally offer more possible crossing points.
        letters = set(answer)
        return sum(len(letters.intersection(set(other))) for other in others if other != answer)

    def create(self, articles, puzzle_id: str, news_date: str) -> dict:
        # Never mix stories from adjacent dates into a daily puzzle.
        dated_articles = [
            article for article in articles
            if article.published_date == news_date
            and article.url.startswith("http")
            and article.title.strip()
        ]
        if not dated_articles:
            raise ValueError(f"No valid source articles found for {news_date}.")

        pool = extract_candidates(dated_articles, self.strategy)
        unique = {}
        for candidate in pool:
            answer = candidate.answer.upper()
            if 3 <= len(answer) <= 8 and answer.isalpha():
                unique.setdefault(answer, candidate)
        pool = list(unique.values())

        groups = {
            topic: sorted(
                (c for c in pool if c.topic == topic),
                key=lambda c: (-c.familiarity, abs(len(c.answer) - 5), c.answer)
            )[:40]
            for topic in self.REQUIRED_TOPICS
        }
        if any(not groups[topic] for topic in self.REQUIRED_TOPICS):
            missing = [topic for topic in self.REQUIRED_TOPICS if not groups[topic]]
            raise ValueError(
                "Not enough same-day source-backed candidates for required topics: "
                + ", ".join(missing)
            )

        # Prioritize balanced topic anchors, then choose remaining answers for
        # letter overlap and manageable lengths. Keep grid calls strictly bounded.
        anchors = list(product(*(groups[t][:40] for t in self.REQUIRED_TOPICS)))
        anchors.sort(key=lambda trio: (
            -sum(c.familiarity for c in trio),
            -sum(self._compatibility(c.answer.upper(),
                [x.answer.upper() for x in trio if x is not c]) for c in trio)
        ))

        # Limit anchor triples before constructing extra combinations. This keeps
        # candidate exploration broad without spending time materializing millions
        # of combinations that can never reach the bounded grid search.
        anchors = anchors[:256]

        # Build a diverse queue of complete eight-answer sets. The previous
        # approach tried only one extra-word combination per anchor triple;
        # that can waste all attempts on individually strong but unplaceable
        # sets. Round-robin the best combinations from different topic anchors.
        proposals = []
        for anchor_index, anchor in enumerate(anchors):
            anchor_answers = {c.answer.upper() for c in anchor}
            remaining = [
                c for c in pool
                if c.answer.upper() not in anchor_answers
            ]
            anchor_words = [c.answer.upper() for c in anchor]
            remaining.sort(key=lambda c: (
                -self._compatibility(c.answer.upper(), anchor_words),
                abs(len(c.answer) - 5),
                -c.familiarity,
                c.answer
            ))
            extras_pool = remaining[:32]
            extra_sets = list(combinations(extras_pool, 5))

            def set_score(extra):
                all_candidates = list(anchor) + list(extra)
                answers = [c.answer.upper() for c in all_candidates]
                overlap = sum(
                    len(set(answers[i]) & set(answers[j]))
                    for i in range(len(answers))
                    for j in range(i + 1, len(answers))
                )
                # Penalize morphological and spelling-near-duplicates: they
                # consume slots without adding much useful crossing variety.
                near_duplicates = 0
                for i in range(len(answers)):
                    for j in range(i + 1, len(answers)):
                        a, b = answers[i], answers[j]
                        if a + "S" == b or b + "S" == a:
                            near_duplicates += 1
                        elif min(len(a), len(b)) >= 5:
                            common_prefix = 0
                            for x, y in zip(a, b):
                                if x != y:
                                    break
                                common_prefix += 1
                            common_suffix = 0
                            for x, y in zip(a[::-1], b[::-1]):
                                if x != y:
                                    break
                                common_suffix += 1
                            if max(common_prefix, common_suffix) >= 4:
                                near_duplicates += 1
                length_penalty = sum(abs(len(answer) - 5) for answer in answers)
                familiarity = sum(c.familiarity for c in all_candidates)
                # Prefer sets with many shared letters, balanced lengths and
                # fewer near-duplicates. Familiarity breaks close ties only.
                return (near_duplicates * 100 - overlap, length_penalty, -familiarity)

            extra_sets.sort(key=set_score)
            # Keep a few alternatives per anchor, then interleave below.
            for rank, extra in enumerate(extra_sets[:20]):
                combo = list(anchor) + list(extra)
                answers = [c.answer.upper() for c in combo]
                proposals.append((rank, anchor_index, set_score(extra), combo, answers))

        # Rank complete sets by actual crossing potential first, rather than
        # allowing familiarity-ranked anchors to dominate the search.
        anchor_limit = 256
        proposals.sort(key=lambda item: (item[2], item[0], item[1]))
        selected = None
        grid = None
        attempts = 0
        last_attempted_answers = []
        seen_sets = set()
        for _, _, _, combo, answers in proposals:
            signature = tuple(sorted(answers))
            if signature in seen_sets:
                continue
            seen_sets.add(signature)
            if attempts >= self.MAX_GRID_ATTEMPTS:
                break
            attempts += 1
            last_attempted_answers = answers.copy()
            try:
                candidate_grid = build_grid(answers)
            except GridError:
                continue
            selected, grid = combo, candidate_grid
            break

        if selected is None or grid is None:
            raise GridError(
                f"No compatible eight-word layout found after {attempts} bounded attempts "
                f"for {news_date}. Last attempted answers: {last_attempted_answers}. Add more same-day articles or improve candidate coverage."
            )

        by_answer = {c.answer.upper(): c for c in selected}
        words, private_context = [], {}
        for entry in grid.entries():
            candidate = by_answer[entry["answer"].upper()]
            clue = generate_clue(
                candidate.answer, candidate.evidence, candidate.clue,
                self.strategy.clue_directness
            )
            word_id = entry["id"]
            words.append({
                **entry,
                "clue": clue,
                "topic": candidate.topic,
                "source": {
                    "title": candidate.article.title,
                    "url": candidate.article.url,
                    "published_date": candidate.article.published_date
                }
            })
            private_context[word_id] = {
                "title": candidate.article.title,
                "description": candidate.article.description,
                "content": candidate.article.content,
                "topic": candidate.topic
            }

        return {
            "puzzle_id": puzzle_id,
            "news_date": news_date,
            "grid": grid.rows(),
            "words": words,
            "plays": [],
            "_player_context": private_context
        }
