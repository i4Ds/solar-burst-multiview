#!/usr/bin/env python3
"""Clean a WSClean clean-component list before it is a rapthor starting model.

WSClean -save-source-list -apply-primary-beam writes <name>-sources.txt (apparent)
and <name>-sources-pb.txt (true sky), with the same components in the same order.
On the 16 deg quiet-Sun field (1133149192, ch 84) the raw lists hold 184 negative
components away from the Sun (down to -1.1 kJy apparent) and, near beam nulls,
true-sky components of +-1.6 MJy. Components within --keep-radius of --keep-ra/--keep-dec
(the Sun) are all kept, negatives included, because they are part of the multiscale
model of the disc. Elsewhere a component is kept only if its apparent flux is positive
and the beam (apparent / true) is at least --min-beam.

    python3 rapthor_filter_skymodel.py <dir>/init --keep-ra 248.8045 --keep-dec -22.0078 \
        [--keep-radius 0.6] [--min-beam 0.2]

writes <dir>/init-filt-sources.txt and <dir>/init-filt-sources-pb.txt.
Standard library only (runs inside the rapthor image).
"""

import argparse
import math


def read(path):
    with open(path) as f:
        lines = f.readlines()
    header = [l for l in lines if l.startswith(("Format", "#")) or not l.strip()]
    rows = [l for l in lines if l not in header]
    return header, rows


def flux(line):
    return float(line.split(",")[4])


def ra_deg(s):
    """WSClean RA 'hh:mm:ss.s', possibly negative ('-07:54:44' = 16:05:16)."""
    neg = s.startswith("-")
    h, m, x = (abs(float(v)) for v in s.lstrip("+-").split(":"))
    v = 15 * (h + m / 60 + x / 3600)
    return 360 - v if neg else v


def dec_deg(s):
    """WSClean Dec 'dd.mm.ss.s'."""
    neg = s.startswith("-")
    p = s.lstrip("+-").split(".")
    v = float(p[0]) + float(p[1]) / 60 + float(".".join(p[2:])) / 3600
    return -v if neg else v


def sep_deg(line, ra0, dec0):
    p = [x.strip() for x in line.split(",")]
    ra, dec = ra_deg(p[2]), dec_deg(p[3])
    dra = (ra - ra0 + 180) % 360 - 180
    return math.hypot(dra * math.cos(math.radians(dec0)), dec - dec0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prefix")
    ap.add_argument("--min-beam", type=float, default=0.2)
    ap.add_argument("--keep-ra", type=float, required=True)
    ap.add_argument("--keep-dec", type=float, required=True)
    ap.add_argument("--keep-radius", type=float, default=0.6)
    a = ap.parse_args()

    h_app, app = read(f"{a.prefix}-sources.txt")
    h_pb, pb = read(f"{a.prefix}-sources-pb.txt")
    assert len(app) == len(pb), "apparent and true-sky lists differ in length"

    keep = []
    for la, lp in zip(app, pb):
        assert la.split(",")[0] == lp.split(",")[0], "component order differs"
        fa, fp = flux(la), flux(lp)
        on_sun = sep_deg(la, a.keep_ra, a.keep_dec) <= a.keep_radius
        if on_sun or (fa > 0 and fp > 0 and fa / fp >= a.min_beam):
            keep.append((la, lp))

    out = a.prefix + "-filt"
    with open(f"{out}-sources.txt", "w") as f:
        f.writelines(h_app + [k[0] for k in keep])
    with open(f"{out}-sources-pb.txt", "w") as f:
        f.writelines(h_pb + [k[1] for k in keep])
    print(f"kept {len(keep)} of {len(app)} components; "
          f"apparent {sum(flux(k[0]) for k in keep):.0f} Jy, true {sum(flux(k[1]) for k in keep):.0f} Jy")


if __name__ == "__main__":
    main()
