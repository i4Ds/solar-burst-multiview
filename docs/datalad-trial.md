# DataLad trial: 4 December 2015 quiet Sun

24 December 2026. Question: is DataLad a good way to manage our solar data? Tested on one finished day (obsid 1133236216, channels 76–77, the run with the Cen A flags kept). Nothing was rerun with P-AIRCARS; no ASVO requests.

## Verdict

**Yes for provenance and for knowing where data lives. Sharing works, with one setting per clone. Keep it to products and catalogues first; do not route the P-AIRCARS work folders through it.**

| Goal | Result |
|---|---|
| Provenance | Works. One WSClean image made with `datalad containers-run`; the commit holds input MS, container image and command. `datalad rerun` rebuilt it: same to 5 parts in 10 million of the peak (not bit-identical: WSClean ran on 4 threads). |
| Where data lives | Works. `git annex whereis` lists Mac, calculon `/scratch` and the NAS for each file. NAS files are catalogued as links, not copied or changed. The external drive was not plugged in: not tested. |
| Sharing | Works. A fresh clone gets the full file list (788 + 102 files) in under a minute and fetches what it needs. Each clone must allow `file://` links once to fetch from the NAS. |
| Speed | Not a problem on calculon (figure 2). Over the VPN the Mac got 0.05–0.8 MB/s; an rsync of the same data was just as slow, so the VPN is the limit, not DataLad. |

## The dataset

![Layout of the trial dataset](../figures/datalad_trial/dataset_tree.svg)

Figure 1. Blue: content stored in the dataset (on calculon `/scratch/andre_csillaghy/datalad_trial/quiet2015`). Green: catalogue only, links to files on the NAS.

## Timings

![Time of each DataLad step](../figures/datalad_trial/timings.svg)

Figure 2. One run each, calculon compute node. A measurement set is only 83 files, so storing it as a folder costs the same as storing it as one tar (13.2 s and 12.1 s). Keep measurement sets as folders.

Linking NAS files: 1.1 s per tar (50 tars of `mwa_data` in 55 s). All 5,046 tars of `mwa_data` would take about 1.5 h; `mwa_data2` (99 tars) took 21 min in the first run, cause not checked.

## Provenance

![First image, rerun image and their difference](../figures/datalad_trial/provenance_rerun.png)

Figure 3. Channel 76 (97.28 MHz), central 2°. Left: image made by `datalad containers-run`. Middle: the same command replayed by `datalad rerun`. Right: difference, at most 0.00037 Jy/beam on a 757 Jy/beam peak.

## Gallery

![Data and provenance box on the 4 December page](../figures/datalad_trial/gallery_box.jpg)

Figure 4. The 4 December 2015 gallery page now ends with a "Data and provenance" box: where each piece is kept and how the maps were made. It is read from a small file (`configs/quiet/provenance/1133236216.json`) that `scripts/datalad_trial/export_provenance.py` writes from the dataset. Pages without such a file are unchanged. Built and checked locally; the box goes online with the next gallery build and push.

## What we learned

- **WSClean crashes (segfault) on a measurement set without its `table.lock` files.** Our copy step left them out (as `solarburst.stage` does). Keep the lock files in the dataset, stored in git (they are tiny), and run WSClean with `datalad run --explicit` so the rewritten locks are not taken as results.
- Files that git-annex stores are write-protected: delete a dataset with `datalad remove`, or `chmod -R u+w` first.
- On calculon, git-annex is not on the SSH login path. Each Mac clone needs `remote.origin.annex-shell` set to the full path (`~/paircars/miniforge3/envs/datalad-trial/bin/git-annex-shell`).
- On the Mac, git-annex comes from Homebrew (conda has no Apple-silicon build); DataLad from conda (env `datalad-trial`).
- A download over a dropped connection resumes where it stopped.
- Commits need a git name and email; set them in the job (the login shell on calculon has none).

## Next steps (proposed)

1. Catalogue both NAS folders in full (about 1.5 h as one sbatch job), so every obsid's raw tar can be found from one place.
2. One dataset per finished obsid with its final maps and the P-AIRCARS version, exported to its gallery page.
3. Plug in the external drive and add it as a place (git-annex directory remote).
4. Leave P-AIRCARS `work/` folders out (6,633 files for one channel pair, nothing needed later).

## Files

| What | Where |
|---|---|
| Batch jobs | `scripts/datalad_trial/*.sbatch` (install, measure, build, provenance, nas, share; debug_* for the WSClean crash) |
| Gallery export | `scripts/datalad_trial/export_provenance.py`, `scripts/quiet_sun_site.py` (`provenance_box`) |
| Trial dataset | calculon `/scratch/andre_csillaghy/datalad_trial/quiet2015`; status files in `…/status/` |
| Mac clone | `data/datalad_trial/quiet2015` |
