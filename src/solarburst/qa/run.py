"""What the tests know about one P-AIRCARS run, all found from its folders.

A run is named by its TAG, the name P-AIRCARS's data, work and out folders share
under the P-AIRCARS base (default /scratch/$USER/paircars):

    data/<TAG>/            the target MS and metafits given to P-AIRCARS
    work/<TAG>/            the work folder (intermediate files, logs, command)
    out/<TAG>/<date>/      the products (caltables, images)

Everything else (Sun and calibrator observation ids, calibrator name, channels,
frequencies, time range, image files) is read from those folders and from the
run-mwa-paircars command line saved in work/<TAG>/paircars_slurm_*.sh. Nothing
is set per observation.
"""
from __future__ import annotations

import os
import re
import shlex
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

import numpy as np
import yaml

REPO = Path(__file__).resolve().parents[3]


def _configs() -> Path:
    """configs/qa in the repository, or next to an installed copy (QA_CONFIGS)."""
    env = os.environ.get("QA_CONFIGS")
    return Path(env) if env else REPO / "configs" / "qa"


def load_limits() -> dict:
    return yaml.safe_load((_configs() / "limits.yaml").read_text())


def load_resolution_exceptions() -> dict[str, list[tuple[float, float]]]:
    """Per-observation resolution exceptions André accepted: controller.yaml
    resolution_exceptions (configs/quiet, next to configs/qa). The one list the
    controller and test D02 both read. Empty if the file is not there."""
    f = _configs().parent / "quiet" / "controller.yaml"
    if not f.exists():
        return {}
    exc = (yaml.safe_load(f.read_text()) or {}).get("resolution_exceptions") or {}
    return {str(k): [(float(a), float(b)) for a, b in v] for k, v in exc.items()}


def load_calibrators() -> dict:
    return yaml.safe_load((_configs() / "calibrators.yaml").read_text())


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


@dataclass
class Run:
    tag: str
    base: Path = field(default_factory=lambda: Path(f"/scratch/{os.environ.get('USER', '')}/paircars"))

    # ---------------------------------------------------------------- folders
    @property
    def data_dir(self) -> Path:
        return self.base / "data" / self.tag

    @property
    def work_dir(self) -> Path:
        return self.base / "work" / self.tag

    @cached_property
    def command(self) -> list[str]:
        """The run-mwa-paircars command line, split into words. It is in the
        Slurm script of the run, or (older runs) in inputs.txt, in the work folder.
        After the clean-up a copy is in out/<TAG>/ (kept since 24 Dec 2026), or
        written by hand in out/<TAG>/paircars_command.txt for runs cleaned before."""
        o = self.base / "out" / self.tag
        for f in [*sorted(self.work_dir.glob("paircars_slurm_*.sh")), self.work_dir / "inputs.txt",
                  *sorted(o.glob("paircars_slurm_*.sh")), o / "inputs.txt", o / "paircars_command.txt"]:
            m = re.search(r"run-mwa-paircars.*", f.read_text()) if f.exists() else None
            if m:
                return shlex.split(m.group(0))
        raise FileNotFoundError(f"no run-mwa-paircars command in {self.work_dir} or {o}")

    def option(self, name: str, default=None):
        c = self.command
        return c[c.index(name) + 1] if name in c else default

    def flag(self, name: str) -> bool:
        return name in self.command

    @cached_property
    def out_date_dir(self) -> Path:
        dirs = sorted(p for p in (self.base / "out" / self.tag).iterdir() if p.is_dir() and p.name.isdigit())
        if not dirs:
            raise FileNotFoundError(f"no dated folder in {self.base / 'out' / self.tag}")
        return dirs[-1]

    @property
    def target_out(self) -> Path:
        return self.out_date_dir / f"{self.sun_obsid}_target"

    @cached_property
    def work_targets(self) -> list[Path]:
        """The work folders of every P-AIRCARS attempt of this run, newest first. A
        rerun reuses what an earlier attempt solved (self-calibration tables, for
        example) and then keeps no trace of it in its own folder."""
        if not self.work_dir.exists():
            from solarburst.qa.core import Skip
            raise Skip("work folder deleted at the clean-up (intermediate files gone)")
        d = sorted((self.work_dir / self.out_date_dir.name).glob(f"{self.sun_obsid}_*_target"), reverse=True)
        if not d:
            raise FileNotFoundError(f"no work target folder in {self.work_dir / self.out_date_dir.name}")
        return d

    @property
    def work_target(self) -> Path:
        return self.work_targets[0]

    def work_glob(self, pattern: str) -> list[Path]:
        """Matches of pattern in the newest work folder that has any."""
        for d in self.work_targets:
            hit = sorted(d.glob(pattern))
            if hit:
                return hit
        return []

    @property
    def logs(self) -> Path:
        return self.work_target / "logs"

    # ---------------------------------------------------------- observations
    @property
    def sun_metafits(self) -> Path:
        return Path(self.option("--target_metafits"))

    @property
    def cal_metafits(self) -> Path | None:
        v = self.option("--cal_metafits")
        return Path(v) if v else None

    @property
    def sun_obsid(self) -> str:
        return self.sun_metafits.stem

    @property
    def cal_obsid(self) -> str | None:
        return self.cal_metafits.stem if self.cal_metafits else None

    @property
    def sun_input_ms(self) -> list[Path]:
        return sorted(Path(self.command[1]).glob("*.ms"))

    @property
    def cal_input_ms(self) -> list[Path]:
        v = self.option("--cal_datadir")
        return sorted(Path(v).glob("*.ms")) if v else []

    @cached_property
    def cal_name(self) -> str | None:
        """Calibrator source name from its metafits (FILENAME, else OBSNAME)."""
        if not self.cal_metafits:
            return None
        from astropy.io import fits
        h = fits.getheader(self.cal_metafits)
        return str(h.get("FILENAME") or h.get("OBSNAME") or "").strip()

    @cached_property
    def calibrator(self) -> dict | None:
        """The calibrators.yaml entry whose key or alias appears in the calibrator's name."""
        if not self.cal_name:
            return None
        name = _norm(self.cal_name)
        for key, c in load_calibrators().items():
            for alias in [key, *c.get("aliases", [])]:
                if _norm(alias) and _norm(alias) in name:
                    return {"key": key, **c}
        return None

    # -------------------------------------------------------------- channels
    @cached_property
    def channels(self) -> list[int]:
        """Coarse channels of this run, from the self-cal tables of the products."""
        # The self-cal tables are missing when self-calibration failed: P-AIRCARS then images
        # with the calibrator solutions and still ends "Successful" (7 Jan 2025, 1420259416,
        # 144-241 MHz). Take the channels from the calibrator tables then, so that S01 reports
        # the failure instead of every test crashing.
        for d in (self.target_out / "caltables", self.out_date_dir / "calibrators" / "caltables"):
            ch = sorted({int(m.group(1)) for p in d.glob("*_ch_*") if (m := re.search(r"_ch_(\d+)\.", p.name))})
            if ch:
                return ch
        raise FileNotFoundError(f"no per-channel tables in {self.target_out / 'caltables'} or the calibrator tables")

    @staticmethod
    def mhz(chan: int) -> float:
        """Centre frequency of an MWA coarse channel."""
        return 1.28 * chan

    @property
    def pairs(self) -> list[tuple[int, int]]:
        """Neighbouring coarse channels processed together (e.g. 76 and 77)."""
        c = self.channels
        return [(a, b) for a, b in zip(c, c[1:]) if b == a + 1]

    # ---------------------------------------------------------------- tables
    def cal_bandpass(self, chan: int) -> Path | None:
        p = self.out_date_dir / "calibrators" / "caltables"
        return next(iter(sorted(p.glob(f"calibrator_*_ch_{chan}.bcal"))), None)

    def cal_bandpass_rounds(self, chan: int) -> list[Path]:
        """The calibrator bandpass of each solving round, in the work folder
        (the final table in out/ has its flagged channels filled in)."""
        return self.work_glob(f"calibrator_*_ch_{chan}_t_*_round_*.bcal")

    def cal_crossphase(self, chan: int) -> Path | None:
        p = self.out_date_dir / "calibrators" / "caltables"
        return next(iter(sorted(p.glob(f"calibrator_*_ch_{chan}.kcrosscal"))), None)

    def selfcal_table(self, chan: int, ext: str) -> Path | None:
        p = self.target_out / "caltables" / f"selfcal_{self.sun_obsid}_ch_{chan}.{ext}"
        return p if p.exists() else None

    # ---------------------------------------------------------------- images
    @cached_property
    def image_dir(self) -> Path:
        d = sorted(p for p in self.target_out.glob("imagedir_*") if "_prev_" not in p.name)   # set aside by reruns
        if not d:
            raise FileNotFoundError(f"no imagedir_* in {self.target_out}")
        return d[-1]

    def _by_freq(self, folder: str, chan: int) -> list[Path]:
        f = self.mhz(chan)
        return sorted(p for p in (self.image_dir / folder).glob("*.fits")
                      if (m := re.search(r"freq_([\d.]+)", p.name)) and abs(float(m.group(1)) - f) < 0.64)

    def images(self, chan: int) -> list[Path]:
        return self._by_freq("images", chan)

    def pbcor_images(self, chan: int) -> list[Path]:
        return self._by_freq("pbcor_images", chan)

    def hpc_images(self, chan: int) -> list[Path]:
        """Helioprojective maps: final_hpcs/ since P-AIRCARS ddd88cb, pbcor_hpcs/ before."""
        return self._by_freq("final_hpcs", chan) or self._by_freq("pbcor_hpcs", chan)

    def selfcal_step_images(self, chan: int) -> list[tuple[str, Path]]:
        """(step name, image) through the self-calibration, in pipeline order:
        intensity rounds, then polarisation rounds (Stokes I plane)."""
        out = []
        for kind, pat in (("intensity", "intselfcal_*_selfcal_{k}_I_image.fits"),
                          ("polarisation", "polselfcal_*_selfcal_{k}_IQUV_image.fits")):
            d = next(iter(self.work_glob(f"selfcal_{self.sun_obsid}_ch_{chan}_t_*_selfcal_"
                                         f"{'int' if kind == 'intensity' else 'pol'}")), None)
            if d is None:
                continue
            k = 0
            while True:
                hit = sorted(d.glob(pat.format(k=k)))
                if not hit:
                    break
                out.append((f"{kind} round {k}", hit[0]))
                k += 1
        return out

    # --------------------------------------------------------------- summary
    def describe(self) -> dict:
        return {"tag": self.tag, "sun": self.sun_obsid, "calibrator": self.cal_obsid,
                "calibrator_name": self.cal_name,
                "calibrator_entry": (self.calibrator or {}).get("key"),
                "channels": self.channels, "timerange": self.option("--timerange"),
                "pol": self.option("--pol", "I"), "out": str(self.out_date_dir)}


def requested_times(run: Run):
    """(start, end) of --timerange as astropy Times, or None."""
    from astropy.time import Time
    v = run.option("--timerange")
    if not v:
        return None
    a, b = v.split("~")
    return Time(_casa_time(a)), Time(_casa_time(b))


def _casa_time(s: str) -> str:
    """'2015/12/04/03:52:26' -> '2015-12-04T03:52:26'."""
    d = s.strip().split("/")
    return f"{d[0]}-{d[1]}-{d[2]}T{d[3]}"


def ms_times(ms: Path) -> np.ndarray:
    """Unique TIME values of an MS (seconds, MJD scale)."""
    from casacore.tables import table
    with table(str(ms), ack=False) as t:
        return np.unique(t.getcol("TIME"))
