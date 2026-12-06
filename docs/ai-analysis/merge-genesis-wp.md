# Merge of genesis-wp into ulrichwi/genesis-wp, formerly ulrichwi/pythermiagenesis17 (2026-11-30)

## Merge

- `david-aggeler/genesis-wp` forked from our `master` at `37271c3`, so the merge has a clean common base.
- Branch `main` from `master`, remote `genesis-wp`, `git merge --no-ff genesis-wp/main` → merge commit `fcc037d`, no conflicts, tree identical to `genesis-wp@05c8661`.
- `master` is untouched (old `pythermiagenesis` library, PyPI `pythermiagenesis17`). `main` adopts David's structure 1:1 (module `genesis_wp`, distribution `genesis-wp`, no PyPI).
- Baseline tests on the merge: 817 passed, 3 failed in `tests/test_live_target.py` (container refuses connections to `127.0.0.2`; environment, not code).

## Fork additions on top (keep them small for later merges in both directions)

- `genesis_wp/write_guard.py` (new): `WritePolicy` (`skip_unchanged=True`, `min_interval_s=60`, `max_writes_per_day=24`), `validate_writable`, `WriteGuard`, `RECOMMENDED_WRITABLE_REGISTERS` (WPE-I holding 5 room set point, 22/23 hot water start/stop).
- `genesis_wp/__init__.py` hooks: exceptions `GenesisWriteNotEnabledError(GenesisReadOnlyError)` and `GenesisWriteLimitError`, `_make_write_guard`, constructor keywords `writable_registers`/`write_policy`, properties `writable_registers`/`write_policy`/`writes_remaining`, two calls in `_set_data`.
- The guard requires an explicit `writable_registers` allowlist and `read_only=False`. A custom `write_policy` or shared `write_history` cannot enable it without the allowlist. Without guard options, upstream behavior is unchanged.
- Order in `_set_data`: read-only → register writable → enabled → payload → unchanged skip → limits → `valid_when` → write. Attempts are counted when sent, even if they fail (daily cap and `min_interval_s`). Only a write the device acknowledged (`WriteGuard.confirm`) is taken as the held value for `skip_unchanged`, and it overrides the cached read until the next read (PR #7 fixes). Counters are in memory only.
- Tests: `tests/test_write_guard.py` (mock unit + emulator). README section "Write access at your own risk", fork note and credits. Agent rules in `.github/` (David's `CLAUDE.md` untouched).
- Further PR #7 review: a failed write also invalidates the older read used by `skip_unchanged`; a fresh read or acknowledgment is required before skipping again. Shared history with a stricter policy reports zero remaining writes rather than a negative number. Guard configuration rejects non-boolean `skip_unchanged` and malformed register collections with `ValueError`.

## Follow-ups

- Write counters stay in memory (decision 2026-11-30): restarts are rare and the daily cap allows ~8,800 writes/year anyway; loops are still stopped by `skip_unchanged` and `min_interval_s`. The HA part keeps one `WriteHistory` per config entry and passes it as `write_history` to each new client (issue #6), so a reload does not reset the counters.
- The WPE-I user-setting limits are implemented in `genesis_wp/setting_limits.py` (commit `22ac212`); `_set_data` rechecks them immediately before writing after any awaits (commit `6f0c27b`). The full library state through `ff8e356` passed 890 tests with 94.73% coverage.
- The HA integration pins `ff8e356` since `ulrichwi/genesis-wp-ha#11`; the pin to the `v0.5.0` tag commit follows in `ulrichwi/genesis-wp-ha#12` (see `merge-thermiagenesis.md`).
