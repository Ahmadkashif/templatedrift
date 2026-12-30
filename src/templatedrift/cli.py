"""templatedrift: what have projects missed since their template made them?"""

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from .git import GitError
from .merge import CLASH, CLEAN, HAS, REMOVED
from .scan import RECORD, Report, Template, patch, scan

PAGE = Path(__file__).with_name("page.html")


def percent(part: int, whole: int) -> str:
    return f"{100 * part / whole:.0f}%" if whole else "none"


def show(r: Report) -> str:
    if r.status == "unreadable":
        return f"{r.name}: could not be checked, {r.why}"
    if r.status == "current":
        return f"{r.name}: on this template version or a newer one"
    out = [f"{r.name}: made from a template version {r.days} days older. {r.missing} changes missing, {r.count(CLEAN)} fit cleanly, {r.count(CLASH)} need a person."]
    for f in r.files:
        bits = [f"{f.count(k)} {word}" for k, word in ((CLEAN, "clean"), (CLASH, "to decide"), (HAS, "already in"), (REMOVED, "skipped, you deleted this file")) if f.count(k)]
        out.append(f"  {f.action:<6} {f.path:<44} {', '.join(bits)}")
        for c in f.changes:
            if c.kind == CLASH:
                out.append(f"         line {c.line}: you changed the same lines as the template")
    if r.skipped:
        out.append(f"  kept out of updates by a skip rule or because they are links: {len(r.skipped)} files")
    return "\n".join(out)


def fleet(reports: list[Report]) -> dict:
    behind = [r for r in reports if r.status == "behind"]
    status = Counter(r.status for r in reports)
    files = {}
    for r in behind:
        for f in r.files:
            row = files.setdefault(f.path, Counter())
            row["projects"] += bool(f.count(CLEAN) + f.count(CLASH))
            for k in (CLEAN, CLASH, HAS, REMOVED):
                row[k] += f.count(k)
    clean, clash = (sum(r.count(k) for r in behind) for k in (CLEAN, CLASH))
    return {"projects": len(reports), "behind": status["behind"], "current": status["current"], "unreadable": status["unreadable"],
            "missing": clean + clash, "clean": clean, "clash": clash, "median_days": sorted(r.days for r in behind)[len(behind) // 2] if behind else 0,
            "one_patch": sum(r.missing > 0 and not r.count(CLASH) for r in behind),
            "files": sorted(({"path": p, **{k: c[k] for k in ("projects", CLEAN, CLASH, HAS, REMOVED)}} for p, c in files.items()), key=lambda f: (-f["projects"], f["path"]))}


def show_fleet(s: dict, top: int = 10) -> str:
    out = [f"{s['behind']} of {s['projects']} projects are behind the template, by {s['median_days']} days in the middle case. {s['current']} are up to date, {s['unreadable']} could not be checked.",
           f"{s['missing']:,} template changes are missing. {s['clean']:,} ({percent(s['clean'], s['missing'])}) fit without touching a local edit, {s['clash']:,} need a person.",
           f"{s['one_patch']} projects could be brought up to date with no clash at all.", "", f"  {'file':<44} {'projects':>8} {'clean':>6} {'clash':>6}"]
    out += [f"  {f['path'][:44]:<44} {f['projects']:>8} {f[CLEAN]:>6} {f[CLASH]:>6}" for f in s["files"][:top]]
    return "\n".join(out)


def as_data(r: Report) -> dict:
    return {"name": r.name, "status": r.status, "why": r.why, "days": r.days,
            "files": [{"path": f.path, "action": f.action, "changes": [{"kind": c.kind, "old": c.old[:12], "new": c.new[:12], "more": max(0, len(c.old) - 12) + max(0, len(c.new) - 12)} for c in f.changes]} for f in r.files]}


def write_page(path: Path, reports: list[Report], title: str, source: str = "") -> None:
    data = json.dumps({"title": title, "summary": fleet(reports), "source": source, "projects": [as_data(r) for r in reports]}, ensure_ascii=False).replace("<", "\\u003c")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(PAGE.read_text(encoding="utf-8").replace("/*DATA*/null", data.encode("utf-8", "replace").decode()), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="templatedrift", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    one, many = sub.add_parser("check", help="check one project"), sub.add_parser("fleet", help="check every project in a folder")
    one.add_argument("project", type=Path)
    one.add_argument("--patch", type=Path, help="write the clean changes here, for `git apply`")
    many.add_argument("folder", type=Path)
    many.add_argument("--html", type=Path)
    for p in (one, many):
        p.add_argument("--template", type=Path, required=True, help="a local clone of the template")
        p.add_argument("--to", default="HEAD", help="template version to compare with")
        p.add_argument("--ignore", action="append", default=[], help="files that the template's hooks would delete")
        p.add_argument("--json", type=Path)
    d = sub.add_parser("demo", help="a real template and its real projects, offline")
    d.add_argument("--out", type=Path, default=Path("demo/index.html"))
    args = parser.parse_args(argv)
    if args.command == "demo":
        from .demo import run
        return run(args.out)
    try:
        template = Template(args.template, args.to)
        if args.command == "check":
            report, mine = scan(args.project, template, ignore=args.ignore)
            reports = [report]
            print(show(report))
            if args.patch:
                args.patch.write_text(patch(report, mine), encoding="utf-8", newline="")
                print(f"Wrote {args.patch}. Look at it, then: git apply {args.patch}")
                left = [f.path for f in report.files if f.count(CLEAN) and b"\0" in (f.merged or b"")]
                if left:
                    print(f"Not in the patch, because they are not text: {', '.join(left)}")
                if report.count(CLASH):
                    print(f"{report.count(CLASH)} changes still need you, so leave the version in {RECORD} as it is until they are settled.")
        else:
            repos = sorted(p for p in args.folder.iterdir() if (p / ".git").exists() or (p / "HEAD").exists())
            if not repos:
                raise GitError(f"no git repositories in {args.folder}")
            reports = [scan(p, template, ignore=args.ignore)[0] for p in repos]
            print(show_fleet(fleet(reports)))
            if args.html:
                write_page(args.html, reports, args.template.resolve().name)
        if args.json:
            args.json.write_text(json.dumps([as_data(r) for r in reports], indent=1), encoding="utf-8")
    except (GitError, OSError) as e:
        print(f"templatedrift: {e}", file=sys.stderr)
        return 2
    return 0
