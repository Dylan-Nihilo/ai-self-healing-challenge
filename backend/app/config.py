"""Runtime configuration.

Every setting comes from an environment variable so the same image runs
locally, in Compose and in CI. Tests build a Settings object directly.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    data_dir: Path = Path('./data')
    token: str = 'local-preview'
    worker_concurrency: int = 2
    step_delay_ms: int = 0
    seed_demo: bool = True
    # Where tickets/ and docs/TASK.md live. Assessment material for the in-app briefing, not product data.
    briefing_dir: Path = REPO_ROOT

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> 'Settings':
        env = os.environ if env is None else env
        return cls(
            data_dir=Path(env.get('DATA_DIR', './data')),
            token=env.get('WORKBENCH_TOKEN', 'local-preview'),
            worker_concurrency=int(env.get('WORKER_CONCURRENCY', '2')),
            step_delay_ms=int(env.get('ARCHIVE_STEP_DELAY_MS', '0')),
            seed_demo=env.get('SEED_DEMO', '1').lower() not in {'0', 'false', 'no'},
            briefing_dir=Path(env.get('BRIEFING_DIR', str(REPO_ROOT))),
        )
