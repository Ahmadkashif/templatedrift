# Status

State: done

- Tests, from a clean copy: `23 passed in 1.70s`
- Demo: `uv run templatedrift demo` (about 1 s, offline, writes `demo/index.html`)

| # | Acceptance criterion | Evidence |
|---|---|---|
| 1 | Behind, up to date, or can't be checked | `test_current_project_and_unknown_version`, `test_a_side_branch_is_not_called_up_to_date` |
| 2 | Four kinds of change | `test_local_edits_survive_the_patch_and_clashes_are_left_out`, `test_changes_already_made_by_hand_and_deleted_files_are_not_asked_for`, `test_merge_agrees_with_git` |
| 3 | The patch is clean, applies, and keeps local edits | `test_an_untouched_project_is_all_clean_and_the_patch_gives_the_new_template`, `test_files_without_a_last_newline_and_binary_files`, `bench/results/apply.json` (134 of 134 real patches) |
| 4 | Skip rules | `test_skip_rules_are_honoured` |
| 5 | Never runs a template's code | `test_hostile_templates_cannot_run_code`, `test_answers_cannot_choose_a_path_outside_the_project`, `test_hooks_never_run_and_symlinks_are_never_written_through` |
| 6 | Fleet view | `test_fleet_counts_every_project_once` |
| 7 | Offline demo, one page, phone width | `test_demo_is_offline_and_self_contained`, `test_template_text_cannot_break_the_page`, viewed at 1280 and 375 px |

## Known gaps

- "Clean" means that the lines don't overlap. No project was built or tested after a patch.
- The check against past updates is partly circular, because many of them were made with tools that merge in a similar way.
- One template family only.
