"""Candidate calibrators for the 42 noon quiet-Sun days of 2013 (docs/qs-2013-calibrators.md).

For each 2013 row of configs/quiet/quiet_noon_2013_2015.csv: the nearest archived calibrator
scan with the same channel_numbers_csv (any time distance), and the nearest one whose
channels overlap only partly. Candidates as in configs/quiet/README.md: MWA TAP scans with
calibration='True' (any project, up to Sep 2016 = end of Phase I) plus the `calibrator`
rows of André's xlsx (G0002) plus G0002 scans named after a calibrator source, each with archived data, not deleted, mode HW_LFILES.

    python scripts/qs2013/calibrator_catalogue.py CACHE_DIR OUT.csv
CACHE_DIR holds the TAP answers (tap_calflag.csv, tap_g0002.csv); missing ones are fetched.
"""
import sys
from pathlib import Path

import pandas as pd

TAP = "https://vo.mwatelescope.org/mwa_asvo/tap"
COLS = ("obs_id,starttime_utc,duration,obsname,projectid,calibration,calibrators,"
        "channel_numbers_csv,total_archived_data_bytes,deleted_flag,mode,ra_pointing,"
        "dec_pointing,good_tiles,dataqualityname")
QUERIES = {
    "calflag": f"SELECT {COLS} FROM mwa.observation WHERE calibration='True' AND starttime_utc<'2016-09-01'",
    "g0002": f"SELECT {COLS} FROM mwa.observation WHERE projectid='G0002' AND starttime_utc<'2016-09-01'",
}
ROOT = Path(__file__).resolve().parents[2]
# data/ is not in git: in a worktree (.claude/worktrees/<name>) use the main checkout's copy
XLSX = next(p for p in (ROOT / "data", ROOT.parents[2] / "data") if (p / "G0002_2013_2015_good_only.xlsx").exists()) \
    / "G0002_2013_2015_good_only.xlsx"


def tap(cache, key):
    f = cache / f"tap_{key}.csv"
    if not f.exists():
        import pyvo
        t = pyvo.dal.TAPService(TAP).search(QUERIES[key], maxrec=500000).to_table().to_pandas()
        t.to_csv(f, index=False)
    return pd.read_csv(f)


def candidates(cache):
    a = tap(cache, "calflag")
    a["from_xlsx"] = False
    # header=None: the 2014 and 2015 sheets have no header row (first row is data)
    ids = set()
    for v in pd.read_excel(XLSX, sheet_name=None, header=None).values():
        cal = v.iloc[:, -1].astype(str).eq("calibrator")
        ids |= set(pd.to_numeric(v.iloc[:, 0][cal], errors="coerce").dropna().astype(int))
    g = tap(cache, "g0002")
    # (c) G0002 scans named after a calibrator but in neither (a) nor (b), e.g. 3C444_picket
    # 1082757616 (28 Apr 2014). 3C392 (W44, extended) left out as in the README.
    src = g.obsname.astype(str).str.split("_").str[0]
    ids |= set(g.obs_id[src.isin(["PicA", "CenA", "HydA", "3C444", "HerA", "PKS2356-61", "VirA"])])
    b = g[g.obs_id.isin(ids)].copy()
    b["from_xlsx"] = True
    c = pd.concat([a, b]).sort_values("from_xlsx").drop_duplicates("obs_id", keep="first")
    c["from_xlsx"] = c.obs_id.isin(ids)
    c = c[(c["mode"] == "HW_LFILES") & (c.total_archived_data_bytes > 0) & ~c.deleted_flag.astype(bool)]
    c = c.reset_index(drop=True)
    c["t"] = pd.to_datetime(c.starttime_utc)
    c["chset"] = c.channel_numbers_csv.astype(str).map(lambda s: frozenset(int(x) for x in s.split(",") if x))
    return c


def main(cache, out):
    cache = Path(cache)
    cat = pd.read_csv(ROOT / "configs/quiet/quiet_noon_2013_2015.csv")
    # all 42 rows of 2013: 31 have no calibrator, 11 have one 152-176 days away (cal_dt_h > max_dt_h)
    days = cat[cat.sheet.astype(str).eq("2013")].copy()
    c = candidates(cache)
    rows, perch = [], []
    for _, d in days.iterrows():
        t = pd.Timestamp(d.starttime_utc)
        ch = frozenset(int(x) for x in d.channel_numbers_csv.split(","))
        dt = (c.t - t).dt.total_seconds() / 86400
        nov = c.chset.map(lambda s: len(s & ch))
        r = dict(obs_id=d.obs_id, date=t.date(), obsname=d.obsname, n_ch=len(ch))
        for tag, m in (("same", c.chset.map(lambda s: s == ch)), ("part", (nov > 0) & c.chset.map(lambda s: s != ch))):
            if not m.any():
                continue
            i = dt[m].abs().idxmin()
            k = c.loc[i]
            r.update({f"{tag}_obs_id": k.obs_id, f"{tag}_name": k.obsname, f"{tag}_project": k.projectid,
                      f"{tag}_dt_days": round(dt[i], 2), f"{tag}_GB": round(k.total_archived_data_bytes / 1e9, 1),
                      f"{tag}_n_overlap": nov[i], f"{tag}_tap_flag": bool(k.calibration),
                      f"{tag}_overlap_ch": ",".join(map(str, sorted(k.chset & ch)))})
        # channels that some calibrator within +-1 / +-7 days covers (any number of scans)
        for win in (1, 7):
            near = c.chset[(dt.abs() <= win) & (nov > 0)]
            cov = frozenset().union(*near) & ch if len(near) else frozenset()
            r[f"cover_{win}d_n"] = len(cov)
            r[f"cover_{win}d_ch"] = ",".join(map(str, sorted(cov)))
        rows.append(r)
        # per channel: the nearest scan that has it
        for x in sorted(ch):
            m = c.chset.map(lambda s: x in s)
            i = dt[m].abs().idxmin() if m.any() else None
            perch.append(dict(obs_id=d.obs_id, date=t.date(), ch=x,
                              cal_obs_id=None if i is None else c.obs_id[i],
                              cal_name=None if i is None else c.obsname[i],
                              cal_project=None if i is None else c.projectid[i],
                              dt_days=None if i is None else round(dt[i], 3)))
    pd.DataFrame(perch).to_csv(str(out).replace(".csv", "_perchannel.csv"), index=False)
    df = pd.DataFrame(rows)
    df.to_csv(out, index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(df.drop(columns=[x for x in df if x.endswith("overlap_ch")]).to_string())


if __name__ == "__main__":
    main(*sys.argv[1:3])
