"""Checks of the test framework itself (solarburst.qa), no data needed."""
import numpy as np

from solarburst.qa import tests  # noqa: F401  (registers the tests)
from solarburst.qa.core import FAIL, PASS, REGISTRY, WARN, Result
from solarburst.qa.measure import disk_flux_jy, local_outliers
from solarburst.qa.run import load_calibrators, load_limits

NAMES = ("CenA", "NGC5128", "98.56", "97.28", "1133236216", "1133236576", "2015")


def test_every_test_documented():
    for t in REGISTRY.values():
        for part in ("What:", "Why:", "Passes when:", "Walkthrough:"):
            assert part in t.doc, f"{t.id} docstring lacks {part}"
        assert t.step.startswith("B"), t.id


def test_no_source_day_or_frequency_in_test_code():
    """Names of sources, observations and frequencies belong in the docstrings
    (as the example that set a limit) or in configs/qa, never in the code."""
    import ast, inspect
    for t in REGISTRY.values():
        tree = ast.parse(inspect.getsource(t.func).lstrip())
        fn = tree.body[0]
        body = fn.body[1:] if isinstance(fn.body[0], ast.Expr) else fn.body   # drop the docstring
        code = "\n".join(ast.unparse(n) for n in body)
        for name in NAMES:
            assert name not in code, f"{t.id} names {name} in its code"


def test_result_limits():
    assert Result.compare_max(0.04, 0.05, 0.1).status == PASS
    assert Result.compare_max(0.07, 0.05, 0.1).status == WARN
    assert Result.compare_max(0.2, 0.05, 0.1).status == FAIL
    assert Result.compare_range(1.27, (0.95, 1.08), (0.9, 1.13)).status == FAIL
    assert Result.compare_range(0.99, (0.95, 1.08), (0.9, 1.13)).status == PASS


def test_configs_load_as_numbers():
    lim = load_limits()
    assert all(isinstance(x, float) for x in lim["quiet_sun"]["tb_peak_K"]["warn"])
    cals = load_calibrators()
    assert "NGC5128" in cals["CenA"]["aliases"]


def test_disk_flux_order_of_magnitude():
    # 1 MK disk of 1.1 x 16 arcmin at 98.56 MHz: about 25 kJy
    s = disk_flux_jy(1e6, 1.1 * 16.2 / 60, 98.56e6)
    assert 20e3 < s < 30e3


def test_local_outliers_finds_spike():
    y = np.ones(32)
    y[20] = 3.0
    y += np.random.default_rng(0).normal(0, 0.01, 32)
    z = local_outliers(y, 5)
    assert int(np.argmax(z)) == 20 and z[20] > 12
