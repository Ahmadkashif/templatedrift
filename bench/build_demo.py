"""Pack the scan for the offline demo. Template lines keep their text (BSD-3-Clause). Project lines become numbers."""
import gzip, json
from pathlib import Path
from survey import DATA, IGNORE, projects
from templatedrift.git import commit_id, tree
from templatedrift.render import render
from templatedrift.scan import RECORD, Template, left_alone, matches, read_record, scan

t = Template(DATA / "template.git", "v0.8.0")
ids, words, contents, seen, rows = {}, {}, [], {}, []
NEUTRAL = {"project_name": "my-package", "package_name": "my_package", "github_user": "my-org", "author_full_name": "Your Name", "author_email": "you@example.com"}


def pack(data):
    if data is None:
        return None
    lines = tuple(ids.setdefault(x, len(ids)) for x in data.decode("utf-8", "replace").split("\n"))
    if lines not in seen:
        seen[lines] = len(contents)
        contents.append(lines)
    return seen[lines]


neutral = {}
for repo in projects():
    r, mine = scan(repo, t, name=repo.name[:-4].replace("+", "/"), ignore=IGNORE)
    row = {"name": r.name, "status": r.status, "why": r.why, "days": r.days}
    if r.status == "behind":
        answers = read_record(tree(repo, "HEAD", {RECORD}))["context"]["cookiecutter"]
        old, new = render(t.tree(r.at), answers), render(t.tree(t.to), answers)
        get = lambda s, p: s[p][1] if p in s else None
        row["files"] = {f.path: [pack(get(s, f.path)) for s in (old, new, mine)] for f in r.files}
        for v in (r.at, t.to):
            if v not in neutral:
                neutral[v] = {x for _, d in render(t.tree(v), NEUTRAL).values() for x in d.decode("utf-8", "replace").split("\n")}
    rows.append(row)
for v in neutral.values():
    words.update({ids[x]: x for x in v if x in ids})
out = {"title": "scverse projects against template v0.8.0", "source": "Template: scverse/cookiecutter-scverse, BSD-3-Clause. Projects: the list its owners publish in scverse/ecosystem-packages. Read on 2026-12-31. Lines written by the projects are not copied here.",
       "words": words, "contents": contents, "projects": rows}
p = Path(__file__).resolve().parent.parent / "src/templatedrift/demo_data.json.gz"
p.write_bytes(gzip.compress(json.dumps(out, separators=(",", ":")).encode(), 9, mtime=0))
print(p.stat().st_size // 1000, "KB", len(rows), len(ids), len(words))
