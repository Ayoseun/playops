import os, shutil, subprocess
import pytest


def _working_solc():
    exe = os.environ.get("PLAYOPS_SOLC") or shutil.which("solc")
    if not exe:
        return None
    try:
        r = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    return exe if r.returncode == 0 and "Version" in r.stdout else None


@pytest.fixture(scope="session")
def solc():
    exe = _working_solc()
    if not exe:
        pytest.skip("no working solc (set PLAYOPS_SOLC or run `solc-select install 0.8.20 && solc-select use 0.8.20`)")
    return exe
