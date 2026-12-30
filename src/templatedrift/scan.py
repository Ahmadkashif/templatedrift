"""One project against its template: what it is missing, and what can be put in without touching local changes."""

import difflib
import fnmatch
import json
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .git import GitError, Tree, commit_id, commit_time, git, tree
from .merge import CLASH, CLEAN, HAS, REMOVED, FileResult, compare
from .render import RenderError, render

RECORD = ".cruft.json"
DAY = 86400


@dataclass
class Report:
    name: str
    status: str                      # "current", "behind" or "unreadable"
    why: str = ""
    at: str = ""
    days: int = 0                    # age of the project's template version when the target version came out
    files: list[FileResult] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)

    def count(self, kind: str) -> int:
        return sum(f.count(kind) for f in self.files)

    @property
    def missing(self) -> int:
        return self.count(CLEAN) + self.count(CLASH)


class Template:
    """A template repository, with each version read once."""

    def __init__(self, repo: Path, to: str = "HEAD"):
        self.repo, self.to, self.trees = repo, commit_id(repo, to), {}
        self.time = commit_time(repo, self.to)

    def tree(self, rev: str) -> Tree:
        if rev not in self.trees:
            self.trees[rev] = tree(self.repo, rev)
        return self.trees[rev]

    def place(self, rev: str) -> str:
        """Where `rev` stands against the target: "behind", "current" (the same or newer) or "aside"."""
        base = git(self.repo, "merge-base", rev, self.to).decode().strip() if rev != self.to else rev
        return "current" if base == self.to or rev == self.to else "behind" if base == rev else "aside"


def matches(path: str, globs: list[str]) -> bool:
    return any(fnmatch.fnmatch(path, g) or path.startswith(g.rstrip("/*") + "/") and not any(c in g.rstrip("/*") for c in "*?[") for g in globs)


def left_alone(record: dict, files: Tree, new_template: Tree) -> list[str]:
    """Files that the project, or the template's own settings, keep out of updates."""
    globs = list(record.get("skip") or [])
    try:
        globs += tomllib.loads(files["pyproject.toml"][1].decode())["tool"]["cruft"]["skip"]
    except (KeyError, ValueError, TypeError):
        pass
    globs += json.loads(new_template["cookiecutter.json"][1]).get("_exclude_on_template_update") or []
    return [g for g in globs if isinstance(g, str)]


def compare_trees(old: Tree, new: Tree, mine: Tree, skip: list[str]) -> tuple[list[FileResult], list[str]]:
    results, skipped = [], []
    get = lambda t, p: t[p][1] if p in t else None
    for path in sorted(old.keys() | new.keys()):
        if get(old, path) == get(new, path):
            continue
        if path == RECORD or matches(path, skip):
            skipped.append(path)
            continue
        if any(t[path][0] == "120000" for t in (old, new, mine) if path in t):
            skipped.append(path)                  # never write through a symbolic link
            continue
        r = compare(path, get(old, path), get(new, path), get(mine, path), (mine.get(path) or new.get(path) or old[path])[0])
        if r and r.changes:
            results.append(r)
    return results, skipped


def read_record(files: Tree) -> dict:
    try:
        record = json.loads(files[RECORD][1])
        if isinstance(record["commit"], str) and isinstance(record["context"]["cookiecutter"], dict):
            return record
    except (KeyError, ValueError, TypeError):
        pass
    raise RenderError(f"no usable {RECORD}, the file where cruft notes the template version")


def scan(repo: Path, template: Template, rev: str = "HEAD", name: str = "", ignore: list[str] = ()) -> tuple[Report, Tree]:
    """The report, and the project's own files (for writing a patch)."""
    name = name or repo.resolve().name
    try:
        record = read_record(tree(repo, rev, {RECORD}))
        at = commit_id(template.repo, record["commit"])
    except GitError:
        return Report(name, "unreadable", "its template version is not in the template's history"), {}
    except RenderError as e:
        return Report(name, "unreadable", str(e)), {}
    place = template.place(at)
    if place == "aside":
        return Report(name, "unreadable", "it follows a side branch of the template, so there is no clear older or newer", at), {}
    if place == "current":
        return Report(name, "current", at=at), {}
    try:
        answers = record["context"]["cookiecutter"]
        old, new = render(template.tree(at), answers), render(template.tree(template.to), answers)
        mine = tree(repo, rev, old.keys() | new.keys() | {"pyproject.toml"})
    except (RenderError, GitError) as e:
        return Report(name, "unreadable", str(e), at), {}
    old, new = ({p: v for p, v in t.items() if not matches(p, list(ignore))} for t in (old, new))
    files, skipped = compare_trees(old, new, mine, left_alone(record, mine, template.tree(template.to)))
    return Report(name, "behind", "", at, (template.time - commit_time(template.repo, at)) // DAY, files, skipped), mine


def patch(report: Report, mine: Tree) -> str:
    """A patch for `git apply` with only the clean changes. It leaves the recorded version alone while clashes remain."""
    out = []
    for f in report.files:
        before, after = mine.get(f.path, ("", None))[1], f.merged
        if before == after or not f.count(CLEAN):
            continue
        if any(b"\0" in (d or b"") for d in (before, after)):
            continue
        a, b = (("" if d is None else d.decode()) for d in (before, after))
        quoted = lambda side: json.dumps(f"{side}/{f.path}") if any(c in f.path for c in '"\\\t') or not f.path.isascii() else f"{side}/{f.path}"
        head = [f"diff --git {quoted('a')} {quoted('b')}\n"]
        if before is None:
            head.append(f"new file mode {f.mode}\n")
        elif after is None:
            head.append(f"deleted file mode {f.mode}\n")
        split = lambda s: [x + "\n" for x in s.split("\n")[:-1]] + ([s.split("\n")[-1]] if s.split("\n")[-1] else [])
        body = difflib.unified_diff(split(a), split(b), quoted("a") if before is not None else "/dev/null", quoted("b") if after is not None else "/dev/null")
        out += head + [x if x.endswith("\n") else x + "\n\\ No newline at end of file\n" for x in body]
    return "".join(out)
