# AI analysis cache

Cached analysis results for AI agents (and humans), so related repositories and Home Assistant need not be re-analyzed in every session. Keep the copies in `ulrichwi/genesis-wp` and `ulrichwi/genesis-wp-ha` synchronized when updating the analysis.

Publication state at this snapshot: on 2026-12-06 the repositories were renamed, `ulrichwi/pythermiagenesis17` to `ulrichwi/genesis-wp` (default branch now `main`) and `ulrichwi/thermiagenesis` to `ulrichwi/genesis-wp-ha`; GitHub redirects the old URLs. The library released `v0.5.0` (tag on `95c095e`, based on david-aggeler/genesis-wp v0.4.2); the integration pins it and releases its own `v0.5.0` (issue #12).

| File | Content |
|---|---|
| `repos.md` | The six related repositories: role, lineage, structure, state |
| `home-assistant.md` | Home Assistant (current release) and how custom integrations and their libraries plug in |
| `merge-thermiagenesis.md` | How `david-aggeler/genesis-wp-ha` was merged into `ulrichwi/genesis-wp-ha` (formerly `ulrichwi/thermiagenesis`) |
| `merge-genesis-wp.md` | How `david-aggeler/genesis-wp` was merged into `ulrichwi/genesis-wp` (formerly `ulrichwi/pythermiagenesis17`), plus the write guard |

## Checked state (analysis date 2026-12-08)

| Repository | Branch | Last checked commit |
|---|---|---|
| `CJNE/pythermiagenesis` | `master` | `74400ad` (2026-12-06, 0.1.12) |
| `ulrichwi/genesis-wp` (formerly `pythermiagenesis17`) | `main` (default since 2026-12-06) | `6aee5de` (2026-12-06, CI and tests only since the pinned `v0.5.0` / `95c095e`; setting limits `22ac212`, pre-write recheck `6f0c27b`). Branch `issue-15-modbus-4128` (`515c827`, test pin only, not in `main`) |
| `david-aggeler/genesis-wp` | `main` | `05c8661` (2026-11-24, VERSION 0.4.2) |
| `CJNE/thermiagenesis` | `master` | `4359b6e` (2026-12-06, 0.1.2) |
| `ulrichwi/genesis-wp-ha` (formerly `thermiagenesis`) | `main` | `e690cc1` (2026-12-06, library pin `95c095e`); beta `beta/0.5.2` at `8b53f3c` (PR #22, deprecated HA API migration) |
| `david-aggeler/genesis-wp-ha` | `main` | `e6bd084` (2026-11-24, v0.4.2) |
| Home Assistant core | `dev` / release | 2026.12.1 |

Upstream comparison of 2026-12-08: David's repos are fully contained in ours (all 40 `cr-*` branches too); nothing is left to take over. The CJNE changes since 2026-11-30 are either already equivalent in our library (passive cooling status 8, pool temperature scale 100, stricter write validation) or concern write entities and release automation that we handle differently; see `repos.md`.

## Is the cache still current?

```bash
for r in CJNE/pythermiagenesis:master ulrichwi/genesis-wp:main david-aggeler/genesis-wp:main \
         CJNE/thermiagenesis:master ulrichwi/genesis-wp-ha:main david-aggeler/genesis-wp-ha:main; do
  gh api "repos/${r%%:*}/commits/${r##*:}" --jq "\"$r \" + .sha[0:7] + \" \" + .commit.committer.date"
done
gh api repos/home-assistant/core/releases/latest --jq .tag_name
```

Compare with the table. Only re-analyze what changed (`git log <old>..<new> --stat`); for larger changes (new modules, packaging, register map, write path, HA platform changes) update the affected file and this table in the same commit.
