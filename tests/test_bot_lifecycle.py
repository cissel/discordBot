import asyncio
import ast
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, Mock
from types import SimpleNamespace


# Load actual lifecycle methods without starting the Discord gateway or reading .env.
def client():
    root = Path(__file__).resolve().parents[1]
    tree = ast.parse((root / 'python/main.py').read_text())
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'BotClient')
    cls.body = [n for n in cls.body if getattr(n, 'name', '') in
                ('__init__', 'on_ready', 'close', '_pipeline_health_loop', '_check_health')]
    class Base:
        def __init__(self, **kwargs):
            self.user = 'test'
            self.is_closed = Mock(return_value=False)
            self.get_channel = Mock(return_value=None)
            self._log_voice_snapshot = Mock()
        async def close(self):
            self.is_closed.return_value = True
    env: dict = dict(asyncio=asyncio, intents=None, discord=SimpleNamespace(Client=Base),
               app_commands=SimpleNamespace(CommandTree=Mock()), TEST_ENV_CHANNEL_ID=1)
    exec(compile(ast.Module(body=[cls], type_ignores=[]), 'main.py', 'exec'), env)
    return env['BotClient']()


class Lifecycle(unittest.IsolatedAsyncioTestCase):
    async def test_repeated_ready(self):
        bot = client()
        once = ['_dj_warmup', '_snapshot_invites', '_restore_scorebug_watches']
        loops = ['_launch_alert_loop', '_flight_watch_loop', '_meteor_shower_alert_loop',
                 '_hurricane_alert_loop', '_daily_ball_loop', '_pipeline_health_loop']
        for key in once + loops:
            setattr(bot, key, AsyncMock(side_effect=asyncio.Event().wait if key in loops else None))
        for key in once + loops:
            getattr(bot, key).__name__ = key
        await asyncio.gather(bot.on_ready(), bot.on_ready())
        await asyncio.sleep(0)
        await bot.on_ready()
        for key in once + loops:
            getattr(bot, key).assert_awaited_once()
        bot._log_voice_snapshot.assert_called_once_with('join')
        old = bot._workers['_flight_watch_loop']
        old.cancel()
        await asyncio.gather(old, return_exceptions=True)
        await bot.on_ready()
        self.assertIsNot(old, bot._workers['_flight_watch_loop'])
        tasks = list(bot._workers.values())
        await bot.close()
        self.assertTrue(all(t.done() for t in tasks))
        self.assertTrue(bot.is_closed())

    async def test_monitor(self):
        import threading
        bot = client()
        channel = AsyncMock()
        bot.get_channel.return_value = channel
        thread = threading.get_ident()
        def audit():
            assert threading.get_ident() != thread
            return ['missing row'], {}
        await bot._check_health(audit)
        await bot._check_health(audit)
        channel.send.assert_awaited_once()
        self.assertIn('missing row', channel.send.await_args.args[0])
        await bot._check_health(lambda: ([], {}))
        self.assertIn('recovered', channel.send.await_args.args[0])
        await bot._check_health(lambda: 1 / 0)
        self.assertIn('ZeroDivisionError', channel.send.await_args.args[0])

