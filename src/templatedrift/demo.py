"""The scverse template and the public projects made from it, compared again offline.

The projects' own lines are stored as numbers, so the comparison is real but none of their text is copied.
"""

import gzip
import json
from pathlib import Path

from .cli import fleet, show_fleet, write_page
from .scan import Report, compare_trees

DATA = Path(__file__).with_name("demo_data.json.gz")


def reports(data: dict) -> list[Report]:
    words = data["words"]  # line number -> text, for lines that come from the template itself
    line = lambda n: words.get(str(n), f"(this project's own line {n})") + "\n"
    file = [("100644", "".join(map(line, f)).encode()) for f in data["contents"]]
    out = []
    for p in data["projects"]:
        r = Report(p["name"], p["status"], p["why"], "", p["days"])
        if p["status"] == "behind":
            old, new, mine = ({path: file[v[i]] for path, v in p["files"].items() if v[i] is not None} for i in range(3))
            r.files, _ = compare_trees(old, new, mine, [])
        out.append(r)
    return out


def run(out: Path) -> int:
    data = json.loads(gzip.decompress(DATA.read_bytes()))
    found = reports(data)
    print(f"{data['title']}\n\n{show_fleet(fleet(found))}\n")
    write_page(out, found, data["title"], data["source"])
    print(f"Wrote {out}")
    return 0
