# templatedrift: spec

**User.** A team that keeps one project template, and has many projects that were made from it.

**Job.** Show what each project has missed since it was made, and write a patch with the part that does not touch the project's own edits.

## Acceptance criteria

1. For each project that has a `.cruft.json`, say if it is behind, up to date, or can't be checked, and why.
2. Sort every missed template change into one of four: fits cleanly, needs a person, already in, or in a file that the project deleted.
3. The patch holds only clean changes, `git apply` accepts it, and every local edit is still there afterwards.
4. Skip rules in the project and in the template are followed.
5. Reading a template or project never runs its code. No hooks, no template extensions, no paths outside the project.
6. One view for the whole fleet: which projects, which files, how much fits.
7. `templatedrift demo` runs offline on a real template and its real projects, and writes one self-contained page that works at phone width.

## Out of scope

- Settling clashes. A person does that.
- Testing the project after the patch.
- Opening pull requests, and templates that are not in Cookiecutter form.
