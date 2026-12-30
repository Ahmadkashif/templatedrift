"""Fetch the few files that are needed, then scan every project. Usage: survey.py [version]"""
import collections, json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from templatedrift.git import ENV, GitError, commit_id, git, listing, tree
from templatedrift.render import RenderError, render
from templatedrift.scan import RECORD, Template, read_record, scan

DATA = Path(__file__).resolve().parent.parent / "data"
IGNORE = ["DELETE-ME", "*/DELETE-ME/*", "docs/template_usage.md"]  # what the template's own hook deletes



def projects():
    """All but the example project that the template's owners generate by machine for each version."""
    return sorted(p for p in (DATA / "repos").glob("*.git") if p.name != "scverse+cookiecutter-scverse-instance.git")


def fetch(repo, oids):
    """Ask once for all missing files, not once for each."""
    raw = subprocess.run(["git", "-C", str(repo), "rev-list", "--objects", "--all", "--missing=print"], capture_output=True, env={**os.environ, **ENV, "GIT_NO_LAZY_FETCH": "1"}).stdout.decode(errors="replace")
    missing = {l[1:] for l in raw.splitlines() if l.startswith("?")}
    gone = [o for o in oids if o in missing]
    if gone:
        time.sleep(0.5)
        subprocess.run(["git", "-C", str(repo), "-c", "fetch.negotiationAlgorithm=noop", "fetch", "-q", "origin", "--no-tags", "--no-write-fetch-head", "--filter=blob:none", "--stdin"], input="\n".join(gone).encode() + b"\n", capture_output=True, env={**os.environ, **ENV}, timeout=100)


def prepare(repo, revs_names):
    fetch(repo, sorted({v[1] for rev, names in revs_names for p, v in listing(repo, rev).items() if p in names and v[0] != "160000"}))


if __name__ == "__main__":
    t = Template(DATA / "template.git", sys.argv[1] if len(sys.argv) > 1 else "v0.8.0")
    def one(repo):
        try:
            prepare(repo, [("HEAD", {RECORD, "pyproject.toml"})])
            rec = read_record(tree(repo, "HEAD", {RECORD}))
            at = commit_id(t.repo, rec["commit"])
            a = rec["context"]["cookiecutter"]
            prepare(repo, [("HEAD", render(t.tree(at), a).keys() | render(t.tree(t.to), a).keys())])
        except (GitError, RenderError, subprocess.SubprocessError):
            pass
        return scan(repo, t, name=repo.name[:-4].replace("+", "/"), ignore=IGNORE)[0]
    repos = projects()
    with ThreadPoolExecutor(3) as pool:
        reports = list(pool.map(one, repos))
    print(collections.Counter(r.status for r in reports), collections.Counter(r.why[:90] for r in reports if r.why))
    b = [r for r in reports if r.status == "behind"]
    for k in ("clean", "clash", "has it", "removed"):
        print(k, sum(r.count(k) for r in b))
    print("days", sorted(r.days for r in b)[::10])
    for r in b[:12]: print(r.name, r.days, {k: r.count(k) for k in ("clean", "clash", "has it", "removed")})
