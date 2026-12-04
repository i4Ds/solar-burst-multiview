# Rapthor strategy for a quiet-Sun field, run raw_B: direction-dependent phase-only
# calibration. As strategy_sun_phaseonly_mask3.py (run A5 / raw_A5) except
# max_directions = 8 and target_flux = 5 Jy: rapthor groups the sky model into up to
# 8 calibration patches (it raises target_flux until there are at most 8), each with
# its own phase solutions, and images with facets. Phase only, so the Sun's flux is
# not absorbed into amplitude gains; this is the only change from raw_A5.
#
# Rapthor runs this file with runpy; it must define strategy_steps.
#
# Changes from the LOFAR default (rapthor/lib/strategy.py), and why:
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
        "target_flux": 5.0,
        "max_directions": 8,
        "max_distance": 10.0,
        "regroup_model": True,
        "max_normalization_delta": 0.3,
        "scale_normalization_delta": True,
        "solve_min_uv_lambda": 20,
        "fast_timestep_sec": 10.0,
        "medium_timestep_sec": 60.0,
        "slow_timestep_sec": 280.0,
        "fulljones_timestep_sec": 280.0,
        "do_image": True,
        "auto_mask": 3.0,
        "auto_mask_nmiter": 2,
        "threshisl": 4.0 if i == 0 else 3.0,
        "threshpix": 5.0,
        "max_nmiter": 10,
        "channel_width_hz": 8e6,
        "do_check": False,
    })

# Final cycle: same as the last self-cal cycle.
strategy_steps.append(dict(strategy_steps[-1]))
