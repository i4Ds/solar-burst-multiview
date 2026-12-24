# solar-burst-multiview

MWA imaging for the
[solar-radio-imaging-spectroscopy](https://github.com/i4Ds/solar-radio-imaging-spectroscopy)
sabbatical. Two pieces live in this tree:

1. **Sharma et al. 2022** (ApJ 937, 99) — reproduce the solar maps. Mechanics:
   [docs/reproduction-plan.md](docs/reproduction-plan.md).
2. **Imaging pipeline** — birli / hyperdrive / wsclean on the laptop, on
   calculon, and on CSCS. Notes: [docs/calculon-mwa.md](docs/calculon-mwa.md).

This is not a multi-instrument project. STIX and e-Callisto live elsewhere.

## Status (24 December 2026)

| Phase | Gate | State |
|-------|------|--------|
| 0 Foundations | conda env, `src/solarburst/`, stage from calculon | done |
| 1 Subtraction | `python -m solarburst.subtract` vs Sharma `_sub.ms` | done (scan-mean, bit-exact) |
| 2 Figures | `python -m solarburst.figures` vs paper Figs 3, 5, 7, 9, 11, 12 | done (Table 2 counts still approximate; Figs 7, 11, 12 remade on 20 Dec 2026 with the 50″ pixel of Sharma's residual maps, was 25″) |
| 3 Re-image from visibilities | CASA and P-AIRCARS on calculon, weak-burst method; remake of the §4.1–4.2 residual images for 8 bands × 6 scans (24 Dec 2026: all 8 bands with full data; a blind search finds the paper's Fig. 10C drift burst and the 240 MHz train at the paper's times) | in progress, see [docs/weak-bursts-paircars-plan.md](docs/weak-bursts-paircars-plan.md) |

The paper’s 15 s running median is implemented as `--method running_median` but
was **not** what produced the validation `_sub.ms`. CASA logs show a scan-long
complex mean (`scan_mean`). Sharma's residual maps (`Tb_*_sub.p`) were made
with yet another subtraction, one fixed second subtracted from the whole scan
(CASA `subvs`, found 20 Dec 2026); on the one scan checked, the bursts in
them do not show in the visibilities. Rohit says the residual images behind
the paper are not on the NAS (22 Dec 2026); whether `Tb_*_sub.p` is one of
them is open, so this finding does not apply to the paper.

The non-solar demo is how the stack is installed: Docker on the laptop,
Singularity on calculon GPU nodes, Podman on CSCS. Operational notes:
[docs/calculon-mwa.md](docs/calculon-mwa.md). Hyperdrive DI-calibrate can run
locally or on calculon (`scripts/calculon/di-calibrate.sbatch`).

P-AIRCARS is a separate path: Apple Silicon
([docs/paircars-mac.md](docs/paircars-mac.md)) and calculon CPU cluster
([docs/calculon-paircars.md](docs/calculon-paircars.md)), not the Singularity
images.

## Package

Reusable code is `src/solarburst/` (`config`, `stage`, `subtract`, `maps`,
`bursts`, `figures`). Config: `configs/sharma2022.yaml`. Staged data:
`data/sharma2022/` (gitignored). Rebuilt figures: `figures/sharma2022/`.

```bash
conda env create -f environment.yml
conda activate solar-burst-multiview
pip install -e .
```

```bash
python -m solarburst.stage --check     # 1.2 GB validation MS pair (FHNW VPN)
python -m solarburst.subtract          # Phase 1 gate
python -m solarburst.figures           # Phase 2 figures
```

Machine setup (Miniforge, SSH to calculon, Zotero):
[docs/new-machine-setup.md](docs/new-machine-setup.md).

Full Sharma reproduction mechanics:
[docs/reproduction-plan.md](docs/reproduction-plan.md).

## References

`references/core_references.bib` — Sharma 2022, Oberoi 2017, Mohan 2017, and the
other papers the conversion and imaging rest on. Rebuild with
`python scripts/resolve_references.py`.

## Related

- [i4Ds/solar-radio-imaging-spectroscopy](https://github.com/i4Ds/solar-radio-imaging-spectroscopy) — sabbatical umbrella and [project board](https://github.com/orgs/i4Ds/projects/18)
- [i4Ds/Karabo-Pipeline](https://github.com/i4Ds/Karabo-Pipeline) — SKA / Karabo experiments
- [MWATelescope/mwa-demo](https://github.com/MWATelescope/mwa-demo) — upstream Docker image this demo runs; not a separate i4Ds repo
