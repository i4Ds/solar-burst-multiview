"""One-change P-AIRCARS runs of 7 Oct 2025 (Phase III test, 30 Dec 2026).

mode control: the quiet-Sun pipeline's pc_run as it is now, but without interference
              flagging (the original run of 26 Dec 2026 had none), own TAG and calibrator copy.
mode byname:  the same, with PAIRCARS_MATCH_ANT_NAMES=1 (calibrator tables renumbered by
              tile name before they are applied).
Usage: python p3fix.py <mode> <pair>   (in the qs-stage environment, PYTHONPATH=~/mwa/qs/bin)
"""
import copy
import os
import sys
from pathlib import Path

mode, pair = sys.argv[1], sys.argv[2]
from qs import steps, common  # noqa: E402

ROOT = Path(f"/scratch/{os.environ['USER']}/qs-cmp/p3fix/root")
OBS = "1443844816"
_rec = common.recipe()


def recipe():
    r = copy.deepcopy(_rec)
    r["paircars"]["rfi_flag"] = {"enabled": False}
    r["tag_prefix"] = f"p3{mode[0]}"
    return r


steps.recipe = recipe
common.recipe = recipe
steps.tag_prefix = lambda: f"p3{mode[0]}"
if mode == "byname":
    os.environ["PAIRCARS_MATCH_ANT_NAMES"] = "1"
else:
    os.environ.pop("PAIRCARS_MATCH_ANT_NAMES", None)
print("mode", mode, "pair", pair, "tag", steps.pc_tag(OBS, pair, "self"), "match", os.environ.get("PAIRCARS_MATCH_ANT_NAMES"))
sys.exit(steps.pc_run(ROOT, OBS, pair, "self"))
