# AI analysis cache

Cached analysis results for AI agents (and humans), so related repositories and Home Assistant need not be re-analyzed in every session. Keep the copies in `ulrichwi/genesis-wp` and `ulrichwi/genesis-wp-ha` synchronized when updating the analysis.

Publication state at this snapshot: on 2026-12-06 the repositories were renamed, `ulrichwi/pythermiagenesis17` to `ulrichwi/genesis-wp` (default branch now `main`) and `ulrichwi/thermiagenesis` to `ulrichwi/genesis-wp-ha`; GitHub redirects the old URLs. The integration pins the library at `ff8e356` (PR #11). Both repositories prepare their first own release `v0.5.0` (library issue #18, integration issue #12).

| File | Content |
|---|---|
| `repos.md` | The six related repositories: role, lineage, structure, state |
| `home-assistant.md` | Home Assistant (current release) and how custom integrations and their libraries plug in |
| `merge-thermiagenesis.md` | How `david-aggeler/genesis-wp-ha` was merged into `ulrichwi/genesis-wp-ha` (formerly `ulrichwi/thermiagenesis`) |
| `merge-genesis-wp.md` | How `david-aggeler/genesis-wp` was merged into `ulrichwi/genesis-wp` (formerly `ulrichwi/pythermiagenesis17`), plus the write guard |

## Checked state (analysis date 2026-11-30)

| Repository | Branch | Last checked commit |
|---|---|---|
| `CJNE/pythermiagenesis` | `master` | `25871d3` (2026-11-30, 0.1.10) |
| `ulrichwi/genesis-wp` (formerly `pythermiagenesis17`) | `main` (default since 2026-12-06) | `66358ea` (2026-12-06); setting limits `22ac212`, pre-write recheck `6f0c27b` |
| `david-aggeler/genesis-wp` | `main` | `05c8661` (2026-11-24, VERSION 0.4.2) |
| `CJNE/thermiagenesis` | `master` | `8d8da25` (2026-11-30) |
| `ulrichwi/genesis-wp-ha` (formerly `thermiagenesis`) | `main` | `55c567e` (2026-12-06, library pin `ff8e356`) |
| `david-aggeler/genesis-wp-ha` | `main` | `e6bd084` (2026-11-24, v0.4.2) |
| Home Assistant core | `dev` / release | 2026.11.3 |

## Is the cache still current?

```bash
for r in CJNE/pythermiagenesis:master ulrichwi/genesis-wp:main david-aggeler/genesis-wp:main \
         CJNE/thermiagenesis:master ulrichwi/genesis-wp-ha:main david-aggeler/genesis-wp-ha:main; do
  gh api "repos/${r%%:*}/commits/${r##*:}" --jq "\"$r \" + .sha[0:7] + \" \" + .commit.committer.date"
done
gh api repos/home-assistant/core/releases/latest --jq .tag_name
```

Compare with the table. Only re-analyze what changed (`git log <old>..<new> --stat`); for larger changes (new modules, packaging, register map, write path, HA platform changes) update the affected file and this table in the same commit.
