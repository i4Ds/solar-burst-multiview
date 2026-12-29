# Stage graph on the gallery day pages (plan, 29 Dec 2026)

André, 29 Dec 2026: "Yes, plan it", then "Build it".

**Status (29 Dec 2026): built and checked, not published.** Code: `scripts/qs_pull.py`
(copies the states), `scripts/qs_stage_graph.py` (draws), `scripts/qs_page.py` (puts it
first in Steps). Checked in the browser on 1 Dec 2015, 18 Dec 2024 and 7 Jan 2025
(still processing). Two things found while checking are handled: days whose data were
on the NAS show "download: on the NAS", and stages skipped because the run before them
failed say "upstream failed", not "not needed". The gallery must be built in the
main checkout (it has the gallery figures a worktree lacks), then published.

Example: `prototypes/workflow/results/stage_graph_1418529616.svg` (18 Dec 2024),
made by `prototypes/workflow/stage_graph.py`.

## What the page gets

Each day page of the gallery (i4Ds/mwa-quiet-sun) gets the stage graph at the top
of its **Steps** section: every stage of the day, coloured by its state (ok, poor,
skipped, failed, running, not run), the run time of each job, the tries where the
fix library retried, the number of failed tests per channel, the activity verdict
and whether the day is in the hand-off list. Days still being processed get it too,
so the page shows how far they are.

The figure says when it was made and from which state copy (pull time).

## Where it is drawn: on the laptop, in the gallery build

Two places are possible. The laptop is the better one.

| | Laptop (gallery build) | calculon (pipeline `figs` step) |
|---|---|---|
| Change to the running pipeline | none | `qs/figs.py`, needs André's go |
| Shows clean-up, activity and hand-off | yes | no: `figs` runs before the clean-up and is not run again after it |
| Days still processing | yes, at each pull | only when a stage finishes |
| Depends on | `qs_pull.py` (as all gallery content already does) | nothing new |

## Steps

1. **Pull the states.** `scripts/qs_pull.py`: add the day's `state/` folder (small
   text files, ~140 kB for a 24-channel day), the calibrator's `state/`,
   `activity.json`, and `active_handoff.csv` (once, from the controller root).
   No change on calculon.
2. **Drawing module.** Move `prototypes/workflow/stage_graph.py` to
   `scripts/qs_stage_graph.py` with one function `draw(obsid, cal, out)` that reads
   `data/qs/<obsid>/state`. Stage order stays read from `scripts/calculon/qs/columns`,
   so a new stage appears without a change here. The hand-off box reads
   `active_handoff.csv`.
3. **Stages that did not exist yet.** Older days (e.g. 1 Dec 2015) have no Sun phase
   check. Their boxes say "not in this day's recipe" (from `recipe_version` in the
   state folder), not "not run", so nothing looks missing that never was.
4. **Day page.** `scripts/qs_page.py`: the graph as the first figure of **Steps**,
   with a caption written from the states (e.g. "24 channels; tests poor in all
   24; run again with the Sun correction in 21, not needed in 3; active: noise
   storm in 10 channels, bursts in 5; in the hand-off list"). Facts only.
5. **Check** on three kinds of day: 12 pairs with the old recipe (1 Dec 2015),
   24 channels with the full recipe (18 Dec 2024), and one day still processing.
   Look at each page in the browser before publishing.
6. **Publish** the gallery the same day, as for every gallery change.

Effort: about half a day.

## Not in this plan

- No change to the controller, the stages or `figs.py` on calculon.
- No graph for the bursts pipeline yet; the same module works for it once its
  stage list exists.
