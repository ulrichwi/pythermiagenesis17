# Repository rules (ulrichwi/genesis-wp, formerly ulrichwi/pythermiagenesis17, branch `main`)

Supplements the user-level general rules. Adapted from the rules of `ulrichwi/genesis-wp-ha`.
Priority: safety > correctness > understanding of the repository > minimal changes > token efficiency.

## What this repository is

- Since the merge of [david-aggeler/genesis-wp](https://github.com/david-aggeler/genesis-wp), the trunk is `main`: David Aggeler's async library `genesis_wp` (distribution `genesis-wp`, Python >= 3.12, Modbus via Home Assistant's `modbus-connection`) with a Modbus TCP emulator, plus one fork addition: the opt-in write guard `genesis_wp/write_guard.py`.
- `master` keeps the pre-merge library (`pythermiagenesis`, `pyModbusTCP`, PyPI `pythermiagenesis17`). Do not change `master` unless asked.
- Consumer: `ulrichwi/genesis-wp-ha` (Home Assistant integration, formerly `ulrichwi/thermiagenesis`, itself merged from `david-aggeler/genesis-wp-ha`).
- Cached analysis of all related repos, Home Assistant and both merges: `docs/ai-analysis/`. Read it before re-analyzing; refresh it when the recorded SHAs are outdated (command in `docs/ai-analysis/README.md`).
- Conflicts: the stricter rule wins, except language (answers in German, code/identifiers/comments in English).

## Upstream compatibility with genesis-wp (merge-friendliness)

- Remote `genesis-wp` = `https://github.com/david-aggeler/genesis-wp`. Take his changes with `git merge genesis-wp/main` (merge commit, never rebase or squash his history).
- `CLAUDE.md` / `AGENTS.md` (symlink) are David's openbrain-specific agent file: never edit them; rules for this fork live only in `.github/`. His `DHF-REQ`/`DHF-TEST` references point to his records; do not invent new ones.
- Keep fork changes additive and small inside David's files: new code goes into new modules (`write_guard.py`, new test files), hooks in `genesis_wp/__init__.py` stay a few lines. Never reformat, reorder or rename his code, never run black/isort/flake8 auto-fixes; no whitespace-only edits.
- Without `writable_registers` and `write_policy` the client must behave exactly like upstream, and David's tests must stay green unchanged.
- Credit David Aggeler as author of the library (README "Lineage and license"; `LICENSE` keeps all three copyright notices).

## Hard safety rules (never relaxed by any other rule)

- **Never write to a real heat pump:** never send Modbus function codes 5, 6, 15, 16 to it, from any tool, test or script. Never run `examplewrite.py` against a real host.
- **Live reads only as an owner-approved run:** the owner (@ulrichwi) may approve a read-only run (function codes 1-4) against his own heat pump, for each run separately; an approval does not carry over to later runs. Allowed tools: the live plant read tests (`GENESIS_WP_TEST_TARGET=live`, `tests/targets.py`; only `plant_read` tests run) and read-only probes whose every write method raises before connecting. The host comes only from the environment (`GENESIS_WP_LIVE_HOST`), never from a file, commit, log or chat output. One run at a time, no loops or polling. Without that approval, never contact a real heat pump, not even read-only; never run `example.py` against a real host.
- Every other test uses the emulator or `mock_modbus_unit`, loopback only (`tests/conftest.py` enforces this; never weaken it, and never relax the live target's guards).
- Writes stay behind the global opt-in `read_only=False`. Write-guard defaults (per-register enablement, `skip_unchanged`, `min_interval_s`, `max_writes_per_day`) may only become stricter; loosening them, adding registers to `RECOMMENDED_WRITABLE_REGISTERS`, or writing from read paths needs an issue that explicitly asks for it.
- Write limits exist to protect the controller's flash memory; any write in a loop, retry or polling path is a bug.
- Never commit: host names or IP addresses of the user's plant, serial numbers, manufacturer documents (PDFs, manuals, photos), `config_local.py`, `scratchpad/`, `.logs/`, secrets.
- No push, force-push, release, tag or PyPI upload without explicit approval. Commits only on request, on a branch, with the `Co-authored-by` trailer.

## Change tracking

- Every code change is tracked by a GitHub issue in `ulrichwi/genesis-wp` with problem, intended change and acceptance criteria. Search existing issues first. Docs-only and agent-instruction edits need no issue.
- Branch `issue-<n>-<short-name>` from `main`, test-first, tests green. Before the PR, check the diff against every acceptance criterion and write down the evidence.
- PRs target `main` and reference the issue. Creating issues, PRs, comments, merges and releases needs explicit approval each time. Never open issues, PRs or comments in other people's repositories (`CJNE/*`, `david-aggeler/*`).

## Releases (fork)

- `.claude/skills/publish/SKILL.md` is David's release process for `david-aggeler/genesis-wp`; do not use or edit it here.
- Release `vX.Y.Z` only with explicit approval: `VERSION` holds `X.Y.Z` (LF) and is merged to `main` through a PR; then an annotated tag `vX.Y.Z` on that merge commit, `git push origin vX.Y.Z`, and `gh release create vX.Y.Z --repo ulrichwi/genesis-wp --verify-tag --title "genesis-wp vX.Y.Z" --notes-file scratchpad/release-notes-vX.Y.Z.md`. No package index upload, no assets.
- Release notes name the upstream base (for example "based on david-aggeler/genesis-wp v0.4.2") and the fork additions.
- Consumers pin the full SHA of the tag's commit (`git ls-remote https://github.com/ulrichwi/genesis-wp "refs/tags/vX.Y.Z^{}"`), never the tag name.

## Register map and protocol

- Every register change must be traceable to a protocol document (Thermia V10/V17.1, Stiebel Eltron WPE-I 2025/11); name document and table in the issue/PR. `const.py` keeps upstream layout and register names so fixes stay portable.
- Register metadata (address, block, scale, sign, unit, sentinel, enum, `valid_when`, source per model) drives decoding; no special cases in code.
- Public identifiers are API: model keys, `ATTR_*` names, exception classes and `ThermiaGenesis` signatures stay backward compatible.

## Environment

- venv (gitignored): `python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt -e ".[emulator]"`.
- Tests (capture first, report the real exit code): `.venv/bin/python -m pytest -q -p no:cacheprovider > scratchpad/test.out 2>&1; rc=$?; tail -20 scratchpad/test.out; echo "pytest rc=$rc"`. The full suite takes about 3-4 minutes.
- Known environment failure: `tests/test_live_target.py` fails in containers where connections to `127.0.0.2` are refused; not a code defect.
- Gates: `.venv/bin/python scripts/check_complexity.py` (<= 15 cyclomatic and cognitive) and `.venv/bin/python scripts/check_coverage.py` (>= 90 %).
- Working files go into `scratchpad/` (gitignored).
- Packaging and test files are `setup.py`, `setup.cfg`, `requirements.txt`, `requirements-dev.txt` (hyphen) and `pytest.ini`; there is no `pyproject.toml`. GitHub Actions mirrors the complexity and coverage checks in `.github/workflows/ci.yml`; it does not replace the local gates.

## Windows host and WSL (learned from failed tool calls; follow them to avoid retries)

Applies only to an agent running on the owner's Windows host with PowerShell and WSL. Agents on Linux/macOS or in GitHub-hosted runners ignore this section.

- The Windows clone (`C:\Users\ulric\src\repos\pythermiagenesis17`) has no `.venv`; tests run only in WSL distro `Ubuntu` (user `ulrichw`), clone `~/pythermiagenesis17` with `.venv` (has `pip`). That clone only sees committed work and may be on another branch: check `git status`/branch first, or use `git worktree add --detach ~/lib-<name> <ref>` after `git fetch`.
- **Never inline shell code in `wsl ... bash -c "..."`** (PowerShell expands `$...` and splits nested quotes, `|`, `(`). Write `scratchpad\<name>.sh` with the `create` tool and run `wsl -d Ubuntu -- bash -c "tr -d '\r' < /mnt/c/Users/ulric/src/repos/pythermiagenesis17/scratchpad/<name>.sh > ~/<name>.sh && bash ~/<name>.sh"`. No `rg` in WSL (use `grep -rn`).
- Do not run tests on `/mnt/c` (CRLF, slow I/O) and do not test source via `PYTHONPATH` against another venv: an installed `genesis-wp` shadows it, and `genesis_wp/_version.py` needs a git checkout or `VERSION`.
- PowerShell 5.1: no `2>&1` on native commands (`git`, `gh`), check `$LASTEXITCODE`; with `gh` use `--json ... | ConvertFrom-Json` instead of `--jq` with spaces or quotes.
- Library changes are verified for the consumer by installing the commit into the integration's WSL venv: `~/.local/bin/uv pip install --python .venv/bin/python --force-reinstall --no-deps "genesis-wp[emulator] @ git+https://github.com/ulrichwi/genesis-wp@<SHA>"` (the SHA must be pushed).

## Code conventions

- Follow David's style in each file; asyncio, no blocking I/O in async paths; log with the module `_LOGGER`, never log hosts or serials above `DEBUG` (use the existing redaction).
- Every test module sets `pytestmark` to one of the classes in `tests/conftest.py` (`TEST_CLASSES`).
- US English in code, comments and commit messages. New dependencies must be MIT-compatible; version bumps only on request.
