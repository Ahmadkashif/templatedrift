"""Compare three versions of a file: as the template made it, as the template makes it now, and as the project has it."""

from dataclasses import dataclass, field
from difflib import SequenceMatcher

HAS, CLEAN, CLASH, REMOVED = "has it", "clean", "clash", "removed"


@dataclass
class Change:
    kind: str              # one of the four above
    old: list[str]         # lines as the template made them
    new: list[str]         # lines as the template makes them now
    mine: list[str]        # lines in the project
    line: int = 1          # where in the project's file
    start: int = 0         # where in the old template file, counted from 0


@dataclass
class FileResult:
    path: str
    action: str                                   # "edit", "add" or "delete"
    changes: list[Change] = field(default_factory=list)
    merged: bytes | None = None                   # the project's file with the clean changes in; None if it should not exist
    mode: str = "100644"

    def count(self, kind: str) -> int:
        return sum(c.kind == kind for c in self.changes)


def hunks(a: list[str], b: list[str]) -> list[tuple[int, int, int, int]]:
    return [(i, j, k, m) for tag, i, j, k, m in SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if tag != "equal"]


def three_way(old: list[str], new: list[str], mine: list[str]) -> tuple[list[Change], list[str]]:
    """A template change is clean only if the project left those lines, and the lines next to them, as they were."""
    theirs, ours = hunks(old, new), hunks(old, mine)
    out, merged, t, o, done = [], [], 0, 0, 0
    shift = lambda hs, n, at: (hs[n - 1][3] - hs[n - 1][1] if n else 0) + at  # position in the other file of an untouched line
    while t < len(theirs) or o < len(ours):
        start = min(h[n][0] for h, n in ((theirs, t), (ours, o)) if n < len(h))
        end, t0, o0, grew = start, t, o, True
        while grew:
            grew = False
            if t < len(theirs) and theirs[t][0] <= end:
                end, t, grew = max(end, theirs[t][1]), t + 1, True
            if o < len(ours) and ours[o][0] <= end:
                end, o, grew = max(end, ours[o][1]), o + 1, True
        new_part = new[shift(theirs, t0, start):shift(theirs, t, end)]
        at = shift(ours, o0, start)
        my_part = mine[at:shift(ours, o, end)]
        merged += old[done:start]
        if t == t0:
            merged += my_part                     # only the project changed this
        else:
            kind = CLEAN if o == o0 else HAS if my_part == new_part else CLASH
            out.append(Change(kind, old[start:end], new_part, my_part, at + 1, start))
            merged += new_part if kind == CLEAN else my_part
        done = end
    return out, merged + old[done:]


def text(data: bytes) -> list[str] | None:
    if b"\0" in data:
        return None
    try:
        parts = data.decode("utf-8").split("\n")  # splitlines() would also break on form feeds and other marks
    except UnicodeDecodeError:
        return None
    return [x + "\n" for x in parts[:-1]] + ([parts[-1]] if parts[-1] else [])


def compare(path: str, old: bytes | None, new: bytes | None, mine: bytes | None, mode: str = "100644") -> FileResult | None:
    """None when the template did not change this file."""
    if old == new:
        return None
    lines = lambda d: [] if d is None else (text(d) or ["(binary file)\n"] if d else [])
    whole = lambda kind: [Change(kind, lines(old), lines(new), lines(mine))]
    if old is None:
        kind = CLEAN if mine is None else HAS if mine == new else CLASH
        return FileResult(path, "add", whole(kind), new if kind == CLEAN else mine, mode)
    if mine is None:
        return FileResult(path, "edit" if new is not None else "delete", whole(REMOVED if new is not None else HAS), None, mode)
    if new is None:
        kind = CLEAN if mine == old else CLASH
        return FileResult(path, "delete", whole(kind), None if kind == CLEAN else mine, mode)
    a, b, c = text(old), text(new), text(mine)
    if a is None or b is None or c is None:
        kind = HAS if mine == new else CLEAN if mine == old else CLASH
        return FileResult(path, "edit", whole(kind), new if kind == CLEAN else mine, mode)
    changes, merged = three_way(a, b, c)
    return FileResult(path, "edit", changes, "".join(merged).encode(), mode)
