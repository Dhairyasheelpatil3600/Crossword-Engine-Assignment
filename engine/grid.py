from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

SIZE = 9
SEARCH_BUDGET = 9000
MAX_SPOTS_PER_WORD = 16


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
        return [(p.row + i * dr, p.col + i * dc) for i in range(len(p.answer))]

    def can_place(self, answer: str, row: int, col: int, direction: str, require_crossing: bool = True) -> bool:
        answer = answer.upper()
        if direction not in {"across", "down"} or not answer.isalpha() or len(answer) < 3:
            return False
        p = Placement(answer, row, col, direction)
        coords = self._coords(p)
        if any(not (0 <= r < self.size and 0 <= c < self.size) for r, c in coords):
            return False
        dr, dc = (0, 1) if direction == "across" else (1, 0)
        before, after = (row - dr, col - dc), (coords[-1][0] + dr, coords[-1][1] + dc)
        for r, c in (before, after):
            if 0 <= r < self.size and 0 <= c < self.size and self.cells[r][c] != "#":
                return False
        crossings = 0
        for (r, c), ch in zip(coords, answer):
            existing = self.cells[r][c]
            if existing not in {"#", ch}:
                return False
            if existing == ch:
                crossings += 1
            side_cells = ((r - 1, c), (r + 1, c)) if direction == "across" else ((r, c - 1), (r, c + 1))
            for sr, sc in side_cells:
                if 0 <= sr < self.size and 0 <= sc < self.size and self.cells[sr][sc] != "#" and existing == "#":
                    return False
        return not (require_crossing and self.placements and crossings == 0)

    def place(self, answer: str, row: int, col: int, direction: str, require_crossing: bool = True):
        answer = answer.upper()
        if not self.can_place(answer, row, col, direction, require_crossing):
            raise GridError(f"Cannot place {answer} at ({row},{col}) {direction}")
        placement = Placement(answer, row, col, direction)
        for (r, c), ch in zip(self._coords(placement), answer):
            self.cells[r][c] = ch
        self.placements.append(placement)

    def rows(self):
        return ["".join(row) for row in self.cells]

    def entries(self):
        out, number = [], 0
        def at(r, c):
            return self.cells[r][c] if 0 <= r < self.size and 0 <= c < self.size else "#"
        for r in range(self.size):
            for c in range(self.size):
                if at(r, c) == "#":
                    continue
                starts = []
                for direction, dr, dc in (("across", 0, 1), ("down", 1, 0)):
                    if at(r-dr, c-dc) == "#" and at(r+dr, c+dc) != "#":
                        letters, y, x = [], r, c
                        while at(y, x) != "#":
                            letters.append(at(y, x)); y += dr; x += dc
                        starts.append((direction, "".join(letters)))
                if starts:
                    number += 1
                    for direction, answer in starts:
                        out.append({"id": f"{number}{direction[0].upper()}", "direction": direction,
                                    "row": r + 1, "col": c + 1, "answer": answer})
        return out


def build_grid(answers: Iterable[str]) -> CrosswordGrid:
    """Bounded backtracking crossword builder with crossing-only placements."""
    words = [w.strip().upper() for w in answers]
    if len(words) != 8 or len(set(words)) != 8:
        raise GridError("Exactly eight unique answers are required")
    if any(len(w) < 3 or len(w) > SIZE or not w.isalpha() for w in words):
        raise GridError("Answers must contain 3 to 9 A-Z letters")

    def spots(grid, word):
        found = []
        for r in range(SIZE):
            for c in range(SIZE):
                ch = grid.cells[r][c]
                if ch == "#":
                    continue
                for i, letter in enumerate(word):
                    if letter != ch:
                        continue
                    for direction, dr, dc in (("across", 0, 1), ("down", 1, 0)):
                        rr, cc = r - i * dr, c - i * dc
                        if grid.can_place(word, rr, cc, direction):
                            p = Placement(word, rr, cc, direction)
                            crossings = sum(grid.cells[y][x] == z for (y, x), z in zip(grid._coords(p), word))
                            found.append((-crossings, abs(rr-4)+abs(cc-4), direction, rr, cc))
        return sorted(set(found))[:12]

    def final_ok(grid):
        actual = sorted(x["answer"] for x in grid.entries())
        return actual == sorted(words) and len(grid.placements) == 8

    budget = [9000]
    def dfs(grid, remaining):
        budget[0] -= 1
        if budget[0] < 0:
            return None
        if not remaining:
            return grid if final_ok(grid) else None
        options = []
        for word in remaining:
            ps = spots(grid, word)
            if ps:
                options.append((len(ps), -len(word), word, ps))
        if not options:
            return None
        options.sort(key=lambda x: (x[0], x[1], x[2]))
        for _, _, word, ps in options[:3]:
            rest = [w for w in remaining if w != word]
            for _, _, direction, row, col in ps[:8]:
                child = CrosswordGrid()
                child.cells = [line[:] for line in grid.cells]
                child.placements = grid.placements[:]
                child.place(word, row, col, direction)
                answer = dfs(child, rest)
                if answer is not None:
                    return answer
                if budget[0] < 0:
                    return None
        return None

    budget = [9000]
    for first in sorted(words, key=lambda w: (-len(w), w)):
        seed_positions = sorted((abs(r-4)+abs(c-4), r, c, d)
                                for d in ("across", "down")
                                for r in range(SIZE) for c in range(SIZE))
        for _, row, col, direction in seed_positions:
            if budget[0] < 0:
                break
            initial = CrosswordGrid()
            if not initial.can_place(first, row, col, direction, False):
                continue
            initial.place(first, row, col, direction, False)
            result = dfs(initial, [w for w in words if w != first])
            if result is not None:
                return result
        if budget[0] < 0:
            break
    raise GridError("No valid connected 9x9 layout found within bounded search")
