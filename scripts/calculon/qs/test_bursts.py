"""Tests of qs/bursts.py on synthetic helioprojective maps (laptop, no Slurm).

    cd scripts/calculon && python -m qs.test_bursts

1. A burst in two channels 30 MHz apart is found in both, is "solar", and both share one event.
2. A burst in one channel only is "unclassified", never "instrumental".
3. A quiet channel gives no burst.
4. IDs: <obsid>_<YYYYMMDDThhmmss.s>_<MHz>; a rerun at a finer step keeps the old ID
   when one new burst overlaps the old one, and gives pieces split_from when it is split.
"""
from __future__ import annotations

import datetime as dt
import tempfile
from pathlib import Path

import numpy as np


def write_map(path: Path, mhz: float, t: dt.datetime, peak_jy: float, rng, burst_jy: float = 0.0, burst_v: float = 0.9) -> None:
    from astropy.io import fits
    n, cell = 100, 60.0
    d = rng.normal(0, 0.05, (4, n, n))
    yy, xx = np.mgrid[:n, :n]
    disk = np.hypot(xx - 50, yy - 50) * cell <= 960
    d[0][disk] += 1.0
    src = np.exp(-(((xx - 60) ** 2 + (yy - 45) ** 2) / 4.0))
    d[0] += (peak_jy + burst_jy) * src
    d[3] += (0.9 * peak_jy + burst_v * burst_jy) * src
    h = fits.Header()
    h.update(CRPIX1=51, CRPIX2=51, CDELT1=cell, CDELT2=cell, CRVAL1=0.0, CRVAL2=0.0, RSUN_OBS=960.0,
             BMAJ=180 / 3600, BMIN=150 / 3600, BPA=0.0, **{"DATE-OBS": t.isoformat()})
    fits.writeto(path, d[None].astype(np.float32), h, overwrite=True)


def make_day(base: Path, step: float, bursts: dict[float, list[tuple[float, float, float]]]) -> dict:
    """Maps for 3 channels over 30 s; bursts {mhz: [(t0 s, t1 s, Jy)]}. Returns {pair: [files]}."""
    rng = np.random.default_rng(1)
    t0 = dt.datetime(2024, 11, 26, 4, 0, 4)
    files = {}
    for pair, mhz in (("101", 129.28), ("127", 162.56), ("150", 192.0)):
        out = base / pair
        out.mkdir(parents=True, exist_ok=True)
        files[pair] = []
        for i in range(int(30 / step)):
            s = i * step
            t = t0 + dt.timedelta(seconds=s)
            hit = [b for b in bursts.get(mhz, []) if b[0] <= s <= b[1]]
            jy = sum(b[2] for b in hit)
            v = hit[0][3] if hit and len(hit[0]) > 3 else 0.9
            if hit and v != 0.9:        # unpolarised jump: V of the storm is lost too
                v = -0.9 * 5.0 / jy
            f = out / f"img_time_{t:%Y%m%d%H%M%S}.{int(t.microsecond / 1e5)}_freq_{mhz}_HPC.fits"
            write_map(f, mhz, t, 5.0, rng, jy, v)
            files[pair].append(f)
    return files


def main() -> int:
    import qs.steps as steps
    from qs import bursts as B
    tmp = Path(tempfile.mkdtemp(prefix="bursts-test-"))
    root, ob = tmp / "root", "1416628816"
    (root / ob).mkdir(parents=True)
    (root / ob / "derive.json").write_text('{"datedir": "20241126", "pairs": {"101": {}, "127": {}, "150": {}}}')

    def run(step, bursts, sub):
        files = make_day(tmp / sub, step, bursts)
        steps._hpc_maps = lambda o, p, d: files[p]
        return [r for r in B.day(root, ob) if r["status"] == "ok"], B.day.__globals__

    # 1-3: a burst at 129.28 and 162.56 MHz (10-12 s), one at 192.0 MHz only (20-21 s)
    rows, _ = run(0.5, {129.28: [(15, 17, 60)], 162.56: [(15.5, 17, 60)], 192.0: [(24, 25, 60)]}, "a")
    by = {r["freq_mhz"]: [x for x in rows if x["freq_mhz"] == r["freq_mhz"]] for r in rows}
    assert set(by) == {"129.28", "162.56", "192.00"}, rows
    a, b, c = by["129.28"][0], by["162.56"][0], by["192.00"][0]
    assert a["origin"] == b["origin"] == "solar" and a["event_id"] == b["event_id"], (a, b)
    assert c["origin"] == "unclassified" and c["origin"] != "instrumental", c
    assert a["burst_id"].startswith(f"{ob}_20241126T0400") and a["burst_id"].endswith("_129.28"), a["burst_id"]
    assert float(a["tb_peak_mk"]) > 0 and abs(float(a["vi"]) - 0.9) < 0.1, a
    old_a = a["burst_id"]

    # 4a: rerun at 0.25 s, same bursts: IDs stay
    rows2, _ = run(0.25, {129.28: [(15, 17, 60)], 162.56: [(15.5, 17, 60)], 192.0: [(24, 25, 60)]}, "b")
    assert old_a in {r["burst_id"] for r in rows2}, [r["burst_id"] for r in rows2]
    assert all(r["dt_s"] in ("0.25", 0.25) for r in rows2), rows2

    # 4b: rerun where the 129.28 MHz burst comes out as two pieces: split_from = old ID, event = old ID
    rows3, _ = run(0.25, {129.28: [(15, 15.75, 60), (16.5, 17, 60)], 162.56: [(15.5, 17, 60)],
                          192.0: [(24, 25, 60)]}, "c")
    pieces = [r for r in rows3 if r["freq_mhz"] == "129.28"]
    assert len(pieces) == 2 and all(r["split_from"] == old_a and r["event_id"] == old_a for r in pieces), pieces
    import csv
    allrows = list(csv.DictReader(open(root / ob / "bursts" / "bursts.csv")))
    assert any(r["burst_id"] == old_a and r["status"] == "split" for r in allrows), allrows
    assert (root / "bursts.csv").exists()

    # 5a. a real (polarised) burst at the scan start, normal noise: passes the first-frame test,
    #     stays solar, noted "scan start"
    rows5, _ = run(0.5, {129.28: [(0, 0.5, 60)], 162.56: [(0, 0.5, 60)], 192.0: [(0, 0.5, 60)]}, "d")
    #     (192 MHz on a 2024 day: V/I not trusted, normal noise -> first frame not decidable)
    first = {r["freq_mhz"]: r for r in rows5 if r["t_start"].endswith("04:00:04.00")}
    assert len(first) == 3 and all(first[m]["origin"] == "solar" and "scan start" in first[m]["note"]
                                   for m in ("129.28", "162.56")), rows5
    assert first["192.00"]["origin_test"] == "first frame (F12) not decidable" \
        and "polarisation not trusted (>= 180 MHz" in first["192.00"]["note"], first["192.00"]
    # 5b. every channel jumps together at the scan start and V/I collapses (26 Nov 2024): instrumental, kept
    rows6, _ = run(0.5, {129.28: [(0, 0.5, 10, 0)], 162.56: [(0, 0.5, 10, 0)], 192.0: [(0, 0.5, 10, 0)]}, "e")
    #     at 192 MHz V/I is not used (2024 day): the collapse there does not count, noise normal
    first = {r["freq_mhz"]: r for r in rows6 if r["t_start"].endswith("04:00:04.00")}
    assert len(first) == 3 and all(first[m]["origin"] == "instrumental" and first[m]["origin_test"] == "first frame (F12)"
                                   for m in ("129.28", "162.56")), rows6
    assert first["192.00"]["origin"] == "unclassified", first["192.00"]
    print(f"ALL BURSTS TESTS PASSED ({tmp})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
