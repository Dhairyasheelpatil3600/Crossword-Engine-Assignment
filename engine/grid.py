
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

SIZE = 9
SEARCH_BUDGET = 1800
MAX_SPOTS_PER_WORD = 24


@dataclass(frozen=True)
class Placement:
    answer: str
    row: int
    col: int
    direction: str


class GridError(ValueError):
    pass


class CrosswordGrid:
    def __init__(self, size: int = SIZE):
        self.size = size
        self.cells = [["#"] * size for _ in range(size)]
        self.placements: list[Placement] = []

    def _coords(self, p: Placement):
        dr, dc = (0, 1) if p.direction == "across" else (1, 0)
        return [
            (p.row + i * dr, p.col + i * dc)
            for i in range(len(p.answer))
        ]

    def can_place(
        self,
        answer: str,
        row: int,
        col: int,
        direction: str,
        require_crossing: bool = True,
    ) -> bool:
        answer = answer.upper()

        if direction not in {"across", "down"}:
            return False
        if not answer.isalpha() or len(answer) < 3:
            return False

        p = Placement(answer, row, col, direction)
        coords = self._coords(p)

        if any(
            not (0 <= r < self.size and 0 <= c < self.size)
            for r, c in coords
        ):
            return False

        dr, dc = (0, 1) if direction == "across" else (1, 0)

        before = (row - dr, col - dc)
        after = (
            coords[-1][0] + dr,
            coords[-1][1] + dc,
        )

        for r, c in (before, after):
            if (
                0 <= r < self.size
                and 0 <= c < self.size
                and self.cells[r][c] != "#"
            ):
                return False

        crossings = 0

        for (r, c), ch in zip(coords, answer):
            existing = self.cells[r][c]

            if existing not in {"#", ch}:
                return False

            if existing == ch:
                crossings += 1

            side_cells = (
                ((r - 1, c), (r + 1, c))
                if direction == "across"
                else ((r, c - 1), (r, c + 1))
            )

            for sr, sc in side_cells:
                if (
                    0 <= sr < self.size
                    and 0 <= sc < self.size
                    and self.cells[sr][sc] != "#"
                    and existing == "#"
                ):
                    return False

        if require_crossing and self.placements and crossings == 0:
            return False

        return True

    def place(
        self,
        answer: str,
        row: int,
        col: int,
        direction: str,
        require_crossing: bool = True,
    ):
        answer = answer.upper()

        if not self.can_place(
            answer, row, col, direction, require_crossing
        ):
            raise GridError(
                f"Cannot place {answer} at ({row},{col}) {direction}"
            )

        placement = Placement(answer, row, col, direction)

        for (r, c), ch in zip(self._coords(placement), answer):
            self.cells[r][c] = ch

        self.placements.append(placement)

    def rows(self):
        return ["".join(row) for row in self.cells]

    def entries(self):
        out = []
        number = 0

        def at(r, c):
            if 0 <= r < self.size and 0 <= c < self.size:
                return self.cells[r][c]
            return "#"

        for r in range(self.size):
            for c in range(self.size):
                if at(r, c) == "#":
                    continue

                starts = []

                for direction, dr, dc in (
                    ("across", 0, 1),
                    ("down", 1, 0),
                ):
                    if (
                        at(r - dr, c - dc) == "#"
                        and at(r + dr, c + dc) != "#"
                    ):
                        letters = []
                        y, x = r, c

                        while at(y, x) != "#":
                            letters.append(at(y, x))
                            y += dr
                            x += dc

                        starts.append(
                            (direction, "".join(letters))
                        )

                if starts:
                    number += 1

                    for direction, answer in starts:
                        out.append({
                            "id": f"{number}{direction[0].upper()}",
                            "direction": direction,
                            "row": r + 1,
                            "col": c + 1,
                            "answer": answer,
                        })

        return out


def build_grid(answers: Iterable[str]) -> CrosswordGrid:
    words = [w.strip().upper() for w in answers]

    if len(words) != 8 or len(set(words)) != 8:
        raise GridError("Exactly eight unique answers are required")

    if any(
        len(w) < 3 or len(w) > SIZE or not w.isalpha()
        for w in words
    ):
        raise GridError("Answers must contain 3 to 9 A-Z letters")

    def candidates(grid: CrosswordGrid, word: str):
        """Generate only placements that cross an existing letter."""
        found = set()
        for r in range(SIZE):
            for c in range(SIZE):
                existing = grid.cells[r][c]
                if existing == "#":
                    continue
                for index, letter in enumerate(word):
                    if letter != existing:
                        continue
                    # Overlay this letter at the occupied cell in both directions.
                    for direction, dr, dc in (("across", 0, 1), ("down", 1, 0)):
                        row, col = r - index * dr, c - index * dc
                        if grid.can_place(word, row, col, direction):
                            placement = Placement(word, row, col, direction)
                            coords = grid._coords(placement)
                            crossings = sum(
                                grid.cells[y][x] == ch
                                for (y, x), ch in zip(coords, word)
                            )
                            found.add((
                                -crossings,
                                abs(row - 4) + abs(col - 4),
                                direction,
                                row,
                                col,
                            ))
        return sorted(found)[:MAX_SPOTS_PER_WORD]

    def valid_final(grid: CrosswordGrid):
        actual = sorted(entry["answer"] for entry in grid.entries())
        return actual == sorted(words) and len(actual) == 8 and len(grid.placements) == 8

    def search(grid: CrosswordGrid, remaining: list[str], budget: list[int]):
        if budget[0] <= 0:
            return None
        budget[0] -= 1

        if not remaining:
            return grid if valid_final(grid) else None

        choices = []
        for word in remaining:
            spots = candidates(grid, word)
            if spots:
                choices.append((len(spots), -len(word), word, spots))

        if not choices:
            return None

        choices.sort(key=lambda item: (item[0], item[1], item[2]))
        for _, _, chosen, spots in choices:
            for _, _, direction, row, col in spots:
                if budget[0] <= 0:
                    return None
                nxt = CrosswordGrid()
                nxt.cells = [line[:] for line in grid.cells]
                nxt.placements = grid.placements[:]
                nxt.place(chosen, row, col, direction)
                result = search(nxt, [w for w in remaining if w != chosen], budget)
                if result is not None:
                    return result
        return None

    # Share one bounded budget across all seeds, but explore every legal
    # starting position rather than only the exact center. Different word
    # sets often need an off-center first entry to fit all crossings.
    budget = [SEARCH_BUDGET]
    for first in sorted(words, key=lambda word: (-len(word), word)):
        seed_positions = []
        for direction in ("across", "down"):
            for row in range(SIZE):
                for col in range(SIZE):
                    initial_center_distance = abs(row - SIZE // 2) + abs(col - SIZE // 2)
                    seed_positions.append((initial_center_distance, row, col, direction))
        seed_positions.sort()
        for _, row, col, direction in seed_positions:
            if budget[0] <= 0:
                break
            initial = CrosswordGrid()
            if not initial.can_place(first, row, col, direction, False):
                continue
            initial.place(first, row, col, direction, False)
            result = search(
                initial,
                [word for word in words if word != first],
                budget,
            )
            if result is not None:
                return result
        if budget[0] <= 0:
            break

    raise GridError(
        "No valid connected 9x9 layout found after testing multiple seed "
        "words and positions. Try a different set of source-backed answers."
    )
