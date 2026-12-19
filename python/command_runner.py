"""Async subprocess support for Discord commands."""
import asyncio
import logging
import os
import signal
import subprocess

log = logging.getLogger(__name__)


def _label(args):
    # Script names are fixed; later arguments can contain user input.
    if len(args) > 1 and str(args[1]).endswith((".R", ".py")):
        return os.path.basename(args[1])
    return os.path.basename(args[0])


class CommandRunner:
    def __init__(self, limit=1):
        self._slots = asyncio.Semaphore(limit)

    async def run(self, args, *, timeout):
        try:
            async with asyncio.timeout(timeout), self._slots:
                return await self._execute(args)
        except TimeoutError:
            log.warning("%s timed out after %ss", _label(args), timeout)
            raise

    async def _execute(self, args):
        proc = await asyncio.create_subprocess_exec(
            *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            start_new_session=True,
        )
        try:
            stdout, stderr = await proc.communicate()
        except asyncio.CancelledError:
            # A descendant may still hold an output pipe or write the shared PNG.
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            await proc.communicate()
            raise
        if proc.returncode:
            log.warning("%s exited with status %s", _label(args), proc.returncode)
        return subprocess.CompletedProcess(
            args, proc.returncode, stdout.decode(errors="replace"), stderr.decode(errors="replace")
        )
