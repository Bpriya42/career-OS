"""The e2e fake service keeps the career-ops Node tools off, so tests never touch the network (plan 5.0.9)."""

import importlib.util
import os
import sys

import pytest
from conftest import REPO

from career_os.bridge import env as benv


def test_fake_service_turns_the_node_bridge_off(monkeypatch):
    saved_env, saved_path = dict(os.environ), list(sys.path)
    # another test package may own the name `scripts`; take it out of the way while the real one loads
    saved_mods = {
        k: sys.modules.pop(k) for k in list(sys.modules) if k == "scripts" or k.startswith("scripts.")
    }
    monkeypatch.setattr(benv, "node_path", benv.node_path)  # restored at teardown
    monkeypatch.delenv("CAREER_OS_FAKE_ALLOW_NODE", raising=False)
    sys.path.insert(0, str(REPO))
    try:
        spec = importlib.util.spec_from_file_location(
            "run_fake_service", REPO / "scripts" / "run_fake_service.py"
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.build(0)
        with pytest.raises(benv.BridgeUnavailable, match="off in the test service"):
            benv.node_path()
    finally:
        os.environ.clear()
        os.environ.update(saved_env)
        sys.path[:] = saved_path
        for k in [k for k in sys.modules if k == "scripts" or k.startswith("scripts.")]:
            del sys.modules[k]
        sys.modules.update(saved_mods)
