"""Columns of the quiet-Sun pipeline.

Each column module declares STAGES, an ordered list of Stage objects. The
controller treats every column the same way, so a new column (another imaging
package) is one new module added to COLUMNS below, with no change to the
controller.

A Stage has
  name      unique stage name (also the state-file name, plus @<key>)
  column    column name (used on the pages)
  scope     "pair" (one job per coarse-channel pair) or "chan" (per coarse
            channel) or "day" (one job per observation)
  needs     function(ctx, key) -> list of (entity, state key) that must be final,
            or a string reason to skip (written as <stage>.skip)
  resources key in controller.yaml resources
  command   function(ctx, key) -> argv run inside qs-stage.sbatch
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import importlib

from . import paircars  # noqa: E402  (registered below)


@dataclass
class Stage:
    name: str
    column: str
    scope: str
    needs: Callable
    resources: str
    command: Callable


COLUMNS = [paircars]   # P-AIRCARS only (André, 10 December 2026); CASA and Rapthor are in git history


def columns() -> list:
    """controller.yaml columns: (module names in qs/columns), default COLUMNS."""
    from qs.common import CONTROLLER_PATH, load_yaml
    names = load_yaml(CONTROLLER_PATH).get("columns")
    return [importlib.import_module(f"qs.columns.{n}") for n in names] if names else COLUMNS


def all_stages() -> list[Stage]:
    out: list[Stage] = []
    for mod in columns():
        out.extend(mod.stages(Stage))
    return out
