"""Run repository tests with the synthetic content and loopback bypass enabled."""

from __future__ import annotations

import builtins
import sys
import unittest
from pathlib import Path


builtins._TRANSLATORAI_SYNTHETIC_TEST_MODE = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

if __name__ == "__main__":
    unittest.main(module=None)
