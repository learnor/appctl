"""SSH remote command forwarding."""
import subprocess
import sys
from typing import List


def run_remote(host: str, args: List[str]) -> int:
    """
    Forward an appctl command to a remote Mac via SSH.
    Streams output to local stdout/stderr.
    Returns the remote exit code.
    """
    cmd = ["ssh", host, "appctl"] + args
    result = subprocess.run(cmd)
    return result.returncode
