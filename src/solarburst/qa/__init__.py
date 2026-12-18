"""Tests of a P-AIRCARS calibration: find problems in the data and its
calibration, and bugs in the software.

    python -m solarburst.qa run TAG [TAG ...]   test P-AIRCARS runs (on calculon)
    python -m solarburst.qa catalogue           write docs/qa-tests.md
    python -m solarburst.qa list                print the tests

Layout
    core.py         how a test is declared (@check), Result, the runner
    run.py          what is known about one run, all found from its folders
    measure.py      shared measurements (Sun position, flux, T_B, dynamic range)
    tests/          the tests, one module per pipeline stage (B2, B3, B5-B7, B8)
    configs/qa/limits.yaml       every number a test compares with
    configs/qa/calibrators.yaml  calibrator positions and sizes

Nothing in the tests names a source, a day or a frequency: those come from
the run (metafits, MS, command line) and the two configuration files.
"""
