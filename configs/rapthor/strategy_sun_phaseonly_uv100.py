# Rapthor strategy for a quiet-Sun field, run A3: as strategy_sun_phaseonly.py, but the
# solve uses only baselines longer than 100 lambda. Test of whether the southern bulge
# comes from the short baselines, where the clean model lacks the extended emission
# (model holds 74-82 % of the flux within 2 R_sun at 108 MHz, 36-38 % at 160 MHz).
# Rapthor runs this file with runpy; it must define strategy_steps.
#
# Changes from the LOFAR default (rapthor/lib/strategy.py), and why:
# - max_directions = 1: the Sun (~1e4 Jy, 0.5 deg) dominates the field.
# - solve_min_uv_lambda = 20 (default 750): MWA Phase I at 108 MHz reaches only
#   ~1000 lambda, and the Sun's flux is on the short baselines.
# - do_slowgain_solve = False: phase only, so the Sun's flux is not absorbed into
#   amplitude gains.
# - do_normalize = False: the normalization step queries external surveys.

strategy_steps = []
for i in range(3):
    strategy_steps.append({
        "do_calibrate": True,
        "do_slowgain_solve": False,
        "do_fulljones_solve": False,
        "do_normalize": False,
        "peel_outliers": i == 0,
        "peel_bright_sources": False,
        "target_flux": 1.0,
        "max_directions": 1,
        "max_distance": 10.0,
        "regroup_model": True,
        "max_normalization_delta": 0.3,
        "scale_normalization_delta": True,
        "solve_min_uv_lambda": 100,
        "fast_timestep_sec": 10.0,
        "medium_timestep_sec": 60.0,
        "slow_timestep_sec": 280.0,
        "fulljones_timestep_sec": 280.0,
        "do_image": True,
        "auto_mask": 5.0 if i == 0 else 4.0,
        "auto_mask_nmiter": 2,
        "threshisl": 4.0 if i == 0 else 3.0,
        "threshpix": 5.0,
        "max_nmiter": 10,
        "channel_width_hz": 8e6,
        "do_check": False,
    })

# Final cycle: same as the last self-cal cycle.
strategy_steps.append(dict(strategy_steps[-1]))
