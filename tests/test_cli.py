import json
import re
import socket

import pytest
from conftest import commit

from templatedrift.cli import main


def test_check_writes_a_patch_and_says_what_is_left(world, capsys):
    p = world.project(edit={"old.cfg": "mine\n"})
    out = world.tmp / "p.patch"
    assert main(["check", str(p), "--template", str(world.template), "--patch", str(out)]) == 0
    said = capsys.readouterr().out
    assert "4 changes missing, 3 fit cleanly, 1 need a person" in said and "leave the version in .cruft.json" in said
    assert "checkout@v2" in out.read_text() and "old.cfg" not in out.read_text()


def test_fleet_counts_every_project_once(world, capsys):
    world.project("a"), world.project("b", edit={"old.cfg": "mine\n"}), world.project("c", commit=world.v2), world.project("d", commit="0" * 40)
    (world.tmp / "fleet").mkdir()
    for n in "abcd":
        (world.tmp / n).rename(world.tmp / "fleet" / n)
    page, data = world.tmp / "f.html", world.tmp / "f.json"
    assert main(["fleet", str(world.tmp / "fleet"), "--template", str(world.template), "--html", str(page), "--json", str(data)]) == 0
    said = capsys.readouterr().out
    assert "2 of 4 projects are behind" in said and "1 are up to date, 1 could not be checked" in said and "7 (88%) fit" in said
    assert [r["status"] for r in json.loads(data.read_text())] == ["behind", "behind", "current", "unreadable"]


def test_template_text_cannot_break_the_page(world):
    commit(world.template, {"{{cookiecutter.name}}/new.cfg": "</script><script>alert(1)</script>\n"})
    (world.tmp / "fleet").mkdir()
    world.project("a").rename(world.tmp / "fleet" / "a")
    page = world.tmp / "f.html"
    main(["fleet", str(world.tmp / "fleet"), "--template", str(world.template), "--html", str(page)])
    assert page.read_text().count("</script>") == 1 and "innerHTML" not in page.read_text()


def test_mistakes_are_explained(world, capsys):
    assert main(["check", str(world.tmp), "--template", str(world.tmp / "nowhere")]) == 2
    assert main(["check", str(world.project()), "--template", str(world.template), "--to", "v99"]) == 2
    (world.tmp / "empty").mkdir()
    assert main(["fleet", str(world.tmp / "empty"), "--template", str(world.template)]) == 2
    assert capsys.readouterr().err.count("templatedrift: ") == 3


def test_demo_is_offline_and_self_contained(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(socket, "socket", lambda *a, **k: pytest.fail("the demo must not use the network"))
    out = tmp_path / "index.html"
    assert main(["demo", "--out", str(out)]) == 0
    assert "135 of 198 projects are behind" in capsys.readouterr().out
    assert not re.search(r"""<(script|link|img)[^>]+(src|href)=|@import|fetch\(""", out.read_text().split("const D =")[0])
