import os, shutil, subprocess
import pytest


def _ok(cmd, marker):
    if not cmd:
        return None
    try:
        r = subprocess.run([cmd, "--version"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    return cmd if r.returncode == 0 and marker in (r.stdout + r.stderr) else None


@pytest.fixture(scope="session")
def tools():
    solc = _ok(os.environ.get("PLAYOPS_SOLC") or shutil.which("solc"), "Version")
    anvil = _ok(os.environ.get("PLAYOPS_ANVIL") or shutil.which("anvil"), "anvil")
    if not (solc and anvil):
        pytest.skip("needs solc and anvil (set PLAYOPS_SOLC / PLAYOPS_ANVIL)")
    return solc, anvil
