# templatedrift

Many projects start as a copy of one template, and when the template improves, the copies don't. templatedrift shows what every copy has missed, and writes a patch with the changes that don't touch anything the project edited itself.

![135 of 198 projects are behind their template, and 86% of what they miss fits without touching a local edit](demo/screenshot.png)

## Quick start

```sh
uv run templatedrift demo          # offline, writes demo/index.html

# your own projects, as local clones
uv run templatedrift fleet projects/ --template my-template/ --html report.html
uv run templatedrift check projects/shop --template my-template/ --patch shop.patch
```

It works with [Cookiecutter](https://github.com/cookiecutter/cookiecutter) templates and projects that have a `.cruft.json`, the file where [cruft](https://github.com/cruft/cruft) notes the template version and the answers.

## What it finds in a real fleet

The scverse community keeps one template for Python packages and publishes the list of projects made from it. We compared all 198 with template version 0.8.0, on 2026-12-31:

- **135 are behind.** In the middle case, their template version is 520 days older.
- They miss 10,882 template changes. **9,337 of them (86%) fit without touching a local edit.** The other 1,545 need a person.
- Only 9 projects could be updated with no clash at all. That is why updating in one go tends to stall, and why taking the clean part first is worth it.

A "change" is one block of neighbouring lines, so one improvement can count several times.

## How it works

1. **Fill in the template twice** with the project's own answers: the version it was made from, and the version you want.
2. **Compare three ways.** Old template, new template, project. A change is clean only if the project left those lines, and the lines next to them, as they were.
3. **Write the patch** with only the clean changes.

Templates and projects are treated as untrusted. Hooks never run, template code runs in Jinja's sandbox, nothing is checked out, and a name can't point outside the project.

No language model is used. The rules are fixed and give the same answer every time.

## How is this different from cruft?

cruft updates one project at a time and runs a full three-way merge, with conflict marks to settle. `cruft check` answers yes or no. Use cruft to make and update a project. templatedrift is for the person who looks after the template: it shows the whole fleet at once, says how much is easy, and never runs template code.

## Is the clean part really safe to take?

**Compared with what maintainers did.** The projects' histories hold 178 past template updates in 70 projects. We took each project just before the update, made our patch, and compared it with the commit that the maintainers accepted.

| | Result | 95% range |
|---|---|---|
| Changes we call clean that maintainers took | 85% | 82 to 88 |
| Changes we call a clash that maintainers took | 30% | 25 to 36 |

| Files that end up exactly as the maintainers left them | Our patch | Copying the template's file |
|---|---|---|
| Files where all changes are clean (1,023) | **83%** | 71% |
| All files with something missing (1,632) | **60%** | 51% |

Many of those updates were made with cruft or the community's update bot, which merge in a similar way. So this shows agreement with normal practice, not independent proof.

**Compared with git.** `git apply` accepts all 134 patches. Both sides changed 629 files. For 622 of them, git's own merge agrees: it also finds a clash, or it gives exactly the same text.

## Limits

- **Clean does not mean tested.** A change can fit and still break a project. Run its checks before merging.
- About 1 in 7 clean changes was not taken by the maintainers. They may have had a reason that no diff shows.
- A clean patch can hold half of a change if the other half clashes. The report lists what is left, and the recorded version should stay as it is until that is settled.
- Hooks don't run, so files that a hook would delete show up as new. List them with `--ignore`, as `bench/survey.py` does.
- A template that needs its own Python extensions can't be read.
- One template and its community were measured. Other fleets will differ.

## Run the measurements again

```sh
uv run pytest
sh bench/fetch.sh                  # about 100 MB, a few minutes, anonymous
uv run python bench/survey.py      # fetches the needed files, a few minutes the first time
uv run python bench/history.py
uv run python bench/apply_all.py
uv run python bench/build_demo.py
```

## Data

The template and the project list are BSD-3-Clause. The demo data holds the template's lines, project names and numbers that stand for project lines. It holds none of the projects' own text. See [DATA_LICENSES.md](DATA_LICENSES.md). The code is MIT.
