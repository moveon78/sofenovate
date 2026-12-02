import os
import subprocess
import sys
from pathlib import Path


def test_agent_modules_load_without_provider_credentials():
    """Configuration errors should occur on a model call, not during app import."""
    environment = os.environ.copy()
    for name in list(environment):
        if name.startswith("XFYUN_"):
            environment[name] = ""

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import agents.base as base; "
            "assert base.ai_client is not None; "
            "print(base.ai_client.model_id)",
        ],
        cwd=Path(__file__).resolve().parents[1],
        env=environment,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
