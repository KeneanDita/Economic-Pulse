"""The project's chronological split (chosen in notebooks/eda/02_target_analysis.ipynb).

The test period is held out: nothing in model selection may look at it before the final
comparison in Milestone 4.
"""

from __future__ import annotations

import pandas as pd

TRAIN_END = pd.Timestamp("2016-12-01")
VALIDATION_START = pd.Timestamp("2017-01-01")
VALIDATION_END = pd.Timestamp("2021-12-01")
TEST_START = pd.Timestamp("2022-01-01")


def train(y: pd.Series) -> pd.Series:
    return y.loc[:TRAIN_END]


def validation(y: pd.Series) -> pd.Series:
    return y.loc[VALIDATION_START:VALIDATION_END]
