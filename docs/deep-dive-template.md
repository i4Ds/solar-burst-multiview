# Deep dive into an oddity: how we do it

A template, taken from the 4 December 2015 walkthrough
([paircars-walkthrough-dec4.md](paircars-walkthrough-dec4.md)).
There, 98.56 MHz came out 27 % brighter than 97.28 MHz, only 1.3 % away.
The deep dive found the cause: P-AIRCARS removed our calibrator flags.
A one-line fix brought the ratio back to 0.99.

Use this template whenever a result looks wrong and nobody knows why.

**A deep dive shows every calibration step.** It is a walkthrough in the form of the 4 December
one: Part B goes through every P-AIRCARS step (data selection, flagging, calibrator model,
bandpass, cross-hand phase, attenuation, self-calibration rounds, polarisation, final imaging,
beam, solar coordinates), each with its figure and its numbers, compared with a reference run
that kept every intermediate file. A list of test results with a few maps is not a deep dive
(André, 24 Dec 2026). For another day, copy `walkthrough/paircars_walkthrough_jul12.py` (the
12 July 2014 version: configuration at the top, `wt.configure()` for labels) and run it on
calculon with `walkthrough/run_py_cells.py`, which saves every figure under its section number.

**On the gallery from the first day.** Every deep dive has a page in the quiet-Sun
gallery (i4Ds/mwa-quiet-sun), listed under "Deep dives" in the top bar and linked from
each observation page it is about. When you start one, add it to `DIVES` in
`scripts/deepdive_site.py` (slug, document, title, obsids, one-line finding). After every
change to the document, run

    python scripts/deepdive_site.py ~/Projects/mwa-quiet-sun

and push the gallery the same day. When the finding changes, update the one-line finding
and the observation page's figures and captions too. The gallery shows the current state
only.

## 1. Pick the oddity and the check

- Write down the oddity as one number that should be something else
  (here: flux ratio 1.27, expected about 1).
- Choose the smallest data set that still shows it
  (here: one pair of coarse channels, one 10 s image).
- Choose one quantity to follow through every step (here: the flux ratio).

## 2. Keep a reference run

- Run the full pipeline once on calculon and keep every intermediate file
  (P-AIRCARS: `--keep_backup --keep_calibrated_ms --make_msplot`).
- Give the run its own TAG and its own copy of the calibrator data.
  Never touch earlier runs.

## 3. Write the walkthrough: notebook and document together

- **Notebook** (`walkthrough/`): repeats each pipeline step with the same
  programs and settings, plots what the step changes, and compares with the
  reference run's files.
- **Document** (`docs/`): the same section numbers as the notebook.
  - Part A: background. Every term is defined, in plain sentences.
  - Part B: one section per pipeline step, each naming the section of the
    paper it follows and where the code does something else.
  - One figure per step (SVG, real text), made by a script in `scripts/`
    that reads only the reference run.
  - The tracked quantity after each step, in a table at the end.
  - At the end: "found in the code, not confirmed by a test", "where the
    code differs from the paper", "open questions", "where it is in the code".
- A cause that is not tested is written as "not confirmed".
- Every question the reader asks is answered in both the notebook and the
  document.
- After every change, sync the online copy of the document.

## 4. Find the step where the quantity goes wrong

Follow the tracked quantity step by step. Where it jumps, go down to fine
channels, tiles and the raw data (here: two fine channels with interference
in Cen A, whose hand-set flags were gone after the first bandpass round).
Then read the code at that step and its git history (here: a change of
29 July 2026 that made the flagging function remove all flags first).

## 5. Test the cause with full pipeline runs

One change per run, everything else identical, each with its own TAG:

- remove the suspected bad data (here: flag the two channels in the Sun data, ratio 1.03);
- fix the suspected code (here: keep the calibrator flags, ratio 0.99).

Only when the runs agree is the cause written as found.

## 6. Fix and pass it on

- Put the fix into our P-AIRCARS on calculon as a patch, tag the state
  before, and record it in [calculon-paircars.md](calculon-paircars.md).
- Draft the report for the developers in
  [paircars-upstream.md](paircars-upstream.md). André reviews it and
  contacts the developers.
- Rerun the affected results with the fix.

## 7. Update everything that showed the wrong result

- Rewrite the walkthrough for the fixed code, with the bug kept as a short
  note and a before/after figure.
- Redo the figures and highlights that used the wrong result, and update the
  gallery.
- Add a highlight on the umbrella README when the finding matters beyond
  the pipeline.
