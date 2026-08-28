"""Load gimbal walk tracker configuration."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class WeeklyTarget:
  min: int
  max: int


@dataclass(frozen=True)
class GimbalWalkConfig:
  weekly_target: WeeklyTarget
  areas: list[str]
  leaders: list[str]
  data_dir: Path
  database_name: str

  @property
  def database_path(self) -> Path:
    return self.data_dir / self.database_name


def load_config(config_path: Path | None = None) -> GimbalWalkConfig:
  if config_path is None:
    config_path = Path(__file__).resolve().parent / "config.yaml"

  with config_path.open(encoding="utf-8") as handle:
    raw = yaml.safe_load(handle)

  project_root = config_path.resolve().parent.parent
  data_dir = project_root / raw["storage"]["data_dir"]

  target = raw["weekly_target"]
  return GimbalWalkConfig(
    weekly_target=WeeklyTarget(min=int(target["min"]), max=int(target["max"])),
    areas=list(raw.get("areas", [])),
    leaders=list(raw.get("leaders", [])),
    data_dir=data_dir,
    database_name=raw["storage"]["database"],
  )
