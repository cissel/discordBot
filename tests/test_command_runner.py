import asyncio
from pathlib import Path
import sys
import unittest
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python"))
import commands
import discord


class RunnerTests(unittest.IsolatedAsyncioTestCase):
    async def test_child_yields_to_heartbeat_and_captures_text(self):
        self.assertTrue(hasattr(commands, "CommandRunner"))
        runner = commands.CommandRunner()
        task = asyncio.create_task(runner.run([
            sys.executable, "-c", "import time; time.sleep(.15); print('done')"
        ], timeout=2))
        await asyncio.sleep(.04)
        self.assertFalse(task.done())
        result = await task
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "done\n", ""))

    async def test_timed_out_child_is_reaped_and_logged(self):
        runner = commands.CommandRunner()
        children = []
        spawn = asyncio.create_subprocess_exec

        async def record(*args, **kwargs):
            child = await spawn(*args, **kwargs)
            children.append(child)
            return child

        with patch.object(asyncio, "create_subprocess_exec", record):
            with self.assertLogs("command_runner", "WARNING"), self.assertRaises(TimeoutError):
                await runner.run([sys.executable, "-c", "import time; time.sleep(.5)"], timeout=.1)
        self.assertLess(children[0].returncode, 0)

    async def test_single_slot_limits_concurrent_processes(self):
        runner = commands.CommandRunner()
        gate = asyncio.Event()
        started = asyncio.Event()
        calls = []

        async def spawn(*args, **kwargs):
            calls.append(args)
            started.set()
            await gate.wait()
            return Mock(returncode=0, communicate=AsyncMock(return_value=(b"", b"")))

        with patch.object(asyncio, "create_subprocess_exec", spawn):
            tasks = [asyncio.create_task(runner.run(["test"], timeout=1)) for _ in range(2)]
            await asyncio.wait_for(started.wait(), 1)
            count = len(calls)
            gate.set()
            await asyncio.gather(*tasks)
            self.assertEqual(count, 1)
            self.assertEqual(len(calls), 2)

    async def test_nonzero_exit_logged_without_arguments_or_stderr(self):
        runner = commands.CommandRunner()
        with self.assertLogs("command_runner", "WARNING") as logs:
            result = await runner.run([
                sys.executable, "-c", "import sys; sys.stderr.write('private'); sys.exit(2)"
            ], timeout=2)
        self.assertEqual((result.returncode, result.stderr), (2, "private"))
        self.assertNotIn("private", str(logs.output))


    async def test_failed_chart_logs_script_without_exposing_ticker(self):
        child = Mock(returncode=1, communicate=AsyncMock(return_value=(b"", b"private")))
        with patch.object(asyncio, "create_subprocess_exec", return_value=child), \
                self.assertLogs("command_runner", "WARNING") as logs:
            await commands.CommandRunner().run(["Rscript", "r/stockChart.R", "SECRET"], timeout=2)
        self.assertIn("stockChart.R", str(logs.output))
        self.assertNotIn("SECRET", str(logs.output))


class HandlerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.guild = discord.Object(id=1)
        self.tree = discord.app_commands.CommandTree(discord.Client(intents=discord.Intents.none()))
        commands.register_commands(self.tree, self.guild, "R", "python", "outputs")
        self.result = Mock(returncode=0, stdout="2026\n", stderr="")
        self.run_child = self.enterContext(patch.object(commands.CommandRunner, "run", return_value=self.result))
        # Never launch a real bot script, even if a direct call is reintroduced.
        self.sync = self.enterContext(patch("subprocess.run", return_value=self.result))
        self.enterContext(patch("discord.File"))
        self.enterContext(patch("os.path.exists", return_value=True))

    def callback(self, group, name):
        parent = self.tree.get_command(group, guild=self.guild)
        assert isinstance(parent, discord.app_commands.Group)
        command = parent.get_command(name)
        assert isinstance(command, discord.app_commands.Command)
        return command.callback

    async def test_shared_outputs_locked_from_fetch_through_upload(self):
        cases = [("markets", "chart", {"ticker": "spy"}),
                 ("markets", "trades", {"ticker": "spy", "timeframe": Mock(value="day")})]
        cases.extend(("nfl", pos + "stats", {"player": "A Player"}) for pos in ("wr", "te", "rb", "qb"))
        for group, name, kwargs in cases:
            with self.subTest(name=name):
                self.run_child.reset_mock()
                callback = self.callback(group, name)
                first, second = AsyncMock(), AsyncMock()
                uploading, release = asyncio.Event(), asyncio.Event()

                async def send(*args, **kwargs):
                    uploading.set()
                    await release.wait()

                first.followup.send.side_effect = send
                task = asyncio.create_task(callback(first, **kwargs))
                await asyncio.wait_for(uploading.wait(), 1)
                other = asyncio.create_task(callback(second, **kwargs))
                await asyncio.sleep(.03)
                during = self.run_child.await_count
                release.set()
                await asyncio.gather(task, other)
                second.response.defer.assert_awaited_once()
                self.assertEqual(during, 2)
                self.assertEqual(self.run_child.await_count, 4)
                self.sync.assert_not_called()
                assert self.run_child.await_args is not None
                args = self.run_child.await_args.args[0]
                if group == "nfl":
                    self.assertEqual(args[-2:], ["2026", "A Player"])
                else:
                    self.assertEqual(args[-2:], ["SPY", "day" if name == "trades" else "6mo"])

    async def test_timeout_stops_pipeline_and_releases_lock(self):
        for group, name, kwargs in [("markets", "chart", {"ticker": "ABC"}),
                                    ("nfl", "wrstats", {"player": "A Player"})]:
            with self.subTest(name=name):
                callback = self.callback(group, name)
                self.run_child.side_effect = [TimeoutError(), self.result, self.result]
                interaction = AsyncMock()
                await callback(interaction, **kwargs)
                interaction.followup.send.assert_awaited_once()
                self.assertIn("timed out", interaction.followup.send.await_args.args[0])
                self.assertNotIn("file", interaction.followup.send.await_args.kwargs)
                retry = AsyncMock()
                await asyncio.wait_for(callback(retry, **kwargs), 1)
                self.assertIn("file", retry.followup.send.await_args.kwargs)

    async def test_missing_executable_logged_and_reported(self):
        interaction = AsyncMock()
        self.run_child.side_effect = FileNotFoundError()
        with self.assertLogs("commands", "ERROR"):
            await self.callback("markets", "chart")(interaction, ticker="ABC")
        interaction.followup.send.assert_awaited_once()
        self.assertNotIn("file", interaction.followup.send.await_args.kwargs)
