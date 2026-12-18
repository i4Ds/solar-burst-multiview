"""All tests, one module per stage of the pipeline, in the order of the
P-AIRCARS walkthrough (docs/paircars-walkthrough-dec4.md):

    data        B2   the input data and their flags
    calibrator  B3   the calibrator: flags, bandpass, cross-hand phase, image
    selfcal     B5-B7 self-calibration on the Sun
    image       B8   the final images

Importing this package registers every test (solarburst.qa.core.REGISTRY).
"""
from solarburst.qa.tests import calibrator, data, image, selfcal  # noqa: F401
