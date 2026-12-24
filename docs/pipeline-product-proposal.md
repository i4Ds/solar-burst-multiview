# The quiet-Sun pipeline as a software product (proposal, 24 Dec 2026)

André, 24 Dec 2026: the pipeline must be managed like a real software product,
installable elsewhere, where everyone can see what changed, when and why.

## Decision (André, 24 Dec 2026)

Probably no one else will install it, so installability is not a goal:
no container, no site files for other places, no public release. A few more
days of changes first; the move to versioned releases (0.x: own repository,
tags, changelog, issue and PR per change, P-AIRCARS pinned to a commit,
lock files, release recorded in every product) starts around 29 Dec 2026.
Points 2, 8 and the container parts below are dropped for now.

## Where we are

| | Now | Problem |
|---|---|---|
| Code | `scripts/calculon/qs/` plus `src/solarburst/qa`, ~5000 lines, inside the Sharma repo | Not a package; mixed with notebooks, walkthroughs and figures |
| Install | `install.sh` rsyncs whatever is checked out to `~/mwa/qs/bin` | No releases; a run names a commit, at best |
| Version | `recipe.yaml` `version: 2`, raised by hand; package version `0.1.0`, never changed | Nobody can tell what changed between two runs |
| Changes | 64 commits this month, straight to main, long commit messages | No issues, no review, no changelog |
| Site | 40 hard-coded calculon paths, cluster and partition names | Cannot run anywhere else |
| P-AIRCARS | label `new`, moved three times; patches only on calculon until today | Not reproducible |
| Environment | conda envs built by hand, no lock files | Not reproducible |
| Tests | `test_controller.py`, `tests/test_qa.py`; run by hand | No CI |

## Proposal

1. **Own repository and package.** `i4Ds/mwa-quiet-sun-pipeline` (name to
   decide), Python package `mwaqs`, command `mwaqs` (`run`, `status`,
   `check-install`, `archive`). In it: controller, stages, tests (QA), figures,
   fix library, science configuration, docs. The Sharma reproduction,
   notebooks and walkthroughs stay in `solar-burst-multiview`.
2. **Two kinds of configuration.**
   - *Science configuration* ships with the release (today's recipe, limits,
     calibrators, fixes). Changing it means a new release.
   - *Site configuration* belongs to one installation: data and work paths,
     NAS, scheduler (Slurm cluster and partition, or local), ASVO account.
     Examples in the repo: `sites/calculon.yaml`, `sites/cscs.yaml`, `sites/laptop.yaml`.
3. **Versions (semantic versioning), git tag `vX.Y.Z`, GitHub release.**
   - MAJOR: science products change (maps or numbers differ). Older products
     are marked stale.
   - MINOR: new features or products; existing products unchanged.
   - PATCH: fixes that do not change products.
   The recipe version goes away; the release version replaces it.
4. **Dependencies pinned per release.** P-AIRCARS as a pinned dependency (a
   tag of `i4Ds/P-AIRCARS` until upstream releases contain our fixes), plus
   lock files for the full environment (CASA, casacore, wsclean) generated with
   `conda-lock`. A release lists them in `release-manifest.yaml`.
5. **How changes are made.** Every change starts as a GitHub issue (symptom,
   evidence, cause or "not confirmed"). Work goes on a branch, then a PR that
   names the issue and adds a `CHANGELOG.md` entry: what, why, which products
   change. Changes to science output need André's approval. The fix library
   entries become issues.
6. **CI (GitHub Actions)** on every PR: lint, unit tests, controller dry run,
   QA tests on a small reference data set.
7. **Validation before a release.** The release candidate runs the test days
   on calculon; a report compares the products with the previous release, and
   it is attached to the GitHub release.
8. **Installation anywhere.** `pip install` from a release tag into an env
   built from the lock file, then `mwaqs check-install --site <site.yaml>`.
   Production runs refuse an install that is not a release. Every product
   records the release, the P-AIRCARS commit and the lock-file hash (also in
   the FITS header).
9. **Documentation** in the repo: install, site configuration, running,
   tests (`docs/qa-tests.md`), changelog.

## Steps

1. Create the repository; move the code with its history; make it a package;
   pull the site values out into `sites/calculon.yaml`.
2. Pin P-AIRCARS and lock the environments.
3. CI with the existing tests.
4. Release `v1.0.0` = today's pipeline, products unchanged (checked on one
   test day).
5. Then the P-AIRCARS update (now on test, `calculon-latest`) as the first
   change through the process: issue, PR, validation on the test days,
   `v2.0.0`.
6. FITS archive as a MINOR release.

Rough effort: steps 1–4 two to three days, the rest after.
