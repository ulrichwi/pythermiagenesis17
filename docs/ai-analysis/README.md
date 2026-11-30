# AI analysis cache

Cached analysis results for AI agents (and humans), so related repositories and Home Assistant need not be re-analyzed in every session. Keep the copies in `ulrichwi/pythermiagenesis17` and `ulrichwi/thermiagenesis` synchronized when updating the analysis.

Publication state at this snapshot: the library's new `main` exists locally only; GitHub still has `master` as its default branch. The integration copy is prepared on `docs/ai-analysis`, not yet merged into `main`. A missing remote `main` for the library is therefore expected, not evidence that its merge was published.

| File | Content |
|---|---|
| `repos.md` | The six related repositories: role, lineage, structure, state |
| `home-assistant.md` | Home Assistant (current release) and how custom integrations and their libraries plug in |
| `merge-thermiagenesis.md` | How `david-aggeler/genesis-wp-ha` was merged into `ulrichwi/thermiagenesis` |
| `merge-genesis-wp.md` | How `david-aggeler/genesis-wp` was merged into `ulrichwi/pythermiagenesis17`, plus the write guard |

## Checked state (analysis date 2026-11-30)

| Repository | Branch | Last checked commit |
|---|---|---|
| `CJNE/pythermiagenesis` | `master` | `25871d3` (2026-11-30, 0.1.10) |
| `ulrichwi/pythermiagenesis17` | remote `master` / local `main` | `37271c3` / merge `fcc037d`, guard `5924df7`, analysis `3ae852d` |
| `david-aggeler/genesis-wp` | `main` | `05c8661` (2026-11-24, VERSION 0.4.2) |
| `CJNE/thermiagenesis` | `master` | `8d8da25` (2026-11-30) |
| `ulrichwi/thermiagenesis` | `main` | `86b2bb0` (2026-11-27) |
| `david-aggeler/genesis-wp-ha` | `main` | `e6bd084` (2026-11-24, v0.4.2) |
| Home Assistant core | `dev` / release | 2026.11.3 |

## Is the cache still current?

```bash
for r in CJNE/pythermiagenesis:master ulrichwi/pythermiagenesis17:main david-aggeler/genesis-wp:main \
         CJNE/thermiagenesis:master ulrichwi/thermiagenesis:main david-aggeler/genesis-wp-ha:main; do
  gh api "repos/${r%%:*}/commits/${r##*:}" --jq "\"$r \" + .sha[0:7] + \" \" + .commit.committer.date"
done
gh api repos/home-assistant/core/releases/latest --jq .tag_name
```

Compare with the table. Only re-analyze what changed (`git log <old>..<new> --stat`); for larger changes (new modules, packaging, register map, write path, HA platform changes) update the affected file and this table in the same commit.
