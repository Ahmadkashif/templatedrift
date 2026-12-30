"""Check the patches against what maintainers really did. Writes bench/results/history.json.

For every past update in the projects' histories we take the project just before the update, make our patch for the same
two template versions, and compare it with the commit that the maintainers accepted.
"""
import collections, json, random, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from survey import DATA, IGNORE, prepare, projects

from templatedrift.git import GitError, commit_id, git, tree
from templatedrift.merge import CLASH, CLEAN, HAS, compare, hunks, text, three_way
from templatedrift.render import RenderError, render
from templatedrift.scan import RECORD, Template, compare_trees, left_alone, matches, read_record


RATES = {"clean changes that maintainers took": ("clean taken", "clean changes"), "clashing changes that maintainers took": ("clash taken", "clash changes"),
         "clean files identical, our patch": ("clean files ours", "clean files"), "clean files identical, template's copy": ("clean files overwrite", "clean files"),
         "all files identical, our patch": ("files ours", "files"), "all files identical, template's copy": ("files overwrite", "files")}


def updates(repo, t):
    commits = git(repo, "log", "--first-parent", "--format=%H %P", "--", RECORD).decode().split("\n")
    pairs = [(l.split()[0], l.split()[1]) for l in commits if len(l.split()) > 1]
    prepare(repo, [(c, {RECORD}) for pair in pairs for c in pair])
    for after, before in pairs:
        try:
            a, b = (read_record(tree(repo, c, {RECORD})) for c in (before, after))
            old, new = commit_id(t.repo, a["commit"]), commit_id(t.repo, b["commit"])
        except (GitError, RenderError):
            continue
        if old != new and git(t.repo, "merge-base", old, new).decode().strip() == old:
            yield before, after, a, old, new


def study(repo, t):
    out = []
    for before, after, record, a, b in updates(repo, t):
        try:
            old, new = ({p: v for p, v in render(t.tree(x), record["context"]["cookiecutter"]).items() if not matches(p, IGNORE)} for x in (a, b))
            names = old.keys() | new.keys() | {"pyproject.toml"}
            prepare(repo, [(before, names), (after, names)])
            mine, real = tree(repo, before, names), tree(repo, after, names)
        except (GitError, RenderError):
            continue
        files, _ = compare_trees(old, new, mine, left_alone(record, mine, t.tree(b)))
        row = collections.Counter()
        get = lambda s, p: s[p][1] if p in s else None
        for f in files:
            was, now, target = get(mine, f.path), get(real, f.path), get(new, f.path)
            for c in f.changes:
                row["seen " + c.kind] += 1
            if f.count(CLEAN) + f.count(CLASH) == 0:
                continue
            row["files"] += 1
            row["files ours"] += f.merged == now
            row["files overwrite"] += target == now
            row["files untouched"] += was == now
            if not f.count(CLASH):
                row["clean files"] += 1
                row["clean files ours"] += f.merged == now
                row["clean files overwrite"] += target == now
            if f.action == "edit" and None not in (was, now, target) and None not in (text(was), text(now), text(target)):
                o, n = text(get(old, f.path)), text(target)
                later = [c for c in three_way(o, n, text(now))[0]]
                for i, j, _, _ in hunks(o, n):
                    kind = lambda cs: next(c.kind for c in cs if c.start <= i and j <= c.start + len(c.old))
                    k = kind(f.changes)
                    row[k + " changes"] += 1
                    row[k + " taken"] += kind(later) == HAS
                own = [h for h in hunks(o, text(was)) if h not in hunks(o, n)]
                row["own"] += len(own)
                row["own kept"] += sum(any(h[:2] == g[:2] and text(was)[h[2]:h[3]] == text(now)[g[2]:g[3]] for g in hunks(o, text(now))) for h in own)
        out.append({"project": repo.name[:-4].replace("+", "/"), "commit": after, "from": a, "to": b, "bot": "utomated template update" in git(repo, "show", "-s", "--format=%s", after).decode(), **row})
    return out


def main():
    t = Template(DATA / "template.git", "v0.8.0")
    repos = projects()
    def safe(repo):
        try:
            return study(repo, t)
        except (GitError, subprocess.SubprocessError, StopIteration) as e:
            print(repo.name, repr(e)[:200], file=sys.stderr)
            return []
    with ThreadPoolExecutor(3) as pool:
        rows = [r for rs in pool.map(safe, repos) for r in rs]
    rows = list({r["commit"]: r for r in rows}.values())  # forks share commits with the project they came from
    total = collections.Counter()
    for r in rows:
        total.update({k: v for k, v in r.items() if isinstance(v, int) and k != "bot"})
    summary = {"updates": len(rows), "projects": len({r["project"] for r in rows}), "from the template bot": sum(r["bot"] for r in rows), **dict(sorted(total.items()))}
    # 95% ranges: draw whole projects again and again, because updates in one project are alike
    names, rng = sorted({r["project"] for r in rows}), random.Random(1)
    by = {n: collections.Counter() for n in names}
    for r in rows:
        by[r["project"]].update({k: v for k, v in r.items() if isinstance(v, int) and k != "bot"})
    shares = {k: [] for k in RATES}
    for _ in range(2000):
        c = collections.Counter()
        for n in rng.choices(names, k=len(names)):
            c.update(by[n])
        for k, (top, bottom) in RATES.items():
            shares[k].append(c[top] / max(c[bottom], 1))
    summary["rates"] = {k: [round(100 * x, 1) for x in (total[RATES[k][0]] / total[RATES[k][1]], sorted(v)[50], sorted(v)[1949])] for k, v in shares.items()}
    out = Path(__file__).resolve().parent / "results"
    out.mkdir(exist_ok=True)
    (out / "history.json").write_text(json.dumps({"summary": summary, "updates": rows}, indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
