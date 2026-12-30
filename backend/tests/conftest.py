"""Test configuration: isolated temp database + mock LLM for every test run."""

import os
import tempfile

# Must be set before app.db / app.main import the engine.
_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp.close()
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_tmp.name}")
os.environ.setdefault("LLM_PROVIDER", "mock")
os.environ.setdefault("JWT_SECRET", "test-secret-at-least-32-bytes-long-xx")
