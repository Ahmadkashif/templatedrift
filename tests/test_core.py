import json
import random
import subprocess

import pytest
from conftest import CI, ENV, ROOT, commit, run

from templatedrift.merge import CLASH, CLEAN, HAS, REMOVED, three_way
from templatedrift.render import RenderError, render
from templatedrift.scan import Template, patch, scan


def look(world, repo, **kw):
    return scan(repo, Template(world.template), **kw)


def kinds(report):
    return {f.path: [c.kind for c in f.changes] for f in report.files}


def test_an_untouched_project_is_all_clean_and_the_patch_gives_the_new_template(world):
    p = world.project()
    report, mine = look(world, p)
    assert (report.status, report.days) == ("behind", 60)
    assert kinds(report) == {"ci.yml": [CLEAN, CLEAN], "new.cfg": [CLEAN], "old.cfg": [CLEAN]}
    subprocess.run(["git", "-C", p, "apply", "--check", "-"], input=patch(report, mine).encode(), env=ENV, check=True)
    subprocess.run(["git", "-C", p, "apply", "-"], input=patch(report, mine).encode(), env=ENV, check=True)
    assert (p / "ci.yml").read_text() == CI.replace("{{ cookiecutter.name }}", "proj").replace("checkout@v1", "checkout@v2").replace("on: push\n", "on: push\npermissions: {}\n")
    assert (p / "new.cfg").read_text() == "made for proj\n" and not (p / "old.cfg").exists()


def test_local_edits_survive_the_patch_and_clashes_are_left_out(world):
    mine_ci = CI.replace("checkout@v1", "my-checkout").replace("{{ cookiecutter.name }}", "proj --fast")
    p = world.project(edit={"ci.yml": mine_ci, "old.cfg": "my own setting\n"})
    report, mine = look(world, p)
    assert kinds(report)["ci.yml"] == [CLEAN, CLASH] and kinds(report)["old.cfg"] == [CLASH]
    subprocess.run(["git", "-C", p, "apply", "-"], input=patch(report, mine).encode(), env=ENV, check=True)
    after = (p / "ci.yml").read_text()
    assert "my-checkout" in after and "--fast" in after and "permissions: {}" in after
    assert (p / "old.cfg").read_text() == "my own setting\n"


def test_changes_already_made_by_hand_and_deleted_files_are_not_asked_for(world):
    p = world.project(edit={"ci.yml": None, "new.cfg": "made for proj\n"})
    report, mine = look(world, p)
    assert kinds(report)["ci.yml"] == [REMOVED] and kinds(report)["new.cfg"] == [HAS]
    assert "ci.yml" not in patch(report, mine)


def test_current_project_and_unknown_version(world):
    assert look(world, world.project("a", commit=world.v2))[0].status == "current"
    r = look(world, world.project("b", commit="0" * 40))[0]
    assert r.status == "unreadable" and "not in the template's history" in r.why
    assert look(world, world.project("c", edit={".cruft.json": None}))[0].status == "unreadable"
    assert look(world, world.project("d", edit={".cruft.json": "[]"}))[0].status == "unreadable"
    assert look(world, world.project("e", commit="--upload-pack=x"))[0].status == "unreadable"


def test_a_side_branch_is_not_called_up_to_date(world):
    run(world.template, "checkout", "-q", "-b", "side", world.v1)
    side = commit(world.template, {"extra": "x"})
    r = scan(world.project(commit=side), Template(world.template, world.v2))[0]
    assert r.status == "unreadable" and "side branch" in r.why
    assert scan(world.project("new", commit=world.v2), Template(world.template, world.v1))[0].status == "current"


def test_skip_rules_are_honoured(world):
    p = world.project(skip=["new.cfg"], edit={"pyproject.toml": '[tool.cruft]\nskip = ["old*"]\n'})
    report, _ = look(world, p)
    assert set(kinds(report)) == {"ci.yml"} and report.skipped == ["new.cfg", "old.cfg"]


def test_merge_agrees_with_git(tmp_path):
    rng, agreed = random.Random(7), 0

    def edit(lines):
        lines = lines[:]
        for _ in range(rng.randint(1, 3)):
            i, k = rng.randrange(len(lines)), rng.random()
            if k < 0.4:
                lines[i] = f"n{rng.randint(0, 3)}\n"
            elif k < 0.7:
                lines.insert(i, f"i{rng.randint(0, 3)}\n")
            else:
                del lines[i]
        return lines

    for _ in range(150):
        old = [f"line {rng.randint(0, 30)}\n" for _ in range(25)]
        new, mine = edit(old), edit(old)
        changes, merged = three_way(old, new, mine)
        for name, v in zip("onm", (old, new, mine)):
            (tmp_path / name).write_text("".join(v))
        r = subprocess.run(["git", "merge-file", "-p", tmp_path / "m", tmp_path / "o", tmp_path / "n"], capture_output=True, text=True)
        if r.returncode == 0 and not any(c.kind == CLASH for c in changes):
            agreed += 1
            assert r.stdout == "".join(merged)
    assert agreed > 80


def template(**files):
    return {"cookiecutter.json": ("100644", json.dumps({"name": "x"}).encode()), **{ROOT + k: ("100644", v.encode()) for k, v in files.items()}}


@pytest.mark.parametrize("bad", [
    "{{ ''.__class__.__mro__[1].__subclasses__() }}", "{{ cookiecutter.__init__.__globals__ }}", "{% for i in range(10**9) %}x{% endfor %}", "{% include '/etc/passwd' %}", "{{ missing }}",
])
def test_hostile_templates_cannot_run_code(bad):
    with pytest.raises(RenderError):
        render(template(a=bad), {"name": "x"})


@pytest.mark.parametrize("name", ["../../evil", "/etc/evil", "a/.git/hooks", "a\nb"])
def test_answers_cannot_choose_a_path_outside_the_project(name):
    with pytest.raises(RenderError, match="unsafe"):
        render(template(**{"{{cookiecutter.name}}/f": "x"}), {"name": name})


def test_hooks_never_run_and_symlinks_are_never_written_through(world):
    commit(world.template, {"hooks/pre_gen_project.py": f"open({str(world.tmp / 'ran')!r}, 'w')"})
    p = world.project()
    (p / "ci.yml").unlink()
    (p / "ci.yml").symlink_to("/etc/hostname")
    run(p, "add", "-A"), run(p, "commit", "-qm", "link")
    report, mine = look(world, p)
    assert not (world.tmp / "ran").exists()
    assert "ci.yml" in report.skipped and "ci.yml" not in patch(report, mine)


def test_files_without_a_last_newline_and_binary_files(world):
    commit(world.template, {ROOT + "ci.yml": CI + "last", ROOT + "logo.png": b"\0\1\2"})
    p = world.project()
    report, mine = look(world, p)
    text = patch(report, mine)
    assert "\\ No newline at end of file" in text and "logo.png" not in text
    subprocess.run(["git", "-C", p, "apply", "-"], input=text.encode(), env=ENV, check=True)
    assert (p / "ci.yml").read_text().endswith("last")
