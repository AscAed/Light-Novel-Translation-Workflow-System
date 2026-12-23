"""Run repository tests with the synthetic content and loopback bypass enabled."""

from __future__ import annotations

import builtins
import os
import sys
import unittest
from pathlib import Path


os.environ.setdefault("TRANSLATORAI_TEST_ALLOW_SYNTHETIC_CONTENT", "1")
os.environ.setdefault("TRANSLATORAI_TEST_ALLOW_SYNTHETIC_LOOPBACK", "1")
builtins._TRANSLATORAI_SYNTHETIC_TEST_MODE = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

if __name__ == "__main__":
    unittest.main(module=None)
