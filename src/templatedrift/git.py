"""Read files from git repositories without checking anything out or running anything from them."""

import os
import subprocess
from pathlib import Path

ENV = {"GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_NO_REPLACE_OBJECTS": "1", "GIT_OPTIONAL_LOCKS": "0"}
Tree = dict[str, tuple[str, bytes]]  # path -> (mode, content)


class GitError(Exception):
    pass


def git(repo: Path, *args: str, stdin: bytes | None = None) -> bytes:
    # core.fsmonitor and hooks could start a program named by the repository's own config.
    p = subprocess.run(["git", "-c", "core.fsmonitor=false", "-c", f"core.hooksPath={os.devnull}", "-C", str(repo), *args], input=stdin, capture_output=True, env={**os.environ, **ENV})
    if p.returncode:
        raise GitError(f"{repo}: {p.stderr.decode(errors='replace').strip().splitlines()[0] if p.stderr.strip() else 'git failed'}")
    return p.stdout


def commit_id(repo: Path, rev: str) -> str:
    if rev.startswith("-"):
        raise GitError(f"not a revision: {rev}")
    return git(repo, "rev-parse", "--verify", "--quiet", "--end-of-options", rev + "^{commit}").decode().strip()


def commit_time(repo: Path, rev: str) -> int:
    return int(git(repo, "show", "-s", "--format=%ct", commit_id(repo, rev)))


def listing(repo: Path, rev: str) -> dict[str, tuple[str, str]]:
    """path -> (mode, object id). Symbolic links and submodules are kept in the list but never followed."""
    out = {}
    for line in git(repo, "ls-tree", "-r", "-z", commit_id(repo, rev)).split(b"\0"):
        if line:
            head, path = line.split(b"\t", 1)
            mode, _, oid = head.decode().split()
            out[path.decode(errors="surrogateescape")] = (mode, oid)
    return out


def contents(repo: Path, oids: list[str]) -> dict[str, bytes]:
    if not oids:
        return {}
    raw, out, at = git(repo, "cat-file", "--batch", stdin="\n".join(oids).encode() + b"\n"), {}, 0
    for oid in oids:
        end = raw.index(b"\n", at)
        head = raw[at:end].split()
        if len(head) != 3:
            raise GitError(f"{repo}: object {oid} is missing")
        size = int(head[2])
        out[oid] = raw[end + 1:end + 1 + size]
        at = end + size + 2
    return out


def tree(repo: Path, rev: str, only: set[str] | None = None) -> Tree:
    names = {p: v for p, v in listing(repo, rev).items() if v[0] != "160000" and (only is None or p in only)}
    data = contents(repo, list({oid for _, oid in names.values()}))
    return {p: (mode, data[oid]) for p, (mode, oid) in names.items()}
