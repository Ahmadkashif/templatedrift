import json
import os
import subprocess

import pytest

ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}


def run(repo, *args, check=True, **kw):
    return subprocess.run(["git", "-C", str(repo), *args], env=ENV, check=check, capture_output=True, text=True, **kw).stdout.strip()


def commit(repo, files, date="2026-01-01T00:00:00Z"):
    if not (repo / ".git").exists():
        repo.mkdir(parents=True, exist_ok=True)
        run(repo, "init", "-q")
    for path, text in files.items():
        p = repo / path
        if text is None:
            p.unlink()
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.encode() if isinstance(text, str) else text)
    ENV["GIT_COMMITTER_DATE"] = ENV["GIT_AUTHOR_DATE"] = date
    run(repo, "add", "-A")
    run(repo, "commit", "-q", "-m", "x")
    return run(repo, "rev-parse", "HEAD")


ROOT = "{{cookiecutter.name}}/"
QUESTIONS = {"name": "thing", "kind": ["lib", "app"]}
CI = "name: test\non: push\njobs:\n  a:\n    steps:\n      - checkout@v1\n      - python@v1\n      - run: test {{ cookiecutter.name }}\n      - done\n"


@pytest.fixture
def world(tmp_path):
    """A template with two versions, and a function that makes projects from the first."""
    t = tmp_path / "template"
    v1 = commit(t, {"cookiecutter.json": json.dumps(QUESTIONS), ROOT + "ci.yml": CI, ROOT + "README.md": "# {{ cookiecutter.name }}\n", ROOT + "old.cfg": "x\n"})
    v2 = commit(t, {ROOT + "ci.yml": CI.replace("checkout@v1", "checkout@v2").replace("on: push\n", "on: push\npermissions: {}\n"), ROOT + "new.cfg": "made for {{ cookiecutter.name }}\n", ROOT + "old.cfg": None}, "2026-03-02T00:00:00Z")

    def project(name="proj", edit=None, **record):
        files = {"ci.yml": CI.replace("{{ cookiecutter.name }}", name), "README.md": f"# {name}\n", "old.cfg": "x\n",
                 ".cruft.json": json.dumps({"template": "t", "commit": v1, "context": {"cookiecutter": {"name": name, "kind": "lib"}}, **record})}
        commit(tmp_path / name, {k: v for k, v in {**files, **(edit or {})}.items() if v is not None})
        return tmp_path / name

    return type("World", (), {"template": t, "v1": v1, "v2": v2, "project": staticmethod(project), "tmp": tmp_path})
