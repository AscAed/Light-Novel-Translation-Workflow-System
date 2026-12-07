import runpy
import sys
from pathlib import Path
from unittest.mock import patch

project_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project_root))

# The loopback E2E adapter represents a synthetic overseas embedding provider.
with patch(
    "api_pool.model_origin_class_for_provider",
    return_value="overseas",
):
    runpy.run_path(
        str(project_root / "scripts" / "align_chapters.py"),
        run_name="__main__",
    )
