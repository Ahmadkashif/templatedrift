"""Fill in a Cookiecutter template without running its hooks or its Python extensions.

A template is somebody else's code. Jinja runs in its sandbox here, so a template can only produce text.
"""

import fnmatch
import json
import re
import unicodedata
from datetime import date
from functools import lru_cache

from jinja2 import StrictUndefined, TemplateError, nodes
from jinja2.ext import Extension
from jinja2.sandbox import ImmutableSandboxedEnvironment

from .git import Tree

MAX_FILE = 5_000_000


class RenderError(Exception):
    pass


class Now(Extension):
    """Cookiecutter's {% now 'utc', '%Y' %}. Both versions get the same day, so a date never looks like a change."""

    tags = {"now"}

    def parse(self, parser):
        line = next(parser.stream).lineno
        parser.parse_expression()
        fmt = parser.parse_expression() if parser.stream.skip_if("comma") else nodes.Const("%Y-%m-%d")
        return nodes.Output([self.call_method("day", [fmt])]).set_lineno(line)

    def day(self, fmt):
        return date.today().strftime(str(fmt))


def slugify(value: str, separator: str = "-", **_) -> str:
    text = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", separator, text).strip(separator)


def environment(settings: dict) -> ImmutableSandboxedEnvironment:
    allowed = {"trim_blocks", "lstrip_blocks", "block_start_string", "block_end_string", "variable_start_string", "variable_end_string", "comment_start_string", "comment_end_string", "newline_sequence"}
    env = ImmutableSandboxedEnvironment(undefined=StrictUndefined, keep_trailing_newline=True, extensions=[Now], **{k: v for k, v in settings.items() if k in allowed})
    env.filters["jsonify"] = lambda o: json.dumps(o, sort_keys=True, indent=4)
    env.filters["slugify"] = slugify
    env.globals.pop("range", None)  # keeps a hostile template from looping for hours
    env.globals.pop("lipsum", None)
    return env


@lru_cache(maxsize=4096)
def compiled(settings: str, text: str):
    """A fleet fills in the same few template versions again and again."""
    return environment(json.loads(settings)).from_string(text)


def answers(template: Tree, given: dict) -> dict:
    """The project's own answers, and the template's defaults for questions that are newer than the project."""
    try:
        questions = json.loads(template["cookiecutter.json"][1])
    except (KeyError, ValueError):
        raise RenderError("the template has no readable cookiecutter.json") from None
    if not isinstance(questions, dict) or not isinstance(given, dict):
        raise RenderError("the template's questions or the project's answers are not a list of names and values")
    env, out = environment({}), {}
    for name, default in questions.items():
        if name.startswith("_"):
            out[name] = default  # settings always come from the template version itself
        elif name in given and (not isinstance(default, list) or given[name] in default):
            out[name] = given[name]
        else:
            value = default[0] if isinstance(default, list) and default else default
            try:
                out[name] = env.from_string(value).render(cookiecutter={**given, **out}) if isinstance(value, str) else value
            except TemplateError as e:
                raise RenderError(f"question {name}: {e}") from None
    return {**{k: v for k, v in given.items() if not k.startswith("_")}, **out}


def render(template: Tree, given: dict) -> Tree:
    values = answers(template, given)
    settings = json.dumps(values.get("_jinja2_env_vars") or {})
    raw = values.get("_copy_without_render") or []
    root = next((p.split("/")[0] for p in template if "/" in p and "cookiecutter" in p.split("/")[0] and "{{" in p.split("/")[0]), None)
    if root is None:
        raise RenderError("the template has no project folder")
    fill = lambda text: compiled(settings, text).render(cookiecutter=values)
    out: Tree = {}
    for path, (mode, data) in template.items():
        if not path.startswith(root + "/"):
            continue
        inner = path[len(root) + 1:]
        try:
            name = fill(inner)
            if not name.split("/")[-1].strip():
                continue                          # Cookiecutter leaves out files whose name comes out empty
            keep = mode == "120000" or b"\0" in data[:8000] or any(fnmatch.fnmatch(n, g) for g in raw for n in (inner, name))
            if not keep:
                if len(data) > MAX_FILE:
                    raise RenderError(f"{inner} is too large")
                data = fill(data.decode("utf-8")).encode()
        except UnicodeDecodeError:
            pass
        except (TemplateError, TypeError, ValueError, ArithmeticError) as e:
            raise RenderError(f"{inner}: {e}") from None
        parts = name.split("/")
        if name.startswith("/") or ".." in parts or ".git" in parts or "" in parts or "\n" in name or "\0" in name:
            raise RenderError(f"{inner} would be written to an unsafe place")
        out[name] = (mode, data)
    return out
