# Merge of genesis-wp-ha into ulrichwi/thermiagenesis (analysis 2026-11-30)

Source: git history and PR #1 of `ulrichwi/thermiagenesis` (the original Copilot sessions ran on another machine and were not retrievable).

## What happened

1. PR #1 "Integrate really good fork from David Aggeler" → merge commit `fd6b04f` (2026-11-25). Parents: `b55fa58` (old CJNE-based state) and `e6bd084` (David's `main`, v0.4.2).
2. From then on `main` is the trunk; `master` is stale. Remote names are clone-local configuration: check `git remote -v` rather than inferring them from the merge.
3. Own commits after the merge:
   - `LICENSE`: added David and Ulrich notices; README: maintainer ulrichwi, credits for David, HACS URL.
   - `manifest.json`: codeowners `@ulrichwi`, documentation and issue tracker URLs.
   - `c169399` set `read_only` to `False`, `445d4c0` reverted it to `True` (writes stay disabled until a guarded opt-in exists).
   - Copilot rules (`.github/copilot-instructions.md`, `.github/instructions/*`), CI fixes for Python 3.14.
   - flake8 fixes (whitespace only) — a likely source of future merge conflicts with David's `main`.
   - Executor fix for blocking profile reads (`df79c65`, test `f7f6788`).
4. Diff to David's `main`: 25 files, +222/−73.

## Lessons applied to pythermiagenesis17

- Merge David's `main` unchanged with a merge commit (keeps his history, later merges are fast).
- Avoid whitespace/format-only edits in his files; put fork features into new files.
- Do not flip `read_only` defaults; add an explicit opt-in instead.
- Credit David in README and keep all copyright notices.

## Open for thermiagenesis

- Re-pin `manifest.json` to `ulrichwi/pythermiagenesis17@<sha on main>` once the write guard is published.
- Add the write opt-in (options flow, liability notice, per-parameter enablement), climate/water-heater/number entities that write only on verified direct user actions, debounced. `context.user_id` alone is not sufficient; see `home-assistant.md`. Keep one `WriteHistory` per config entry across reloads and pass it as `write_history` (counters are in memory only; see `merge-genesis-wp.md`).
