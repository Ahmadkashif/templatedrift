"""Does git accept every patch, and does git's own merge see the same clashes? Writes bench/results/apply.json."""
import json, os, subprocess, tempfile
from pathlib import Path
from survey import DATA, IGNORE, projects
from templatedrift.git import ENV, tree
from templatedrift.merge import CLASH, CLEAN
from templatedrift.render import render
from templatedrift.scan import RECORD, Template, patch, read_record, scan

t, out = Template(DATA / "template.git", "v0.8.0"), dict(patches=0, accepted=0, files_edited_by_both=0, git_agrees=0)
for repo in projects():
    r, mine = scan(repo, t, ignore=IGNORE)
    if r.status != "behind":
        continue
    with tempfile.TemporaryDirectory() as d:
        env = {**os.environ, **ENV, "GIT_INDEX_FILE": f"{d}/index"}
        git = lambda *a, **k: subprocess.run(["git", "-C", str(repo), *a], env=env, capture_output=True, **k)
        git("read-tree", "HEAD")
        made = patch(r, mine)
        if made:
            done = git("apply", "--cached", "--whitespace=nowarn", "-", input=made.encode())
            out["patches"] += 1
            out["accepted"] += done.returncode == 0
            if done.returncode:
                print(repo.name, done.stderr.decode()[:200])
        answers = read_record(tree(repo, "HEAD", {RECORD}))["context"]["cookiecutter"]
        old, new = render(t.tree(r.at), answers), render(t.tree(t.to), answers)
        for f in r.files:
            if f.action != "edit" or f.path not in mine or mine[f.path] == old[f.path]:
                continue
            for n, v in (("o", old), ("n", new), ("m", mine)):
                Path(d, n).write_bytes(v[f.path][1])
            m = subprocess.run(["git", "merge-file", "-p", f"{d}/m", f"{d}/o", f"{d}/n"], capture_output=True)
            out["files_edited_by_both"] += 1
            out["git_agrees"] += (m.returncode == 0 and m.stdout == f.merged) if not f.count(CLASH) else m.returncode != 0
print(out)
p = Path(__file__).resolve().parent / "results"; p.mkdir(exist_ok=True); (p / "apply.json").write_text(json.dumps(out, indent=1))
