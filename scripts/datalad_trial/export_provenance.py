"""Write configs/quiet/provenance/<obsid>.json from the DataLad trial dataset on calculon.

Run on calculon with the datalad-trial env (reads git metadata only, no data):
    python export_provenance.py /scratch/andre_csillaghy/datalad_trial/quiet2015 1133236216 > 1133236216.json
The gallery builder (scripts/quiet_sun_site.py, provenance_box) turns the JSON into the
"Data and provenance" box on the obsid page.
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path


def git(ds: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(ds), *args], check=True, capture_output=True, text=True).stdout


def where_names(entry: dict) -> set[str]:
    """Readable place names for one `git annex whereis --json` record."""
    out = set()
    for w in entry.get("whereis", []):
        d = w.get("description", "")
        if w.get("here") or "calc-" in d:
            out.add("calculon /scratch")
        elif d == "web":
            for u in w.get("urls", []):
                if u.startswith("file:///mnt/nas05/"):
                    folder = u.split("/")[-2] if "/MWA_data/" in u else "rohit"
                    out.add(f"calculon NAS ({folder})")
        elif "/Users/" in d or "Mac" in d:
            out.add("Mac")
        elif d:
            out.add(d)
    return out


def piece(ds: Path, path: str, what: str) -> dict:
    recs = [json.loads(line) for line in git(ds, "annex", "whereis", "--json", path).splitlines() if line]
    keys = {r["key"]: r for r in recs}
    size = 0
    for k in keys:
        s = [p for p in k.split("--")[0].split("-") if p.startswith("s")]
        size += int(s[0][1:]) if s else 0
    # a place counts only if it holds every file of the piece
    places = set.intersection(*(where_names(r) for r in keys.values())) if keys else set()
    order = ["Mac", "calculon /scratch"]
    where = sorted(places, key=lambda p: (order.index(p) if p in order else 9, p))
    gb = size / 1e9
    return {"what": what, "where": where or ["—"], "size": f"{gb:.1f} GB" if gb >= 0.1 else f"{size / 1e6:.1f} MB"}


def main() -> None:
    root, obsid = Path(sys.argv[1]), sys.argv[2]
    sub, nas = root / obsid, root / "nas" / "mwa_data2"
    ms76 = next((sub / "images/20151204/1133236216_target/calibrated_ms").glob("*_ch_76_*.ms")).relative_to(sub)
    pieces = [
        piece(nas, "1133236216_1124591_ms.tar", "Raw Sun visibilities, ASVO tar"),
        piece(nas, "1133236576_1124592_ms.tar", "Raw Cen A visibilities, ASVO tar"),
        piece(sub, "ms_folder", "Sun MS, channels 76–77 (P-AIRCARS input)"),
        piece(sub, "cal", "Cen A calibrator MS, channels 76–77"),
        piece(sub, "images", "P-AIRCARS outputs (images, tables, plots)"),
        piece(sub, str(ms76), "Calibrated Sun MS, channel 76"),
        piece(sub, "images/trial/ch76-image.fits", "Trial WSClean image, channel 76 (FITS)"),
    ]
    runs = git(root, "log", "--format=%h%x09%s", "--grep=DATALAD RUNCMD").splitlines()
    first, rerun = (runs[-1].split("\t")[0], runs[0].split("\t")[0]) if len(runs) >= 2 else (runs[0].split("\t")[0], "")
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    out = {
        "obsid": obsid,
        "dataset": f"quiet2015/{obsid}",
        "commit": git(sub, "rev-parse", "--short", "HEAD").strip(),
        "added": now,
        "pieces": pieces,
        "maps": {
            "code": "P-AIRCARS with the Cen A flags kept (fd52fd4ce + restore_flag=False)",
            "run": "1133236216_ch76-77_cenaflag, 10 s, Stokes IQUV",
        },
        "trial_run": {
            "container": "mwatelescope/mwa-demo:cuda12.5.1 (WSClean)",
            "commit": first,
            "rerun": f"datalad rerun ({rerun}): same image to 5 parts in 10 million of the peak" if rerun else "",
        },
    }
    json.dump(out, sys.stdout, indent=1, ensure_ascii=False)
    print()


if __name__ == "__main__":
    main()
