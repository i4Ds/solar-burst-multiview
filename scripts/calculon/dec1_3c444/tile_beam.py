"""Approximate MWA tile power response (4x4 dipole array factor with metafits delays,
1.1 m spacing, dipoles 0.3 m above a ground plane, short-dipole pattern), toward the Sun
relative to the calibrator, per frequency. An estimate, not the FEE beam model."""
import numpy as np
C = 299792458.0; D = 1.1; H = 0.3; DT = 435e-12

def unit(alt, az):
    za = np.radians(90 - alt); az = np.radians(az)
    return np.sin(za) * np.sin(az), np.sin(za) * np.cos(az), np.cos(za)   # east, north, up

def power(delays, alt, az, f):
    e, n, u = unit(alt, az); lam = C / f
    i = np.arange(16); x = (i % 4 - 1.5) * D; y = (1.5 - i // 4) * D
    ph = 2 * np.pi * f * (np.array(delays) * DT - (x * e + y * n) / C)
    af = np.abs(np.exp(1j * ph).sum()) ** 2
    gp = (2 * np.sin(2 * np.pi * H * u / lam)) ** 2
    px = 1 - e ** 2; py = 1 - n ** 2           # E-W (X) and N-S (Y) short dipoles
    return af * gp * 0.5 * (px + py)

obs = {
    "3C444 07:04": (list(map(int, "3,8,13,18,2,7,12,17,1,6,11,16,0,5,10,15".split(","))), (50.8, 84.2), (48.3, 266.6)),
    "Cen A 01:02": ([0, 0, 0, 0, 2, 2, 2, 2, 4, 4, 4, 4, 6, 6, 6, 6], (73.6, 180.9), (49.0, 93.0)),
}
print("  MHz " + "".join(f"  {k:>22s}" for k in obs) + "   (tile power toward the Sun / toward the calibrator)")
for f in [79.4, 88.3, 97.3, 107.5, 119.0, 131.8, 144.6, 160.0, 177.9, 195.8, 216.3, 239.4]:
    row = [power(dl, *sun, f * 1e6) / power(dl, *cal, f * 1e6) for dl, cal, sun in obs.values()]
    print(f"{f:6.1f} " + "".join(f"  {r:22.3g}" for r in row))
