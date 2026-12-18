# commands.py  ──  all slash commands
# Called from main.py via register_commands().
#
# MIGRATION NOTES
# ───────────────
# Every on_message keyword trigger has become a @app_commands.command().
# Where the original had a "thinking…" plain-text prefix, we now use
# interaction.response.defer(thinking=True) so Discord shows the spinner.
# Blocking subprocess/file-IO calls are run via asyncio.to_thread().
# All responses use interaction.followup.send() after a defer, or
# interaction.response.send_message() for instant replies.
#
# Commands are grouped into cogs-style groups using app_commands.Group
# so the slash-menu stays tidy:
#
#   /ping
#   /r2
#   /goodmorning
#   /bully  <target>          (one command, one choice param)
#   /chucktronic
#   /ts
#   /dontavius
#   /boobs
#   /scrote
#   /nuggets
#   /hali
#
#   /weather  today | tomorrow | surf | wavemap | windmap
#             jaxradar | flradar | usradar | jaxsat
#             buoywaves | tideplot | windplot | hurricane
#
#   /history  server | channel | user | daily | userreport
#
#   /spotify  connect | submit | disconnect | genres | artists [timeframe: short|medium|long]
#   /wordle   scores [option: time|distribution]
#   /maptap   scores
#   /cats     next | today | win | lost | hockeytoday | hockeytomorrow
#             kodak | barkov | bobby | thuggybobby | chucky | reino
#             ekblad | swaggy | marchand | drunkMarchand | benny | eetu
#             gaddy | sethjones | lundy | forsling | jesper | schmidty
#             pantr | ilikethepanthers | pleasecats | floridapanthers
#   /nhl      today | tomorrow | standings
#
#   /nfl      nextgame | standings | jags | jagsgame | jagswin | howboutthemjags
#             wr | fantasyscoreboard | epamap | room40points | amonra
#             wrstats | rbstats | qbstats | testats | olstats | runradars | playcall
#             penalties
#             bets (HardRock +EV monitor)
#
#   /nba      scoreboard | today | tomorrow | standings
#
#   /mlb      (many commands) | standings
#
#   /markets  fedrate | yieldcurve | yieldspread | yieldspreadshort
#   /snapshot [timeframe]  (standalone - markets_group is at 25-cmd Discord limit)
#             intraday | 1w | 1mo | 3mo | 6mo | 1y
#
#   /space    nextlaunch
#
#   /ufc      nextevent | standings [division]
#
#   /nascar   nextevent | standings
#
#   /usa
#   /jaxplanes
#   /track  <tail>
#   /serversdown
#   /standings            (already existed in original commands.py)
#   /duval  /westside

import asyncio
import os
import random
import re
import subprocess
import time
from pathlib import Path
from datetime import datetime, timedelta
import aiohttp
import discord
from discord import app_commands
import pandas as pd
import spotifyAuth

CURRENT_YEAR = datetime.now().year

# ── helpers ───────────────────────────────────────────────────────────────────

def _run(*args, **kwargs):
    """Blocking subprocess.run wrapper (call via asyncio.to_thread)."""
    kwargs.setdefault("capture_output", True)
    kwargs.setdefault("text", True)
    return subprocess.run(list(args), check=False, timeout=120, **kwargs)

async def _defer(interaction: discord.Interaction, ephemeral=False):
    await interaction.response.defer(thinking=True, ephemeral=ephemeral)

_TRANSIENT_NET_ERRORS = (
    aiohttp.ClientOSError,
    aiohttp.ClientConnectionError,
    aiohttp.ServerDisconnectedError,
    ConnectionResetError,
    asyncio.TimeoutError,
)

def _reset_files(kwargs: dict) -> None:
    """Rewind any discord.File attachments so a retried send re-reads from byte 0."""
    files = kwargs.get("files")
    if files:
        for f in files:
            try:
                f.reset(seek=True)
            except Exception:
                pass
    f = kwargs.get("file")
    if f is not None:
        try:
            f.reset(seek=True)
        except Exception:
            pass

async def _send(interaction: discord.Interaction, content=None, *, _retries: int = 2, **kwargs):
    """Send a followup after defer. Retries on transient network drops
    (e.g. ClientOSError: Connection reset by peer) so a flaky upload doesn't
    kill the whole command - seen on /spy performance's image upload."""
    last_err = None
    for attempt in range(_retries + 1):
        if attempt > 0:
            _reset_files(kwargs)
            await asyncio.sleep(1.5 * attempt)
        try:
            await interaction.followup.send(content, **kwargs)
            return
        except _TRANSIENT_NET_ERRORS as ex:
            last_err = ex
            print(f"[_send] transient error on attempt {attempt + 1}/{_retries + 1}: {ex!r}", flush=True)
            continue
    raise last_err

async def _quick(interaction: discord.Interaction, content=None, *, _retries: int = 2, **kwargs):
    """Instant (no defer) response. Same transient-network retry as _send."""
    last_err = None
    for attempt in range(_retries + 1):
        if attempt > 0:
            _reset_files(kwargs)
            await asyncio.sleep(1.5 * attempt)
        try:
            await interaction.response.send_message(content, **kwargs)
            return
        except _TRANSIENT_NET_ERRORS as ex:
            last_err = ex
            print(f"[_quick] transient error on attempt {attempt + 1}/{_retries + 1}: {ex!r}", flush=True)
            continue
    raise last_err


# ── DJ voice state ────────────────────────────────────────────────────────────
# Keyed by guild_id. Each value: {'vc': VoiceClient, 'queue': [Path], 'now_playing': Path|None}
_dj_state: dict[int, dict] = {}

# ── /game voice-channel-status state ─────────────────────────────────────────
# Keyed by voice channel_id. Each value: {'task': asyncio.Task, 'sport': str,
# 'team': str, 'last_bug': str|None}. See game_group in register_commands().
_game_watch_state: dict[int, dict] = {}

_AUDIO_EXTS  = {".mp3", ".m4a", ".wav", ".ogg", ".flac"}
_DJ_MUSIC    = Path(os.path.expanduser("~/discordBot/outputs/dj/music/"))
_DJ_MIXES    = Path(os.path.expanduser("~/discordBot/outputs/dj/mixes/"))
_DJ_XML      = Path(os.path.expanduser("~/discordBot/outputs/dj/rekordbox.xml"))

_dj_genre_index:  dict[str, list[Path]] | None = None  # built lazily on first use
_dj_artist_index: dict[str, list[Path]] | None = None  # built lazily on first use

_GENRE_NORMALIZE = {
    "Tech-House":       "Tech House",
    "UK-House":         "UK Garage / Bassline",
    "UK Garage / Bassline": "UK Garage",
    "Garage / Bassline / Grime": "UK Garage",
}

def _dj_build_genre_index() -> dict[str, list[Path]]:
    from mutagen.id3 import ID3
    index: dict[str, list[Path]] = {}
    for root, _, files in os.walk(_DJ_MUSIC):
        for f in files:
            if Path(f).suffix.lower() not in _AUDIO_EXTS or f.startswith("._"):
                continue
            path = Path(root) / f
            try:
                genre = str(ID3(str(path)).get("TCON") or "Unknown").strip()
                genre = _GENRE_NORMALIZE.get(genre, genre)
            except Exception:
                genre = "Unknown"
            index.setdefault(genre, []).append(path)
    return index

def _dj_genres() -> dict[str, list[Path]]:
    global _dj_genre_index
    if _dj_genre_index is None:
        _dj_genre_index = _dj_build_genre_index()
    return _dj_genre_index

def _dj_build_artist_index() -> dict[str, list[Path]]:
    from mutagen.id3 import ID3
    from mutagen.mp4 import MP4
    index: dict[str, list[Path]] = {}
    for root, _, files in os.walk(_DJ_MUSIC):
        for f in files:
            suffix = Path(f).suffix.lower()
            if suffix not in _AUDIO_EXTS or f.startswith("._"):
                continue
            path = Path(root) / f
            artist = None
            try:
                if suffix in {".mp3", ".wav"}:
                    a = ID3(str(path)).get("TPE1")
                    artist = str(a).strip() if a else None
                elif suffix in {".m4a", ".mp4"}:
                    a = MP4(str(path)).get("\xa9ART")
                    artist = str(a[0]).strip() if a else None
            except Exception:
                pass
            if not artist:
                # fallback: parse "Artist - Title" from filename
                stem = path.stem
                artist = stem.split(" - ")[0].strip() if " - " in stem else "Unknown"
            index.setdefault(artist, []).append(path)
    return index

def _dj_artists() -> dict[str, list[Path]]:
    global _dj_artist_index
    if _dj_artist_index is None:
        _dj_artist_index = _dj_build_artist_index()
    return _dj_artist_index

def _dj_mixes() -> list[Path]:
    if not _DJ_MIXES.exists():
        return []
    return sorted(f for f in _DJ_MIXES.iterdir() if f.suffix.lower() in _AUDIO_EXTS)

def _dj_playlists() -> dict[str, list[Path]]:
    """Read playlists from a rekordbox XML export at outputs/dj/rekordbox.xml."""
    if not _DJ_XML.exists():
        return {}
    import xml.etree.ElementTree as _ET
    from urllib.parse import unquote as _unquote
    try:
        tree = _ET.parse(str(_DJ_XML))
        root = tree.getroot()

        # build filename -> Path map from music folder
        name_map: dict[str, Path] = {}
        for f in _DJ_MUSIC.iterdir():
            if f.suffix.lower() in _AUDIO_EXTS:
                name_map[f.name.lower()] = f

        # build TrackID -> Path map from COLLECTION
        track_map: dict[str, Path] = {}
        collection = root.find('COLLECTION')
        if collection is not None:
            for track in collection.findall('TRACK'):
                tid   = track.get('TrackID')
                loc   = _unquote(track.get('Location', ''))
                fname = loc.split('/')[-1]
                if fname.lower() in name_map:
                    track_map[tid] = name_map[fname.lower()]

        # walk PLAYLISTS
        result: dict[str, list[Path]] = {}
        playlists_node = root.find('PLAYLISTS')
        if playlists_node is not None:
            for node in playlists_node.iter('NODE'):
                if node.get('Type') != '1':
                    continue  # skip folders
                name = node.get('Name', '').strip()
                if not name or name in ('ROOT', 'CUE Analysis Playlist'):
                    continue
                tracks = [track_map[t.get('Key')]
                          for t in node.findall('TRACK')
                          if t.get('Key') in track_map]
                if tracks:
                    result[name] = tracks

        print(f"[DJ] loaded {len(result)} playlists from XML "
              f"({sum(len(v) for v in result.values())} total tracks)")
        return result
    except Exception as e:
        print(f"[DJ] playlist read error: {e}")
        return {}

async def _dj_advance(guild_id: int) -> None:
    state = _dj_state.get(guild_id)
    if not state:
        return
    vc: discord.VoiceClient | None = state.get("vc")
    if not vc or not vc.is_connected():
        state["now_playing"] = None
        return
    if vc.is_playing() or vc.is_paused():
        return  # TTS or another source already active - don't interrupt
    queue: list[Path] = state.get("queue", [])
    if not queue:
        state["now_playing"] = None
        return
    track = queue.pop(0)
    state["now_playing"] = track
    loop = asyncio.get_running_loop()

    source = discord.FFmpegPCMAudio(str(track))
    source = discord.PCMVolumeTransformer(source, volume=1.0)

    def _after(err):
        if err:
            print(f"[DJ] player error: {err}")
        asyncio.run_coroutine_threadsafe(_dj_advance(guild_id), loop)
    vc.play(source, after=_after)
    print(f"[DJ] now playing: {track.stem} ({len(queue)} left in queue)")


# ── register_commands ─────────────────────────────────────────────────────────

def register_commands(tree: app_commands.CommandTree, guild: discord.Object,
                      R_PATH: str, PYTHON_PATH: str, OUTPUT_PATH: str):
    """
    Called once from main.py setup_hook().
    Registers every slash command onto the provided tree.
    """

    rp  = R_PATH
    pp  = PYTHON_PATH
    op  = OUTPUT_PATH
    PYTHON = os.path.expanduser("~/discordBot/venv/bin/python3")

    # ── /standings ────────────────────────────────────────────────────────────
    # (kept from original commands.py – full implementation preserved)
    from pathlib import Path as _Path
    from datetime import datetime as _dt, timezone as _tz

    RSCRIPT  = _Path("~/discordBot/r/room40leaderboard.R").expanduser()
    CSV_PATH = _Path("~/discordBot/outputs/sports/nfl/room40leaderboard.csv").expanduser()

    def _to_pct(val):
        s = str(val).strip()
        if s.endswith("%"):
            try: return float(s[:-1]) / 100.0
            except ValueError: return float("nan")
        try:
            v = float(s)
            return v if 0.0 <= v <= 1.0 else v / 100.0
        except ValueError:
            return float("nan")

    def _fmt_mtime(p):
        try: return datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds")
        except FileNotFoundError: return "missing"

    def _load_df():
        if not CSV_PATH.exists():
            raise FileNotFoundError(f"CSV not found at {CSV_PATH}")
        cols = ["team_name","wins","losses","accuracy","fpts","fpts_against","ppts"]
        df = pd.read_csv(CSV_PATH)[cols].copy()
        to_i = lambda s: pd.to_numeric(s, errors="coerce").fillna(0).astype(int)
        df["wins"]   = to_i(df["wins"])
        df["losses"] = to_i(df["losses"])
        df["fpts"]   = pd.to_numeric(df["fpts"],         errors="coerce").fillna(0)
        df["fpa"]    = pd.to_numeric(df["fpts_against"], errors="coerce").fillna(0)
        df["ppts"]   = pd.to_numeric(df["ppts"],         errors="coerce").fillna(0)
        df = df.sort_values(["wins","fpts","ppts"], ascending=[False,False,False]).reset_index(drop=True)
        ICONS = {0:"🏆",1:"🥈",2:"🥉",3:"⭐",4:"5️⃣",5:"6️⃣",6:"7️⃣",7:"8️⃣",8:"😰",9:"🧻",10:"💩",11:"🚽"}
        rows = []
        for i, r in df.iterrows():
            prefix = ICONS.get(i, f"{i+1}")
            name = str(r["team_name"])[:26]
            if i < 3: name = f"**{name}**"
            acc = _to_pct(r["accuracy"])
            rows.append({
                "Team": f"{prefix} {name} ({int(r['wins'])}–{int(r['losses'])})",
                "PFPA": f"{r['fpts']:.0f}–{r['fpa']:.0f}",
                "Acc":  f"{acc:.1%}" if pd.notna(acc) else "-",
            })
        return pd.DataFrame(rows)

    def _make_pages(df, rows_per_page=12, title=":football: Room 40 Standings",
                    color=discord.Color.green()):
        pages = []
        for start in range(0, len(df), rows_per_page):
            ch  = df.iloc[start:start+rows_per_page]
            col = lambda s: "\n".join(s.astype(str)) or "-"
            emb = discord.Embed(title=title, color=color)
            emb.add_field(name="Team",     value=col(ch["Team"]), inline=True)
            emb.add_field(name="PF–PA",    value=col(ch["PFPA"]), inline=True)
            emb.add_field(name="Accuracy", value=col(ch["Acc"]),  inline=True)
            emb.set_footer(text="scoreboard")
            pages.append(emb)
        return pages

    def _refresh_csv():
        subprocess.run(["Rscript", str(RSCRIPT), str(CSV_PATH)],
                       check=False, timeout=90)

    @tree.command(name="standings", description="Show fantasy league standings", guild=guild)
    async def standings(interaction: discord.Interaction):
        await _defer(interaction)
        try:
            await asyncio.to_thread(_refresh_csv)
            df    = await asyncio.to_thread(_load_df)
            pages = _make_pages(df)
            if not pages:
                await _send(interaction, "No standings available right now.")
                return
            await interaction.edit_original_response(embed=pages[0])
            for emb in pages[1:]:
                await _send(interaction, embed=emb)
        except FileNotFoundError as e:
            await _send(interaction, str(e), ephemeral=True)
        except Exception as e:
            await _send(interaction, f"Error building standings: {e}", ephemeral=True)

    # ── /ping ─────────────────────────────────────────────────────────────────
    @tree.command(name="ping", description="pong 🏓", guild=guild)
    async def ping(interaction: discord.Interaction):
        await _quick(interaction, "pong 🏓")

    # ── /takemyenergy - custom recipient ────────────────────────────────────────
    @tree.command(name="takemyenergy", description="༼ つ ◕◕ ༽つ TAKE MY ENERGY (pick who gets it)", guild=guild)
    @app_commands.describe(recipient="who/what should receive your energy")
    async def takemyenergy(interaction: discord.Interaction, recipient: str):
        await _quick(interaction, f"༼ つ ◕◕ ༽つ {recipient.upper()} TAKE MY ENERGY ༼ つ ◕◕ ༽つ")

    # ── /duval /westside ──────────────────────────────────────────────────────
    @tree.command(name="duval", description="duval", guild=guild)
    async def duval(interaction: discord.Interaction):
        await _quick(interaction, "bang em")

    @tree.command(name="westside", description="westside", guild=guild)
    async def westside(interaction: discord.Interaction):
        await _quick(interaction, "jville")

    # ── /ts ───────────────────────────────────────────────────────────────────
    @tree.command(name="ts", description="type shit", guild=guild)
    async def ts(interaction: discord.Interaction):
        await _quick(interaction, "ong fr")

    # ── /goodmorning ──────────────────────────────────────────────────────────
    @tree.command(name="goodmorning", description="gm 🌞", guild=guild)
    async def goodmorning(interaction: discord.Interaction):
        await _quick(interaction, "good morning! :)")

    # ── /dontavius ────────────────────────────────────────────────────────────
    @tree.command(name="dontavius", description="ayo dontavius", guild=guild)
    async def dontavius(interaction: discord.Interaction):
        await _quick(interaction, "you gotta stay gaming bruh. don't focus on no girls just stay gaming.")

    # ── /r2 ───────────────────────────────────────────────────────────────────
    @tree.command(name="r2", description="random bot sound", guild=guild)
    async def r2(interaction: discord.Interaction):
        audio_folder = os.path.join(op, "botSounds")
        files = [os.path.join(audio_folder, f) for f in os.listdir(audio_folder)
                 if f.endswith((".wav", ".mp3", ".mp4"))]
        if not files:
            await _quick(interaction, "no audio files found")
            return
        await interaction.response.send_message(file=discord.File(random.choice(files)))

    # ── /chucktronic ──────────────────────────────────────────────────────────
    @tree.command(name="chucktronic", description="chucktronic", guild=guild)
    async def chucktronic(interaction: discord.Interaction):
        await interaction.response.send_message(
            file=discord.File(os.path.join(op, "misc/chucktronic.jpg")))

    # ── /serversdown ──────────────────────────────────────────────────────────
    @tree.command(name="serversdown", description="EA SPORTS YOUR MOTHAFUCKIN SERVER IS DOWN", guild=guild)
    async def serversdown(interaction: discord.Interaction):
        await _defer(interaction)
        lines = [
            "EA SPORTS YOUR MOTHAFUCKIN SERVER IS DOWN",
            "get that shit back up we tryna play",
            "there's a bunch of motherfuckers at home that's locked and loaded right now",
            "FIX THIS SHIT",
            "Bill Gates Microsoft whoever the fuck",
            "all these mothafuckin",
            "bullshit ass vaccines yall tryna give us",
            "FIX THE MOTHAFUCKIN VIDEO GAME :ninja:",
        ]
        for line in lines:
            await _send(interaction, line)
            await asyncio.sleep(2)
        await _send(interaction, "NOW", file=discord.File(os.path.join(op, "misc/serversDown.mp4")))

    # ── /scrote ───────────────────────────────────────────────────────────────
    @tree.command(name="scrote", description="trae young", guild=guild)
    async def scrote(interaction: discord.Interaction):
        await interaction.response.send_message(
            file=discord.File(os.path.join(op, "sports/nba/traeYoung.png")))

    # ── /nuggets ──────────────────────────────────────────────────────────────
    @tree.command(name="nuggets", description="denver nuggets", guild=guild)
    async def nuggets(interaction: discord.Interaction):
        await _defer(interaction)
        await _send(interaction, "joke around and find out")
        await _send(interaction, file=discord.File(os.path.join(op, "sports/nba/thugJokic.jpg")))

    # ── /hali ─────────────────────────────────────────────────────────────────
    @tree.command(name="hali", description="the haliban strikes again", guild=guild)
    async def hali(interaction: discord.Interaction):
        await _defer(interaction)
        await _send(interaction, "the haliban strikes again")
        await _send(interaction, file=discord.File(os.path.join(op, "sports/nba/hali.png")))

    # ── /boobs ────────────────────────────────────────────────────────────────
    @tree.command(name="boobs", description="🎲", guild=guild)
    async def boobs(interaction: discord.Interaction):
        if random.random() < 0.333:
            await _quick(interaction, "gulag")
            return
        folder = os.path.join(op, "misc/bb")
        files  = [os.path.join(folder, f) for f in os.listdir(folder)
                  if f.endswith((".png",".jpg",".jpeg",".gif",".mov"))]
        if not files:
            await _quick(interaction, "no files found")
            return
        await interaction.response.send_message(file=discord.File(random.choice(files)))

    # ── /bully ────────────────────────────────────────────────────────────────
    # All bully targets in one command with an autocomplete choice
    BULLY_RESPONSES = {
        "chuck":   [("!kingcap", 0), ("🤣🫵", 1)],
        "fish":    [("fuck you fish", 0), ("🤣🫵", 1)],
        "bryce":   [("no", 0), ("squidly rulez", 1)],
        "weston":  [("no we play poker together", 0), ("we love weston", 1)],
        "james":   [
            ("which one bro there are several james in here", 0),
            ("you know what", 1), ("fuck you james", 1), ("fuck you too james", 1),
        ],
        "cissel":  [("fuck you james", 0), ("🤣🫵", 1)],
        "peyton":  [("fuck you p", 0), ("🤣🫵", 1)],
        "eli":     [("silky johnson player hater of the year 2025", 0)],
        "vapedad": [("hell nah", 0), ("we did hard time together", 1)],
        "verv":    [("i'll swiss cheese ur ass right here twin", 0), ("JIT", 1)],
        "tyjo":    [("fuck you tyler", 0), ("get your tall strong handsome ass outta here smh", 1)],
    }

    @tree.command(name="bully", description="bully someone", guild=guild)
    @app_commands.describe(target="fuck this person in particular")
    async def bully(interaction: discord.Interaction, target: str):
        key = target.lower().strip()
        lines = BULLY_RESPONSES.get(key)
        if not lines:
            await _quick(interaction, f"i don't know who {target} is lol")
            return
        await _defer(interaction)
        first = True
        for text, delay in lines:
            if delay:
                await asyncio.sleep(delay)
            if first:
                await _send(interaction, text)
                first = False
            else:
                await _send(interaction, text)

    @bully.autocomplete("target")
    async def bully_autocomplete(interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=k, value=k)
            for k in BULLY_RESPONSES
            if current.lower() in k
        ]

    # ─────────────────────────────────────────────────────────────────────────
    # HYPE GROUP  /hype <subcommand>
    # ─────────────────────────────────────────────────────────────────────────
    hype_group = app_commands.Group(name="hype", description="hype commands", guild_ids=[guild.id])

    def _hype_engine_block():
        rows = [
            "      o  O",
            "    _][____.--.",
            "   |______|[]|",
            "    'O-O-O--O-'",
        ]
        w = max(len(r) for r in rows)
        return [r.ljust(w) for r in rows]

    def _hype_box_car(text, min_width=21):
        text = text.upper()
        w = max(min_width, len(text) + 6)
        if w % 2:
            w += 1
        top = " " + "_" * (w - 2) + " "
        mid = "|" + text.center(w - 2) + "|"
        bot = "|" + "_" * (w - 2) + "|"
        wheel = list(" " * w)
        for i, ch in enumerate("(o)"):
            wheel[2 + i] = ch
            wheel[w - 5 + i] = ch
        return [top, mid, bot, "".join(wheel)]

    def _build_hype_train(who=None):
        """Monospace ASCII train. Must stay inside a ``` code block in Discord -
        the underscores/slashes get mangled into italics/strikethrough otherwise."""
        eng = _hype_engine_block()
        sign_text = f"{who.upper()} HYPE TRAIN" if who else "HYPE TRAIN"
        cars = [_hype_box_car(sign_text, min_width=23), _hype_box_car("TOOT TOOT!", min_width=15)]
        blocks = [eng] + cars
        gap = "  "
        n = max(len(b) for b in blocks)
        rows = [gap.join(b[i] for b in blocks) for i in range(n)]
        total_w = len(rows[-1])
        rail = ("=|" * (total_w // 2 + 1))[:total_w]
        rows.append(rail)
        return "\n".join(rows)

    @hype_group.command(name="train", description="choo choo! send the hype train")
    @app_commands.describe(who="who/what we're hyping up (optional)")
    async def hype_train(interaction: discord.Interaction, who: str = None):
        if who:
            who = who.strip()[:20]
        banner = (f"🚂💨 TOOT TOOT! ALL ABOARD THE **{who.upper()}** HYPE TRAIN 💨🚂" if who
                  else "🚂💨 TOOT TOOT! ALL ABOARD THE HYPE TRAIN 💨🚂")
        art = _build_hype_train(who)
        await _quick(interaction, f"{banner}\n```\n{art}\n```")

    tree.add_command(hype_group)

    # ─────────────────────────────────────────────────────────────────────────
    # WEATHER GROUP  /weather <subcommand>
    # ─────────────────────────────────────────────────────────────────────────
    weather_group = app_commands.Group(name="weather", description="weather commands", guild_ids=[guild.id])
    surf_group     = app_commands.Group(name="surf",    description="surf & ocean conditions", guild_ids=[guild.id])

    @weather_group.command(name="today", description="today's weather")
    async def weather_today(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "weathe.R"))
        await _send(interaction, "have a great day :)",
                    file=discord.File(os.path.join(op, "weather/weatherTd.png")))

    @weather_group.command(name="tomorrow", description="tomorrow's weather")
    async def weather_tomorrow(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "weatherTm.R"))
        await _send(interaction, "here ya go:",
                    file=discord.File(os.path.join(op, "weather/weatherTm.png")))

    @surf_group.command(name="forecast", description="surf forecast")
    async def surf_forecast(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "surf4castPlot.R"))
        await _send(interaction, "here's the latest surf forecast:",
                    file=discord.File(os.path.join(op, "weather/surf_fcst.png")))

    @surf_group.command(name="wavemap", description="wave forecast map (slow)")
    async def wavemap(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "surfMap.R"))
        await _send(interaction, "here's the latest forecast map:",
                    file=discord.File(os.path.join(op, "weather/wave_animation.gif")))

    @surf_group.command(name="windmap", description="wind forecast map (slow)")
    async def windmap(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "windMap.R"))
        await _send(interaction, "here's the latest wind forecast map:",
                    file=discord.File(os.path.join(op, "weather/wind_animation.gif")))

    @weather_group.command(name="jaxradar", description="Jacksonville NWS radar loop")
    async def jaxradar(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "jaxRada.R"))
        await _send(interaction, "here's the latest radar loop:",
                    file=discord.File(os.path.join(op, "weather/nwsJaxRadar.gif")))

    @weather_group.command(name="flradar", description="Florida radar loop")
    async def flradar(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "flRada.R"))
        await _send(interaction, "here's the latest radar loop:",
                    file=discord.File(os.path.join(op, "weather/flRadar.gif")))

    @weather_group.command(name="usradar", description="US radar loop")
    async def usradar(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "usRada.R"))
        await _send(interaction, "here's the latest radar loop:",
                    file=discord.File(os.path.join(op, "weather/usRadar.gif")))

    @weather_group.command(name="jaxsat", description="Jacksonville satellite gif")
    async def jaxsat(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "jaxSat.R"))
        await _send(interaction, "here's the latest satellite view:",
                    file=discord.File(os.path.join(op, "weather/nwsJaxSat.gif")))

    @surf_group.command(name="buoywaves", description="NOAA buoy wave plot")
    async def buoywaves(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "noaaBuoy.R"))
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "buoyWavePlot.R"))
        await _send(interaction, "latest observations from NOAA buoy #41117:",
                    file=discord.File(os.path.join(op, "weather/buoyWaves.png")))

    @surf_group.command(name="tideplot", description="Mayport tide plot")
    async def tideplot(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "tidePlot.R"))
        await _send(interaction, "current tides:",
                    file=discord.File(os.path.join(op, "weather/mayportTides.png")))

    @surf_group.command(name="windplot", description="Mayport wind plot")
    async def windplot(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "mayportWind.R"))
        await _send(interaction, "current winds:",
                    file=discord.File(os.path.join(op, "weather/mayportWinds.png")))

    @weather_group.command(name="hurricane", description="7-day tropical weather outlook")
    async def hurricane(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "hurricane.R"))
        outlook_path = os.path.join(op, "weather/two7d.png")
        if not os.path.exists(outlook_path):
            await _send(interaction, "couldn't fetch the tropical weather outlook :(", ephemeral=True)
            return

        # reuse the same TWO text parser the hurricane alert loop uses, so the
        # per-system breakdown here matches what /would/ trigger an alert
        try:
            from hurricaneAlert import fetch_outlook_disturbances
            disturbances = await asyncio.to_thread(fetch_outlook_disturbances)
        except Exception as e:
            print(f"[/weather hurricane] outlook text parse failed: {e}")
            disturbances = {}

        emb = discord.Embed(
            title="🌴 Atlantic Tropical Weather Outlook",
            description="NHC's 7-day formation outlook for the Atlantic basin.",
            color=0x3399FF,
        )

        if disturbances:
            for did, info in disturbances.items():
                val = f"{info['snippet']}\n"
                val += f"**Formation chance (48h):** {info['cat_48h'].title()} ({info['pct_48h']}%)\n"
                val += f"**Formation chance (7-day):** {info['cat_7d'].title()} ({info['pct_7d']}%)"
                if len(val) > 1024:
                    val = val[:1021] + "..."
                emb.add_field(name=f"{info['name']} ({did})", value=val, inline=False)
        else:
            emb.add_field(name="Active Systems", value="No named disturbances in the current outlook.", inline=False)

        emb.add_field(
            name="Forecast",
            value="[NHC Tropical Weather Outlook](https://www.nhc.noaa.gov/gtwo.php?basin=atlc)",
            inline=False,
        )
        emb.set_footer(text="Source: NHC / Atlantic Tropical Weather Outlook")

        noaa_logo = os.path.expanduser("~/discordBot/stickers/noaa_logo.png")
        if os.path.exists(noaa_logo):
            emb.set_thumbnail(url="attachment://noaa_logo.png")
            await _send(interaction, embed=emb, file=discord.File(noaa_logo, filename="noaa_logo.png"))
        else:
            await _send(interaction, embed=emb)

        # forecast image sent full-size as its own message - embedding it alongside
        # the logo squashes it down to thumbnail-sized in Discord's renderer.
        await interaction.channel.send(file=discord.File(outlook_path, filename="outlook.png"))

    @weather_group.command(name="alerts", description="Active NWS weather alerts for Duval County")
    async def weather_alerts(interaction: discord.Interaction):
        await _defer(interaction)
        result = await asyncio.to_thread(
            lambda: subprocess.run(
                [PYTHON, os.path.join(pp, "nwsAlerts.py")],
                capture_output=True, text=True, timeout=30
            )
        )
        csv_path = os.path.join(op, "weather/nwsAlerts.csv")
        if result.returncode != 0 or not os.path.exists(csv_path):
            await _send(interaction, "couldn't reach NWS alerts API :(", ephemeral=True)
            return
        df = pd.read_csv(csv_path)
        if df.empty:
            await _send(interaction, "no alert data returned")
            return
        # check if only placeholder "no alerts" row
        if len(df) == 1 and str(df.iloc[0].get("event", "")).lower() == "none":
            emb = discord.Embed(
                title="✅ No Active Alerts - Duval County",
                description="No active NWS weather alerts right now.",
                color=0x00CC00,
            )
            emb.set_footer(text="source: NWS / api.weather.gov")
            await _send(interaction, embed=emb)
            return
        SEVERITY_COLOR = {
            "Extreme":   0xFF0000, "Severe":    0xFF6600,
            "Moderate":  0xFFCC00, "Minor":     0xFFFF00,
            "Unknown":   0x888888,
        }
        SEVERITY_EMOJI = {
            "Extreme": "🚨", "Severe": "⚠️", "Moderate": "🟡", "Minor": "🔵", "Unknown": "ℹ️"
        }
        # use color/emoji of the worst alert
        worst_sev = df.iloc[0]["severity"] if "severity" in df.columns else "Unknown"
        color = SEVERITY_COLOR.get(str(worst_sev), 0xFF6600)
        emb = discord.Embed(
            title=f"⚠️ {len(df)} Active Alert{'s' if len(df) > 1 else ''} - Duval County",
            color=color,
        )
        for _, row in df.head(5).iterrows():
            sev   = str(row.get("severity", "Unknown"))
            emoji = SEVERITY_EMOJI.get(sev, "ℹ️")
            event = str(row.get("event", "Alert"))
            hl    = str(row.get("headline", ""))
            exp   = str(row.get("expires", ""))[:16].replace("T", " ")
            area  = str(row.get("area_desc", ""))[:60]
            instr = str(row.get("instruction", ""))
            instr = (instr[:200] + "…") if len(instr) > 200 else instr
            val   = f"**{hl[:120]}**\n"
            val  += f"Expires: {exp}  ·  {area}\n"
            if instr and instr not in ("nan", ""):
                val += f"*{instr}*"
            emb.add_field(name=f"{emoji} {event} ({sev})", value=val.strip(), inline=False)
        if len(df) > 5:
            emb.set_footer(text=f"Showing 5 of {len(df)} alerts  ·  source: NWS / api.weather.gov")
        else:
            emb.set_footer(text="source: NWS / api.weather.gov")
        await _send(interaction, embed=emb)

    tree.add_command(weather_group)
    tree.add_command(surf_group)

    # ─────────────────────────────────────────────────────────────────────────
    # HISTORY GROUP  /history <subcommand>
    # ─────────────────────────────────────────────────────────────────────────
    history_group = app_commands.Group(name="history", description="server history charts", guild_ids=[guild.id])

    @history_group.command(name="server", description="total server message history")
    async def hist_server(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "serverHistory.R"))
        await _send(interaction, ":) <3",
                    file=discord.File(os.path.join(op, "metrics/allMessages.png")))

    @history_group.command(name="channel", description="channel message history")
    async def hist_channel(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "channelHistory.R"))
        await _send(interaction, ":) <3",
                    file=discord.File(os.path.join(op, "metrics/channelMessages.png")))

    @history_group.command(name="user", description="user message history")
    async def hist_user(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "userHistory.R"))
        await _send(interaction, ":) <3",
                    file=discord.File(os.path.join(op, "metrics/userMessages.png")))

    @history_group.command(name="userreport", description="channel activity breakdown for a specific user")
    @app_commands.describe(user="username to look up (discord username, not display name)")
    async def hist_userreport(interaction: discord.Interaction, user: str):
        await _defer(interaction)
        csv_path = os.path.expanduser("~/discordBot/outputs/metrics/server_messages.csv")
        # Validate user exists in the CSV
        try:
            import csv as _csv
            with open(csv_path, newline="", encoding="utf-8") as f:
                reader = _csv.DictReader(f)
                known_users = {row["user_name"] for row in reader}
        except Exception as e:
            await _send(interaction, f"❌ could not read message log: {e}", ephemeral=True)
            return
        if user not in known_users:
            await _send(interaction, f"❌ no messages found for `{user}` - check the username (not display name)", ephemeral=True)
            return
        import shlex as _shlex
        result = await asyncio.to_thread(
            lambda: subprocess.run(
                ["Rscript", os.path.join(rp, "userReport.R"), user],
                capture_output=True, text=True, timeout=60
            )
        )
        out_path = os.path.expanduser("~/discordBot/outputs/metrics/userReport.png")
        if result.returncode != 0 or not os.path.exists(out_path):
            err = result.stderr[-400:] if result.stderr else "no output"
            await _send(interaction, f"❌ plot failed\n```{err}```", ephemeral=True)
            return
        await _send(interaction, f":bar_chart: channel breakdown for **{user}**",
                    file=discord.File(out_path, filename="userReport.png"))

    @hist_userreport.autocomplete("user")
    async def userreport_autocomplete(interaction: discord.Interaction, current: str):
        csv_path = os.path.expanduser("~/discordBot/outputs/metrics/server_messages.csv")
        try:
            import csv as _csv
            with open(csv_path, newline="", encoding="utf-8") as f:
                reader = _csv.DictReader(f)
                users = sorted({row["user_name"] for row in reader
                                if row["user_name"] and "bot" not in row["user_name"].lower()
                                and row["user_name"].lower() not in ("dyno",)})
        except Exception:
            users = []
        filtered = [u for u in users if current.lower() in u.lower()][:25]
        return [app_commands.Choice(name=u, value=u) for u in filtered]

    @history_group.command(name="daily", description="daily messages plot")
    async def hist_daily(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "dailyMessage.R"))
        await _send(interaction, ":) <3",
                    file=discord.File(os.path.join(op, "metrics/dailyMessages.png")))

    @history_group.command(name="voice", description="voice channel hours per user")
    @app_commands.choices(scope=[
        app_commands.Choice(name="total", value="total"),
        app_commands.Choice(name="over time", value="overtime"),
    ])
    async def hist_voice(interaction: discord.Interaction, scope: app_commands.Choice[str] = None):
        await _defer(interaction)

        mode = scope.value if scope else "overtime"

        csv_path = os.path.expanduser("~/discordBot/outputs/metrics/voice_events.csv")
        if not os.path.exists(csv_path):
            await _send(interaction,
                "📊 no voice data yet - the bot started tracking voice channel "
                "sessions from when it was last restarted. check back once "
                "people have hung out in a voice channel for a bit.",
                ephemeral=True)
            return

        if mode == "overtime":
            r_script = "voiceHoursOverTime.R"
            img      = os.path.expanduser("~/discordBot/outputs/metrics/voiceHoursOverTime.png")
        else:
            r_script = "voiceHours.R"
            img      = os.path.expanduser("~/discordBot/outputs/metrics/voiceHours.png")

        result = await asyncio.to_thread(
            lambda: subprocess.run(
                ["Rscript", os.path.join(rp, r_script)],
                capture_output=True, text=True, timeout=60
            )
        )
        if result.returncode != 0 or not os.path.exists(img):
            err = result.stderr[-400:] if result.stderr else "no output"
            await _send(interaction, f"❌ plot failed\n```{err}```", ephemeral=True)
            return
        await _send(interaction, ":) <3",
                    file=discord.File(img, filename=os.path.basename(img)))

    @history_group.command(name="invitegraph", description="bubble network of who invited who to the server")
    async def hist_invitegraph(interaction: discord.Interaction):
        await _defer(interaction)

        log_path = os.path.expanduser("~/discordBot/outputs/server/invite_log.csv")
        if not os.path.exists(log_path):
            await _send(interaction,
                "📊 no invite data yet - the bot started tracking invites from when it was last restarted. "
                "invite history will build up as new members join.",
                ephemeral=True)
            return

        result = await asyncio.to_thread(
            lambda: subprocess.run(
                [PYTHON, os.path.join(pp, "inviteGraph.py")],
                capture_output=True, text=True, timeout=30
            )
        )

        img = os.path.expanduser("~/discordBot/outputs/server/invite_graph.png")
        if not os.path.exists(img):
            err = result.stderr[-300:] if result.stderr else "no output"
            await _send(interaction, f"❌ graph failed\n```{err}```", ephemeral=True)
            return

        await _send(interaction, file=discord.File(img, filename="invite_graph.png"))

    @history_group.command(name="repograph", description="discordBot repo growth - lines of code and commits over time")
    async def hist_repograph(interaction: discord.Interaction):
        await _defer(interaction)

        # Step 1: generate CSV from git log (~20-30s for full history)
        try:
            proc = await asyncio.create_subprocess_exec(
                PYTHON, os.path.join(pp, "repoGraph.py"),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=120)
            except asyncio.TimeoutError:
                proc.kill()
                await proc.communicate()
                await _send(interaction, "⏱️ timed out building repo data, try again", ephemeral=True)
                return
        except Exception as e:
            await _send(interaction, f"❌ failed to build repo data: {e}", ephemeral=True)
            return

        if proc.returncode != 0 or b"error" in stdout.lower():
            err = stderr.decode()[-300:] if stderr else stdout.decode()[-300:]
            await _send(interaction, f"❌ repo data error\n```{err}```", ephemeral=True)
            return

        # Step 2: render the R plot
        try:
            proc2 = await asyncio.create_subprocess_exec(
                "Rscript", os.path.join(rp, "repoGraph.R"),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout2, stderr2 = await asyncio.wait_for(proc2.communicate(), timeout=60)
            except asyncio.TimeoutError:
                proc2.kill()
                await proc2.communicate()
                await _send(interaction, "⏱️ R plot timed out, try again", ephemeral=True)
                return
        except Exception as e:
            await _send(interaction, f"❌ R plot failed: {e}", ephemeral=True)
            return

        img = os.path.expanduser("~/discordBot/outputs/server/repo_graph.png")
        if not os.path.exists(img):
            err = stderr2.decode()[-300:] if stderr2 else "no output"
            await _send(interaction, f"❌ plot not generated\n```{err}```", ephemeral=True)
            return

        await _send(interaction, file=discord.File(img, filename="repo_graph.png"))

    @history_group.command(name="repofilesize", description="discordBot repo - per-file LOC growth over time (stacked area)")
    async def hist_repofilesize(interaction: discord.Interaction):
        await _defer(interaction)

        # Step 1: generate per-file CSV from git history (~60-90s for full history)
        try:
            proc = await asyncio.create_subprocess_exec(
                PYTHON, os.path.join(pp, "repoFileSize.py"),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=180)
            except asyncio.TimeoutError:
                proc.kill()
                await proc.communicate()
                await _send(interaction, "⏱️ timed out building file-size data, try again", ephemeral=True)
                return
        except Exception as e:
            await _send(interaction, f"❌ failed to build file-size data: {e}", ephemeral=True)
            return

        if proc.returncode != 0 or b"error" in stdout.lower():
            err = stderr.decode()[-300:] if stderr else stdout.decode()[-300:]
            await _send(interaction, f"❌ file-size data error\n```{err}```", ephemeral=True)
            return

        # Step 2: render the R plot
        try:
            proc2 = await asyncio.create_subprocess_exec(
                "Rscript", os.path.join(rp, "repoFileSize.R"),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout2, stderr2 = await asyncio.wait_for(proc2.communicate(), timeout=60)
            except asyncio.TimeoutError:
                proc2.kill()
                await proc2.communicate()
                await _send(interaction, "⏱️ R plot timed out, try again", ephemeral=True)
                return
        except Exception as e:
            await _send(interaction, f"❌ R plot failed: {e}", ephemeral=True)
            return

        img = os.path.expanduser("~/discordBot/outputs/server/repo_filesize.png")
        if not os.path.exists(img):
            err = stderr2.decode()[-300:] if stderr2 else "no output"
            await _send(interaction, f"❌ plot not generated\n```{err}```", ephemeral=True)
            return

        await _send(interaction, file=discord.File(img, filename="repo_filesize.png"))

    @history_group.command(name="repotreemap", description="discordBot repo - current file sizes as a treemap")
    async def hist_repotreemap(interaction: discord.Interaction):
        await _defer(interaction)

        # Reuse existing repo_filesize.csv if fresh, else regenerate
        import time
        csv_path = os.path.expanduser("~/discordBot/outputs/server/repo_filesize.csv")
        csv_stale = not os.path.exists(csv_path) or (time.time() - os.path.getmtime(csv_path) > 3600)

        if csv_stale:
            try:
                proc = await asyncio.create_subprocess_exec(
                    PYTHON, os.path.join(pp, "repoFileSize.py"),
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                try:
                    stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=180)
                except asyncio.TimeoutError:
                    proc.kill()
                    await proc.communicate()
                    await _send(interaction, "⏱️ timed out building file-size data, try again", ephemeral=True)
                    return
            except Exception as e:
                await _send(interaction, f"❌ failed to build file-size data: {e}", ephemeral=True)
                return

            if proc.returncode != 0 or b"error" in stdout.lower():
                err = stderr.decode()[-300:] if stderr else stdout.decode()[-300:]
                await _send(interaction, f"❌ file-size data error\n```{err}```", ephemeral=True)
                return

        # Render treemap
        try:
            proc2 = await asyncio.create_subprocess_exec(
                "Rscript", os.path.join(rp, "repoTreemap.R"),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout2, stderr2 = await asyncio.wait_for(proc2.communicate(), timeout=60)
            except asyncio.TimeoutError:
                proc2.kill()
                await proc2.communicate()
                await _send(interaction, "⏱️ R plot timed out, try again", ephemeral=True)
                return
        except Exception as e:
            await _send(interaction, f"❌ R plot failed: {e}", ephemeral=True)
            return

        img = os.path.expanduser("~/discordBot/outputs/server/repo_treemap.png")
        if not os.path.exists(img):
            err = stderr2.decode()[-300:] if stderr2 else "no output"
            await _send(interaction, f"❌ plot not generated\n```{err}```", ephemeral=True)
            return

        await _send(interaction, file=discord.File(img, filename="repo_treemap.png"))

    tree.add_command(history_group)

    # ─────────────────────────────────────────────────────────────────────────
    # WORDLE GROUP  /wordle <subcommand>
    # ─────────────────────────────────────────────────────────────────────────
    wordle_group = app_commands.Group(name="wordle", description="Wordle score tracking", guild_ids=[guild.id])

    @wordle_group.command(name="scores", description="Wordle score time series or distribution for everyone")
    @app_commands.choices(option=[
        app_commands.Choice(name="time", value="time"),
        app_commands.Choice(name="distribution", value="distribution"),
        app_commands.Choice(name="sharpe", value="sharpe"),
    ])
    async def wordle_scores(interaction: discord.Interaction, option: app_commands.Choice[str] = None):
        await _defer(interaction)

        mode = option.value if option else "time"

        import sys as _sys
        if pp not in _sys.path:
            _sys.path.insert(0, pp)
        from wordleScores import build_wordle_scores_csv

        csv_in  = os.path.expanduser("~/discordBot/outputs/metrics/server_messages.csv")
        csv_out = os.path.expanduser("~/discordBot/outputs/games/wordle/wordle_scores.csv")

        try:
            summary = await build_wordle_scores_csv(interaction.guild, csv_in, csv_out)
        except FileNotFoundError:
            await _send(interaction, "❌ no message log found yet", ephemeral=True)
            return
        except Exception as e:
            await _send(interaction, f"❌ failed to parse wordle scores: {e}", ephemeral=True)
            return

        if summary["rows"] == 0:
            await _send(interaction, "📊 no Wordle scores found in the message log yet", ephemeral=True)
            return

        if mode == "distribution":
            r_script = "wordleDistribution.R"
            img_out  = os.path.expanduser("~/discordBot/outputs/games/wordle/wordleDistribution.png")
            label    = "distribution"
        elif mode == "sharpe":
            r_script = "wordleSharpe.R"
            img_out  = os.path.expanduser("~/discordBot/outputs/games/wordle/wordleSharpe.png")
            label    = "risk/reward"
        else:
            r_script = "wordleScores.R"
            img_out  = os.path.expanduser("~/discordBot/outputs/games/wordle/wordleScores.png")
            label    = "time series"

        result = await asyncio.to_thread(
            lambda: subprocess.run(
                ["Rscript", os.path.join(rp, r_script), csv_out, img_out],
                capture_output=True, text=True, timeout=60
            )
        )
        if result.returncode != 0 or not os.path.exists(img_out):
            err = result.stderr[-400:] if result.stderr else "no output"
            await _send(interaction, f"❌ plot failed\n```{err}```", ephemeral=True)
            return

        await _send(
            interaction,
            f":bar_chart: {summary['rows']} Wordle games logged across {len(summary['players'])} players "
            f"({summary['date_min']} to {summary['date_max']}) — {label}",
            file=discord.File(img_out, filename=os.path.basename(img_out)),
        )

    tree.add_command(wordle_group)

    # ─────────────────────────────────────────────────────────────────────────
    # MAPTAP GROUP  /maptap <subcommand>
    # ─────────────────────────────────────────────────────────────────────────
    maptap_group = app_commands.Group(name="maptap", description="MapTap score tracking", guild_ids=[guild.id])

    @maptap_group.command(name="scores", description="time series, or risk/reward sharpe plot, of MapTap scores")
    @app_commands.describe(player="show only this player's history (default: all players; ignored for sharpe)")
    @app_commands.choices(option=[
        app_commands.Choice(name="time", value="time"),
        app_commands.Choice(name="sharpe", value="sharpe"),
    ])
    async def maptap_scores(interaction: discord.Interaction, player: str = None,
                             option: app_commands.Choice[str] = None):
        await _defer(interaction)

        mode = option.value if option else "time"

        import sys as _sys
        if pp not in _sys.path:
            _sys.path.insert(0, pp)
        from maptapScores import build_maptap_scores_csv

        csv_in  = os.path.expanduser("~/discordBot/outputs/metrics/server_messages.csv")
        csv_out = os.path.expanduser("~/discordBot/outputs/games/maptap/maptap_scores.csv")

        player_arg = None if mode == "sharpe" else player

        try:
            summary = await asyncio.to_thread(build_maptap_scores_csv, csv_in, csv_out, player_arg)
        except FileNotFoundError:
            await _send(interaction, "❌ no message log found yet", ephemeral=True)
            return
        except Exception as e:
            await _send(interaction, f"❌ failed to parse maptap scores: {e}", ephemeral=True)
            return

        if summary["rows"] == 0:
            msg = (f"📊 no MapTap scores found for **{player_arg}**" if player_arg
                   else "📊 no MapTap scores found in the message log yet")
            await _send(interaction, msg, ephemeral=True)
            return

        if mode == "sharpe":
            r_script = "maptapSharpe.R"
            img_out  = os.path.expanduser("~/discordBot/outputs/games/maptap/maptapSharpe.png")
            r_args   = ["Rscript", os.path.join(rp, r_script), csv_out, img_out]
        else:
            r_script = "maptapScores.R"
            img_out  = os.path.expanduser("~/discordBot/outputs/games/maptap/maptapScores.png")
            r_args   = ["Rscript", os.path.join(rp, r_script), csv_out, img_out]
            if player_arg:
                r_args.append(summary["players"][0])

        result = await asyncio.to_thread(
            lambda: subprocess.run(
                r_args,
                capture_output=True, text=True, timeout=60
            )
        )
        if result.returncode != 0 or not os.path.exists(img_out):
            err = result.stderr[-400:] if result.stderr else "no output"
            await _send(interaction, f"❌ plot failed\n```{err}```", ephemeral=True)
            return

        if mode == "sharpe":
            label = (f":bar_chart: {summary['rows']} MapTap games logged across "
                     f"{len(summary['players'])} players ({summary['date_min']} to {summary['date_max']}) — risk/reward")
        elif player_arg:
            label = (f":bar_chart: {summary['rows']} MapTap games logged for "
                     f"**{summary['players'][0]}** ({summary['date_min']} to {summary['date_max']})")
        else:
            label = (f":bar_chart: {summary['rows']} MapTap games logged across "
                     f"{len(summary['players'])} players ({summary['date_min']} to {summary['date_max']})")

        await _send(
            interaction,
            label,
            file=discord.File(img_out, filename=os.path.basename(img_out)),
        )

    @maptap_scores.autocomplete("player")
    async def maptap_scores_player_autocomplete(interaction: discord.Interaction, current: str):
        import sys as _sys
        if pp not in _sys.path:
            _sys.path.insert(0, pp)
        from maptapScores import list_players
        csv_in = os.path.expanduser("~/discordBot/outputs/metrics/server_messages.csv")
        try:
            players = list_players(csv_in)
        except Exception:
            players = []
        filtered = [p for p in players if current.lower() in p.lower()][:25]
        return [app_commands.Choice(name=p, value=p) for p in filtered]

    tree.add_command(maptap_group)

    # ─────────────────────────────────────────────────────────────────────────
    # CATS GROUP  /cats <subcommand>  (games, schedule, reactions only)
    # Player image commands dropped for now - add back once bot is stable
    # ─────────────────────────────────────────────────────────────────────────
    cats_group        = app_commands.Group(name="cats",        description="Florida Panthers",              guild_ids=[guild.id])


    # ─────────────────────────────────────────────────────────────────────────
    # CATSGAMES GROUP  /catsgames <subcommand>  (schedule, scores, reactions)
    # ─────────────────────────────────────────────────────────────────────────

    @cats_group.command(name="next", description="next Panthers game")
    async def cats_next(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "nextCats.py"))
        csv = os.path.join(op, "sports/nhl/nextTeamGame.csv")
        if not os.path.exists(csv):
            await _send(interaction, "couldnt find game info 😿", ephemeral=True)
            return
        row = pd.read_csv(csv).iloc[0]
        emb = discord.Embed(
            title="Next Florida Panthers Game",
            description=f"**{row['matchup']}**",
            color=0xB9975B,
        )
        emb.add_field(name="📅 When",  value=row["time"],  inline=False)
        emb.add_field(name="🏟️ Where", value=row["venue"], inline=False)
        emb.set_footer(text="vamos gatos")
        emb.set_thumbnail(url="https://upload.wikimedia.org/wikipedia/en/5/5d/Florida_Panthers_2023_logo.svg")
        await _send(interaction, embed=emb)

    @cats_group.command(name="win", description="cats win!")
    async def cats_win(interaction: discord.Interaction):
        await interaction.response.send_message(
            "W", file=discord.File(os.path.join(op, "sports/nhl/catsWin.png")))

    @cats_group.command(name="lost", description="cats lost :(")
    async def cats_lost(interaction: discord.Interaction):
        await interaction.response.send_message(
            file=discord.File(os.path.join(op, "sports/nhl/sickAssPanther.webp")))

    @cats_group.command(name="stanleycup2024", description="vamos gatos")
    async def stanleycup2024(interaction: discord.Interaction):
        await _defer(interaction)
        await _send(interaction, "vamos gatos")
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "floridaPanthe.R"))
        await _send(interaction, "champions",
                    file=discord.File(os.path.join(op, "sports/nhl/catsCup.png")))

    @cats_group.command(name="ilikethepanthers", description="i like the panthers")
    async def ilikethepanthers(interaction: discord.Interaction):
        await interaction.response.send_message(
            file=discord.File(os.path.join(op, "sports/nhl/iLikeThePanthers.png")))

    @cats_group.command(name="pleasecats", description="please florida panthers")
    async def pleasecats(interaction: discord.Interaction):
        await _defer(interaction)
        await _send(interaction, "please florida panthers")
        await asyncio.sleep(2)
        await _send(interaction, file=discord.File(os.path.join(op, "sports/nhl/stunt.png")))

    @cats_group.command(name="takemyenergy", description="༼ つ ◕◕ ༽つ TAKE MY ENERGY")
    async def floridapanthers(interaction: discord.Interaction):
        await _quick(interaction, "༼ つ ◕◕ ༽つ FLORIDA PANTHERS TAKE MY ENERGY ༼ つ ◕◕ ༽つ")

    @cats_group.command(name="fuckedm", description="FUCK EDM")
    async def fuckedm(interaction: discord.Interaction):
        await _defer(interaction)
        await _send(interaction, "FUCK EDM")
        await _send(interaction, "🤣🫵")

    @cats_group.command(name="curseedm", description="curse edm")
    async def curseedm(interaction: discord.Interaction):
        await _defer(interaction)
        await _send(interaction, "༼ つ •̀_•́ ༽つ ቹጋጮዐክፕዐክ ዐጎረቹዪነ ፕልኡቹ ጮሃ ፪ልጋ ፓ፱ፓ፱ ༼ つ •̀_•́ ༽つ")
        await _send(interaction, file=discord.File(os.path.join(op, "sports/nhl/curseEdm.mp4")))

    @cats_group.command(name="djkhaled", description="WE THE BEST HOCKEY TEAM")
    async def djkhaled(interaction: discord.Interaction):
        await _defer(interaction)
        await _send(interaction, "WE THE BEST HOCKEY TEAM!")
        await _send(interaction, "<3",
                    file=discord.File(os.path.join(op, "sports/nhl/djkhaled.png")))

    # ── /cats rats - single command with player choice ────────────────────────
    RATS = {
        "barkov":       (":)",                                                      "sports/nhl/barky.png"),
        "bobby":        ("BRICK WALL BOB",                                          "sports/nhl/brickwallbob.jpg"),
        "thuggybobby":  (None,                                                      "sports/nhl/bobbyChain.png"),
        "praisebobby":  ("bobby bless",                                             "sports/nhl/stbobby.jpeg"),
        "chucky":       (None,                                                      "sports/nhl/chucky.jpeg"),
        "reino":        ("i love you sam <3",                                       "sports/nhl/reino.png"),
        "ekblad":       ("BOOSTED EKKY",                                            "sports/nhl/ekblad.jpeg"),
        "swaggy":       ("NEVER FORGET",                                            "sports/nhl/buttpuck.mov"),
        "marchand":     ("ALL HAIL THE RAT KING\nPANTHERS LEGEND AND FUTURE HALL OF FAMER BRADLEY MARCHAND", "sports/nhl/marchand.png"),
        "drunkmarchand":("BRAD MF MARCHAND",                                        "sports/nhl/drunkMarchand.jpg"),
        "benny":        (None,                                                      "sports/nhl/benny.jpeg"),
        "eetu":         (None,                                                      "sports/nhl/eetu.png"),
        "gaddy":        ("HEY SIRI PLAY SICKO MODE",                               "sports/nhl/gadjo.jpg"),
        "sethjones":    ("SETH MF JONES",                                           "sports/nhl/sethjones.jpeg"),
        "lundy":        ("lundy a mf shooter fr",                                   "sports/nhl/lundell.png"),
        "forsling":     (None,                                                      "sports/nhl/forsling.png"),
        "jesper":       ("average jesper boqvist moment",                           "sports/nhl/jesper.png"),
        "schmidty":     ("NATE THE GREAT",                                          "sports/nhl/nateSchmidt.png"),
    }

    @cats_group.command(name="rats", description="Florida Panthers player pics")
    @app_commands.describe(player="which rat")
    @app_commands.choices(player=[
        app_commands.Choice(name="Barkov",            value="barkov"),
        app_commands.Choice(name="Bobrovsky",         value="bobby"),
        app_commands.Choice(name="Bobrovsky (iced)",  value="thuggybobby"),
        app_commands.Choice(name="Bobrovsky (saint)", value="praisebobby"),
        app_commands.Choice(name="Tkachuk",           value="chucky"),
        app_commands.Choice(name="Reinhart",          value="reino"),
        app_commands.Choice(name="Ekblad",            value="ekblad"),
        app_commands.Choice(name="Verhaeghe (swaggy)", value="swaggy"),
        app_commands.Choice(name="Marchand",          value="marchand"),
        app_commands.Choice(name="Marchand (drunk)",  value="drunkmarchand"),
        app_commands.Choice(name="Bennett",           value="benny"),
        app_commands.Choice(name="Luostarinen",       value="eetu"),
        app_commands.Choice(name="Gagnier",           value="gaddy"),
        app_commands.Choice(name="Seth Jones",        value="sethjones"),
        app_commands.Choice(name="Lundell",           value="lundy"),
        app_commands.Choice(name="Forsling",          value="forsling"),
        app_commands.Choice(name="Boqvist",           value="jesper"),
        app_commands.Choice(name="Nate Schmidt",      value="schmidty"),
    ])
    async def cats_rats(interaction: discord.Interaction, player: app_commands.Choice[str]):
        key = player.value
        text, relpath = RATS[key]
        filepath = os.path.join(op, relpath)
        if text:
            await _defer(interaction)
            await _send(interaction, text, file=discord.File(filepath))
        else:
            await interaction.response.send_message(file=discord.File(filepath))

    @cats_group.command(name="pantr", description="pantr hands")
    async def pantr(interaction: discord.Interaction):
        await interaction.response.send_message(
            file=discord.File(os.path.join(op, "sports/nhl/pantrHands.jpeg")))

    @cats_group.command(name="kodak", description="Kodak")
    async def kodak(interaction: discord.Interaction):
        await interaction.response.send_message(
            file=discord.File(os.path.join(op, "sports/nhl/kodak.jpg")))

    tree.add_command(cats_group)




    # ─────────────────────────────────────────────────────────────────────────
    # NHL GROUP  /nhl <subcommand>  (league-wide schedule)
    # ─────────────────────────────────────────────────────────────────────────
    nhl_group = app_commands.Group(name="nhl", description="NHL schedule & scores", guild_ids=[guild.id])

    @nhl_group.command(name="today", description="NHL games today")
    async def nhl_today(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "nhlToday.py"))
        csv = os.path.join(op, "sports/nhl/gamesToday.csv")
        if not os.path.exists(csv):
            await _send(interaction, "no hockey today :(")
            return
        df  = pd.read_csv(csv)
        emb = discord.Embed(title="🏒 Today's NHL Matchups", color=0x3498db)
        emb.set_thumbnail(url="attachment://nhl.png")
        for _, row in df.iterrows():
            emb.add_field(name=row["matchup"], value=str(row["time"]), inline=False)
        logo_path = os.path.expanduser("~/discordBot/stickers/nhl.png")
        await interaction.followup.send(embed=emb, file=discord.File(logo_path, filename="nhl.png"))

    @nhl_group.command(name="tomorrow", description="NHL games tomorrow")
    async def nhl_tomorrow(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "nhlTomorrow.py"))
        csv = os.path.join(op, "sports/nhl/gamesTomorrow.csv")
        if not os.path.exists(csv):
            await _send(interaction, "no hockey tomorrow :(")
            return
        df  = pd.read_csv(csv)
        emb = discord.Embed(title="🏒 Tomorrow's NHL Matchups", color=0x3498db)
        emb.set_thumbnail(url="attachment://nhl.png")
        for _, row in df.iterrows():
            emb.add_field(name=row["matchup"], value=str(row["time"]), inline=False)
        logo_path = os.path.expanduser("~/discordBot/stickers/nhl.png")
        await interaction.followup.send(embed=emb, file=discord.File(logo_path, filename="nhl.png"))

    @nhl_group.command(name="standings", description="NHL standings by conference")
    async def nhl_standings(interaction: discord.Interaction):
        await _defer(interaction)
        import aiohttp
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get("https://site.api.espn.com/apis/v2/sports/hockey/nhl/standings",
                                  timeout=aiohttp.ClientTimeout(total=10)) as r:
                    if r.status != 200:
                        raise RuntimeError(f"ESPN returned {r.status}")
                    data = await r.json()
        except Exception as ex:
            await _send(interaction, f"Could not fetch NHL standings: {ex}")
            return
        conferences = data.get("children", [])
        embeds = []
        for conf in conferences:
            conf_name = conf.get("name", "Conference")
            entries   = conf.get("standings", {}).get("entries", [])
            # Sort by points desc, then wins desc
            entries.sort(key=lambda e: (
                -float(next((s["value"] for s in e.get("stats", []) if s["name"] == "points"), 0)),
                -float(next((s["value"] for s in e.get("stats", []) if s["name"] == "wins"), 0)),
            ))
            emb = discord.Embed(title=f"🏒 NHL - {conf_name}", color=0x000000)
            emb.set_thumbnail(url="https://a.espncdn.com/i/teamlogos/leagues/500/nhl.png")
            lines = []
            for i, e in enumerate(entries, 1):
                team   = e.get("team", {})
                abbr   = team.get("abbreviation", "?")
                stats  = {s["name"]: s.get("value", s.get("displayValue", "?")) for s in e.get("stats", [])}
                w      = int(stats.get("wins", 0))
                l      = int(stats.get("losses", 0))
                otl    = int(stats.get("otLosses", 0))
                pts    = int(stats.get("points", 0))
                gb     = stats.get("gamesBehind", "-")
                streak = next((s["displayValue"] for s in e.get("stats", []) if s["name"] == "streak"), "")
                rec    = f"{w}-{l}-{otl}"
                gb_str = f"  GB:{gb}" if str(gb) not in ("-", "", "0", "0.0") else ""
                streak_str = f"  {streak}" if streak else ""
                lines.append(f"`{i:>2}.` **{abbr}**  {rec}  **{pts}pts**{gb_str}{streak_str}")
            emb.add_field(name="\u200b", value="\n".join(lines), inline=False)
            embeds.append(emb)
        if embeds:
            await _send(interaction, embeds=embeds)
        else:
            await _send(interaction, "No NHL standings data available.")

    tree.add_command(nhl_group)

    # ─────────────────────────────────────────────────────────────────────────
    # NFL GROUP  /nfl <subcommand>
    # ─────────────────────────────────────────────────────────────────────────
    nfl_group = app_commands.Group(name="nfl", description="NFL commands", guild_ids=[guild.id])

    def _build_nfl_embed(df, title, color, footer):
        # BUG FIX (Aug 4 2026): df.iloc[0] crashed with IndexError when the
        # CSV had 0 rows (confirmed via bot.log: /jags next crashed this way -
        # happens when the R fetcher (nextJagua.R/nextNFL.R) runs before the
        # season schedule has a row for the team's next game, e.g. deep
        # offseason gap between the schedule release and this being called).
        # Degrade gracefully instead of throwing CommandInvokeError.
        if df.empty:
            return None
        row = df.iloc[0]
        away, home = row["away_team"], row["home_team"]
        matchup = f"{away} ({row['away_moneyline']}) @ {home} ({row['home_moneyline']})"
        spread  = f"{away}: {row['away_spread_odds']} | {home}: {row['home_spread_odds']}"
        ou      = f"Under: {row['under_odds']} | Over: {row['over_odds']}"
        emb = discord.Embed(title=title.format(**row), description=f"**{matchup}**", color=color)
        emb.add_field(name="📅 When",  value=f"{row['gameday']} at {row['gametime']}", inline=True)
        emb.add_field(name="🏟️ Where", value=row["stadium"], inline=True)
        emb.add_field(name="",         value="", inline=False)
        emb.add_field(name=f"🎲 Betting Spread: {row['spread_line']}", value=spread, inline=True)
        emb.add_field(name=f"Total O/U: {row['total_line']}",          value=ou,     inline=True)
        emb.set_footer(text=footer)
        return emb

    @nfl_group.command(name="nextgame", description="next NFL game")
    async def nfl_nextgame(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "nextNFL.R"))
        csv = os.path.join(op, "sports/nfl/nextGame.csv")
        if not os.path.exists(csv):
            await _send(interaction, "couldn't find game info :(", ephemeral=True); return
        emb = _build_nfl_embed(
            pd.read_csv(csv),
            title="🏈 {daysUntil} Days Until Next NFL Game",
            color=0x013369, footer="source: i know ball",
        )
        if emb is None:
            await _send(interaction, "couldn't find game info :(", ephemeral=True); return
        await _send(interaction, embed=emb)

    _NFL_SEASON_LABEL = {1: "Preseason", 2: "Regular Season", 3: "Postseason"}

    async def _fetch_nfl_scoreboard(date_str: str):
        """Return list of ESPN event dicts for the given YYYYMMDD date, or []."""
        import aiohttp
        url = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get(url, params={"dates": date_str}, timeout=aiohttp.ClientTimeout(total=10)) as r:
                    if r.status != 200:
                        return []
                    data = await r.json()
            return data.get("events", [])
        except Exception:
            return []

    def _build_nfl_scoreboard_embed(events, title, thumb_url="attachment://nfl.png"):
        emb = discord.Embed(title=title, color=0x013369)
        emb.set_thumbnail(url=thumb_url)
        for ev in events:
            comp = ev.get("competitions", [{}])[0]
            competitors = comp.get("competitors", [])
            away = next((c for c in competitors if c.get("homeAway") == "away"), {})
            home = next((c for c in competitors if c.get("homeAway") == "home"), {})
            away_name = away.get("team", {}).get("abbreviation", "?")
            home_name = home.get("team", {}).get("abbreviation", "?")

            status = comp.get("status", {}).get("type", {})
            state  = status.get("state", "pre")
            season_type = ev.get("season", {}).get("type")
            season_label = _NFL_SEASON_LABEL.get(season_type, "")

            venue = comp.get("venue", {}).get("fullName", "")

            if state == "post":
                a_score = away.get("score", "?")
                h_score = home.get("score", "?")
                a_win = " 🏆" if away.get("winner") else ""
                h_win = " 🏆" if home.get("winner") else ""
                value = f"**{away_name} {a_score}{a_win} - {home_name} {h_score}{h_win}**\n*Final"
                if venue:
                    value += f" • {venue}"
                value += "*"
            elif state == "in":
                a_score = away.get("score", "0")
                h_score = home.get("score", "0")
                clock = status.get("shortDetail", "")
                value = f"🔴 **{away_name} {a_score} - {home_name} {h_score}**\n*{clock}*"
            else:
                detail = status.get("shortDetail", "")
                odds_list = comp.get("odds", [])
                odds_str = ""
                if odds_list:
                    o = odds_list[0]
                    parts = []
                    if o.get("details"):
                        parts.append(o["details"])
                    if o.get("overUnder"):
                        parts.append(f"O/U {o['overUnder']}")
                    if parts:
                        odds_str = "  •  " + "  ".join(parts)
                value = f"*{detail}*"
                if venue:
                    value += f" • {venue}"
                value += odds_str

            name = f"{away_name} @ {home_name}"
            if season_label and season_label != "Regular Season":
                name += f"  [{season_label}]"
            emb.add_field(name=name, value=value, inline=False)
        return emb

    @nfl_group.command(name="today", description="NFL games today (incl. preseason)")
    async def nfl_today(interaction: discord.Interaction):
        await _defer(interaction)
        import datetime as _dt, pytz
        eastern = pytz.timezone("America/New_York")
        now_et  = _dt.datetime.now(_dt.timezone.utc).astimezone(eastern)
        date_str = now_et.strftime("%Y%m%d")
        events = await _fetch_nfl_scoreboard(date_str)
        if not events:
            await _send(interaction, "no NFL games today :(")
            return
        today_str = now_et.strftime("%B %d, %Y")
        emb = _build_nfl_scoreboard_embed(events, f"🏈 NFL Games - {today_str}")
        emb.set_footer(text="source: i know ball")
        logo_path = os.path.expanduser("~/discordBot/stickers/nfl.png")
        await interaction.followup.send(embed=emb, file=discord.File(logo_path, filename="nfl.png"))

    @nfl_group.command(name="tomorrow", description="NFL games tomorrow (incl. preseason)")
    async def nfl_tomorrow(interaction: discord.Interaction):
        await _defer(interaction)
        import datetime as _dt, pytz
        eastern = pytz.timezone("America/New_York")
        tomorrow_et = _dt.datetime.now(_dt.timezone.utc).astimezone(eastern) + _dt.timedelta(days=1)
        date_str = tomorrow_et.strftime("%Y%m%d")
        events = await _fetch_nfl_scoreboard(date_str)
        if not events:
            await _send(interaction, "no NFL games tomorrow :(")
            return
        tomorrow_str = tomorrow_et.strftime("%B %d, %Y")
        emb = _build_nfl_scoreboard_embed(events, f"🏈 NFL Games - {tomorrow_str}")
        emb.set_footer(text="source: i know ball")
        logo_path = os.path.expanduser("~/discordBot/stickers/nfl.png")
        await interaction.followup.send(embed=emb, file=discord.File(logo_path, filename="nfl.png"))

    @nfl_group.command(name="wr", description="top WR targets this szn")
    async def nfl_wr(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "targetShare.R"))
        await _send(interaction, "here are the top targets",
                    file=discord.File(os.path.join(op, "sports/nfl/tgtShr.png")))

    @nfl_group.command(name="fantasyscoreboard", description="fantasy football scoreboard")
    async def nfl_fsb(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "dynProj.py"))
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "scorekeepe.R"))
        await _send(interaction, "ball don't lie",
                    file=discord.File(os.path.join(op, "sports/nfl/fantasyScoreboard.png")))

    @nfl_group.command(name="epamap", description="mean EPA map by team")
    async def nfl_epamap(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "epaMap.R"))
        await _send(interaction, file=discord.File(os.path.join(op, "sports/nfl/epaMap.png")))

    @nfl_group.command(name="room40points", description="room 40 fantasy points map")
    async def nfl_room40points(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "room40map.R"))
        await _send(interaction, file=discord.File(os.path.join(op, "sports/nfl/room40map.png")))

    @nfl_group.command(name="fantasyfreeagent", description="Room 40 free agents: mean vs volatility of fantasy pts/game, colored by Sharpe")
    @app_commands.describe(position="Position scope", season="Season year (default: current)",
                            top="Max players to plot by total season points (default 40)")
    @app_commands.choices(position=[
        app_commands.Choice(name="QB", value="qb"),
        app_commands.Choice(name="RB", value="rb"),
        app_commands.Choice(name="WR", value="wr"),
        app_commands.Choice(name="TE", value="te"),
        app_commands.Choice(name="FLEX (RB/WR/TE)", value="flex"),
        app_commands.Choice(name="Kicker", value="k"),
        app_commands.Choice(name="D/ST", value="dst"),
    ])
    async def nfl_fantasyfreeagent(interaction: discord.Interaction,
                                    position: app_commands.Choice[str],
                                    season: int = None,
                                    top: int = 40):
        await _defer(interaction)
        try:
            scope = position.value
            yr = str(season) if season else ""
            top_n = str(max(1, min(top, 150)))

            fa_result = await asyncio.to_thread(
                _run, PYTHON, os.path.join(pp, "nflFreeAgents.py"), scope
            )
            if fa_result.returncode != 0:
                err = (fa_result.stderr or fa_result.stdout or "no output")[-500:]
                await _send(interaction, f"\u274c couldn't fetch free agents\n```{err}```", ephemeral=True)
                return

            fa_csv = os.path.join(op, f"sports/nfl/fantasy/free_agents_{scope}.csv")
            out_png = os.path.join(op, f"sports/nfl/fantasy/free_agent_risk_{scope}.png")
            r_result = await asyncio.to_thread(
                lambda: __import__("subprocess").run(
                    ["Rscript", os.path.join(rp, "nflFreeAgentRisk.R"), scope, fa_csv, out_png, yr, top_n],
                    capture_output=True, text=True, timeout=180
                )
            )
            if r_result.returncode != 0 or not os.path.exists(out_png):
                err = (r_result.stderr or r_result.stdout or "no output")[-500:]
                await _send(interaction, f"\u274c Free agent risk plot failed\n```{err}```", ephemeral=True)
                return
            await _send(interaction, file=discord.File(out_png))
        except Exception as e:
            await _send(interaction, f"\u274c error: {e}", ephemeral=True)

    @nfl_group.command(name="teamrisk", description="Room 40 team roster: mean vs volatility of fantasy pts/game, by position")
    @app_commands.describe(team="Room 40 team name (default: your team, drunken sailors)",
                            season="Season year (default: current)")
    async def nfl_teamrisk(interaction: discord.Interaction,
                            team: str = "drunken sailors",
                            season: int = None):
        await _defer(interaction)
        try:
            yr = str(season) if season else ""

            roster_result = await asyncio.to_thread(
                _run, PYTHON, os.path.join(pp, "nflTeamRosterRisk.py"), team
            )
            if roster_result.returncode != 0:
                err = (roster_result.stderr or roster_result.stdout or "no output")[-500:]
                await _send(interaction, f"\u274c couldn't fetch team roster\n```{err}```", ephemeral=True)
                return

            stdout = roster_result.stdout or ""
            roster_csv = None
            team_name = team
            for line in stdout.splitlines():
                if line.startswith("OUT_PATH="):
                    roster_csv = line.split("=", 1)[1].strip()
                elif line.startswith("TEAM_NAME="):
                    team_name = line.split("=", 1)[1].strip()
            if not roster_csv:
                await _send(interaction, f"\u274c couldn't resolve team roster output path\n```{stdout[-500:]}```", ephemeral=True)
                return

            slug = re.sub(r"[^a-z0-9]+", "_", team_name.lower()).strip("_")
            out_png = os.path.join(op, f"sports/nfl/fantasy/team_roster_risk_{slug}.png")
            r_result = await asyncio.to_thread(
                lambda: __import__("subprocess").run(
                    ["Rscript", os.path.join(rp, "nflTeamRosterRisk.R"), roster_csv, out_png, team_name, yr],
                    capture_output=True, text=True, timeout=180
                )
            )
            if r_result.returncode != 0 or not os.path.exists(out_png):
                err = (r_result.stderr or r_result.stdout or "no output")[-500:]
                await _send(interaction, f"\u274c Team risk plot failed\n```{err}```", ephemeral=True)
                return
            await _send(interaction, file=discord.File(out_png))
        except Exception as e:
            await _send(interaction, f"\u274c error: {e}", ephemeral=True)

    @nfl_group.command(name="amonra", description="I RUN THIS SHIT")
    async def nfl_amonra(interaction: discord.Interaction):
        await _defer(interaction)
        await _send(interaction, "I RUN THIS SHIT")
        await _send(interaction, file=discord.File(os.path.join(op, "sports/nfl/amonRa.mov")))

    @nfl_group.command(name="standings", description="NFL standings by conference")
    async def nfl_standings(interaction: discord.Interaction):
        await _defer(interaction)
        import aiohttp
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get("https://site.api.espn.com/apis/v2/sports/football/nfl/standings",
                                  timeout=aiohttp.ClientTimeout(total=10)) as r:
                    if r.status != 200:
                        raise RuntimeError(f"ESPN returned {r.status}")
                    data = await r.json()
        except Exception as ex:
            await _send(interaction, f"Could not fetch NFL standings: {ex}")
            return
        conferences = data.get("children", [])
        embeds = []
        for conf in conferences:
            conf_name = conf.get("name", "Conference")
            entries   = conf.get("standings", {}).get("entries", [])
            entries.sort(key=lambda e: (
                -float(next((s["value"] for s in e.get("stats", []) if s["name"] == "wins"), 0)),
                float(next((s["value"] for s in e.get("stats", []) if s["name"] == "losses"), 0)),
            ))
            emb = discord.Embed(title=f"🏈 NFL - {conf_name}", color=0x013369)
            emb.set_thumbnail(url="https://a.espncdn.com/i/teamlogos/leagues/500/nfl.png")
            lines = []
            for i, e in enumerate(entries, 1):
                team   = e.get("team", {})
                abbr   = team.get("abbreviation", "?")
                stats  = {s["name"]: s.get("value", s.get("displayValue", "?")) for s in e.get("stats", [])}
                w      = int(stats.get("wins", 0))
                l      = int(stats.get("losses", 0))
                t      = int(stats.get("ties", 0))
                pf     = int(stats.get("pointsFor", 0))
                pa     = int(stats.get("pointsAgainst", 0))
                streak = next((s["displayValue"] for s in e.get("stats", []) if s["name"] == "streak"), "")
                div_rec = next((s["displayValue"] for s in e.get("stats", []) if s["name"] == "divisionRecord"), "")
                rec    = f"{w}-{l}" + (f"-{t}" if t else "")
                streak_str = f"  {streak}" if streak else ""
                div_str = f"  div:{div_rec}" if div_rec else ""
                lines.append(f"`{i:>2}.` **{abbr}**  {rec}  {pf}/{pa}{streak_str}{div_str}")
            emb.add_field(name="\u200b", value="\n".join(lines), inline=False)
            embeds.append(emb)
        if embeds:
            await _send(interaction, embeds=embeds)
        else:
            await _send(interaction, "No NFL standings data available.")

    @nfl_group.command(name="wrstats", description="Advanced WR receiving stats - separation, YAC over expected (WR only)")
    @app_commands.describe(season="Season year (default: latest)", player="Optional: filter to a specific player")
    async def nfl_wrstats(interaction: discord.Interaction, season: int = None, player: str = None):
        await _defer(interaction)
        try:
            yr = str(season) if season else ""
            plr = player.strip() if player else ""
            cmd_args = [os.path.join(rp, "nflWrStats.R")]
            if yr:
                cmd_args.append(yr)
            if plr:
                if not yr:
                    # R script reads args positionally; must pass season before player
                    import subprocess as _sp
                    latest = _sp.run(["Rscript", "-e", "suppressPackageStartupMessages({library(nflreadr)}); cat(get_latest_season())"],
                                     capture_output=True, text=True, timeout=15).stdout.strip()
                    cmd_args.append(latest if latest else "2025")
                cmd_args.append(plr)
            result = await asyncio.to_thread(
                lambda: __import__("subprocess").run(
                    ["Rscript"] + cmd_args,
                    capture_output=True, text=True, timeout=90
                )
            )
            out_png = os.path.join(op, "sports/nfl/nflWrStats.png")
            if result.returncode == 2:
                err_line = next((l for l in result.stderr.splitlines() if "not found" in l.lower()), "Player not found.")
                await _send(interaction, f"\u274c {err_line}", ephemeral=True); return
            if result.returncode != 0 or not os.path.exists(out_png):
                err = result.stderr[-400:] if result.stderr else "no output"
                await _send(interaction, f"\u274c WR stats failed\n```{err}```", ephemeral=True); return
            label = season or "latest"
            subtitle = f" - {player}" if player else ""
            await _send(interaction,
                        f"**{label} NFL Advanced Receiving - WR{subtitle}**\nSeparation vs YAC Over Expected | bubble size = targets | color = Rec EPA | min 30 targets",
                        file=discord.File(out_png))
        except Exception as e:
            await _send(interaction, f"\u274c error: {e}", ephemeral=True)

    @nfl_group.command(name="testats", description="Advanced TE receiving stats - separation, YAC over expected (TE only)")
    @app_commands.describe(season="Season year (default: latest)", player="Optional: filter to a specific player")
    async def nfl_testats(interaction: discord.Interaction, season: int = None, player: str = None):
        await _defer(interaction)
        try:
            yr = str(season) if season else ""
            plr = player.strip() if player else ""
            cmd_args = [os.path.join(rp, "nflTeStats.R")]
            if yr:
                cmd_args.append(yr)
            if plr:
                if not yr:
                    # R script reads args positionally; must pass season before player
                    import subprocess as _sp
                    latest = _sp.run(["Rscript", "-e", "suppressPackageStartupMessages({library(nflreadr)}); cat(get_latest_season())"],
                                     capture_output=True, text=True, timeout=15).stdout.strip()
                    cmd_args.append(latest if latest else "2025")
                cmd_args.append(plr)
            result = await asyncio.to_thread(
                lambda: __import__("subprocess").run(
                    ["Rscript"] + cmd_args,
                    capture_output=True, text=True, timeout=90
                )
            )
            out_png = os.path.join(op, "sports/nfl/nflTeStats.png")
            if result.returncode == 2:
                err_line = next((l for l in result.stderr.splitlines() if "not found" in l.lower()), "Player not found.")
                await _send(interaction, f"\u274c {err_line}", ephemeral=True); return
            if result.returncode != 0 or not os.path.exists(out_png):
                err = result.stderr[-400:] if result.stderr else "no output"
                await _send(interaction, f"\u274c TE stats failed\n```{err}```", ephemeral=True); return
            label = season or "latest"
            subtitle = f" - {player}" if player else ""
            await _send(interaction,
                        f"**{label} NFL Advanced Receiving - TE{subtitle}**\nSeparation vs YAC Over Expected | bubble size = targets | color = Rec EPA | min 20 targets",
                        file=discord.File(out_png))
        except Exception as e:
            await _send(interaction, f"\u274c error: {e}", ephemeral=True)

    @nfl_group.command(name="rbstats", description="Advanced RB rushing stats - rush yards over expected, efficiency")
    @app_commands.describe(season="Season year (default: latest)", player="Optional: filter to a specific player")
    async def nfl_rbstats(interaction: discord.Interaction, season: int = None, player: str = None):
        await _defer(interaction)
        try:
            yr = str(season) if season else ""
            plr = player.strip() if player else ""
            cmd_args = [os.path.join(rp, "nflRbStats.R")]
            if yr:
                cmd_args.append(yr)
            if plr:
                if not yr:
                    # R script reads args positionally; must pass season before player
                    import subprocess as _sp
                    latest = _sp.run(["Rscript", "-e", "suppressPackageStartupMessages({library(nflreadr)}); cat(get_latest_season())"],
                                     capture_output=True, text=True, timeout=15).stdout.strip()
                    cmd_args.append(latest if latest else "2025")
                cmd_args.append(plr)
            result = await asyncio.to_thread(
                lambda: __import__("subprocess").run(
                    ["Rscript"] + cmd_args,
                    capture_output=True, text=True, timeout=90
                )
            )
            out_png = os.path.join(op, "sports/nfl/nflRbStats.png")
            if result.returncode == 2:
                err_line = next((l for l in result.stderr.splitlines() if "not found" in l.lower()), "Player not found.")
                await _send(interaction, f"\u274c {err_line}", ephemeral=True); return
            if result.returncode != 0 or not os.path.exists(out_png):
                err = result.stderr[-400:] if result.stderr else "no output"
                await _send(interaction, f"\u274c RB stats failed\n```{err}```", ephemeral=True); return
            label = season or "latest"
            subtitle = f" - {player}" if player else ""
            await _send(interaction,
                        f"**{label} NFL Advanced Rushing - RB{subtitle}**\nNGS Efficiency vs Rush Yards Over Expected per Carry | bubble = carries | min 50 att",
                        file=discord.File(out_png))
        except Exception as e:
            await _send(interaction, f"\u274c error: {e}", ephemeral=True)

    @nfl_group.command(name="qbstats", description="Advanced QB passing stats - CPOE, aggressiveness, EPA")
    @app_commands.describe(season="Season year (default: latest)", player="Optional: filter to a specific player")
    async def nfl_qbstats(interaction: discord.Interaction, season: int = None, player: str = None):
        await _defer(interaction)
        try:
            yr = str(season) if season else ""
            plr = player.strip() if player else ""
            cmd_args = [os.path.join(rp, "nflQbStats.R")]
            if yr:
                cmd_args.append(yr)
            if plr:
                if not yr:
                    # R script reads args positionally; must pass season before player
                    import subprocess as _sp
                    latest = _sp.run(["Rscript", "-e", "suppressPackageStartupMessages({library(nflreadr)}); cat(get_latest_season())"],
                                     capture_output=True, text=True, timeout=15).stdout.strip()
                    cmd_args.append(latest if latest else "2025")
                cmd_args.append(plr)
            result = await asyncio.to_thread(
                lambda: __import__("subprocess").run(
                    ["Rscript"] + cmd_args,
                    capture_output=True, text=True, timeout=90
                )
            )
            out_png = os.path.join(op, "sports/nfl/nflQbStats.png")
            if result.returncode == 2:
                err_line = next((l for l in result.stderr.splitlines() if "not found" in l.lower()), "Player not found.")
                await _send(interaction, f"\u274c {err_line}", ephemeral=True); return
            if result.returncode != 0 or not os.path.exists(out_png):
                err = result.stderr[-400:] if result.stderr else "no output"
                await _send(interaction, f"\u274c QB stats failed\n```{err}```", ephemeral=True); return
            label = season or "latest"
            subtitle = f" - {player}" if player else ""
            await _send(interaction,
                        f"**{label} NFL Advanced Passing - QB{subtitle}**\nAggressiveness % vs Completion % Above Expected | bubble = attempts | min 100 att",
                        file=discord.File(out_png))
        except Exception as e:
            await _send(interaction, f"\u274c error: {e}", ephemeral=True)

    @nfl_group.command(name="olstats", description="Advanced OL blocking stats - pressure rate vs sack rate")
    @app_commands.describe(season="Season year (default: latest)",
                            scope="Individual OL players (default) or whole teams",
                            player="Optional: filter to a specific player (scope=player) or team abbr e.g. JAX (scope=team)")
    @app_commands.choices(scope=[
        app_commands.Choice(name="Players", value="player"),
        app_commands.Choice(name="Teams", value="team"),
    ])
    async def nfl_olstats(interaction: discord.Interaction, season: int = None, scope: str = "player", player: str = None):
        await _defer(interaction)
        try:
            yr = str(season) if season else ""
            plr = player.strip() if player else ""
            team_mode = scope == "team"
            cmd_args = [os.path.join(rp, "nflOlStats.R"), yr, scope]
            if plr:
                cmd_args.append(plr)
            result = await asyncio.to_thread(
                lambda: __import__("subprocess").run(
                    ["Rscript"] + cmd_args,
                    capture_output=True, text=True, timeout=120
                )
            )
            out_png = os.path.join(op, f"sports/nfl/nflOlStats{'Team' if team_mode else ''}.png")
            if result.returncode == 2:
                err_line = next((l for l in result.stderr.splitlines() if "not found" in l.lower()), "Player/team not found.")
                await _send(interaction, f"\u274c {err_line}", ephemeral=True); return
            if result.returncode != 0 or not os.path.exists(out_png):
                err = result.stderr[-400:] if result.stderr else "no output"
                await _send(interaction, f"\u274c OL stats failed\n```{err}```", ephemeral=True); return
            label = season or "latest"
            subtitle = f" - {plr}" if plr else ""
            entity = "Team" if team_mode else "OL"
            min_note = "min 150 pass snaps" if team_mode else "min 150 pass snaps"
            bubble_note = "bubble = team pass snaps" if team_mode else "bubble = pass snaps"
            await _send(interaction,
                        f"**{label} NFL Advanced Blocking - {entity}{subtitle}**\nPressure Rate vs Sack Rate | axes inverted (top-right = elite) | {bubble_note} | {min_note}",
                        file=discord.File(out_png))
        except Exception as e:
            await _send(interaction, f"\u274c error: {e}", ephemeral=True)

    @nfl_group.command(name="penalties", description="Penalty scatter - # penalties vs yards lost, colored by cumulative EPA cost")
    @app_commands.describe(season="Season year (default: latest)",
                            scope="Team totals (default) or individual players")
    @app_commands.choices(scope=[
        app_commands.Choice(name="Teams", value="team"),
        app_commands.Choice(name="Players", value="player"),
    ])
    async def nfl_penalties(interaction: discord.Interaction, season: int = None, scope: str = "team"):
        await _defer(interaction)
        try:
            yr = str(season) if season else ""
            team_mode = scope == "team"
            cmd_args = [os.path.join(rp, "nflPenalties.R"), yr, scope]
            result = await asyncio.to_thread(
                lambda: __import__("subprocess").run(
                    ["Rscript"] + cmd_args,
                    capture_output=True, text=True, timeout=180
                )
            )
            out_png = os.path.join(op, f"sports/nfl/nflPenalties{'Team' if team_mode else 'Player'}.png")
            if result.returncode != 0 or not os.path.exists(out_png):
                err = result.stderr[-400:] if result.stderr else "no output"
                await _send(interaction, f"\u274c Penalties chart failed\n```{err}```", ephemeral=True); return
            await _send(interaction, file=discord.File(out_png))
        except Exception as e:
            await _send(interaction, f"\u274c error: {e}", ephemeral=True)

    @nfl_group.command(name="runradars", description="Run-direction sonar/radar charts per team (volume + avg yards)")
    @app_commands.describe(season="Season year (default: latest)")
    async def nfl_runradars(interaction: discord.Interaction, season: int = None):
        await _defer(interaction)
        try:
            yr = str(season) if season else ""
            cmd_args = [os.path.join(rp, "nflRunRadars.R")]
            if yr:
                cmd_args.append(yr)
            result = await asyncio.to_thread(
                lambda: __import__("subprocess").run(
                    ["Rscript"] + cmd_args,
                    capture_output=True, text=True, timeout=240
                )
            )
            out_png = os.path.join(op, "sports/nfl/nflRunRadars.png")
            if result.returncode != 0 or not os.path.exists(out_png):
                err = result.stderr[-400:] if result.stderr else "no output"
                await _send(interaction, f"\u274c Run radars failed\n```{err}```", ephemeral=True); return
            await _send(interaction, file=discord.File(out_png))
        except Exception as e:
            await _send(interaction, f"\u274c error: {e}", ephemeral=True)

    @nfl_group.command(name="playcall", description="Play-by-play scatter: yards to end zone vs point diff, run/pass, sized by yards gained")
    @app_commands.describe(season="Season year (default: latest)")
    async def nfl_playcall(interaction: discord.Interaction, season: int = None):
        await _defer(interaction)
        try:
            yr = str(season) if season else ""
            cmd_args = [os.path.join(rp, "nflPbpScatter.R")]
            if yr:
                cmd_args.append(yr)
            result = await asyncio.to_thread(
                lambda: __import__("subprocess").run(
                    ["Rscript"] + cmd_args,
                    capture_output=True, text=True, timeout=240
                )
            )
            out_png = os.path.join(op, "sports/nfl/nflPbpScatter.png")
            if result.returncode != 0 or not os.path.exists(out_png):
                err = result.stderr[-400:] if result.stderr else "no output"
                await _send(interaction, f"\u274c Play call scatter failed\n```{err}```", ephemeral=True); return
            await _send(interaction, file=discord.File(out_png))
        except Exception as e:
            await _send(interaction, f"\u274c error: {e}", ephemeral=True)

    # ── /nfl bets ─────────────────────────────────────────────────────────────
    # HardRock Bet +EV monitor (read-only, no wagers placed). Runs
    # hardrockEV.py fresh each call, picks the highest-EV rows from whichever
    # market has a real fair-probability model (espn_bpi / draftkings_devig /
    # sleeper_poisson -- see that script's docstring for what each means and
    # what's deliberately left unmodeled), and posts them as an embed.
    # scope="today" filters to games kicking off on the current ET calendar
    # day (hardrockEV.py's matchTime column is UTC+10 -- isportgenius's own
    # server tz -- so it's converted to UTC then to America/New_York before
    # comparing dates); scope="week" (default) keeps the prior no-filter
    # behavior, i.e. every game in whatever week hardrockEV.py scraped.
    @nfl_group.command(name="bets", description="Top +EV bets on HardRock Bet's current NFL slate (research only, no wagers placed)")
    @app_commands.describe(count="How many bets to show (default 5, max 10)",
                            scope="today's games only, or the whole current NFL week (default)")
    @app_commands.choices(scope=[
        app_commands.Choice(name="Today", value="today"),
        app_commands.Choice(name="This Week", value="week"),
    ])
    async def nfl_bets(interaction: discord.Interaction, count: int = 5, scope: str = "week"):
        await _defer(interaction)
        count = min(max(count, 1), 10)
        try:
            proc = await asyncio.create_subprocess_exec(
                PYTHON, os.path.join(pp, "hardrockEV.py"),
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=120)
            except asyncio.TimeoutError:
                proc.kill()
                await _send(interaction, "HardRock scrape timed out.", ephemeral=True); return
            if proc.returncode != 0:
                await _send(interaction, f"❌ scrape failed:\n```{stderr.decode()[-500:]}```", ephemeral=True); return

            betting_dir = os.path.join(op, "sports/nfl/betting")
            csvs = sorted(
                (f for f in os.listdir(betting_dir) if f.startswith("hardrock_ev_") and f.endswith(".csv")),
                reverse=True,
            )
            if not csvs:
                await _send(interaction, "No hardrock_ev CSV was produced.", ephemeral=True); return
            df = pd.read_csv(os.path.join(betting_dir, csvs[0]))

            scope_label = "Today"
            if scope == "today":
                import pytz
                eastern = pytz.timezone("America/New_York")
                today_et = datetime.now(pytz.utc).astimezone(eastern).date()

                def _kicks_off_today(match_time_str):
                    try:
                        naive = datetime.strptime(str(match_time_str), "%Y-%m-%d %H:%M:%S")
                        utc_dt = (naive - timedelta(hours=10)).replace(tzinfo=pytz.utc)
                        return utc_dt.astimezone(eastern).date() == today_et
                    except (ValueError, TypeError):
                        return False

                df = df[df["matchTime"].apply(_kicks_off_today)]
                if df.empty:
                    await _send(interaction, "No NFL games today on HardRock's slate.")
                    return
            else:
                scope_label = "This Week"

            all_pos = df[df["expectedValue"] > 0]
            if "clvGate" in df.columns:
                pos_ev = all_pos[all_pos["clvGate"] == "PASS"]
            else:
                pos_ev = all_pos
            n_gated_out = len(all_pos) - len(pos_ev)
            pos_ev = pos_ev.sort_values("expectedValue", ascending=False).head(count)
            if pos_ev.empty:
                await _send(interaction, f"No +EV bets passed the CLV gate for {scope_label.lower()} "
                                         f"({n_gated_out} +EV rows are in buckets with no proven closing-line value).")
                return

            model_labels = {
                "espn_bpi": "ESPN BPI model",
                "draftkings_devig": "vs. DraftKings",
                "sleeper_poisson": "Sleeper proj (Poisson)",
            }
            emb = discord.Embed(
                title=f"🏈 Top {len(pos_ev)} +EV Bets — HardRock Bet NFL ({scope_label})",
                description="Research snapshot only — no wagers placed. EV = modeled profit per $1 staked.",
                color=0x013369,
            )
            for i, (_, r) in enumerate(pos_ev.iterrows(), 1):
                model_tag = model_labels.get(r["modelStatus"], r["modelStatus"])
                emb.add_field(
                    name=f"{i}. {r['betDescription']}  ({int(r['payout']):+d})",
                    value=(f"{r['nflGame']}\n"
                           f"Confidence: {r['confidence']:.1f}% | EV: +${r['expectedValue']:.2f} per $1 | {model_tag}"),
                    inline=False,
                )
            emb.set_footer(text=f"CLV-gated: only buckets with proven closing-line value (n>=50, t>=2). "
                                f"{n_gated_out} +EV rows hidden by the gate.")
            await _send(interaction, embed=emb)
        except Exception as e:
            await _send(interaction, f"❌ error: {e}", ephemeral=True)

    tree.add_command(nfl_group)

    # ─────────────────────────────────────────────────────────────────────────
    # JAGS GROUP  /jags <subcommand>
    # ─────────────────────────────────────────────────────────────────────────
    jags_group = app_commands.Group(name="jags", description="Jacksonville Jaguars", guild_ids=[guild.id])

    @jags_group.command(name="next", description="next Jaguars game")
    async def jags_next(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "nextJagua.R"))
        csv = os.path.join(op, "sports/nfl/nextJags.csv")
        if not os.path.exists(csv):
            await _send(interaction, "couldn't find game info 😔", ephemeral=True); return
        emb = _build_nfl_embed(
            pd.read_csv(csv),
            title="🏈 {daysUntil} Days Until Next Jacksonville Jaguars Game",
            color=0x006778, footer="duval bangem westside jville",
        )
        if emb is None:
            await _send(interaction, "couldn't find game info 😔", ephemeral=True); return
        await _send(interaction, embed=emb)

    @jags_group.command(name="today", description="i just wanna party with you <3")
    async def jags_today(interaction: discord.Interaction):
        await interaction.response.send_message(
            "i just wanna party with you <3",
            file=discord.File(os.path.join(op, "sports/nfl/jagsParty.mov")))

    @jags_group.command(name="takemyenergy", description="༼ つ ◕◕ ༽つ TAKE MY ENERGY")
    async def jags_energy(interaction: discord.Interaction):
        await _quick(interaction, "༼ つ ◕◕ ༽つ JACKSONVILLE JAGUARS TAKE MY ENERGY ༼ つ ◕◕ ༽つ")

    @jags_group.command(name="win", description="jags win!")
    async def jags_win(interaction: discord.Interaction):
        await _defer(interaction)
        await _send(interaction, "how do the jags taste with my balls on your face")
        await _send(interaction, file=discord.File(os.path.join(op, "sports/nfl/catnip.mov")))
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "jagsOpponent.R"))
        csv = os.path.join(op, "sports/nfl/jagsOpponent.csv")
        opponent_nick = None
        if os.path.exists(csv):
            odf = pd.read_csv(csv)
            if not odf.empty and pd.notna(odf.iloc[0]["opponent_nick"]):
                opponent_nick = odf.iloc[0]["opponent_nick"]
        if opponent_nick:
            await _send(interaction, f"smoking big {opponent_nick} pack")

    @jags_group.command(name="howbout", description="how bout them jags")
    async def jags_howbout(interaction: discord.Interaction):
        await _defer(interaction)
        lines = [
            "howbout them jaguars!",
            "richard \"i dont watch the games\" sherman come out and play you pussy ass bitch",
            "all them bronco fans who were talking shit - talk that shit now",
            "i'm generational",
            "i went in to denver who was supposed to have the best defense in the league, i carved them up.",
            "i'm FUCKING balling.",
            "sean payton's bountygate 2 incentives didnt work.",
            "i took out my meat - you know what he had to say about that?",
            "*digest it, umm, cant spit it out, you gotta swallow it*",
            "thats right, swallow it like a good girl. small market this dick bitch.",
            "bo nix? more like nose dick.",
            "their fans really thought he was better than me? denver fans? stupid as fuck. must be that thin air.",
            "this is my league now.",
            "we got the coach of the year, the mvp, the comeback player of the year, the best defense in the league, the best offense, the best wide receivers.",
            "the best tight end second only to my wife.",
            "the best fans.",
            "well some of them stupid as fuck - im talking to you doodoodrew and all them haters.",
            "if you ever talked shit about me or my team, you're titans fans now.",
            "dont be celebrating you heard my boy walker.",
            "choke job stroud tried his best to lose.",
            "fuckin idiots really thought that bum ass bitch was better than me?",
            "...",
            "gives great dome though...",
            "anyways i'm going into indy next week to play grandpa rivers.",
            "sorry to disappoint the wish-he-was-brady-bunch.",
            "tell them kids you coach to do their best richard sherman impression next week and dont watch.",
        ]
        for line in lines:
            await _send(interaction, line)
            await asyncio.sleep(2)
        await _send(interaction, file=discord.File(os.path.join(op, "sports/nfl/howBout.mov")))

    tree.add_command(jags_group)

    # ─────────────────────────────────────────────────────────────────────────
    # NBA GROUP  /nba <subcommand>
    # ─────────────────────────────────────────────────────────────────────────
    nba_group = app_commands.Group(name="nba", description="NBA commands", guild_ids=[guild.id])

    @nba_group.command(name="today", description="NBA games today")
    async def nba_today(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "nbaToday.py"))
        csv_today = os.path.join(op, "sports/nba/gamesToday.csv")
        if not os.path.exists(csv_today):
            await _send(interaction, "no hoops today :("); return
        today_df = pd.read_csv(csv_today)
        live_scores = {}
        csv_live = os.path.join(op, "sports/nba/liveScoreboard.csv")
        if os.path.exists(csv_live) and os.path.getsize(csv_live) > 0:
            live_df = pd.read_csv(csv_live)
            live_df = live_df[live_df["game_status"] == 2]
            for _, row in live_df.iterrows():
                abbr = str(row["TEAM_ABBREVIATION"]).strip()
                live_scores[abbr] = {
                    "pts":    int(row["PTS"]) if pd.notna(row["PTS"]) else 0,
                    "status": str(row["game_status_text"]).strip(),
                }
        emb = discord.Embed(title="🏀 Today's NBA Games", color=0x3498db)
        for _, row in today_df.iterrows():
            emb.add_field(name=row["matchup"], value=str(row["time"]), inline=False)
        emb.set_thumbnail(url="attachment://nba.png")
        logo_path = os.path.expanduser("~/discordBot/stickers/nba.png")
        await interaction.followup.send(embed=emb, file=discord.File(logo_path, filename="nba.png"))

    @nba_group.command(name="tomorrow", description="NBA games tomorrow")
    async def nba_tomorrow(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "nbaTomorrow.py"))
        csv = os.path.join(op, "sports/nba/gamesTomorrow.csv")
        if not os.path.exists(csv):
            await _send(interaction, "no hoops tomorrow :("); return
        df  = pd.read_csv(csv)
        if df.empty:
            await _send(interaction, "no hoops tomorrow :("); return
        emb = discord.Embed(title="🏀 Tomorrow's NBA Matchups", color=0x3498db)
        for _, row in df.iterrows():
            emb.add_field(name=row["matchup"], value=str(row["time"]), inline=False)
        await _send(interaction, embed=emb)

    @nba_group.command(name="standings", description="NBA standings by conference")
    async def nba_standings(interaction: discord.Interaction):
        await _defer(interaction)
        import aiohttp
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get("https://site.api.espn.com/apis/v2/sports/basketball/nba/standings",
                                  timeout=aiohttp.ClientTimeout(total=10)) as r:
                    if r.status != 200:
                        raise RuntimeError(f"ESPN returned {r.status}")
                    data = await r.json()
        except Exception as ex:
            await _send(interaction, f"Could not fetch NBA standings: {ex}")
            return
        conferences = data.get("children", [])
        embeds = []
        for conf in conferences:
            conf_name = conf.get("name", "Conference")
            entries   = conf.get("standings", {}).get("entries", [])
            entries.sort(key=lambda e: (
                -float(next((s["value"] for s in e.get("stats", []) if s["name"] == "wins"), 0)),
                float(next((s["value"] for s in e.get("stats", []) if s["name"] == "losses"), 0)),
            ))
            emb = discord.Embed(title=f"🏀 NBA - {conf_name}", color=0x1D428A)
            emb.set_thumbnail(url="https://a.espncdn.com/i/teamlogos/leagues/500/nba.png")
            lines = []
            for i, e in enumerate(entries, 1):
                team   = e.get("team", {})
                abbr   = team.get("abbreviation", "?")
                stats  = {s["name"]: s.get("value", s.get("displayValue", "?")) for s in e.get("stats", [])}
                w      = int(stats.get("wins", 0))
                l      = int(stats.get("losses", 0))
                pct    = f"{stats.get('winPercent', 0):.3f}".lstrip("0") or ".000"
                gb     = stats.get("gamesBehind", "-")
                streak = next((s["displayValue"] for s in e.get("stats", []) if s["name"] == "streak"), "")
                gb_str = f"  GB:{gb}" if str(gb) not in ("-", "", "0", "0.0") else ""
                streak_str = f"  {streak}" if streak else ""
                lines.append(f"`{i:>2}.` **{abbr}**  {w}-{l}  {pct}{gb_str}{streak_str}")
            emb.add_field(name="\u200b", value="\n".join(lines), inline=False)
            embeds.append(emb)
        if embeds:
            await _send(interaction, embeds=embeds)
        else:
            await _send(interaction, "No NBA standings data available.")

    tree.add_command(nba_group)

    # ─────────────────────────────────────────────────────────────────────────
    # MAGIC GROUP  /magic <subcommand>
    # ─────────────────────────────────────────────────────────────────────────   
    magic_group = app_commands.Group(name="magic", description="Orlando Magic", guild_ids=[guild.id])

    @magic_group.command(name="takemyenergy", description="༼ つ ◕◕ ༽つ TAKE MY ENERGY")
    async def magic_energy(interaction: discord.Interaction):
        await _quick(interaction, "༼ つ ◕◕ ༽つ ORLANDO MAGIC TAKE MY ENERGY ༼ つ ◕◕ ༽つ")

    tree.add_command(magic_group)

    # ─────────────────────────────────────────────────────────────────────────
    # PGA GROUP  /pga <subcommand>
    # ─────────────────────────────────────────────────────────────────────────
    pga_group = app_commands.Group(name="pga", description="PGA Tour golf", guild_ids=[guild.id])

    def _fetch_pga_data():
        subprocess.run([PYTHON, os.path.join(pp, "pgaLeaderboard.py")],
                    check=False, timeout=30)
        tourn_csv = os.path.join(op, "sports/pga/tournament.csv")
        lb_csv    = os.path.join(op, "sports/pga/leaderboard.csv")
        if not os.path.exists(tourn_csv) or not os.path.exists(lb_csv):
            return None, None
        t  = pd.read_csv(tourn_csv)
        lb = pd.read_csv(lb_csv)
        if t.empty or lb.empty or not t.iloc[0].get("name"):
            return None, None
        return t.iloc[0], lb

    @pga_group.command(name="tournament", description="live leaderboard for the current PGA tournament")
    async def pga_tournament(interaction: discord.Interaction):
        await _defer(interaction)
        t, lb = await asyncio.to_thread(_fetch_pga_data)
        if t is None:
            await _send(interaction, "⛳ no PGA tournament in progress right now")
            return

        detail = str(t.get("detail") or t.get("status") or "").strip()
        status = str(t.get("status") or "").strip()
        course = t.get("course", "")
        city   = t.get("city", "")
        state  = t.get("state", "")
        location_parts = [x for x in [course, city, state]
                        if x and str(x).strip() and str(x).strip().lower() != "nan"]
        location_line = "  -  ".join(location_parts)

        desc = f"{location_line}\n*{detail}*".strip() if location_line else f"*{detail}*"
        emb = discord.Embed(
            title=f"⛳ {t['name']}",
            description=desc,
            color=0x2E7D32,
        )
        emb.set_thumbnail(url="attachment://pga.png")

        # check if tournament has actual scores yet
        real_scores = lb[
            lb["score"].notna() &
            (lb["score"].astype(str).str.strip() != "-") &
            (lb["score"].astype(str).str.strip() != "–")
        ] if not lb.empty else pd.DataFrame()

        if not real_scores.empty:
            for i, (_, row) in enumerate(real_scores.iterrows(), start=1):
                pos   = str(row.get("position", "")).strip()
                name  = str(row.get("name", "-"))
                score = str(row.get("score", "-"))
                today = str(row.get("today", "")).strip()
                thru  = str(row.get("thru", "")).strip()

                parts = [f"**{score}**"]
                if today and today not in ("-", "–", "nan", ""):
                    parts.append(f"today: {today}")
                if thru and thru not in ("-", "–", "nan", ""):
                    parts.append(f"thru {thru}")

                label = f"{pos} {name}" if pos and pos not in ("-", "–", "nan") else f"{i}. {name}"
                emb.add_field(name=label, value="  ".join(parts), inline=False)
        else:
            # scheduled or between rounds - show tee time info if available
            emb.add_field(
                name="📅 Status",
                value=detail if detail else "Scheduled - tee times not yet posted",
                inline=False,
            )
            if not lb.empty:
                # show field (players with names even if no scores)
                emb.add_field(
                    name=f"👥 Field ({len(lb)} players)",
                    value=", ".join(lb["name"].head(10).tolist()) + ("..." if len(lb) > 10 else ""),
                    inline=False,
                )

        logo_path = os.path.expanduser("~/discordBot/stickers/pga.png")
        await interaction.followup.send(embed=emb, file=discord.File(logo_path, filename="pga.png"))

    @pga_group.command(name="standings", description="PGA Tour season standings - FedEx Cup points")
    async def pga_standings(interaction: discord.Interaction):
        await _defer(interaction)

        def _fetch_standings():
            subprocess.run([PYTHON, os.path.join(pp, "pgaSeasonStandings.py")],
                        check=False, timeout=20)
            csv_path = os.path.join(op, "sports/pga/season_standings.csv")
            if not os.path.exists(csv_path):
                return None
            return pd.read_csv(csv_path)

        df = await asyncio.to_thread(_fetch_standings)
        if df is None or df.empty:
            await _send(interaction, "⛳ couldn't fetch PGA season standings right now")
            return

        import datetime as _dt
        year = _dt.date.today().year
        emb = discord.Embed(
            title=f"⛳ PGA Tour {year} Season Standings",
            description="FedEx Cup Points",
            color=0x2E7D32,
        )
        emb.set_thumbnail(url="attachment://pga.png")

        medals = ["🥇","🥈","🥉"]
        for _, row in df.iterrows():
            rank  = int(row["rank"])
            name  = str(row["name"])
            pts   = str(row["fedex_pts"])
            earn  = str(row["earnings"])
            avg   = str(row["scoring_avg"])
            wins  = str(row["wins"])
            top10 = str(row["top10s"])

            prefix = medals[rank-1] if rank <= 3 else f"{rank}."
            val = f"**{pts} pts** - {earn}"
            if avg and avg != "-":
                val += f" - avg {avg}"
            if wins and wins not in ("0", "-"):
                val += f" - {wins}W"
            if top10 and top10 not in ("0", "-"):
                val += f" / {top10} top10s"

            emb.add_field(name=f"{prefix} {name}", value=val, inline=False)

        logo_path = os.path.expanduser("~/discordBot/stickers/pga.png")
        await interaction.followup.send(embed=emb, file=discord.File(logo_path, filename="pga.png"))

    tree.add_command(pga_group)

    # ─────────────────────────────────────────────────────────────────────────
    # /ball  -  all sports today in one message
    # ─────────────────────────────────────────────────────────────────────────
    async def _post_ball(send_func, is_tomorrow: bool):
        """Build and post the /ball multi-sport digest.

        send_func(content=None, **kwargs) must behave like _send/channel.send
        (accepts embed=, embeds=, file=). Used both by the /ball slash command
        (wraps _send(interaction, ...)) and the scheduled 9am ET morning post
        (wraps channel.send) so the two paths share one implementation.
        """
        import aiohttp, datetime as _dt, pytz
        from bs4 import BeautifulSoup

        day_label   = "Tomorrow" if is_tomorrow else "Today"
        eastern     = pytz.timezone("America/New_York")

        # ── helpers for inline async fetches ────────────────────────────────
        async def _fetch_ufc_event():
            """Return the next upcoming UFC event dict from ESPN, or None."""
            today  = _dt.date.today()
            future = today + _dt.timedelta(days=120)
            url = (
                f"https://site.api.espn.com/apis/site/v2/sports/mma/ufc/scoreboard"
                f"?dates={today.strftime('%Y%m%d')}-{future.strftime('%Y%m%d')}"
            )
            last_err = None
            for attempt in range(2):  # one retry - concurrent /ball load can cause transient timeouts
                try:
                    async with aiohttp.ClientSession() as s:
                        async with s.get(url, timeout=aiohttp.ClientTimeout(total=15)) as r:
                            if r.status != 200:
                                last_err = f"HTTP {r.status}"
                                continue
                            data = await r.json()
                    for ev in data.get("events", []):
                        stype = ev.get("status", {}).get("type", {}).get("name", "")
                        if stype not in ("STATUS_FINAL", "STATUS_POSTPONED"):
                            return ev
                    return None  # fetch succeeded, just no upcoming event
                except Exception as ex:
                    last_err = repr(ex)
                    continue
            print(f"[ball/_fetch_ufc_event] failed after retry: {last_err}", flush=True)
            return None

        async def _fetch_wc_today(date_str: str):
            """Return list of WC match dicts for the given YYYYMMDD date, or []."""
            url = "https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.world/scoreboard"
            try:
                async with aiohttp.ClientSession() as s:
                    async with s.get(url, params={"dates": date_str}, timeout=aiohttp.ClientTimeout(total=10)) as r:
                        if r.status != 200:
                            return []
                        data = await r.json()
                return data.get("events", [])
            except Exception:
                return []

        async def _fetch_epl_today(date_str: str):
            """Return list of Premier League match dicts for the given YYYYMMDD date, or [].""" 
            url = "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/scoreboard"
            try:
                async with aiohttp.ClientSession() as s:
                    async with s.get(url, params={"dates": date_str}, timeout=aiohttp.ClientTimeout(total=10)) as r:
                        if r.status != 200:
                            return []
                        data = await r.json()
                return data.get("events", [])
            except Exception:
                return []

        async def _fetch_mls_today(date_str: str):
            """Return list of MLS match dicts for the given YYYYMMDD date, or [].""" 
            url = "https://site.api.espn.com/apis/site/v2/sports/soccer/usa.1/scoreboard"
            try:
                async with aiohttp.ClientSession() as s:
                    async with s.get(url, params={"dates": date_str}, timeout=aiohttp.ClientTimeout(total=10)) as r:
                        if r.status != 200:
                            return []
                        data = await r.json()
                return data.get("events", [])
            except Exception:
                return []

        async def _fetch_ucl_today(date_str: str):
            """Return list of UEFA Champions League match dicts for the given YYYYMMDD date, or [].""" 
            url = "https://site.api.espn.com/apis/site/v2/sports/soccer/uefa.champions/scoreboard"
            try:
                async with aiohttp.ClientSession() as s:
                    async with s.get(url, params={"dates": date_str}, timeout=aiohttp.ClientTimeout(total=10)) as r:
                        if r.status != 200:
                            return []
                        data = await r.json()
                return data.get("events", [])
            except Exception:
                return []

        async def _fetch_cfb_today(date_str: str):
            """Return list of Top-25 (AP curated rank) FBS college football game
            dicts for the given YYYYMMDD date, or []. groups=80 restricts to FBS
            so garbage/exhibition games from lower divisions don't leak in.

            This payload runs ~800KB-900KB on a busy Saturday (vs ~5KB for the
            NFL scoreboard fetched in the same gather()), and it races alongside
            4 CPU-bound subprocess calls (nhl/mlb/pga/nba *Today.py via
            asyncio.to_thread) plus ~9 other concurrent fetches. On the Pi that
            combo can blow past a short timeout on a loaded morning, so this
            needs more headroom than the other /ball fetches and must log on
            failure instead of silently returning [] (bit us Oct 2026 - CFB
            section just vanished from the post with zero trace in the logs).

            IMPORTANT: ESPN's `dates` param only filters to that single day
            while the season is in regular-season mode. The instant the season
            flips to Postseason/Bowls (mid-Dec), `dates=YYYYMMDD` with
            groups=80 is silently ignored server-side and the endpoint returns
            EVERY remaining bowl game through the natty (confirmed by querying
            Dec 12 2026 vs Dec 13 2026 and getting byte-identical ~47-game
            payloads spanning Dec 15-Jan 26). Since playoff teams are ranked,
            the Top-25 filter below used to still find matches and silently
            post weeks of future bowl games mislabeled as "Today" (bit us Dec
            2026 - opposite failure mode of the Oct 2026 bug: section wasn't
            missing, it was wrong). So we re-filter events to the requested
            Eastern-calendar date ourselves instead of trusting the API."""
            url = "https://site.api.espn.com/apis/site/v2/sports/football/college-football/scoreboard"
            try:
                async with aiohttp.ClientSession() as s:
                    async with s.get(
                        url,
                        params={"dates": date_str, "groups": "80", "limit": "200"},
                        timeout=aiohttp.ClientTimeout(total=20),
                    ) as r:
                        if r.status != 200:
                            print(f"[ball] CFB fetch non-200 status: {r.status}", flush=True)
                            return []
                        data = await r.json()
                events = data.get("events", [])
                try:
                    target_date = _dt.datetime.strptime(date_str, "%Y%m%d").date()
                except ValueError:
                    target_date = None
                ranked = []
                for ev in events:
                    if target_date is not None:
                        raw_date = ev.get("date", "")
                        try:
                            ev_utc = _dt.datetime.strptime(raw_date, "%Y-%m-%dT%H:%MZ").replace(tzinfo=pytz.utc)
                            ev_date_et = ev_utc.astimezone(eastern).date()
                        except ValueError:
                            ev_date_et = None
                        if ev_date_et != target_date:
                            continue
                    comps = ev.get("competitions", [])
                    if not comps:
                        continue
                    competitors = comps[0].get("competitors", [])
                    if any(
                        int(c.get("curatedRank", {}).get("current", 99) or 99) <= 25
                        for c in competitors
                    ):
                        ranked.append(ev)
                return ranked
            except Exception as e:
                print(f"[ball] CFB fetch failed: {type(e).__name__}: {e}", flush=True)
                return []

        async def _fetch_f1_event():
            """Return next upcoming F1 race dict from jolpica, or None."""
            try:
                async with aiohttp.ClientSession(headers={"User-Agent": "Mozilla/5.0"}) as s:
                    async with s.get("https://api.jolpi.ca/ergast/f1/current/next.json",
                                     timeout=aiohttp.ClientTimeout(total=10)) as r:
                        if r.status != 200:
                            return None
                        data = await r.json()
                races = data.get("MRData", {}).get("RaceTable", {}).get("Races", [])
                return races[0] if races else None
            except Exception:
                return None

        async def _fetch_nascar_next():
            """Return next upcoming NASCAR Cup race dict from Fox Sports, or None."""
            import calendar as _cal
            _FOX_KEY = "jE7yBJVRNAwdDesMgTzTXUUSx1It41Fq"
            today = _dt.date.today()
            # Check this month and next two months
            months_to_check = []
            for offset in range(3):
                d = (today.replace(day=1) + _dt.timedelta(days=32 * offset))
                months_to_check.append(d.strftime("%Y%m"))
            try:
                async with aiohttp.ClientSession(headers={"User-Agent": "Mozilla/5.0"}) as s:
                    for ym in months_to_check:
                        url = (f"https://api.foxsports.com/bifrost/v1/nascar/league"
                               f"/scores-segment/{ym}?groupId=2&apikey={_FOX_KEY}")
                        async with s.get(url, timeout=aiohttp.ClientTimeout(total=8)) as r:
                            if r.status != 200:
                                continue
                            data = await r.json()
                        for sec in data.get("sectionList", []):
                            for ev in sec.get("events", []):
                                # eventStatus: 1=live, 2=upcoming, 3=final
                                if ev.get("eventStatus") in (1, 2):
                                    ev_date_str = ev.get("eventTime", "")[:10]
                                    try:
                                        ev_date = _dt.date.fromisoformat(ev_date_str)
                                        if ev_date >= today:
                                            return ev
                                    except Exception:
                                        return ev
            except Exception:
                pass
            return None

        async def _fetch_mlb_asg():
            """Return MLB All-Star Game info dict {date: iso, venue: str} for the
            current season, or None. Home Run Derby is always the night before."""
            year = _dt.date.today().year
            url = (
                f"https://statsapi.mlb.com/api/v1/schedule"
                f"?sportId=1&gameTypes=A&season={year}"
            )
            try:
                async with aiohttp.ClientSession(headers={"User-Agent": "discordBot/1.0"}) as s:
                    async with s.get(url, timeout=aiohttp.ClientTimeout(total=10)) as r:
                        if r.status != 200:
                            return None
                        data = await r.json()
                for d in data.get("dates", []):
                    for g in d.get("games", []):
                        if g.get("gameType") == "A":
                            return {
                                "date": g.get("gameDate", ""),
                                "venue": g.get("venue", {}).get("name", ""),
                                "description": g.get("description", "MLB All-Star Game"),
                            }
            except Exception:
                pass
            return None

        def _soccer_safe_get(d, *keys, default=""):
            """Walk a chain of dict.get() calls, tolerating ESPN returning an
            explicit null for an intermediate key (plain dict.get(k, {}) only
            falls back to {} when the key is ABSENT, not when it's present
            with value None - that's what crashed /ball on Dec 2 2026 when
            ESPN's EPL odds payload had "odds": [None])."""
            for k in keys:
                if not isinstance(d, dict):
                    return default
                d = d.get(k)
            return d if d is not None else default

        def _build_soccer_embed(events, title, color, thumb_url, sep=" @ "):
            """Build a discord.Embed for a list of ESPN soccer scoreboard events, or None if empty."""
            if not events:
                return None
            emb = discord.Embed(title=title, color=color)
            emb.set_thumbnail(url=thumb_url)
            for ev in events:
                try:
                    comps = ev.get("competitions", [])
                    if not comps:
                        continue
                    c = comps[0]
                    competitors = c.get("competitors", [])
                    status_type = ev.get("status", {}).get("type", {})
                    status_name = status_type.get("name", "")
                    status_detail = status_type.get("detail", status_type.get("shortDetail", ""))
                    clock = ev.get("status", {}).get("displayClock", "")

                    away_comp, home_comp = None, None
                    for comp in competitors:
                        if comp.get("homeAway") == "away":
                            away_comp = comp
                        else:
                            home_comp = comp
                    if not away_comp or not home_comp:
                        teams  = [comp.get("team", {}).get("shortDisplayName", "?") for comp in competitors]
                        scores = [comp.get("score", "") for comp in competitors]
                        away_name_s = teams[0] if teams else "?"
                        home_name_s = teams[1] if len(teams) > 1 else "?"
                    else:
                        away_name_s = away_comp.get("team", {}).get("shortDisplayName", "?")
                        home_name_s = home_comp.get("team", {}).get("shortDisplayName", "?")
                        scores = [away_comp.get("score", ""), home_comp.get("score", "")]

                    matchup = f"{away_name_s}{sep}{home_name_s}"

                    is_live  = status_name in ("STATUS_IN_PROGRESS", "STATUS_HALFTIME")
                    is_final = status_name in ("STATUS_FINAL", "STATUS_FULL_TIME", "STATUS_POSTPONED")

                    if is_live or is_final:
                        score_str = f"{scores[0]} - {scores[1]}" if all(str(s) != "" for s in scores) else "? - ?"
                        suffix = f"  ({clock})" if is_live and clock and clock != "0'" else ("  (FT)" if is_final else "")
                        val = f"🔴 {score_str}{suffix}" if is_live else f"✅ {score_str}  (FT)"
                    else:
                        val = status_detail or "TBD"

                        # odds_list entries can be a bare `None` (ESPN sends
                        # "odds": [null] for some fixtures) - filter those out
                        # before indexing, or o.get(...) below raises
                        # AttributeError and kills the whole /ball post.
                        odds_list = [o for o in (c.get("odds") or []) if isinstance(o, dict)]
                        if odds_list:
                            o = odds_list[0]
                            ml  = _soccer_safe_get(o, "moneyline", default={}) or {}
                            ps  = _soccer_safe_get(o, "pointSpread", default={}) or {}
                            tot = _soccer_safe_get(o, "total", default={}) or {}

                            away_ml  = _soccer_safe_get(ml, "away", "close", "odds")
                            home_ml  = _soccer_safe_get(ml, "home", "close", "odds")
                            draw_ml  = _soccer_safe_get(ml, "draw", "close", "odds") or str(_soccer_safe_get(o, "drawOdds", "moneyLine"))

                            away_spread  = _soccer_safe_get(ps, "away", "close", "line")
                            away_sp_odds = _soccer_safe_get(ps, "away", "close", "odds")
                            home_spread  = _soccer_safe_get(ps, "home", "close", "line")
                            home_sp_odds = _soccer_safe_get(ps, "home", "close", "odds")

                            ou_line  = _soccer_safe_get(tot, "over", "close", "line")
                            ou_over  = _soccer_safe_get(tot, "over", "close", "odds")
                            ou_under = _soccer_safe_get(tot, "under", "close", "odds")

                            lines = []
                            if away_ml and home_ml:
                                draw_str = f"  Draw {draw_ml}" if draw_ml else ""
                                lines.append(f"ML: {away_name_s} {away_ml} / {home_name_s} {home_ml}{draw_str}")
                            if away_spread and home_spread:
                                lines.append(f"Spread: {away_name_s} {away_spread} ({away_sp_odds}) / {home_name_s} {home_spread} ({home_sp_odds})")
                            if ou_line and ou_over:
                                lines.append(f"O/U: {ou_line} (o {ou_over} / u {ou_under})")

                            if lines:
                                val += "\n" + "\n".join(lines)

                    venue_str = c.get("venue", {}).get("fullName", "")
                    if venue_str:
                        val += f"\n📍 {venue_str}"

                    emb.add_field(name=matchup, value=val, inline=False)
                except Exception as e:
                    # one malformed event (bad odds payload, missing field,
                    # etc.) must never take down the rest of /ball - log and
                    # skip just this game instead (bit us Dec 2026 - ESPN's
                    # "odds": [null] on an EPL fixture raised unguarded and
                    # aborted the whole post, so NBA/NHL/MLB - already built
                    # earlier - never got sent either).
                    print(f"[ball] soccer event skipped ({title}): {type(e).__name__}: {e}", flush=True)
                    continue
            return emb

        def _build_cfb_embed(events, title):
            """Build a single compact discord.Embed listing Top-25 CFB games
            (one line per game, not one embed per game - CFB has way too many
            games on a Saturday to give each its own embed like soccer)."""
            if not events:
                return None

            def _rank(c):
                rk = c.get("curatedRank", {}).get("current", 99) or 99
                try:
                    return int(rk)
                except (ValueError, TypeError):
                    return 99

            def _start_time(ev):
                return ev.get("date", "")

            lines = []
            for ev in sorted(events, key=_start_time):
                comp = ev.get("competitions", [{}])[0]
                competitors = comp.get("competitors", [])
                away_comp, home_comp = None, None
                for c in competitors:
                    if c.get("homeAway") == "away":
                        away_comp = c
                    else:
                        home_comp = c
                if not away_comp or not home_comp:
                    continue

                def _label(c):
                    rk = _rank(c)
                    name = c.get("team", {}).get("shortDisplayName", "?")
                    return f"#{rk} {name}" if rk <= 25 else name

                away_name = _label(away_comp)
                home_name = _label(home_comp)

                status_type = ev.get("status", {}).get("type", {})
                status_name = status_type.get("name", "")
                status_detail = status_type.get("shortDetail", status_type.get("detail", "TBD"))
                is_live = status_name in ("STATUS_IN_PROGRESS", "STATUS_HALFTIME", "STATUS_END_PERIOD")
                is_final = status_name == "STATUS_FINAL"

                if is_live or is_final:
                    scores = [away_comp.get("score", ""), home_comp.get("score", "")]
                    score_str = f"{scores[0]}-{scores[1]}" if all(str(s) != "" for s in scores) else "?-?"
                    clock = ev.get("status", {}).get("displayClock", "")
                    suffix = f" ({clock})" if is_live and clock else (" (Final)" if is_final else "")
                    emoji = "🔴" if is_live else "✅"
                    lines.append(f"{emoji} **{away_name} @ {home_name}**  {score_str}{suffix}")
                else:
                    lines.append(f"**{away_name} @ {home_name}**  {status_detail}")

            if not lines:
                return None
            emb = discord.Embed(title=title, description="\n".join(lines)[:4096], color=0x8B0000)
            emb.set_thumbnail(url="https://a.espncdn.com/i/teamlogos/leagues/500/ncaa.png")
            return emb

        # ── run all fetches concurrently ─────────────────────────────────────
        target_date = _dt.date.today() + _dt.timedelta(days=1 if is_tomorrow else 0)
        date_str    = target_date.strftime("%Y%m%d")

        if is_tomorrow:
            results = await asyncio.gather(
                asyncio.to_thread(_run, PYTHON,    os.path.join(pp, "nhlTomorrow.py")),
                asyncio.to_thread(_run, PYTHON,    os.path.join(pp, "mlbTomorrow.py")),
                asyncio.to_thread(_run, PYTHON,    os.path.join(pp, "pgaLeaderboard.py")),
                asyncio.to_thread(_run, PYTHON,    os.path.join(pp, "nbaTomorrow.py")),
                _fetch_nfl_scoreboard(date_str),
                _fetch_ufc_event(),
                _fetch_wc_today(date_str),
                _fetch_f1_event(),
                _fetch_nascar_next(),
                _fetch_mlb_asg(),
                _fetch_epl_today(date_str),
                _fetch_mls_today(date_str),
                _fetch_ucl_today(date_str),
                _fetch_cfb_today(date_str),
                return_exceptions=True,
            )
        else:
            results = await asyncio.gather(
                asyncio.to_thread(_run, PYTHON,    os.path.join(pp, "nhlToday.py")),
                asyncio.to_thread(_run, PYTHON,    os.path.join(pp, "mlbToday.py")),
                asyncio.to_thread(_run, PYTHON,    os.path.join(pp, "pgaLeaderboard.py")),
                asyncio.to_thread(_run, PYTHON,    os.path.join(pp, "nbaToday.py")),
                _fetch_nfl_scoreboard(date_str),
                _fetch_ufc_event(),
                _fetch_wc_today(date_str),
                _fetch_f1_event(),
                _fetch_nascar_next(),
                _fetch_mlb_asg(),
                _fetch_epl_today(date_str),
                _fetch_mls_today(date_str),
                _fetch_ucl_today(date_str),
                _fetch_cfb_today(date_str),
                # writes outputs/sports/nfl/gamesToday.csv (used by /game
                # watch's league/game autocomplete - see gameWatch.py).
                # Result unused here, NFL embed above still uses
                # _fetch_nfl_scoreboard's richer event dicts.
                asyncio.to_thread(_run, PYTHON,    os.path.join(pp, "nflToday.py")),
                return_exceptions=True,
            )

        nfl_events   = results[4] if not isinstance(results[4], Exception) else []
        ufc_event    = results[5] if not isinstance(results[5], Exception) else None
        wc_events    = results[6] if not isinstance(results[6], Exception) else []
        f1_race      = results[7] if not isinstance(results[7], Exception) else None
        nascar_event = results[8] if not isinstance(results[8], Exception) else None
        mlb_asg      = results[9] if not isinstance(results[9], Exception) else None
        epl_events   = results[10] if not isinstance(results[10], Exception) else []
        mls_events   = results[11] if not isinstance(results[11], Exception) else []
        ucl_events   = results[12] if not isinstance(results[12], Exception) else []
        cfb_events   = results[13] if not isinstance(results[13], Exception) else []

        embeds = []

        # ── NBA ──────────────────────────────────────────────────────────────
        nba_csv = os.path.join(op, "sports/nba/gamesTomorrow.csv" if is_tomorrow else "sports/nba/gamesToday.csv")
        if os.path.exists(nba_csv) and (time.time() - os.path.getmtime(nba_csv)) < 43200:
            try:
                nba_df = pd.read_csv(nba_csv)
            except Exception:
                nba_df = pd.DataFrame()
            if not nba_df.empty:
                emb = discord.Embed(title=f"🏀 NBA - {day_label}", color=0xC9082A)
                emb.set_thumbnail(url="https://a.espncdn.com/i/teamlogos/leagues/500/nba.png")
                for _, row in nba_df.iterrows():
                    matchup  = str(row["matchup"])
                    time_val = str(row["time"])
                    if not is_tomorrow and " - " in matchup:
                        name_part, score_part = matchup.rsplit(" - ", 1)
                        emb.add_field(name=name_part, value=f"🔴 {score_part}", inline=False)
                    else:
                        emb.add_field(name=matchup, value=time_val, inline=False)
                embeds.append(emb)

        # ── NHL ──────────────────────────────────────────────────────────────
        nhl_csv = os.path.join(op, "sports/nhl/gamesTomorrow.csv" if is_tomorrow else "sports/nhl/gamesToday.csv")
        if os.path.exists(nhl_csv) and (time.time() - os.path.getmtime(nhl_csv)) < 43200:
            try:
                nhl_df = pd.read_csv(nhl_csv)
            except Exception:
                nhl_df = pd.DataFrame()
            if not nhl_df.empty:
                emb = discord.Embed(title=f"🏒 NHL - {day_label}", color=0x000000)
                emb.set_thumbnail(url="https://a.espncdn.com/i/teamlogos/leagues/500/nhl.png")
                for _, row in nhl_df.iterrows():
                    emb.add_field(name=row["matchup"], value=str(row["time"]), inline=False)
                embeds.append(emb)

        # ── MLB ──────────────────────────────────────────────────────────────
        mlb_csv = os.path.join(op, "sports/mlb/gamesTomorrow.csv" if is_tomorrow else "sports/mlb/gamesToday.csv")
        if os.path.exists(mlb_csv) and (time.time() - os.path.getmtime(mlb_csv)) < 43200:
            try:
                mlb_df = pd.read_csv(mlb_csv)
            except Exception:
                mlb_df = pd.DataFrame()
            if not mlb_df.empty:
                emb = discord.Embed(title=f"⚾ MLB - {day_label}", color=0x002D72)
                emb.set_thumbnail(url="https://a.espncdn.com/i/teamlogos/leagues/500/mlb.png")
                for _, row in mlb_df.iterrows():
                    matchup  = str(row["matchup"])
                    time_val = str(row["time"])
                    if not is_tomorrow and "LIVE" in time_val:
                        emb.add_field(name=matchup, value=f"🔴 {time_val}", inline=False)
                    elif not is_tomorrow and "Final" in time_val:
                        emb.add_field(name=matchup, value=f"✅ {time_val}", inline=False)
                    else:
                        emb.add_field(name=matchup, value=time_val, inline=False)
                embeds.append(emb)

        # ── MLB Home Run Derby (night before the All-Star Game) ────────────────
        if mlb_asg and mlb_asg.get("date"):
            try:
                asg_dt_utc = _dt.datetime.fromisoformat(mlb_asg["date"].replace("Z", "+00:00"))
                asg_dt_et  = asg_dt_utc.astimezone(eastern)
                derby_date = asg_dt_et.date() - _dt.timedelta(days=1)
                if derby_date == target_date:
                    emb = discord.Embed(
                        title="💣 MLB Home Run Derby",
                        description=f"*{asg_dt_et.strftime('%A, %B %-d')} - night before the All-Star Game*",
                        color=0x002D72,
                    )
                    emb.set_thumbnail(url="https://a.espncdn.com/i/teamlogos/leagues/500/mlb.png")
                    if mlb_asg.get("venue"):
                        emb.add_field(name="🏟️ Venue", value=mlb_asg["venue"], inline=False)
                    embeds.append(emb)
            except Exception:
                pass

        # ── PGA ──────────────────────────────────────────────────────────────
        tourn_csv = os.path.join(op, "sports/pga/tournament.csv")
        lb_csv    = os.path.join(op, "sports/pga/leaderboard.csv")
        if os.path.exists(tourn_csv) and os.path.exists(lb_csv):
            try:
                t  = pd.read_csv(tourn_csv).iloc[0]
                lb = pd.read_csv(lb_csv)
            except Exception:
                t, lb = None, pd.DataFrame()
            if t is not None and t.get("name") and str(t.get("name","")).strip().lower() not in ("", "nan"):
                status_line = str(t.get("detail") or t.get("status") or "").strip()
                emb = discord.Embed(
                    title=f"⛳ {t['name']}",
                    description=f"*{status_line}*" if status_line else "",
                    color=0x2E7D32,
                )
                emb.set_thumbnail(url="attachment://pga.png")
                # only show leaderboard if there are real scores
                real_scores = lb[lb["score"].notna() & (lb["score"].astype(str) != "-") & (lb["score"].astype(str) != "–")] if not lb.empty else pd.DataFrame()
                if not real_scores.empty:
                    for _, row in real_scores.head(5).iterrows():
                        pos   = str(row.get("position", "")).strip()
                        name  = str(row.get("name", "-"))
                        score = str(row.get("score", "-"))
                        today = str(row.get("today", "")).strip()
                        thru  = str(row.get("thru", "")).strip()
                        label = pos if pos and pos not in ("-", "–", "nan") else ""
                        val_parts = [f"**{score}**"]
                        if today and today not in ("-", "–", "nan", ""):
                            val_parts.append(f"today: {today}")
                        if thru and thru not in ("-", "–", "nan", ""):
                            val_parts.append(f"thru {thru}")
                        emb.add_field(name=f"{label} {name}".strip(), value="  ".join(val_parts), inline=True)
                else:
                    # pre-tournament or no scores yet
                    emb.add_field(name="📅 Tee times", value="Tournament starts soon - no scores yet", inline=False)
                pga_logo = os.path.expanduser("~/discordBot/stickers/pga.png")
                await send_func(embed=emb, file=discord.File(pga_logo, filename="pga.png"))

        # ── NFL ──────────────────────────────────────────────────────────────
        # Uses the ESPN scoreboard for the full day's slate (same fetch as
        # /nfl today|tomorrow). Previously this read nextGame.csv, which
        # nextNFL.R populates with only the single next chronological game
        # league-wide (head(1)) - so /ball showed at most one NFL game even
        # on a full Sunday slate. (fixed Sep 2026)
        # Each sport's embed is built in its own try/except: one bad payload
        # must never take down the others. Before this, a single uncaught
        # exception anywhere after NBA/NHL/MLB in this function (e.g. the
        # EPL odds bug below) killed _post_ball entirely, so embeds already
        # built earlier (NBA/NHL/MLB) - which are only sent in the final
        # batch further down - silently never went out (Dec 2 2026).
        try:
            if nfl_events:
                nfl_emb = _build_nfl_scoreboard_embed(
                    nfl_events, f"🏈 NFL - {day_label}",
                    thumb_url="https://a.espncdn.com/i/teamlogos/leagues/500/nfl.png",
                )
                embeds.append(nfl_emb)
        except Exception as e:
            print(f"[ball] NFL embed failed: {type(e).__name__}: {e}", flush=True)

        # ── College Football (Top 25) ────────────────────────────────────────
        try:
            cfb_emb = _build_cfb_embed(cfb_events, f"🏈 College Football (Top 25) - {day_label}")
            if cfb_emb:
                embeds.append(cfb_emb)
        except Exception as e:
            print(f"[ball] CFB embed failed: {type(e).__name__}: {e}", flush=True)

        # ── World Cup ─────────────────────────────────────────────────────────
        try:
            wc_emb = _build_soccer_embed(
                wc_events, f"🏆 2026 FIFA World Cup - {day_label}", 0x1a6b3a,
                "https://a.espncdn.com/i/leaguelogos/soccer/500-dark/4.png", sep=" vs "
            )
            if wc_emb:
                embeds.append(wc_emb)
        except Exception as e:
            print(f"[ball] World Cup embed failed: {type(e).__name__}: {e}", flush=True)

        # ── Premier League ────────────────────────────────────────────────────
        try:
            epl_emb = _build_soccer_embed(
                epl_events, f"⚽ Premier League - {day_label}", 0x3d195b,
                "https://a.espncdn.com/i/leaguelogos/soccer/500/23.png"
            )
            if epl_emb:
                embeds.append(epl_emb)
        except Exception as e:
            print(f"[ball] EPL embed failed: {type(e).__name__}: {e}", flush=True)

        # ── MLS ───────────────────────────────────────────────────────────────
        try:
            mls_emb = _build_soccer_embed(
                mls_events, f"⚽ MLS - {day_label}", 0x000000,
                "https://a.espncdn.com/i/leaguelogos/soccer/500/19.png"
            )
            if mls_emb:
                embeds.append(mls_emb)
        except Exception as e:
            print(f"[ball] MLS embed failed: {type(e).__name__}: {e}", flush=True)

        # ── UEFA Champions League ────────────────────────────────────────────
        try:
            ucl_emb = _build_soccer_embed(
                ucl_events, f"⚽ Champions League - {day_label}", 0x0e1e5b,
                "https://a.espncdn.com/i/leaguelogos/soccer/500/2.png", sep=" vs "
            )
            if ucl_emb:
                embeds.append(ucl_emb)
        except Exception as e:
            print(f"[ball] UCL embed failed: {type(e).__name__}: {e}", flush=True)

        # ── UFC ───────────────────────────────────────────────────────────────
        if ufc_event:
            event_name = ufc_event.get("name", "UFC Event")
            raw_date   = ufc_event.get("date", "")
            try:
                dt_utc  = _dt.datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
                dt_et   = dt_utc.astimezone(eastern)
                date_str_fmt = dt_et.strftime("%a, %b %-d - %-I:%M %p ET")
            except Exception:
                date_str_fmt = raw_date[:10]

            ev_status = ufc_event.get("status", {}).get("type", {}).get("name", "")
            # Only show UFC if it's today/tomorrow or upcoming within ~7 days
            ev_date = _dt.date.fromisoformat(raw_date[:10]) if raw_date else None
            days_away = (ev_date - target_date).days if ev_date else 999

            if days_away <= (1 if is_tomorrow else 0) or ev_status == "STATUS_IN_PROGRESS":
                comps = ufc_event.get("competitions", [])
                emb = discord.Embed(title=f"🥊 {event_name}", color=0xd4281c)
                emb.set_thumbnail(url="attachment://ufc.png")
                if comps:
                    v = comps[0].get("venue", {})
                    loc = ", ".join(p for p in [v.get("fullName", ""), v.get("address", {}).get("city", "")] if p)
                    geo = comps[0].get("geoBroadcasts", [])
                    broadcast = geo[0].get("media", {}).get("shortName", "TBD") if geo else comps[0].get("broadcast", "TBD")
                    emb.add_field(name="📅 Date", value=date_str_fmt, inline=True)
                    emb.add_field(name="🏟️ Location", value=loc or "TBD", inline=True)
                    emb.add_field(name="📺 Broadcast", value=broadcast, inline=True)
                    # Main event = last competition
                    show = min(len(comps), 3)
                    card_lines = []
                    for i, c in enumerate(reversed(comps[-show:])):
                        fighters = [comp.get("athlete", {}).get("displayName", "?") for comp in c.get("competitors", [])]
                        wt = c.get("type", {}).get("abbreviation", "")
                        prefix = "🔴 MAIN" if i == 0 else ("⚡ CO-MAIN" if i == 1 else "•")
                        card_lines.append(f"{prefix}  {' vs '.join(fighters[:2])}" + (f" ({wt})" if wt else ""))
                    if card_lines:
                        emb.add_field(name="🥋 Main Card", value="\n".join(card_lines), inline=False)
                ufc_logo = os.path.expanduser("~/discordBot/stickers/ufc.png")
                await send_func(embed=emb, file=discord.File(ufc_logo, filename="ufc.png"))

        # ── F1 ────────────────────────────────────────────────────────────────
        if f1_race:
            import pytz as _pytz2
            from datetime import timezone as _tz, timedelta as _td2
            race_name    = f1_race.get("raceName", "F1 Race")
            circuit      = f1_race.get("Circuit", {}).get("circuitName", "?")
            locality     = f1_race.get("Circuit", {}).get("Location", {}).get("locality", "")
            country      = f1_race.get("Circuit", {}).get("Location", {}).get("country", "")
            race_date    = f1_race.get("date", "")
            time_utc_str = f1_race.get("time", "")
            try:
                if time_utc_str:
                    dt_utc = _dt.datetime.strptime(f"{race_date}T{time_utc_str}", "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=_tz.utc)
                    dt_et  = dt_utc.astimezone(_tz(offset=_td2(hours=-4)))
                    race_time_str = dt_et.strftime("%a, %b %-d - %-I:%M %p ET")
                    days_away = (dt_utc.date() - _dt.date.today()).days
                else:
                    dt_date = _dt.datetime.strptime(race_date, "%Y-%m-%d")
                    race_time_str = dt_date.strftime("%a, %b %-d")
                    days_away = (dt_date.date() - _dt.date.today()).days
            except Exception:
                race_time_str = race_date
                days_away = None

            # Only show if race is today, tomorrow, or within the race weekend (7 days)
            if days_away is not None and days_away <= (1 if is_tomorrow else 0):
                flag_map = {
                    "Australia": "🇦🇺", "Bahrain": "🇧🇭", "Saudi Arabia": "🇸🇦",
                    "Japan": "🇯🇵", "China": "🇨🇳", "United States": "🇺🇸",
                    "Italy": "🇮🇹", "Monaco": "🇲🇨", "Canada": "🇨🇦",
                    "Spain": "🇪🇸", "Austria": "🇦🇹", "United Kingdom": "🇬🇧",
                    "Hungary": "🇭🇺", "Belgium": "🇧🇪", "Netherlands": "🇳🇱",
                    "Azerbaijan": "🇦🇿", "Singapore": "🇸🇬", "Mexico": "🇲🇽",
                    "Brazil": "🇧🇷", "Qatar": "🇶🇦", "UAE": "🇦🇪", "Abu Dhabi": "🇦🇪",
                }
                flag = flag_map.get(country, "🏁")
                emb = discord.Embed(
                    title=f"{flag} {race_name}",
                    description=f"**{circuit}** - {locality}, {country}",
                    color=0xe10600,
                )
                emb.add_field(name="🏎️ Race", value=race_time_str, inline=True)
                if days_away is not None:
                    emb.add_field(name="📅 Days away", value=str(days_away), inline=True)
                emb.set_thumbnail(url="attachment://f1.png")
                f1_logo = os.path.expanduser("~/discordBot/stickers/f1.png")
                await send_func(embed=emb, file=discord.File(f1_logo, filename="f1.png"))

        # ── NASCAR ────────────────────────────────────────────────────────────
        if nascar_event:
            ev_time_str  = nascar_event.get("eventTime", "")
            ev_title     = nascar_event.get("title", "NASCAR Race")
            ev_track     = nascar_event.get("subtitle", "")
            ev_location  = nascar_event.get("subtitle2", "")
            ev_tv        = nascar_event.get("tvStation", "")
            ev_status    = nascar_event.get("eventStatus", 2)
            try:
                dt_utc   = _dt.datetime.fromisoformat(ev_time_str.replace("Z", "+00:00"))
                dt_et    = dt_utc.astimezone(eastern)
                ev_date  = dt_et.date()
                time_fmt = dt_et.strftime("%a, %b %-d - %-I:%M %p ET")
                days_away = (ev_date - target_date).days
            except Exception:
                time_fmt  = ev_time_str[:10]
                days_away = 999

            # Show if race is today/tomorrow (or live)
            if days_away <= (1 if is_tomorrow else 0) or ev_status == 1:
                emb = discord.Embed(title=f"🏁 {ev_title}", color=0xe8b42e)
                emb.add_field(name="📅 Date", value=time_fmt, inline=True)
                if ev_track:
                    emb.add_field(name="🏟️ Track", value=f"{ev_track}{', ' + ev_location if ev_location else ''}", inline=True)
                if ev_tv:
                    emb.add_field(name="📺 Broadcast", value=ev_tv, inline=True)
                emb.set_thumbnail(url="attachment://nascar.png")
                nascar_logo = os.path.expanduser("~/discordBot/stickers/nascar.png")
                await send_func(embed=emb, file=discord.File(nascar_logo, filename="nascar.png"))

        if not embeds:
            await send_func(f"nothing going on in the sports world {day_label.lower()} 😔")
            return

        # Discord hard-caps a single message at 10 embeds. With NBA/NHL/MLB/PGA/
        # NFL/World Cup/EPL/MLS/UCL/UFC/F1/NASCAR/HR-Derby all possible in one
        # /ball call, a busy day can exceed that and would otherwise raise.
        if len(embeds) > 10:
            print(f"[ball] {len(embeds)} embeds built, truncating to 10", flush=True)
            embeds = embeds[:10]

        # Discord also hard-caps the TOTAL character count across all embeds in
        # one message at 6000 (title+description+field name/value summed). A
        # busy Saturday (full NBA/NHL/MLB slate + a 17-game CFB Top-25 list +
        # multiple soccer leagues) can blow past that even with <=10 embeds,
        # and discord.py raises HTTPException if it does. Oct 2026: this
        # combined send silently dropped the entire NBA/NHL/MLB/CFB/EPL/MLS
        # batch on a loaded morning with NO exception logged anywhere - so
        # this is now (a) proactively split into multiple messages to avoid
        # ever hitting the cap, and (b) wrapped so any remaining failure logs
        # instead of vanishing.
        def _embed_len(e):
            total = len(e.title or "") + len(e.description or "")
            for f in e.fields:
                total += len(f.name or "") + len(f.value or "")
            return total

        batches, current, current_len = [], [], 0
        for e in embeds:
            e_len = _embed_len(e)
            if current and (len(current) >= 10 or current_len + e_len > 5900):
                batches.append(current)
                current, current_len = [], 0
            current.append(e)
            current_len += e_len
        if current:
            batches.append(current)

        try:
            for batch in batches:
                await send_func(embeds=batch)
        except Exception as e:
            print(f"[ball] FINAL SEND FAILED ({len(embeds)} embeds, {len(batches)} batch(es)): "
                  f"{type(e).__name__}: {e}", flush=True)
            raise

    @tree.command(name="ball", description="sports happening today or tomorrow", guild=guild)
    @app_commands.describe(day="today (default) or tomorrow")
    @app_commands.choices(day=[
        app_commands.Choice(name="Today",    value="today"),
        app_commands.Choice(name="Tomorrow", value="tomorrow"),
    ])
    async def ball(interaction: discord.Interaction, day: str = "today"):
        await _defer(interaction)

        async def _send_func(content=None, **kwargs):
            await _send(interaction, content, **kwargs)

        await _post_ball(_send_func, is_tomorrow=(day == "tomorrow"))

    # exposed for main.py's scheduled 9am /ball post in the #ball channel
    tree._ball_post_func = _post_ball

    # ─────────────────────────────────────────────────────────────────────────
    # OSRS GROUP  /osrs <subcommand>
    # ─────────────────────────────────────────────────────────────────────────
    OSRS_SKILLS = [
        "total",
        "attack", "defence", "strength", "hitpoints", "ranged",
        "prayer", "magic", "cooking", "woodcutting", "fletching",
        "fishing", "firemaking", "crafting", "smithing", "mining",
        "herblore", "agility", "thieving", "slayer", "farming",
        "runecraft", "hunter", "construction", "sailing",
    ]
    OSRS_EMOJI = {
        "total": "📊", "attack": "🗡️", "defence": "🛡️", "strength": "💪",
        "hitpoints": "❤️", "ranged": "🏹", "prayer": "🙏", "magic": "🔮",
        "cooking": "🍳", "woodcutting": "🪓", "fletching": "🪶", "fishing": "🎣",
        "firemaking": "🔥", "crafting": "💎", "smithing": "⚒️", "mining": "⛏️",
        "herblore": "🌿", "agility": "🏃", "thieving": "🗝️", "slayer": "💀",
        "farming": "🌾", "runecraft": "🔵", "hunter": "🐾", "construction": "🏠",
        "sailing": "⛵",
    }
    OSRS_LOGO = os.path.join(op, "osrs/osrs.png")

    osrs_group = app_commands.Group(name="osrs", description="Old School RuneScape hiscores", guild_ids=[guild.id])

    async def osrs_skill_autocomplete(interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=s, value=s)
            for s in OSRS_SKILLS if current.lower() in s.lower()
        ][:25]

    @osrs_group.command(name="hiscores", description="crew hiscores leaderboard - total level or any skill")
    @app_commands.describe(skill="skill to look up (default: total)")
    @app_commands.autocomplete(skill=osrs_skill_autocomplete)
    async def osrs_hiscores(interaction: discord.Interaction, skill: str = "total"):
        await _defer(interaction)
        skill = skill.lower().strip()
        if skill not in OSRS_SKILLS:
            await _send(interaction, f"❓ `{skill}` isn't a valid OSRS skill. Try: total, attack, magic, slayer…", ephemeral=True)
            return

        await asyncio.to_thread(
            lambda: subprocess.run(
                [PYTHON, os.path.join(pp, "osrsHiscores.py"), skill],
                check=False, timeout=60
            )
        )

        csv_path = os.path.join(op, "osrs/hiscores.csv")
        if not os.path.exists(csv_path):
            await _send(interaction, "😔 couldn't fetch hiscores right now", ephemeral=True)
            return

        df = pd.read_csv(csv_path)
        emoji   = OSRS_EMOJI.get(skill, "📊")
        max_lvl = 99 if skill != "total" else 2376
        title   = f"{emoji} OSRS {'Total Level' if skill == 'total' else skill.title()}"
        emb     = discord.Embed(title=title, color=0x8B4513)
        medals  = ["🥇", "🥈", "🥉"]

        for i, (_, row) in enumerate(df.iterrows()):
            lvl  = int(row["level"])
            rank = str(row["rank"])
            xp   = int(row["xp"])
            prefix     = medals[i] if i < 3 else f"`{i+1}.`"
            pct        = min(lvl / max_lvl, 1.0)
            bar_filled = round(pct * 10)
            bar        = "█" * bar_filled + "░" * (10 - bar_filled)
            if skill == "total":
                value = f"**{lvl:,}** / {max_lvl:,}  `{bar}`"
            else:
                value = f"**{lvl}** / {max_lvl}  `{bar}`\nXP: {xp:,}  ·  Rank: {rank}"
            emb.add_field(name=f"{prefix} {row['player']}", value=value, inline=False)

        emb.set_footer(text="source: OSRS hiscores  ·  sorted by level")

        if os.path.exists(OSRS_LOGO):
            emb.set_thumbnail(url="attachment://osrs.png")
            await _send(interaction, embed=emb, file=discord.File(OSRS_LOGO, filename="osrs.png"))
        else:
            await _send(interaction, embed=emb)

    # ── OSRS_PLAYERS for autocomplete on /osrs lvl ────────────────────────────
    OSRS_PLAYERS = [
        "captdeadhead", "SubieVapeski", "Pexci", "swampdog",
        "Squidlies", "Wmwhite", "TrimIsLife", "Fart Johnsun",
        "carpetweed",
    ]

    async def osrs_player_autocomplete(interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=p, value=p)
            for p in OSRS_PLAYERS if current.lower() in p.lower()
        ][:25]

    @osrs_group.command(name="lvl", description="full skill sheet for a player")
    @app_commands.describe(player="RSN to look up (defaults to captdeadhead if not given)")
    @app_commands.autocomplete(player=osrs_player_autocomplete)
    async def osrs_lvl(interaction: discord.Interaction, player: str = ""):
        await _defer(interaction)

        # if no player given, fall back to first crew member as a safe default
        rsn = player.strip() if player.strip() else OSRS_PLAYERS[0]

        import urllib.request, urllib.parse, urllib.error

        SKILLS_ORDER = [
            "total",
            "attack", "defence", "strength", "hitpoints", "ranged",
            "prayer", "magic", "cooking", "woodcutting", "fletching",
            "fishing", "firemaking", "crafting", "smithing", "mining",
            "herblore", "agility", "thieving", "slayer", "farming",
            "runecraft", "hunter", "construction", "sailing",
        ]

        def _fetch_all(rsn: str):
            url = f"https://secure.runescape.com/m=hiscore_oldschool/index_lite.ws?player={urllib.parse.quote(rsn)}"
            req = urllib.request.Request(url, headers={"User-Agent": "discordBot/1.0 personal project"})
            try:
                with urllib.request.urlopen(req, timeout=10) as r:
                    text = r.read().decode("utf-8")
                rows = text.strip().splitlines()
                result = {}
                for i, skill in enumerate(SKILLS_ORDER):
                    if i >= len(rows):
                        break
                    parts = rows[i].split(",")
                    if len(parts) >= 2:
                        result[skill] = {
                            "rank":  int(parts[0]) if parts[0] != "-1" else None,
                            "level": int(parts[1]),
                            "xp":    int(parts[2]) if len(parts) > 2 else 0,
                        }
                return result
            except urllib.error.HTTPError as e:
                print(f"[osrs lvl] HTTP {e.code} for player '{rsn}'")
                return None
            except Exception as e:
                print(f"[osrs lvl] fetch error for '{rsn}': {e}")
                return None

        data = await asyncio.to_thread(_fetch_all, rsn)

        if data is None:
            await _send(interaction, f"😔 couldn't find `{rsn}` on the hiscores - are they ranked?", ephemeral=True)
            return

        print(f"[osrs lvl] got {len(data)} skills for {rsn}")

        # ── build embed ───────────────────────────────────────────────────────
        total   = data.get("total", {})
        tot_lvl = total.get("level", 0)
        tot_xp  = total.get("xp", 0)

        emb = discord.Embed(
            title=f"📜 {rsn}",
            description=f"**Total Level:** {tot_lvl:,}   |   **Total XP:** {tot_xp:,}",
            color=0x8B4513,
        )

        # 24 skills in in-game order (3-column layout in Discord)
        ALL_SKILLS = [
            "attack",      "hitpoints",    "mining",
            "strength",    "agility",      "smithing",
            "defence",     "herblore",     "fishing",
            "ranged",      "thieving",     "cooking",
            "prayer",      "crafting",     "firemaking",
            "magic",       "fletching",    "woodcutting",
            "runecraft",   "slayer",       "farming",
            "construction","hunter",       "sailing",
        ]

        for skill in ALL_SKILLS:
            d = data.get(skill)
            emoji = OSRS_EMOJI.get(skill, "?")
            if d:
                lvl = d["level"]
                xp  = d["xp"]
                bar_filled = round(min(lvl / 99, 1.0) * 6)
                bar = "█" * bar_filled + "░" * (6 - bar_filled)
                val = f"`{bar}`\n**{lvl}** / 99\n{xp:,} xp"
            else:
                val = "unranked"
            emb.add_field(name=f"{emoji} {skill.title()}", value=val, inline=True)

        # 25th field: total level
        rank_str = f"#{total['rank']:,}" if total.get("rank") else "unranked"
        emb.add_field(
            name=f"📊 Total Level",
            value=f"**{tot_lvl:,}** / 2,376\n{tot_xp:,} xp\nRank: {rank_str}",
            inline=True,
        )

        emb.set_footer(text="source: OSRS hiscores")

        if os.path.exists(OSRS_LOGO):
            emb.set_thumbnail(url="attachment://osrs.png")
            await _send(interaction, embed=emb, file=discord.File(OSRS_LOGO, filename="osrs.png"))
        else:
            await _send(interaction, embed=emb)

    OSRS_HISTORY_SKILL_CHOICES = ["allskills"] + OSRS_SKILLS

    async def osrs_history_skill_autocomplete(interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=s, value=s)
            for s in OSRS_HISTORY_SKILL_CHOICES if current.lower() in s.lower()
        ][:25]

    @osrs_group.command(name="history", description="plot XP history over time - one player or the whole crew")
    @app_commands.describe(
        player="RSN to plot, or leave blank for the whole crew",
        skill="skill to plot (default: total), or 'allskills' for every skill on one chart (needs a player)",
    )
    @app_commands.autocomplete(player=osrs_player_autocomplete, skill=osrs_history_skill_autocomplete)
    async def osrs_history(interaction: discord.Interaction, player: str = "", skill: str = "total"):
        await _defer(interaction)

        rsn = player.strip() if player.strip() else "all"
        skill = skill.lower().strip()
        allskills = skill in ("allskills", "all_skills", "all-skills", "skills")
        if not allskills and skill not in OSRS_SKILLS:
            await _send(interaction, f"❓ `{skill}` isn't a valid OSRS skill. Try: total, attack, magic, slayer, allskills…", ephemeral=True)
            return
        if allskills and rsn.lower() == "all":
            await _send(interaction, "❓ `allskills` needs a specific `player` (23 skills x the whole crew would be unreadable)", ephemeral=True)
            return

        result = await asyncio.to_thread(
            lambda: subprocess.run(
                [PYTHON, os.path.join(pp, "osrsXpHistory.py"), rsn, skill],
                check=False, capture_output=True, text=True, timeout=60
            )
        )

        if result.returncode != 0:
            msg = result.stdout.strip().splitlines()[-1] if result.stdout.strip() else "no data yet"
            await _send(interaction, f"😔 couldn't build history plot: {msg}", ephemeral=True)
            return

        safe_player = rsn.lower().replace(" ", "_") if rsn.lower() != "all" else "all"
        img_skill_tag = "allskills" if allskills else skill
        img_path = os.path.join(op, "osrs", f"xp_history_{safe_player}_{img_skill_tag}.png")
        if not os.path.exists(img_path):
            await _send(interaction, "😔 history plot didn't get written", ephemeral=True)
            return

        title_scope = "Crew" if rsn.lower() == "all" else rsn
        if allskills:
            emoji = "📊"
            title = f"{emoji} OSRS Skill Levels Over Time - {title_scope}"
        else:
            emoji = OSRS_EMOJI.get(skill, "📊")
            skill_label = "Total Level" if skill == "total" else skill.title()
            title = f"{emoji} OSRS {skill_label} XP History - {title_scope}"
        emb = discord.Embed(
            title=title,
            color=0x8B4513,
        )
        emb.set_image(url="attachment://xp_history.png")
        emb.set_footer(text="source: daily crew hiscores snapshot (not auto-posted)")

        await _send(interaction, embed=emb, file=discord.File(img_path, filename="xp_history.png"))

    tree.add_command(osrs_group)

    # ─────────────────────────────────────────────────────────────────────────
    # JAXCAMS  /jaxcams
    # ─────────────────────────────────────────────────────────────────────────
    @tree.command(name="jaxcams", description="Live JAX traffic cams from FL511", guild=guild)
    @app_commands.describe(
        group="Which area to show (default: random)",
        mode="grid = 2x2 composite (default) | single = one full-res shot",
        camera="Search for a specific camera by name (e.g. 'acosta' or 'beach blvd')",
    )
    @app_commands.choices(
        group=[
            app_commands.Choice(name="Random",              value="random"),
            app_commands.Choice(name="I-95",                value="i95"),
            app_commands.Choice(name="I-10",                value="i10"),
            app_commands.Choice(name="I-295",               value="i295"),
            app_commands.Choice(name="JTB / Butler Blvd",  value="jtb"),
            app_commands.Choice(name="Beaches",             value="beaches"),
            app_commands.Choice(name="Bridges",             value="bridges"),
            app_commands.Choice(name="Downtown",            value="downtown"),
            app_commands.Choice(name="Northside",           value="northside"),
            app_commands.Choice(name="Southside",           value="southside"),
            app_commands.Choice(name="Westside",            value="westside"),
        ],
        mode=[
            app_commands.Choice(name="Grid  - 2x2 composite (default)", value="grid"),
            app_commands.Choice(name="Single - one camera, full res",   value="single"),
        ],
    )
    async def jaxcams(interaction: discord.Interaction,
                      group:  app_commands.Choice[str] = None,
                      mode:   app_commands.Choice[str] = None,
                      camera: str = ""):
        await _defer(interaction)

        group_val  = group.value if group else "random"
        mode_val   = mode.value  if mode  else "grid"
        camera_val = camera.strip()

        cmd = [PYTHON, os.path.join(pp, "jaxS.py"), group_val, mode_val]
        if camera_val:
            cmd.append(camera_val)

        result = await asyncio.to_thread(
            lambda: subprocess.run(cmd, capture_output=True, text=True, timeout=45)
        )

        # handle search-specific exit codes
        if camera_val and result.returncode == 2:
            stdout = result.stdout.strip()
            if stdout.startswith("NO_MATCH"):
                await _send(interaction,
                    f"❌ No camera matched **\"{camera_val}\"**\n"
                    f"Try a road name or landmark, e.g. `beach blvd`, `dames point`, `acosta`, `atlantic`, `university`",
                    ephemeral=True)
                return
            elif stdout.startswith("TOO_MANY"):
                lines     = stdout.split("\n")
                count     = lines[0].split(":")[1]
                cam_names = "\n".join(l.strip() for l in lines[1:] if l.strip())
                await _send(interaction,
                    f"📷 **{count} cameras** matched **\"{camera_val}\"** - be more specific:\n```{cam_names[:1800]}```",
                    ephemeral=True)
                return

        csv_path = os.path.join(op, "cams/cams.csv")
        if not os.path.exists(csv_path):
            await _send(interaction, "😔 couldn't reach FL511 right now", ephemeral=True)
            return

        df   = pd.read_csv(csv_path)
        good = df[df["ok"] == True]
        if good.empty:
            await _send(interaction, "📷 no cameras returned images - FL511 may be down", ephemeral=True)
            return

        # image path: for grid it's cam_grid.jpg, for single it's cam_0.jpg
        img_path = good.iloc[0]["path"]
        if not os.path.exists(img_path):
            await _send(interaction, "😔 image file missing after fetch", ephemeral=True)
            return

        group_label = (group.name if group else "Random")
        n_ok  = len(good)
        n_tot = len(df)
        ts    = pd.Timestamp.now().strftime("%I:%M %p")

        if mode_val == "single":
            row  = good.iloc[0]
            emb  = discord.Embed(
                title=f"🎥 JAX Cams - {group_label}",
                description=f"**{row['name']}**  ·  {ts}",
                color=0x005F9E,
            )
            emb.set_image(url="attachment://cam.jpg")
            emb.set_footer(text="source: FL511 / FDOT  ·  live feed")
            await _send(interaction, embed=emb, file=discord.File(img_path, filename="cam.jpg"))
        else:
            names = "  ·  ".join(good["name"].tolist()[:4])
            emb   = discord.Embed(
                title=f"🎥 JAX Cams - {group_label}  ({n_ok}/{n_tot})",
                description=f"{names}\n{ts}",
                color=0x005F9E,
            )
            emb.set_image(url="attachment://cam_grid.jpg")
            emb.set_footer(text="source: FL511 / FDOT  ·  live feed")
            await _send(interaction, embed=emb, file=discord.File(img_path, filename="cam_grid.jpg"))

    # ─────────────────────────────────────────────────────────────────────────
    # MARKETS GROUP  /markets <subcommand>
    # ─────────────────────────────────────────────────────────────────────────
    markets_group = app_commands.Group(name="markets", description="markets / macro charts", guild_ids=[guild.id])

    @markets_group.command(name="fedrate", description="federal funds target rate")
    async def fedrate(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "fedTarget.R"))
        await _send(interaction, "here's the federal funds target rate:",
                    file=discord.File(os.path.join(op, "markets/dfedtaru.png")))

    @markets_group.command(name="yieldcurve", description="current yield curve")
    async def yieldcurve(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "yieldCurve.R"))
        await _send(interaction, "this is what the yield curve looks like right now:",
                    file=discord.File(os.path.join(op, "markets/yield_curve.png")))

    @markets_group.command(name="yieldspread", description="U.S. Treasury yields by maturity")
    @app_commands.describe(timeframe="how far back to show (default: full history)")
    @app_commands.choices(timeframe=[
        app_commands.Choice(name="1 Month",      value="30"),
        app_commands.Choice(name="2 Months",     value="60"),
        app_commands.Choice(name="3 Months",     value="90"),
        app_commands.Choice(name="6 Months",     value="180"),
        app_commands.Choice(name="1 Year",       value="365"),
        app_commands.Choice(name="2 Years",      value="730"),
        app_commands.Choice(name="5 Years",      value="1825"),
        app_commands.Choice(name="Full History", value="all"),
    ])
    async def yieldspread(interaction: discord.Interaction, timeframe: str = "all"):
        await _defer(interaction)
        tf = timeframe if timeframe else "all"
        args = ["Rscript", os.path.join(rp, "yieldSpread.R")]
        if tf != "all":
            args.append(tf)
        await asyncio.to_thread(_run, *args)
        # map value back to a readable label
        tf_labels = {"30":"1 Month","60":"2 Months","90":"3 Months","180":"6 Months",
                     "365":"1 Year","730":"2 Years","1825":"5 Years","all":"Full History"}
        label = tf_labels.get(tf, tf)
        await _send(interaction, f"yield spreads - {label}:",
                    file=discord.File(os.path.join(op, "markets/yield_spread.png")))


    CRUDE_TIMEFRAME_CHOICES = [
        app_commands.Choice(name="Intraday - today 5min bars",  value="intraday"),
        app_commands.Choice(name="1 Week - 15min bars",         value="1w"),
        app_commands.Choice(name="1 Month - 1hr bars",          value="1mo"),
        app_commands.Choice(name="3 Months",                    value="3mo"),
        app_commands.Choice(name="6 Months",                    value="6mo"),
        app_commands.Choice(name="1 Year",                      value="1y"),
        app_commands.Choice(name="2 Years",                     value="2y"),
        app_commands.Choice(name="5 Years",                     value="5y"),
        app_commands.Choice(name="10 Years",                    value="10y"),
        app_commands.Choice(name="Max",                         value="max"),
    ]

    @markets_group.command(name="crudeoil", description="WTI crude oil futures price, or U.S. Strategic Petroleum Reserve barrels held")
    @app_commands.describe(view="price history (WTI futures) or SPR barrels held (default: price)",
                            timeframe="time window for price view only (default: 6mo)")
    @app_commands.choices(view=[
        app_commands.Choice(name="Price - WTI Futures (CL=F)", value="price"),
        app_commands.Choice(name="SPR - Strategic Petroleum Reserve barrels (full history)", value="spr"),
    ], timeframe=CRUDE_TIMEFRAME_CHOICES)
    async def crudeoil(interaction: discord.Interaction, view: str = "price", timeframe: app_commands.Choice[str] = None):
        await _defer(interaction)
        if view == "spr":
            result = await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "sprChart.R"))
            img_path = os.path.join(op, "markets/sprChart.png")
            if result.returncode != 0 or not os.path.exists(img_path):
                await _send(interaction, f"couldn't build SPR chart :(\n```{result.stderr[-1500:]}```", ephemeral=True)
                return
            await _send(interaction, "full history of U.S. Strategic Petroleum Reserve barrels:",
                        file=discord.File(img_path))
            return
        tf = timeframe.value if timeframe else "6mo"
        result = await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "crude.R"),
                                          os.path.join(op, "markets/crudewti.png"), tf)
        img_path = os.path.join(op, "markets/crudewti.png")
        if result.returncode != 0 or not os.path.exists(img_path):
            await _send(interaction, f"couldn't build crude oil chart :(\n```{result.stderr[-1500:]}```", ephemeral=True)
            return
        await _send(interaction, f"WTI crude oil futures (CL=F) - {timeframe.name if timeframe else '6 Months'}:",
                    file=discord.File(img_path))
        
    CHART_TIMEFRAME_CHOICES = [
    app_commands.Choice(name="Intraday - today 1min bars",  value="intraday"),
    app_commands.Choice(name="1 Week",                       value="1w"),
    app_commands.Choice(name="1 Month",                      value="1mo"),
    app_commands.Choice(name="3 Months",                     value="3mo"),
    app_commands.Choice(name="6 Months",                     value="6mo"),
    app_commands.Choice(name="1 Year",                       value="1y"),
    app_commands.Choice(name="2 Years",                      value="2y"),
    app_commands.Choice(name="5 Years",                      value="5y"),
    app_commands.Choice(name="10 Years",                     value="10y"),
    app_commands.Choice(name="Max",                          value="max"),
]

    @markets_group.command(name="chart", description="return stock price chart")
    @app_commands.describe(ticker="ticker symbol (e.g. SPY, AAPL)", timeframe="time window to display (default: 6mo)")
    @app_commands.choices(timeframe=CHART_TIMEFRAME_CHOICES)
    async def chart(interaction: discord.Interaction, ticker: str, timeframe: app_commands.Choice[str] = None):

        ticker = ticker.upper().strip()
        if not ticker.isalpha() or len(ticker) > 10:
            await interaction.response.send_message("Invalid ticker symbol.", ephemeral=True)
            return

        tf = timeframe.value if timeframe else "6mo"

        await interaction.response.defer()

        # Step 1: Fetch bar data from Alpaca
        fetch_result = subprocess.run(
            [PYTHON, os.path.join(pp, "fetchStockBars.py"), ticker, tf],
            capture_output=True,
            text=True
        )
        if fetch_result.returncode != 0:
            await interaction.followup.send(f"Error fetching data for **${ticker}**.\n```{fetch_result.stderr[-1500:]}```")
            print("FETCH ERROR:", fetch_result.stderr)
            return

        # Step 2: Generate chart
        result = subprocess.run(
            ["Rscript", os.path.join(rp, "stockChart.R"), ticker, tf],
            capture_output=True,
            text=True
        )
        if result.returncode != 0:
            await interaction.followup.send(f"Error generating chart for **${ticker}**.")
            print(result.stderr)
            return

        output_path = os.path.join(op, "markets/stockchart.png")
        if os.path.exists(output_path):
            await interaction.followup.send(
                content=f"**${ticker}**",
                file=discord.File(output_path)
            )
        else:
            await interaction.followup.send("Chart file not found.")

    TIMEFRAME_CHOICES = [
    app_commands.Choice(name="Recent - last hour of trading",         value="recent"),
    app_commands.Choice(name="Close - last hour of market (3-4 PM)",  value="close"),
    app_commands.Choice(name="Open - first hour of market (9:30-10:30 AM)", value="open"),
    app_commands.Choice(name="Day - regular session (9:30 AM - 4 PM)", value="day"),
    app_commands.Choice(name="Full - pre-market through after-hours",  value="full"),
]

    @markets_group.command(name="trades", description="Return trade level chart for a given timeframe")
    @app_commands.describe(ticker="ticker symbol (e.g. SPY, AAPL)", timeframe="time window to display")
    @app_commands.choices(timeframe=TIMEFRAME_CHOICES)
    async def trades(interaction: discord.Interaction, ticker: str, timeframe: app_commands.Choice[str]):

        ticker = ticker.upper().strip()
        if not ticker.isalpha() or len(ticker) > 10:
            await interaction.response.send_message("Invalid ticker symbol.", ephemeral=True)
            return

        await interaction.response.defer()

        # Step 1: Pull trade data
        pull_result = subprocess.run(
            [PYTHON, os.path.join(pp, "marketTrades.py"), ticker, timeframe.value],
            capture_output=True,
            text=True
        )

        if pull_result.returncode != 0:
            await interaction.followup.send(f"Error pulling trade data for **${ticker}**.\n```{pull_result.stderr[-1500:]}```")
            print("PULL ERROR:", pull_result.stderr)
            return

        # Step 2: Generate chart
        chart_result = subprocess.run(
            ["Rscript", os.path.join(rp, "tradeChart.R"), ticker, timeframe.value],
            capture_output=True,
            text=True
        )

        if chart_result.returncode != 0:
            await interaction.followup.send(f"Error generating chart for **${ticker}**.\n```{chart_result.stderr[-1500:]}```")
            print("CHART ERROR:", chart_result.stderr)
            return

        output_path = os.path.join(op, "markets/tradechart.png")

        if os.path.exists(output_path):
            await interaction.followup.send(
                content=f"**${ticker}** - {timeframe.name}",
                file=discord.File(output_path)
            )
        else:
            await interaction.followup.send("Chart file not found.")

    @markets_group.command(name="fear", description="CNN Fear & Greed Index")
    async def markets_fear(interaction: discord.Interaction):
        await _defer(interaction)
        result = await asyncio.to_thread(
            lambda: subprocess.run(
                [PYTHON, os.path.join(pp, "marketFear.py")],
                capture_output=True, text=True, timeout=30
            )
        )
        csv_path = os.path.join(op, "markets/feargreed.csv")
        if result.returncode != 0 or not os.path.exists(csv_path):
            await _send(interaction, f"couldn't fetch Fear & Greed data :(", ephemeral=True)
            return
        df = pd.read_csv(csv_path)
        if df.empty:
            await _send(interaction, "no data returned :(", ephemeral=True)
            return
        row = df.iloc[0]
        score = float(row["score"])
        rating = str(row["rating"])
        RATING_EMOJI = {
            "Extreme Fear": "😱", "Fear": "😨", "Neutral": "😐",
            "Greed": "😏", "Extreme Greed": "🤑"
        }
        RATING_COLOR = {
            "Extreme Fear": 0xFF0000, "Fear": 0xFF6600, "Neutral": 0xFFFF00,
            "Greed": 0x66FF00, "Extreme Greed": 0x00CC00
        }
        emoji = RATING_EMOJI.get(rating, "📊")
        color = RATING_COLOR.get(rating, 0xFFFFFF)
        bar_filled = round(score / 10)
        bar = "█" * bar_filled + "░" * (10 - bar_filled)
        emb = discord.Embed(
            title=f"{emoji} CNN Fear & Greed Index",
            description=f"**{rating}**   `{bar}`   **{score:.0f} / 100**",
            color=color,
        )
        def _hist_field(score_val, rating_val):
            if pd.isna(score_val) or pd.isna(rating_val):
                return "-"
            e = RATING_EMOJI.get(str(rating_val), "")
            return f"{e} **{float(score_val):.0f}** - {rating_val}"
        emb.add_field(name="Previous Close", value=_hist_field(row.get("prev_close_score"), row.get("prev_close_rating")), inline=True)
        emb.add_field(name="1 Week Ago",     value=_hist_field(row.get("one_week_score"),   row.get("one_week_rating")),   inline=True)
        emb.add_field(name="1 Month Ago",    value=_hist_field(row.get("one_month_score"),  row.get("one_month_rating")),  inline=True)
        emb.set_footer(text="source: CNN Business")
        await _send(interaction, embed=emb)

    @markets_group.command(name="movers", description="Top 5 gainers and losers today")
    async def markets_movers(interaction: discord.Interaction):
        await _defer(interaction)
        result = await asyncio.to_thread(
            lambda: subprocess.run(
                [PYTHON, os.path.join(pp, "marketMovers.py")],
                capture_output=True, text=True, timeout=60
            )
        )
        g_csv = os.path.join(op, "markets/gainers.csv")
        l_csv = os.path.join(op, "markets/losers.csv")
        if not os.path.exists(g_csv) or not os.path.exists(l_csv):
            await _send(interaction, "couldn't fetch movers data :(", ephemeral=True)
            return
        gainers = pd.read_csv(g_csv)
        losers  = pd.read_csv(l_csv)
        emb = discord.Embed(title="📈📉 Market Movers", color=0x2ECC71)
        def _movers_field(df):
            lines = []
            for _, r in df.iterrows():
                pct = float(r["change_pct"])
                arrow = "🟢" if pct >= 0 else "🔴"
                lines.append(f"{arrow} **${r['symbol']}** {pct:+.1f}%  `${float(r['price']):.2f}`  {str(r['name'])[:22]}")
            return "\n".join(lines) or "-"
        emb.add_field(name="🚀 Top Gainers", value=_movers_field(gainers), inline=False)
        emb.add_field(name="💀 Top Losers",  value=_movers_field(losers),  inline=False)
        emb.set_footer(text="source: Yahoo Finance · delayed ~15min")
        await _send(interaction, embed=emb)

    @markets_group.command(name="earnings", description="Upcoming earnings (7 days) or earnings history for a ticker")
    @app_commands.describe(ticker="optional: ticker to look up (e.g. AAPL). Leave blank for next 7 days.")
    async def markets_earnings(interaction: discord.Interaction, ticker: str = ""):
        await _defer(interaction)
        args = [PYTHON, os.path.join(pp, "marketEarnings.py")]
        if ticker.strip():
            args.append(ticker.upper().strip())
        proc = await asyncio.create_subprocess_exec(
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            await asyncio.wait_for(proc.communicate(), timeout=120)
        except asyncio.TimeoutError:
            proc.kill()
            await _send(interaction, "earnings fetch timed out - try again :(", ephemeral=True)
            return
        if ticker.strip():
            csv_path = os.path.join(op, "markets/earnings_ticker.csv")
            if not os.path.exists(csv_path):
                await _send(interaction, f"couldn't fetch earnings for **${ticker.upper()}** :(", ephemeral=True)
                return
            df = pd.read_csv(csv_path)
            if df.empty:
                await _send(interaction, f"no earnings data found for **${ticker.upper()}**")
                return
            emb = discord.Embed(title=f"📅 Earnings - ${ticker.upper()}", color=0xF39C12)
            for _, row in df.iterrows():
                date_str = str(row["date"])[:10]
                est  = f"`{float(row['eps_estimate']):.2f}`" if pd.notna(row.get("eps_estimate")) and str(row.get("eps_estimate")) not in ("nan","") else "-"
                rep  = f"`{float(row['reported_eps']):.2f}`" if pd.notna(row.get("reported_eps")) and str(row.get("reported_eps")) not in ("nan","") else "-"
                surp = f"`{float(row['surprise_pct']):.1f}%`" if pd.notna(row.get("surprise_pct")) and str(row.get("surprise_pct")) not in ("nan","") else "-"
                emb.add_field(name=date_str, value=f"Est: {est}  Rep: {rep}  Surp: {surp}", inline=False)
            emb.set_footer(text="source: Yahoo Finance")
            await _send(interaction, embed=emb)
        else:
            csv_path = os.path.join(op, "markets/earnings_upcoming.csv")
            if not os.path.exists(csv_path):
                await _send(interaction, "couldn't fetch upcoming earnings :(", ephemeral=True)
                return
            df = pd.read_csv(csv_path)
            emb = discord.Embed(title="📅 Earnings - Next 7 Days", color=0xF39C12)
            if df.empty:
                emb.description = "No major earnings in the next 7 days"
            else:
                for _, row in df.iterrows():
                    date_str = str(row["date"])[:10]
                    est = f"`{float(row['eps_estimate']):.2f}`" if pd.notna(row.get("eps_estimate")) and str(row.get("eps_estimate")) not in ("nan","") else "-"
                    emb.add_field(name=f"**${row['ticker']}** - {row['company_name']}", value=f"{date_str}  Est EPS: {est}", inline=False)
            emb.set_footer(text="source: Yahoo Finance · major tickers only")
            await _send(interaction, embed=emb)

    @markets_group.command(name="options", description="Options chain for a ticker (top calls & puts by volume)")
    @app_commands.describe(ticker="ticker symbol (e.g. AAPL)", expiry="expiry date e.g. 2026-06-20 (default: nearest)")
    async def markets_options(interaction: discord.Interaction, ticker: str, expiry: str = ""):
        ticker = ticker.upper().strip()
        await _defer(interaction)
        args = [PYTHON, os.path.join(pp, "marketOptions.py"), ticker]
        if expiry.strip():
            args.append(expiry.strip())
        result = await asyncio.to_thread(
            lambda: subprocess.run(args, capture_output=True, text=True, timeout=60)
        )
        meta_csv  = os.path.join(op, "markets/options_meta.csv")
        calls_csv = os.path.join(op, "markets/options_calls.csv")
        puts_csv  = os.path.join(op, "markets/options_puts.csv")
        if not os.path.exists(meta_csv):
            await _send(interaction, f"couldn't fetch options for **${ticker}** - check the ticker or try again :(", ephemeral=True)
            return
        meta   = pd.read_csv(meta_csv).iloc[0]
        calls  = pd.read_csv(calls_csv)  if os.path.exists(calls_csv)  else pd.DataFrame()
        puts   = pd.read_csv(puts_csv)   if os.path.exists(puts_csv)   else pd.DataFrame()
        cur_px = float(meta["current_price"])
        emb = discord.Embed(
            title=f"⚙️ Options - ${ticker}",
            description=f"Expiry: **{meta['expiry_used']}**  ·  Current: **${cur_px:.2f}**  ·  Strikes ±15%",
            color=0x9B59B6,
        )
        def _opts_field(df, label):
            if df.empty:
                return "-"
            lines = []
            for _, r in df.head(8).iterrows():
                itm  = "✅" if str(r.get("itm","")).lower() == "true" else "  "
                vol  = int(r["volume"])  if pd.notna(r.get("volume"))  else 0
                oi   = int(r["oi"])      if pd.notna(r.get("oi"))      else 0
                iv   = float(r["iv"])    if pd.notna(r.get("iv"))      else 0
                bid  = float(r["bid"])   if pd.notna(r.get("bid"))     else 0
                ask  = float(r["ask"])   if pd.notna(r.get("ask"))     else 0
                lines.append(f"{itm}`${float(r['strike']):.1f}` b/a `{bid:.2f}/{ask:.2f}` vol `{vol:,}` oi `{oi:,}` iv `{iv:.0%}`")
            return "\n".join(lines)
        emb.add_field(name="📗 Calls (top by volume)", value=_opts_field(calls, "calls"), inline=False)
        emb.add_field(name="📕 Puts  (top by volume)", value=_opts_field(puts,  "puts"),  inline=False)
        emb.set_footer(text="✅ = in the money  ·  source: Yahoo Finance")
        await _send(interaction, embed=emb)

    @markets_group.command(name="short", description="Short interest & float data for a ticker")
    @app_commands.describe(ticker="ticker symbol (e.g. GME, TSLA)")
    async def markets_short(interaction: discord.Interaction, ticker: str):
        ticker = ticker.upper().strip()
        await _defer(interaction)
        result = await asyncio.to_thread(
            lambda: subprocess.run(
                [PYTHON, os.path.join(pp, "marketShort.py"), ticker],
                capture_output=True, text=True, timeout=30
            )
        )
        csv_path = os.path.join(op, "markets/short.csv")
        if result.returncode != 0 or not os.path.exists(csv_path):
            await _send(interaction, f"couldn't fetch short data for **${ticker}** :(", ephemeral=True)
            return
        row = pd.read_csv(csv_path).iloc[0]
        sf  = float(row["short_float_pct"]) if pd.notna(row.get("short_float_pct")) else None
        dtc = float(row["days_to_cover"])   if pd.notna(row.get("days_to_cover"))   else None
        ss  = int(row["shares_short"])      if pd.notna(row.get("shares_short"))    else None
        sf_ = int(row["shares_float"])      if pd.notna(row.get("shares_float"))    else None
        px  = float(row["price"])           if pd.notna(row.get("price"))           else None
        vol = int(row["avg_volume"])        if pd.notna(row.get("avg_volume"))      else None
        ds  = str(row.get("date_short_interest", ""))
        # squeeze meter: simple color based on short float %
        if sf is not None:
            if sf >= 20:   color, meter = 0xFF0000, "🔥🔥🔥 High short interest"
            elif sf >= 10: color, meter = 0xFF6600, "🔥🔥 Elevated"
            elif sf >= 5:  color, meter = 0xFFFF00, "🔥 Moderate"
            else:          color, meter = 0x00CC00, "Normal"
        else:
            color, meter = 0x888888, "-"
        emb = discord.Embed(title=f"📊 Short Interest - ${ticker}", description=meter, color=color)
        emb.add_field(name="💲 Price",          value=f"${px:.2f}"      if px  else "-", inline=True)
        emb.add_field(name="📉 Short Float %",  value=f"{sf:.2f}%"      if sf  is not None else "-", inline=True)
        emb.add_field(name="📅 Days to Cover",  value=f"{dtc:.1f} days" if dtc is not None else "-", inline=True)
        emb.add_field(name="🔢 Shares Short",   value=f"{ss:,}"         if ss  else "-", inline=True)
        emb.add_field(name="🏊 Shares Float",   value=f"{sf_:,}"        if sf_ else "-", inline=True)
        emb.add_field(name="📊 Avg Volume",      value=f"{vol:,}"        if vol else "-", inline=True)
        if ds and ds not in ("nan", ""):
            emb.set_footer(text=f"Short interest as of: {ds[:10]}  ·  source: Yahoo Finance")
        else:
            emb.set_footer(text="source: Yahoo Finance")
        await _send(interaction, embed=emb)

    # ─────────────────────────────────────────────────────────────────────────
    # /markets forecast  - GARCH/SARIMA animated price forecast
    # ─────────────────────────────────────────────────────────────────────────

    @markets_group.command(name="forecast", description="Animated price/macro forecast - GJR-GARCH, EGARCH, SARIMA with Monte Carlo bands")
    @app_commands.describe(
        category="what to forecast",
        symbol="ticker, coin, or FRED series (e.g. AAPL, BTC, CPI, T10Y2Y)",
        timeframe="bar granularity for stocks/crypto (ignored for economic)",
        horizon="how far out to forecast",
        model="model to use (default: auto selects GJR-GARCH or EGARCH + Monte Carlo)",
    )
    @app_commands.choices(
        category=[
            app_commands.Choice(name="Stocks",           value="stocks"),
            app_commands.Choice(name="Crypto",           value="crypto"),
            app_commands.Choice(name="Economic (FRED)",  value="economic"),
        ],
        timeframe=[
            app_commands.Choice(name="1 Minute",   value="1min"),
            app_commands.Choice(name="5 Minutes",  value="5min"),
            app_commands.Choice(name="15 Minutes", value="15min"),
            app_commands.Choice(name="1 Hour",     value="1h"),
            app_commands.Choice(name="Daily",      value="1d"),
        ],
        horizon=[
            app_commands.Choice(name="Rest of Day (1min bars to close)", value="rod"),
            app_commands.Choice(name="1 Hour",    value="1h"),
            app_commands.Choice(name="4 Hours",   value="4h"),
            app_commands.Choice(name="1 Day",     value="1d"),
            app_commands.Choice(name="1 Week",    value="1w"),
            app_commands.Choice(name="1 Month",   value="1mo"),
            app_commands.Choice(name="3 Months",  value="3mo"),
            app_commands.Choice(name="6 Months",  value="6mo"),
            app_commands.Choice(name="1 Year",    value="1yr"),
        ],
        model=[
            app_commands.Choice(name="Auto (GJR-GARCH / EGARCH + Monte Carlo)", value="auto"),
            app_commands.Choice(name="NNETAR (Neural Network AR - no MC)",       value="nnetar"),
        ],
    )
    async def markets_forecast(
        interaction: discord.Interaction,
        category: str,
        symbol: str,
        timeframe: str = "1d",
        horizon: str = "3mo",
        model: str = "auto",
    ):
        symbol = symbol.upper().strip()
        await _defer(interaction)

        # ── guard: rod is stocks + 1min only ───────────────────────────────
        if horizon == "rod" and (category != "stocks" or timeframe != "1min"):
            await interaction.followup.send(
                "⚠️ **Rest of Day** horizon is only available for **Stocks** with **1 Minute** bars."
            )
            return

        # ── step 1: fetch data ──────────────────────────────────────────────
        await interaction.followup.send(
            f"📊 fetching data for **{symbol}** ({category}) - this may take a minute...",
            ephemeral=True
        )

        fetch_result = await asyncio.to_thread(
            lambda: subprocess.run(
                [PYTHON, os.path.join(pp, "fetchForecastData.py"),
                 category, symbol, timeframe, horizon, model],
                capture_output=True, text=True, timeout=120
            )
        )

        if fetch_result.returncode != 0:
            err = fetch_result.stderr[-1500:] if fetch_result.stderr else "unknown error"
            await interaction.followup.send(
                f"error fetching data for **{symbol}**:\n```{err}```"
            )
            return

        # parse metadata from stdout
        import json as _json
        meta_line = fetch_result.stdout.strip().splitlines()[-1] if fetch_result.stdout.strip() else ""
        try:
            meta = _json.loads(meta_line)
        except Exception:
            await interaction.followup.send(
                f"error parsing data metadata for **{symbol}**\n```{fetch_result.stdout[-800:]}```"
            )
            return

        csv_path_out = meta.get("out_path", "")
        if not csv_path_out or not os.path.exists(csv_path_out):
            await interaction.followup.send(f"data file not found for **{symbol}** :(")
            return

        n_bars      = meta.get("n_bars") or meta.get("n_obs", 0)
        last_price  = meta.get("last_close") or meta.get("last_value", 0)
        model_used  = meta.get("model", "unknown")
        mc_sims     = meta.get("mc_sims", 500)
        horizon_bars = meta.get("horizon_bars", 20)
        series_name = meta.get("series_name", symbol)
        display_sym = series_name if category == "economic" else symbol

        safe_sym    = symbol.replace("/", "")
        gif_out     = os.path.join(op, f"markets/forecast_{safe_sym}_{timeframe}_{horizon}.gif")
        os.makedirs(os.path.dirname(gif_out), exist_ok=True)

        # ── step 2: run R ───────────────────────────────────────────────────
        await interaction.followup.send(
            f"🔢 fitting **{model_used}** {'+ running ' + str(mc_sims) + ' Monte Carlo simulations' if model != 'nnetar' else '(NNETAR - no MC)'} - hang tight...",
            ephemeral=True
        )

        r_result = await asyncio.to_thread(
            lambda: subprocess.run(
                ["Rscript", os.path.join(rp, "marketForecast.R"),
                 csv_path_out, category, symbol, str(horizon_bars),
                 model_used, str(mc_sims), gif_out, display_sym],
                capture_output=True, text=True, timeout=600
            )
        )

        if r_result.returncode != 0:
            err = r_result.stderr[-2000:] if r_result.stderr else r_result.stdout[-2000:]
            await interaction.followup.send(
                f"R error while generating forecast for **{symbol}**:\n```{err}```"
            )
            return

        # parse R output JSON
        r_out_json = {}
        for line in r_result.stdout.splitlines():
            if line.startswith("OUTPUT_JSON:"):
                try:
                    r_out_json = _json.loads(line[len("OUTPUT_JSON:"):])
                except Exception:
                    pass
                break

        # ── step 3: build embed + send GIFs ────────────────────────────────
        if category == "stocks":
            model_desc = "GJR-GARCH(1,1) w/ student-t innovations"
            color      = 0x00BFFF
            emoji      = "📈"
            price_label = "Last Close"
        elif category == "crypto":
            model_desc = "EGARCH(1,1) w/ student-t innovations"
            color      = 0xF7931A
            emoji      = "🪙"
            price_label = "Last Price"
        else:
            model_desc = f"auto.ARIMA (SARIMA) - {r_out_json.get('model_str', 'auto')}"
            color      = 0x9B59B6
            emoji      = "📉"
            price_label = "Last Value"

        data_src    = meta.get("data_source", "")
        bars_detail = f"**Bars used:** {n_bars:,}"
        if data_src:
            bars_detail += f"  ({data_src})"
        horizon_label = f"Rest of Day ({horizon_bars} min)" if horizon == "rod" else horizon
        emb = discord.Embed(
            title=f"{emoji} {display_sym} - Forecast ({horizon_label})",
            description=f"**Model:** {model_desc}\n{bars_detail}  |  **Forecast steps:** {horizon_bars}",
            color=color,
        )

        if category in ("stocks", "crypto"):
            p50  = r_out_json.get("p50_end")
            p10  = r_out_json.get("p10_end")
            p90  = r_out_json.get("p90_end")
            p25  = r_out_json.get("p25_end")
            p75  = r_out_json.get("p75_end")
            mu   = r_out_json.get("mu_ret")
            sig  = r_out_json.get("sig_ret")
            kurt = r_out_json.get("kurt")

            emb.add_field(name=price_label,       value=f"`${last_price:,.4f}`",    inline=True)
            emb.add_field(name="Median Forecast",  value=f"`${p50:,.4f}`" if p50 else "-", inline=True)
            emb.add_field(name="\u200b",           value="\u200b",                  inline=True)
            emb.add_field(name="10th / 90th pct",  value=f"`${p10:,.2f}` / `${p90:,.2f}`" if p10 and p90 else "-", inline=False)
            emb.add_field(name="25th / 75th pct",  value=f"`${p25:,.2f}` / `${p75:,.2f}`" if p25 and p75 else "-", inline=False)
            if mu is not None and sig is not None:
                emb.add_field(name="Daily log return - mu / sigma",
                              value=f"`{mu:.6f}` / `{sig:.6f}`", inline=False)
            if kurt is not None:
                excess_k = kurt
                emb.add_field(name="Excess kurtosis",
                              value=f"`{excess_k:.3f}` {'- fat tails confirmed' if excess_k > 1 else ''}",
                              inline=False)
        else:
            last_v = r_out_json.get("last_value")
            mean_e = r_out_json.get("mean_end")
            lo80   = r_out_json.get("lo80_end")
            hi80   = r_out_json.get("hi80_end")
            emb.add_field(name="Last Value",       value=f"`{last_v:,.4f}`"  if last_v else "-", inline=True)
            emb.add_field(name="Forecast (mean)",  value=f"`{mean_e:,.4f}`"  if mean_e else "-", inline=True)
            emb.add_field(name="\u200b",           value="\u200b",           inline=True)
            emb.add_field(name="80% CI",           value=f"`{lo80:,.4f}` to `{hi80:,.4f}`" if lo80 and hi80 else "-", inline=False)

        emb.set_footer(text=f"source: {'Alpaca Markets' if category != 'economic' else 'FRED / St. Louis Fed'} | not financial advice")

        # send GIF 1 (MC paths or rolling for economic)
        gif1 = r_out_json.get("gif1", "")
        gif2 = r_out_json.get("gif2", "")
        dist_png = r_out_json.get("distpng") or r_out_json.get("staticpng", "")

        files_to_send = []
        if gif1 and os.path.exists(gif1):
            files_to_send.append(discord.File(gif1, filename=os.path.basename(gif1)))
        if gif2 and gif2 != gif1 and os.path.exists(gif2):
            files_to_send.append(discord.File(gif2, filename=os.path.basename(gif2)))

        if files_to_send:
            await interaction.followup.send(embed=emb, files=files_to_send[:2])
        else:
            await interaction.followup.send(embed=emb)

        # distribution PNG generated but not sent - available locally if needed

    # ─────────────────────────────────────────────────────────────────────────
    tree.add_command(markets_group)

    # ─────────────────────────────────────────────────────────────────────────
    # /markets model  - render and post the living SPY model document
    # ─────────────────────────────────────────────────────────────────────────

    @markets_group.command(
        name="model",
        description="Render and post the SPY returns model (OLS + NW-HAC + AR lags + options)"
    )
    @app_commands.describe(
        asset   = "which asset model to render (default: SPY)",
        lookback= "lookback window in days (default: 756 = 3yr)",
    )
    @app_commands.choices(
        asset=[
            app_commands.Choice(name="SPY (S&P 500)", value="SPY"),
        ],
        lookback=[
            app_commands.Choice(name="1 Year  (252d)",  value="252"),
            app_commands.Choice(name="2 Years (504d)",  value="504"),
            app_commands.Choice(name="3 Years (756d)",  value="756"),
            app_commands.Choice(name="5 Years (1260d)", value="1260"),
            app_commands.Choice(name="Max",             value="9999"),
        ],
    )
    async def markets_model(
        interaction: discord.Interaction,
        asset:       str = "SPY",
        lookback:    str = "756",
    ):
        await _defer(interaction)
        await interaction.followup.send(
            f"📊 rendering **{asset}** model (lookback={lookback}d) - hang tight ~20s...",
            ephemeral=True
        )

        rmd_path = os.path.join(rp, "research", f"{asset.lower()}_model.Rmd")
        html_out = os.path.join(op, f"research/{asset.lower()}_model.html")
        os.makedirs(os.path.dirname(html_out), exist_ok=True)

        if not os.path.exists(rmd_path):
            await interaction.followup.send(f"no model document found for {asset} at `{rmd_path}`")
            return

        pandoc_bin = "/home/jhcv/.local/share/r-pandoc/3.10/pandoc-3.10/bin"
        env_str    = f"RSTUDIO_PANDOC={pandoc_bin}"

        try:
            r_proc = await asyncio.create_subprocess_exec(
                "env", f"RSTUDIO_PANDOC={pandoc_bin}",
                "Rscript", "-e",
                f"rmarkdown::render('{rmd_path}', output_file='{html_out}', "
                f"params=list(lookback_days={lookback}), quiet=TRUE)",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            r_out, r_err = await asyncio.wait_for(r_proc.communicate(), timeout=180)
        except asyncio.TimeoutError:
            try: r_proc.kill()
            except Exception: pass
            await interaction.followup.send("model render timed out (>180s)")
            return
        except Exception as e:
            await interaction.followup.send(f"render error: {e}")
            return

        if r_proc.returncode != 0:
            err = r_err.decode("utf-8", errors="replace")[-1500:]
            await interaction.followup.send(f"render failed:\n```{err}```")
            return

        if not os.path.exists(html_out):
            await interaction.followup.send("render completed but output file not found :(")
            return

        size_kb = os.path.getsize(html_out) // 1024
        emb = discord.Embed(
            title=f"📊 {asset} Returns Model",
            description=(
                f"Full interactive report rendered - open the attached HTML in any browser.\n\n"
                f"**Sections:** Data overview, correlation matrix, OLS coefficients (NW-HAC), "
                f"residual diagnostics, rolling R2, CUSUM structural break test"
                + (", options variables" if os.path.exists(os.path.join(op, "research", f"{asset}_options_daily.csv")) else
                   "\n\n*Options variables accumulating - cron runs daily at 4:15pm ET*")
            ),
            color=0x00BFFF,
        )
        emb.set_footer(text=f"lookback={lookback}d | NW-HAC robust SEs | not financial advice | {size_kb}KB")

        await interaction.followup.send(
            embed=emb,
            files=[discord.File(html_out, filename=f"{asset.lower()}_model.html")]
        )


    CRYPTO_TIMEFRAME_CHOICES = [
        app_commands.Choice(name="Intraday - today 1min bars",  value="intraday"),
        app_commands.Choice(name="1 Week",                       value="1w"),
        app_commands.Choice(name="1 Month",                      value="1mo"),
        app_commands.Choice(name="3 Months",                     value="3mo"),
        app_commands.Choice(name="6 Months",                     value="6mo"),
        app_commands.Choice(name="1 Year",                       value="1y"),
        app_commands.Choice(name="2 Years",                      value="2y"),
        app_commands.Choice(name="5 Years",                      value="5y"),
        app_commands.Choice(name="10 Years",                     value="10y"),
        app_commands.Choice(name="Max",                          value="max"),
    ]

    # ── /markets macro ────────────────────────────────────────────────────────
    # ── /markets corr ─────────────────────────────────────────────────────────
    # shared timeframe choices for dashboard commands
    DASH_TF_CHOICES = [
        app_commands.Choice(name="3 Months",  value="90"),
        app_commands.Choice(name="6 Months",  value="180"),
        app_commands.Choice(name="1 Year",    value="365"),
        app_commands.Choice(name="5 Years",   value="1825"),
        app_commands.Choice(name="10 Years",  value="3650"),
    ]

    @markets_group.command(name="corr", description="Correlation matrix - SPY, BTC, ETH, rates, DXY, VIX, gold (default 3Y)")
    @app_commands.describe(timeframe="lookback window (default: 3 years)")
    @app_commands.choices(timeframe=DASH_TF_CHOICES)
    async def markets_corr(interaction: discord.Interaction, timeframe: app_commands.Choice[str] = None):
        await interaction.response.defer()
        days    = timeframe.value if timeframe else "756"
        png_out = os.path.join(op, f"markets/correlMatrix_{days}d.png")
        proc = await asyncio.create_subprocess_exec(
            "Rscript", os.path.join(rp, "correlMatrix.R"), png_out, days,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        try:
            _, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)
        except asyncio.TimeoutError:
            proc.kill(); await proc.communicate()
            await interaction.followup.send("⏱️ correlation matrix timed out"); return
        if not os.path.exists(png_out):
            await interaction.followup.send(f"❌ correlation matrix failed\n```{stderr.decode()[-800:]}```"); return
        lbl = timeframe.name if timeframe else "3 Years"
        await interaction.followup.send(
            f"📐 **Correlation Matrix** - {lbl} daily returns",
            files=[discord.File(png_out, filename="correlMatrix.png")]
        )


    # ── /markets news ─────────────────────────────────────────────────────────
    @markets_group.command(name="news", description="Latest market news - optionally filtered by ticker")
    @app_commands.describe(ticker="stock ticker to filter news (optional - leave blank for market-wide)")
    async def markets_news(interaction: discord.Interaction, ticker: str = ""):
        await interaction.response.defer()
        import aiohttp, datetime as _dt
        ticker = ticker.upper().strip()
        base_url = "https://data.alpaca.markets/v1beta1/news"
        params = {"limit": 10, "sort": "desc"}
        if ticker:
            params["symbols"] = ticker
        headers = {
            "APCA-API-KEY-ID":     os.getenv("APCA_API_KEY_ID", ""),
            "APCA-API-SECRET-KEY": os.getenv("APCA_API_SECRET_KEY", ""),
        }
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(base_url, params=params, headers=headers, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                    if resp.status != 200:
                        await interaction.followup.send(f"❌ news fetch failed (HTTP {resp.status})"); return
                    data = await resp.json()
        except Exception as e:
            await interaction.followup.send(f"❌ news error: {e}"); return

        articles = data.get("news", [])
        if not articles:
            await interaction.followup.send(f"no recent news found{' for **' + ticker + '**' if ticker else ''}"); return

        title = f"📰 Latest News{' - ' + ticker if ticker else ''}"
        emb = discord.Embed(title=title, color=0x00bfff)
        for a in articles[:8]:
            headline = a.get("headline", "")[:200]
            source   = a.get("source", "").capitalize()
            url      = a.get("url", "")
            syms     = ", ".join(a.get("symbols", [])[:4])
            ts_raw   = a.get("created_at", "")
            try:
                ts = _dt.datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
                age_h = (_dt.datetime.now(_dt.timezone.utc) - ts).total_seconds() / 3600
                if age_h < 1:
                    age_str = f"{int(age_h*60)}m ago"
                elif age_h < 24:
                    age_str = f"{age_h:.1f}h ago"
                else:
                    age_str = f"{age_h/24:.1f}d ago"
            except Exception:
                age_str = ""
            sym_str = f" `{syms}`" if syms else ""
            val = f"[{source}]({url}) - {age_str}{sym_str}" if url else f"{source} - {age_str}{sym_str}"
            emb.add_field(name=headline, value=val, inline=False)
        emb.set_footer(text="Source: Alpaca Markets / Benzinga | JHCV")
        await interaction.followup.send(embed=emb)

    # ── /markets fomc ─────────────────────────────────────────────────────────
    @markets_group.command(name="fomc", description="FOMC meeting calendar with Fed Funds futures implied rate probabilities")
    async def markets_fomc(interaction: discord.Interaction):
        await interaction.response.defer()
        fomc_script = os.path.join(pp, "marketsFomc.py")
        proc = await asyncio.create_subprocess_exec(
            PYTHON, fomc_script,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=30)
        except asyncio.TimeoutError:
            proc.kill(); await proc.communicate()
            await interaction.followup.send("⏱️ FOMC data timed out"); return
        try:
            import json as _json
            data = _json.loads(stdout.decode())
        except Exception:
            await interaction.followup.send(f"❌ FOMC parse error\n```{stderr.decode()[-600:]}```"); return

        cur_rate  = data.get("current_rate", "?")
        cur_range = data.get("current_range", "?")
        meetings  = data.get("meetings", [])

        emb = discord.Embed(
            title="🏦 FOMC Meeting Calendar",
            description=f"**Current Fed Funds Rate: {cur_rate:.2f}%** (target range {cur_range}%)\n*Implied rates from 30-day Fed Funds futures (ZQ)*",
            color=0x00bfff
        )
        for m in meetings[:6]:
            label      = m.get("label", "?")
            days_away  = m.get("days_away", 0)
            impl_rate  = m.get("implied_rate", cur_rate)
            p_hold     = m.get("prob_hold", 100)
            p_cut      = m.get("prob_cut25", 0)
            p_hike     = m.get("prob_hike25", 0)
            chg        = impl_rate - cur_rate
            chg_str    = f"{chg:+.2f}%" if abs(chg) > 0.01 else "unch"
            bar_hold  = "🟦" * max(1, round(p_hold  / 20))
            bar_cut   = "🟥" * max(0, round(p_cut   / 20)) if p_cut  > 5 else ""
            bar_hike  = "🟩" * max(0, round(p_hike  / 20)) if p_hike > 5 else ""
            val = (
                f"Implied: **{impl_rate:.2f}%** ({chg_str})  |  {days_away}d away\n"
                f"Hold {p_hold:.0f}% {bar_hold}  Cut {p_cut:.0f}% {bar_cut}  Hike {p_hike:.0f}% {bar_hike}"
            )
            emb.add_field(name=f"📅 {label}", value=val, inline=False)
        emb.set_footer(text="Source: FRED + Yahoo Finance (ZQ futures) | JHCV - simplified linear interpolation, not official CME probabilities")
        await interaction.followup.send(embed=emb)

    # ── /markets vix ──────────────────────────────────────────────────────────
    @markets_group.command(name="vix", description="VIX term structure (9D/30D/3M/6M/1Y) + VVIX vol-of-vol gauge")
    async def markets_vix(interaction: discord.Interaction):
        await interaction.response.defer()
        png_out = os.path.join(op, "markets/vixTerm.png")
        proc = await asyncio.create_subprocess_exec(
            "Rscript", os.path.join(rp, "vixTerm.R"), png_out,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        try:
            _, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)
        except asyncio.TimeoutError:
            proc.kill(); await proc.communicate()
            await interaction.followup.send("⏱️ VIX chart timed out"); return
        if not os.path.exists(png_out):
            await interaction.followup.send(f"❌ VIX chart failed\n```{stderr.decode()[-800:]}```"); return
        await interaction.followup.send(
            "😨 **VIX Term Structure** - fear curve (9D to 1Y) + VVIX vol-of-vol",
            files=[discord.File(png_out, filename="vixTerm.png")]
        )

    # ── /markets commodities ──────────────────────────────────────────────────
    COMM_CAT_CHOICES = [
        app_commands.Choice(name="All (12-panel)",  value="all"),
        app_commands.Choice(name="Metals",          value="Metals"),
        app_commands.Choice(name="Energy",          value="Energy"),
        app_commands.Choice(name="Softs / Grains",  value="Softs"),
    ]

    @markets_group.command(name="commodities", description="Commodities dashboard - all 12 panels or filter by Metals / Energy / Softs")
    @app_commands.describe(
        category="category filter (default: all 12)",
        timeframe="lookback window (default: 3 months)"
    )
    @app_commands.choices(category=COMM_CAT_CHOICES, timeframe=DASH_TF_CHOICES)
    async def markets_commodities(
        interaction: discord.Interaction,
        category: app_commands.Choice[str] = None,
        timeframe: app_commands.Choice[str] = None
    ):
        await interaction.response.defer()
        days    = timeframe.value if timeframe else "90"
        cat_val = category.value if category else "all"
        cat_lbl = category.name  if category else "All"
        tf_lbl  = timeframe.name if timeframe else "3 Months"
        png_out = os.path.join(op, f"markets/commoditiesChart_{cat_val}_{days}d.png")
        proc = await asyncio.create_subprocess_exec(
            "Rscript", os.path.join(rp, "commoditiesChart.R"), png_out, days, cat_val,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        try:
            _, stderr = await asyncio.wait_for(proc.communicate(), timeout=90)
        except asyncio.TimeoutError:
            proc.kill(); await proc.communicate()
            await interaction.followup.send("⏱️ commodities chart timed out"); return
        if not os.path.exists(png_out):
            await interaction.followup.send(f"❌ commodities chart failed\n```{stderr.decode()[-800:]}```"); return
        await interaction.followup.send(
            f"🥇 **Commodities - {cat_lbl}** | {tf_lbl}",
            files=[discord.File(png_out, filename="commoditiesChart.png")]
        )

    # ── /markets fx ───────────────────────────────────────────────────────────
    @markets_group.command(name="fx", description="FX dashboard - EUR/USD, GBP/USD, USD/JPY and 5 more major pairs")
    @app_commands.describe(timeframe="lookback window (default: 3 months)")
    @app_commands.choices(timeframe=DASH_TF_CHOICES)
    async def markets_fx(interaction: discord.Interaction, timeframe: app_commands.Choice[str] = None):
        await interaction.response.defer()
        days    = timeframe.value if timeframe else "90"
        png_out = os.path.join(op, f"markets/fxDashboard_{days}d.png")
        proc = await asyncio.create_subprocess_exec(
            "Rscript", os.path.join(rp, "fxDashboard.R"), png_out, days,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        try:
            _, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)
        except asyncio.TimeoutError:
            proc.kill(); await proc.communicate()
            await interaction.followup.send("⏱️ FX dashboard timed out"); return
        if not os.path.exists(png_out):
            await interaction.followup.send(f"❌ FX dashboard failed\n```{stderr.decode()[-800:]}```"); return
        lbl = timeframe.name if timeframe else "3 Months"
        await interaction.followup.send(
            f"💱 **FX Dashboard** - {lbl}",
            files=[discord.File(png_out, filename="fxDashboard.png")]
        )

    # ── /markets bonds ────────────────────────────────────────────────────────
    @markets_group.command(name="bonds", description="Bond market dashboard - TLT/IEF/SHY (duration) + HYG/LQD/EMB (credit), normalized")
    @app_commands.describe(timeframe="lookback window (default: 3 months)")
    @app_commands.choices(timeframe=DASH_TF_CHOICES)
    async def markets_bonds(interaction: discord.Interaction, timeframe: app_commands.Choice[str] = None):
        await interaction.response.defer()
        days    = timeframe.value if timeframe else "90"
        png_out = os.path.join(op, f"markets/bondsChart_{days}d.png")
        proc = await asyncio.create_subprocess_exec(
            "Rscript", os.path.join(rp, "bondsChart.R"), png_out, days,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        try:
            _, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)
        except asyncio.TimeoutError:
            proc.kill(); await proc.communicate()
            await interaction.followup.send("⏱️ bonds chart timed out"); return
        if not os.path.exists(png_out):
            await interaction.followup.send(f"❌ bonds chart failed\n```{stderr.decode()[-800:]}```"); return
        lbl = timeframe.name if timeframe else "3 Months"
        await interaction.followup.send(
            f"📈 **Bond Market Dashboard** - {lbl}, blue=duration / orange=credit",
            files=[discord.File(png_out, filename="bondsChart.png")]
        )


    @markets_group.command(name="macro", description="Macro dashboard - Fed rate, 10Y Treasury, real yield, CPI, M2, DXY")
    @app_commands.describe(timeframe="lookback window (default: 5 years)")
    @app_commands.choices(timeframe=DASH_TF_CHOICES)
    async def markets_macro(interaction: discord.Interaction, timeframe: app_commands.Choice[str] = None):
        await interaction.response.defer()
        days    = timeframe.value if timeframe else "1825"
        png_out = os.path.join(op, f"markets/macroDashboard_{days}d.png")
        proc = await asyncio.create_subprocess_exec(
            "Rscript", os.path.join(rp, "macroDashboard.R"), png_out, days,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        try:
            _, stderr = await asyncio.wait_for(proc.communicate(), timeout=90)
        except asyncio.TimeoutError:
            proc.kill(); await proc.communicate()
            await interaction.followup.send("⏱️ macro dashboard timed out"); return
        if not os.path.exists(png_out):
            await interaction.followup.send(f"❌ macro dashboard failed\n```{stderr.decode()[-800:]}```"); return
        lbl = timeframe.name if timeframe else "5 Years"
        await interaction.followup.send(
            f"📊 **Macro Dashboard** - {lbl}",
            files=[discord.File(png_out, filename="macroDashboard.png")]
        )

    # ── /markets sector ───────────────────────────────────────────────────────
    @markets_group.command(name="sector", description="S&P 500 heatmap - full 503-stock Finviz-style or sector ETF summary")
    @app_commands.describe(view="full S&P 500 heatmap (default) or sector ETF summary")
    @app_commands.choices(view=[
        app_commands.Choice(name="Full S&P 500 (all stocks)",  value="sp500"),
        app_commands.Choice(name="Sector ETF summary (XLK/XLF/...)", value="etf"),
    ])
    async def markets_sector(interaction: discord.Interaction, view: app_commands.Choice[str] = None):
        await interaction.response.defer()
        use_sp500 = (view is None or view.value == "sp500")
        if use_sp500:
            png_out = os.path.join(op, "markets/sp500Heatmap.png")
            script  = os.path.join(rp, "sp500Heatmap.R")
            label   = "📊 **S&P 500 Heatmap** - all 503 stocks by sector"
            fname   = "sp500Heatmap.png"
            tmt     = 120
        else:
            png_out = os.path.join(op, "markets/sectorHeatmap.png")
            script  = os.path.join(rp, "sectorHeatmap.R")
            label   = "🗂️ **S&P 500 Sector ETF Performance**"
            fname   = "sectorHeatmap.png"
            tmt     = 60
        proc = await asyncio.create_subprocess_exec(
            "Rscript", script, png_out,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        try:
            _, stderr = await asyncio.wait_for(proc.communicate(), timeout=tmt)
        except asyncio.TimeoutError:
            proc.kill(); await proc.communicate()
            await interaction.followup.send("⏱️ sector heatmap timed out"); return
        if not os.path.exists(png_out):
            await interaction.followup.send(f"❌ sector heatmap failed\n```{stderr.decode()[-800:]}```"); return
        await interaction.followup.send(label, files=[discord.File(png_out, filename=fname)])

    # ── /markets series ───────────────────────────────────────────────────────
    @markets_group.command(name="series", description="Individual macro series chart - DXY, M2, real yield, CPI, Fed Funds, 10Y")
    @app_commands.describe(indicator="which macro indicator to chart")
    @app_commands.choices(indicator=[
        app_commands.Choice(name="DXY - Broad Dollar Index",  value="DXY"),
        app_commands.Choice(name="M2 Money Supply",           value="M2"),
        app_commands.Choice(name="10Y Real Yield (TIPS)",     value="REALYIELD"),
        app_commands.Choice(name="CPI - Year over Year %",    value="CPI"),
        app_commands.Choice(name="Fed Funds Rate",            value="FEDFUNDS"),
        app_commands.Choice(name="10Y Treasury Yield",        value="10Y"),
    ])
    async def markets_series(interaction: discord.Interaction, indicator: app_commands.Choice[str]):
        await interaction.response.defer()
        series = indicator.value
        safe_s = series.replace("/", "_")
        png_out = os.path.join(op, f"markets/macro_{safe_s}.png")
        proc = await asyncio.create_subprocess_exec(
            "Rscript", os.path.join(rp, "macroSeries.R"), series, png_out,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        try:
            _, stderr = await asyncio.wait_for(proc.communicate(), timeout=90)
        except asyncio.TimeoutError:
            proc.kill(); await proc.communicate()
            await interaction.followup.send(f"⏱️ {indicator.name} chart timed out"); return
        if not os.path.exists(png_out):
            await interaction.followup.send(f"❌ {indicator.name} failed\n```{stderr.decode()[-800:]}```"); return
        await interaction.followup.send(
            f"📈 **{indicator.name}**",
            files=[discord.File(png_out, filename=f"macro_{safe_s}.png")]
        )

    @markets_group.command(name="crypto", description="Crypto price chart - BTC, ETH, SOL, DOGE - or BTC on-chain metrics")
    @app_commands.describe(coin="which coin or metric", timeframe="time window (default: 6mo)")
    @app_commands.choices(
        coin=[
            app_commands.Choice(name="Bitcoin  (BTC)",         value="BTC"),
            app_commands.Choice(name="Ethereum (ETH)",         value="ETH"),
            app_commands.Choice(name="Solana   (SOL)",         value="SOL"),
            app_commands.Choice(name="Dogecoin (DOGE)",        value="DOGE"),
            app_commands.Choice(name="BTC Hashrate (EH/s)",    value="HASHRATE"),
            app_commands.Choice(name="BTC Rainbow Chart",      value="RAINBOW"),
            app_commands.Choice(name="BTC NUPL",               value="NUPL"),
            app_commands.Choice(name="BTC MVRV Ratio",         value="MVRV"),
            app_commands.Choice(name="BTC S2F Power Law",       value="S2F"),
            app_commands.Choice(name="BTC Dominance",          value="DOMINANCE"),
            app_commands.Choice(name="BTC Realized Price",     value="REALIZED"),
            app_commands.Choice(name="BTC Miner Capitulation",  value="MINERCAP"),
        ],
        timeframe=CRYPTO_TIMEFRAME_CHOICES,
    )
    async def markets_crypto(interaction: discord.Interaction,
                             coin: app_commands.Choice[str],
                             timeframe: app_commands.Choice[str] = None):
        symbol = coin.value
        tf     = timeframe.value if timeframe else "6mo"
        await interaction.response.defer()

        # ── hashrate ──────────────────────────────────────────────────────────
        if symbol == "HASHRATE":
            png_out = os.path.join(op, "markets/btcHashrate.png")
            proc = await asyncio.create_subprocess_exec(
                "Rscript", os.path.join(rp, "btcHashrate.R"), png_out,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            try:
                _, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)
            except asyncio.TimeoutError:
                proc.kill(); await proc.communicate()
                await interaction.followup.send("⏱️ hashrate chart timed out"); return
            if not os.path.exists(png_out):
                await interaction.followup.send(f"❌ hashrate chart failed\n```{stderr.decode()[-800:]}```"); return
            await interaction.followup.send(
                "⛏️ **BTC Network Hashrate**",
                files=[discord.File(png_out, filename="btcHashrate.png")]
            )
            return

        # ── rainbow chart ─────────────────────────────────────────────────────
        if symbol == "RAINBOW":
            png_out = os.path.join(op, "markets/btcRainbow.png")
            proc = await asyncio.create_subprocess_exec(
                "Rscript", os.path.join(rp, "btcRainbow.R"), png_out,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            try:
                _, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)
            except asyncio.TimeoutError:
                proc.kill(); await proc.communicate()
                await interaction.followup.send("⏱️ rainbow chart timed out"); return
            if not os.path.exists(png_out):
                await interaction.followup.send(f"❌ rainbow chart failed\n```{stderr.decode()[-800:]}```"); return
            await interaction.followup.send(
                "🌈 **BTC Rainbow Chart** - power law regression + halving cycles",
                files=[discord.File(png_out, filename="btcRainbow.png")]
            )
            return

        # ── NUPL ──────────────────────────────────────────────────────────────
        if symbol == "NUPL":
            png_out = os.path.join(op, "markets/btcNUPL.png")
            proc = await asyncio.create_subprocess_exec(
                "Rscript", os.path.join(rp, "btcNUPL.R"), png_out,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            try:
                _, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)
            except asyncio.TimeoutError:
                proc.kill(); await proc.communicate()
                await interaction.followup.send("⏱️ NUPL chart timed out"); return
            if not os.path.exists(png_out):
                await interaction.followup.send(f"❌ NUPL chart failed\n```{stderr.decode()[-800:]}```"); return
            await interaction.followup.send(
                "📊 **BTC NUPL** - Net Unrealized Profit/Loss by sentiment zone",
                files=[discord.File(png_out, filename="btcNUPL.png")]
            )
            return

        # ── MVRV ──────────────────────────────────────────────────────────────
        if symbol == "MVRV":
            png_out = os.path.join(op, "markets/btcMVRV.png")
            proc = await asyncio.create_subprocess_exec(
                "Rscript", os.path.join(rp, "btcMVRV.R"), png_out,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            try:
                _, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)
            except asyncio.TimeoutError:
                proc.kill(); await proc.communicate()
                await interaction.followup.send("⏱️ MVRV chart timed out"); return
            if not os.path.exists(png_out):
                await interaction.followup.send(f"❌ MVRV chart failed\n```{stderr.decode()[-800:]}```"); return
            await interaction.followup.send(
                "📊 **BTC MVRV Ratio** - Market Value to Realized Value",
                files=[discord.File(png_out, filename="btcMVRV.png")]
            )
            return

        # ── BTC S2F Power Law ─────────────────────────────────────────────────
        if symbol == "S2F":
            png_out = os.path.join(op, "markets/btcS2F.png")
            proc = await asyncio.create_subprocess_exec(
                "Rscript", os.path.join(rp, "btcS2F.R"), png_out,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            try:
                _, stderr = await asyncio.wait_for(proc.communicate(), timeout=90)
            except asyncio.TimeoutError:
                proc.kill(); await proc.communicate()
                await interaction.followup.send("⏱️ S2F chart timed out"); return
            if not os.path.exists(png_out):
                await interaction.followup.send(f"❌ S2F chart failed\n```{stderr.decode()[-800:]}```"); return
            await interaction.followup.send(
                "📐 **BTC Stock-to-Flow (S2F) Power Law** - ln(P) = a + b·ln(S2F)",
                files=[discord.File(png_out, filename="btcS2F.png")]
            )
            return

        # ── BTC Dominance ─────────────────────────────────────────────────────
        if symbol == "DOMINANCE":
            png_out = os.path.join(op, "markets/btcDominance.png")
            proc = await asyncio.create_subprocess_exec(
                "Rscript", os.path.join(rp, "btcDominance.R"), png_out,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            try:
                _, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)
            except asyncio.TimeoutError:
                proc.kill(); await proc.communicate()
                await interaction.followup.send("⏱️ BTC dominance chart timed out"); return
            if not os.path.exists(png_out):
                await interaction.followup.send(f"❌ BTC dominance chart failed\n```{stderr.decode()[-800:]}```"); return
            await interaction.followup.send(
                "🟠 **BTC Dominance** - % of total crypto market cap",
                files=[discord.File(png_out, filename="btcDominance.png")]
            )
            return

        if symbol == "MINERCAP":
            png_out = os.path.join(op, "markets/btcMinerCap.png")
            proc = await asyncio.create_subprocess_exec(
                "Rscript", os.path.join(rp, "btcMinerCapitulation.R"), png_out,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            try:
                _, stderr = await asyncio.wait_for(proc.communicate(), timeout=90)
            except asyncio.TimeoutError:
                proc.kill(); await proc.communicate()
                await interaction.followup.send("⏱️ miner capitulation chart timed out"); return
            if not os.path.exists(png_out):
                await interaction.followup.send(f"❌ miner capitulation chart failed\n```{stderr.decode()[-800:]}```"); return
            await interaction.followup.send(
                "⛏️ **BTC Miner Capitulation** - Price / Price at Difficulty Bottom, colored by blocks since bottom",
                files=[discord.File(png_out, filename="btcMinerCap.png")]
            )
            return

        if symbol == "REALIZED":
            png_out = os.path.join(op, "markets/btcRealizedPrice.png")
            proc = await asyncio.create_subprocess_exec(
                "Rscript", os.path.join(rp, "btcRealizedPrice.R"), png_out,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            try:
                _, stderr = await asyncio.wait_for(proc.communicate(), timeout=90)
            except asyncio.TimeoutError:
                proc.kill(); await proc.communicate()
                await interaction.followup.send("⏱️ realized price chart timed out"); return
            if not os.path.exists(png_out):
                await interaction.followup.send(f"❌ realized price chart failed\n```{stderr.decode()[-800:]}```"); return
            await interaction.followup.send(
                "📊 **BTC Realized Price** - Realized Price / True Market Mean / Active Investor Mean / STH Cost Basis",
                files=[discord.File(png_out, filename="btcRealizedPrice.png")]
            )
            return

        fetch_proc = await asyncio.create_subprocess_exec(
            PYTHON, os.path.join(pp, "fetchCryptoBars.py"), symbol, tf,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        try:
            _, fetch_err = await asyncio.wait_for(fetch_proc.communicate(), timeout=60)
        except asyncio.TimeoutError:
            fetch_proc.kill(); await fetch_proc.communicate()
            await interaction.followup.send(f"Data fetch timed out for **{symbol}**."); return
        if fetch_proc.returncode != 0:
            await interaction.followup.send(f"Error fetching data for **{symbol}**.\n```{fetch_err.decode()[-1500:]}```")
            return

        chart_proc = await asyncio.create_subprocess_exec(
            "Rscript", os.path.join(rp, "cryptoChart.R"), symbol, tf,
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        try:
            _, chart_err = await asyncio.wait_for(chart_proc.communicate(), timeout=60)
        except asyncio.TimeoutError:
            chart_proc.kill(); await chart_proc.communicate()
            await interaction.followup.send(f"Chart generation timed out for **{symbol}**."); return
        if chart_proc.returncode != 0:
            await interaction.followup.send(f"Error generating chart for **{symbol}**.\n```{chart_err.decode()[-1500:]}```")
            return
        out = os.path.join(op, "markets/cryptochart.png")
        if os.path.exists(out):
            await interaction.followup.send(content=f"**{symbol}/USD**", file=discord.File(out))
        else:
            await interaction.followup.send("Chart file not found.")

    # ─────────────────────────────────────────────────────────────────────────
    # SPACE GROUP  /space <subcommand>
    # ─────────────────────────────────────────────────────────────────────────
    space_group = app_commands.Group(name="space", description="space / launch commands", guild_ids=[guild.id])

    @space_group.command(name="nextlaunch", description="next rocket launch from KSC")
    async def nextlaunch(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "spaceLaunches.py"))
        csv = os.path.join(op, "aerospace/next_launch.csv")
        if not os.path.exists(csv):
            await _send(interaction, "🚫 Couldn't find launch data.", ephemeral=True); return
        row = pd.read_csv(csv).iloc[0]
        mission_desc = str(row["Mission"])
        if len(mission_desc) > 1000:
            mission_desc = mission_desc[:997] + "..."
        emb = discord.Embed(
            title=f"⏳ **T - {row['T-minus']}**",
            description="Next Launch from Kennedy Space Center",
            color=0x5865F2,
        )
        emb.add_field(name="🚀 Mission",            value=f"{row['Name']}\n{mission_desc}", inline=False)
        emb.add_field(name="📋 Status",              value=row["Status"],                   inline=True)
        emb.add_field(name="🗓️ Launch Window Opens", value=row["Window (ET)"],              inline=True)
        emb.add_field(name="🏢 Agency",              value=row["Provider"],                 inline=True)
        emb.add_field(name="📍 Launch Pad",          value=row["Pad"],                      inline=False)
        if isinstance(row["Image"], str) and row["Image"].startswith("http"):
            emb.set_image(url=row["Image"])
        await _send(interaction, embed=emb)


    @space_group.command(name="isspass", description="next ISS passes over Jacksonville")
    async def isspass(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "issPass.py"))
        csv_path = os.path.join(op, "aerospace/issPasses.csv")
        if not os.path.exists(csv_path):
            await _send(interaction, "couldn't compute ISS passes :(", ephemeral=True)
            return

        df = pd.read_csv(csv_path)
        if df.empty:
            await _send(interaction, "no ISS passes found in the next 7 days")
            return

        # lead with the next visible pass if one exists, otherwise next pass at all
        visible = df[df["visible"] == True]
        next_visible = visible.iloc[0] if not visible.empty else None
        next_any     = df.iloc[0]
        featured     = next_visible if next_visible is not None else next_any

        def duration_fmt(s):
            return f"{int(s) // 60}m {int(s) % 60}s"

        def el_bar(el):
            filled = round(el / 10)  # max ~90 deg -> 9 blocks
            return "█" * filled + "░" * (9 - min(filled, 9)) + f"  {el}°"

        # ── main embed ────────────────────────────────────────────────────────
        is_vis = bool(featured["visible"])
        color  = 0x44ccff if is_vis else 0x555577
        eye    = "👁️  Visible pass" if is_vis else "🌑  Pass (ISS in shadow)"

        emb = discord.Embed(
            title=f"Next ISS Pass Over Jacksonville",
            description=f"**{eye}**",
            color=color,
        )
        emb.add_field(name="📅 When (ET)",   value=featured["rise_et"],              inline=False)
        emb.add_field(name="🧭 Rises from",  value=featured["rise_az"],              inline=True)
        emb.add_field(name="🏔️ Max elevation", value=el_bar(featured["max_el"]),     inline=True)
        emb.add_field(name="🧭 Sets toward", value=featured["set_az"],               inline=True)
        emb.add_field(name="⏱️ Duration",    value=duration_fmt(featured["duration_s"]), inline=True)

        if not is_vis and next_visible is not None:
            emb.add_field(
                name="✨ Next visible pass",
                value=next_visible["rise_et"],
                inline=False
            )

        # ── upcoming passes table ─────────────────────────────────────────────
        lines = []
        for _, row in df.head(5).iterrows():
            eye_icon = "👁️" if row["visible"] else "🌑"
            lines.append(
                f"{eye_icon} **{row['rise_et']}**  ·  "
                f"↑{row['rise_az']} → ↓{row['set_az']}  ·  "
                f"{row['max_el']}° max  ·  {duration_fmt(row['duration_s'])}"
            )
        emb.add_field(name="📋 Next 5 passes", value="\n".join(lines), inline=False)
        emb.set_footer(text="TLE data: Celestrak · 👁️ = dark sky + ISS in sunlight (naked eye visible)")
        emb.set_thumbnail(url="https://upload.wikimedia.org/wikipedia/commons/thumb/0/04/International_Space_Station_after_undocking_of_STS-132.jpg/600px-International_Space_Station_after_undocking_of_STS-132.jpg")

        await _send(interaction, embed=emb)

    tree.add_command(space_group)

    # ─────────────────────────────────────────────────────────────────────────
    # F1 GROUP  /f1 <subcommand>
    # ─────────────────────────────────────────────────────────────────────────
    f1_group = app_commands.Group(name="f1", description="Formula 1", guild_ids=[guild.id])

    @f1_group.command(name="nextrace", description="next Formula 1 race weekend")
    async def f1_nextrace(interaction: discord.Interaction):
        await _defer(interaction)

        def _fetch():
            import urllib.request, json
            url = "https://api.jolpi.ca/ergast/f1/current/next.json"
            with urllib.request.urlopen(url, timeout=15) as r:
                return json.loads(r.read())

        try:
            data  = await asyncio.to_thread(_fetch)
            races = data["MRData"]["RaceTable"]["Races"]
            if not races:
                await _send(interaction, "no upcoming races found :(", ephemeral=True)
                return
            race = races[0]
        except Exception as e:
            await _send(interaction, f"couldn't fetch F1 data: {e}", ephemeral=True)
            return

        # ── parse ─────────────────────────────────────────────────────────────
        name     = race["raceName"]
        circuit  = race["Circuit"]["circuitName"]
        locality = race["Circuit"]["Location"]["locality"]
        country  = race["Circuit"]["Location"]["country"]
        date     = race["date"]               # YYYY-MM-DD
        time_utc = race.get("time", "")       # HH:MM:SSZ or missing

        # format race date nicely
        from datetime import datetime, timezone, timedelta
        try:
            if time_utc:
                dt_utc = datetime.strptime(f"{date}T{time_utc}", "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
                dt_et  = dt_utc.astimezone(timezone(timedelta(hours=-4)))  # EDT
                race_time_str = dt_et.strftime("%a %b %-d, %-I:%M %p ET")
                days_away = (dt_utc.date() - datetime.now(timezone.utc).date()).days
            else:
                dt_date = datetime.strptime(date, "%Y-%m-%d")
                race_time_str = dt_date.strftime("%a %b %-d")
                days_away = (dt_date.date() - datetime.now(timezone.utc).date()).days
        except Exception:
            race_time_str = date
            days_away = "?"

        # ── session schedule ─────────────────────────────────────────────────
        session_fields = []
        session_keys = [
            ("FirstPractice",  "🔧 Practice 1"),
            ("SecondPractice", "🔧 Practice 2"),
            ("ThirdPractice",  "🔧 Practice 3"),
            ("SprintQualifying", "⚡ Sprint Quali"),
            ("Sprint",         "⚡ Sprint Race"),
            ("Qualifying",     "⏱️ Qualifying"),
        ]
        for key, label in session_keys:
            if key in race:
                s = race[key]
                try:
                    s_utc = datetime.strptime(f"{s['date']}T{s['time']}", "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
                    s_et  = s_utc.astimezone(timezone(timedelta(hours=-4)))
                    val   = s_et.strftime("%a %-I:%M %p ET")
                except Exception:
                    val = s["date"]
                session_fields.append((label, val))

        # ── embed ─────────────────────────────────────────────────────────────
        flag_map = {
            "Australia": "🇦🇺", "Bahrain": "🇧🇭", "Saudi Arabia": "🇸🇦",
            "Japan": "🇯🇵", "China": "🇨🇳", "United States": "🇺🇸",
            "Italy": "🇮🇹", "Monaco": "🇲🇨", "Canada": "🇨🇦",
            "Spain": "🇪🇸", "Austria": "🇦🇹", "United Kingdom": "🇬🇧",
            "Hungary": "🇭🇺", "Belgium": "🇧🇪", "Netherlands": "🇳🇱",
            "Azerbaijan": "🇦🇿", "Singapore": "🇸🇬", "Mexico": "🇲🇽",
            "Brazil": "🇧🇷", "Las Vegas": "🇺🇸", "Qatar": "🇶🇦",
            "UAE": "🇦🇪", "Abu Dhabi": "🇦🇪",
        }
        flag = flag_map.get(country, "🏁")

        emb = discord.Embed(
            title=f"{flag}  {name}",
            description=f"**{circuit}** - {locality}, {country}",
            color=0xe10600,   # F1 red
        )
        emb.add_field(name="🏎️ Race",        value=race_time_str,      inline=True)
        emb.add_field(name="📅 Days away",   value=str(days_away),     inline=True)
        for label, val in session_fields:
            emb.add_field(name=label, value=val, inline=True)
        emb.set_footer(text="Data: jolpica-f1 · times in ET")
        logo_path = os.path.expanduser("~/discordBot/stickers/f1.png")
        emb.set_thumbnail(url="attachment://f1.png")
        await interaction.followup.send(embed=emb, file=discord.File(logo_path, filename="f1.png"))

    @f1_group.command(name="standings", description="current F1 driver and constructor standings")
    async def f1_standings(interaction: discord.Interaction):
        await _defer(interaction)

        import urllib.request, json
        def _fetch_drivers():
            url = "https://api.jolpi.ca/ergast/f1/current/driverStandings.json"
            with urllib.request.urlopen(url, timeout=15) as r:
                return json.loads(r.read())

        def _fetch_constructors():
            url = "https://api.jolpi.ca/ergast/f1/current/constructorStandings.json"
            with urllib.request.urlopen(url, timeout=15) as r:
                return json.loads(r.read())

        try:
            d_data, c_data = await asyncio.gather(
                asyncio.to_thread(_fetch_drivers),
                asyncio.to_thread(_fetch_constructors),
            )
        except Exception as e:
            await _send(interaction, f"couldn't fetch F1 standings: {e}", ephemeral=True)
            return

        try:
            sl        = d_data["MRData"]["StandingsTable"]["StandingsLists"][0]
            season    = sl["season"]
            round_num = sl["round"]
            drivers   = sl["DriverStandings"]
            constructors = c_data["MRData"]["StandingsTable"]["StandingsLists"][0]["ConstructorStandings"]
        except (KeyError, IndexError) as e:
            await _send(interaction, f"standings data missing: {e}", ephemeral=True)
            return

        # ── position medals ──────────────────────────────────────────────────────
        medals = {1: "🥇", 2: "🥈", 3: "🥉"}

        # ── driver standings (top 10) ────────────────────────────────────────────
        driver_lines = []
        for d in drivers[:10]:
            pos      = int(d["position"])
            medal    = medals.get(pos, f"`{pos:>2}.`")
            code     = d["Driver"]["code"]
            team     = d["Constructors"][0]["name"] if d["Constructors"] else ""
            pts      = d["points"]
            wins     = d["wins"]
            win_str  = f" · {wins}W" if int(wins) > 0 else ""
            driver_lines.append(f"{medal} **{code}** {pts} pts{win_str}  _{team}_")

        # ── constructor standings (all, usually 10) ──────────────────────────────
        constructor_lines = []
        for c in constructors[:10]:
            pos     = int(c["position"])
            medal   = medals.get(pos, f"`{pos:>2}.`")
            name    = c["Constructor"]["name"]
            pts     = c["points"]
            wins    = c["wins"]
            win_str = f" · {wins}W" if int(wins) > 0 else ""
            constructor_lines.append(f"{medal} **{name}** {pts} pts{win_str}")

        emb = discord.Embed(
            title=f"🏎️  F1 {season} Standings - Round {round_num}",
            color=0xe10600,
        )
        emb.add_field(
            name="🪖 Drivers (Top 10)",
            value="\n".join(driver_lines) or "no data",
            inline=False,
        )
        emb.add_field(
            name="🏭 Constructors",
            value="\n".join(constructor_lines) or "no data",
            inline=False,
        )
        emb.set_footer(text="Data: jolpica-f1")
        logo_path = os.path.expanduser("~/discordBot/stickers/f1.png")
        emb.set_thumbnail(url="attachment://f1.png")
        await interaction.followup.send(embed=emb, file=discord.File(logo_path, filename="f1.png"))

    tree.add_command(f1_group)

    # ─────────────────────────────────────────────────────────────────────────
    # MLB GROUP  /mlb <subcommand>
    # ─────────────────────────────────────────────────────────────────────────
    mlb_group = app_commands.Group(name="mlb", description="Major League Baseball", guild_ids=[guild.id])

    @mlb_group.command(name="today", description="MLB games today")
    async def mlb_today(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "mlbToday.R"))

        csv_path = os.path.join(op, "sports/mlb/gamesToday.csv")

        try:
            df = pd.read_csv(csv_path)
        except FileNotFoundError:
            await interaction.followup.send("❌ Could not load today's MLB schedule.")
            return

        if df.empty:
            await interaction.followup.send("No MLB games scheduled for today.")
            return

        today_str = datetime.today().strftime("%B %d, %Y")
        embed = discord.Embed(
            title=f"⚾ MLB Games - {today_str}",
            color=0x002D72
        )

        for _, row in df.iterrows():
            away  = row["teams_away_team_name"]
            home  = row["teams_home_team_name"]
            state = row["status_abstract_game_state"]  # "Preview", "Live", "Final"
            venue = row["venue_name"]
            time  = row.get("game_time", "TBD")

            away_pct = row.get("teams_away_league_record_pct", "")
            home_pct = row.get("teams_home_league_record_pct", "")

            away_rec = f"({away_pct})" if pd.notna(away_pct) and away_pct != "" else ""
            home_rec = f"({home_pct})" if pd.notna(home_pct) and home_pct != "" else ""

            if state == "Final":
                away_score = int(row["teams_away_score"])
                home_score = int(row["teams_home_score"])
                away_w = "🏆 " if away_score > home_score else ""
                home_w = "🏆 " if home_score > away_score else ""
                value = (
                    f"{away_w}**{away}** - {away_score}\n"
                    f"{home_w}**{home}** - {home_score}\n"
                    f"*Final • {venue}*"
                )
            elif state == "Live":
                away_score = int(row["teams_away_score"])
                home_score = int(row["teams_home_score"])
                value = (
                    f"🔴 **{away}** - {away_score}\n"
                    f"🔴 **{home}** - {home_score}\n"
                    f"*Live • {venue}*"
                )
            else:  # Preview
                value = f"*{time} ET • {venue}*"

            embed.add_field(
                name=f"{away} ({away_pct}) @ {home} ({home_pct})",
                value=value,
                inline=False
            )

        embed.set_footer(text="Data via MLB Stats API")
        await interaction.followup.send(embed=embed)

    @mlb_group.command(name="tomorrow", description="MLB games tomorrow")
    async def mlb_tomorrow(interaction: discord.Interaction):
        await _defer(interaction)
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "mlbtomorrow.R"))

        csv_path = os.path.join(op, "sports/mlb/gamestomorrow.csv")

        try:
            df = pd.read_csv(csv_path)
        except FileNotFoundError:
            await _send(interaction, "❌ Could not load tomorrow's MLB schedule.")
            return

        if df.empty:
            await _send(interaction, "No MLB games scheduled for tomorrow.")
            return

        tomorrow_str = (datetime.today() + timedelta(days=1)).strftime("%B %d, %Y")
        embed = discord.Embed(
            title=f"⚾ MLB Games - {tomorrow_str}",
            color=0x002D72
        )

        for _, row in df.iterrows():
            away     = row["teams_away_team_name"]
            home     = row["teams_home_team_name"]
            away_pct = row.get("teams_away_league_record_pct", "")
            home_pct = row.get("teams_home_league_record_pct", "")
            venue    = row["venue_name"]
            time     = row.get("game_time", "TBD")

            embed.add_field(
                name=f"{away} @ {home}",
                value=f"*{time} ET • {venue}*",
                inline=False
            )

        embed.set_footer(text="Data via MLB Stats API")
        await _send(interaction, embed=embed)

    @mlb_group.command(name="gmscore", description="World Sillies GM Score - full-season z-score composite: draft VOE, lineup eff, transactions, record")
    async def mlb_gmscore(interaction: discord.Interaction):
        await _defer(interaction)
        import json as _json

        await interaction.followup.send("⚾ crunching full-season GM scores - hang tight ~60s...", ephemeral=True)

        csv_path = os.path.join(op, "sports/mlb/fantasy/gm_scores.csv")
        plot_path = os.path.join(op, "sports/mlb/fantasy/gm_score_plot.png")
        gm_path   = os.path.join(op, "sports/mlb/fantasy/gm_scores.json")

        # Run the Python data script
        proc = await asyncio.create_subprocess_exec(
            PYTHON, os.path.join(pp, "worldSilliesGMScore.py"),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=180)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.communicate()
            await _send(interaction, "⏱️ GM score timed out", ephemeral=True)
            return

        if not os.path.exists(gm_path):
            err = stderr.decode()[-500:] if stderr else "no output"
            await _send(interaction, f"❌ GM score data failed\n```{err}```", ephemeral=True)
            return

        # Run R plot
        await asyncio.to_thread(
            _run, "Rscript", os.path.join(rp, "mlbGMScore.R"), csv_path, plot_path
        )

        with open(gm_path) as f:
            data = _json.load(f)

        teams   = data.get("teams", [])
        n_weeks = data.get("n_weeks", "?")

        if not teams:
            await _send(interaction, "❌ no GM score data found", ephemeral=True)
            return

        grade_colors = {
            "A+": 0x00C853, "A": 0x00C853, "A-": 0x64DD17,
            "B+": 0xAEEA00, "B": 0xC6FF00, "B-": 0xFFFF00,
            "C+": 0xFFD600, "C": 0xFFAB00, "C-": 0xFF6D00,
            "D+": 0xFF3D00, "D": 0xDD2C00, "F": 0xB71C1C,
        }
        grade_emoji = {
            "A+": "🏆", "A": "🌟", "A-": "✅",
            "B+": "👍", "B": "👍", "B-": "👍",
            "C+": "➡️", "C": "➡️", "C-": "➡️",
            "D+": "⚠️", "D": "⚠️", "F": "💀",
        }

        def fmt_z(z):
            return f"(z={'+' if z >= 0 else ''}{z:.2f})"

        dock = next((t for t in teams if "dock" in t["team_name"].lower()), None)
        emb_color = grade_colors.get(dock["grade"], 0x002D72) if dock else 0x002D72

        emb = discord.Embed(
            title=f"⚾ World Sillies GM Score - {n_weeks} Weeks",
            description="Full-season composite: Draft VOE + Lineup Efficiency + Transaction Net + Record\nAll components z-scored and summed equally.",
            color=emb_color,
        )

        for i, t in enumerate(teams):
            rank       = i + 1
            name       = t["team_name"]
            grade      = t["grade"]
            gm         = t["gm_score"]
            wins       = t["wins"]
            losses     = t["losses"]
            pts        = t["pts"]
            draft_voe  = t["draft_voe"]
            avg_eff    = t["avg_eff"] * 100
            txn_net    = t["txn_net"]
            z_d        = t["z_draft"]
            z_e        = t["z_eff"]
            z_t        = t["z_txn"]
            z_r        = t["z_record"]
            top_pick   = t.get("top_pick")
            worst_pick = t.get("worst_pick")

            emoji      = grade_emoji.get(grade, "➡️")
            rank_medal = ["🥇", "🥈", "🥉"][i] if i < 3 else f"{rank}."
            gm_str     = f"{'+' if gm >= 0 else ''}{gm:.2f}"

            lines = [
                f"**{wins}-{losses}**  {pts:.0f} PF",
                f"`Draft VOE {draft_voe:+.0f}` {fmt_z(z_d)}  `Lineup {avg_eff:.1f}%` {fmt_z(z_e)}",
                f"`Txn Net {txn_net:+.0f}` {fmt_z(z_t)}  `Record` {fmt_z(z_r)}",
            ]
            if top_pick:
                lines.append(f"⭐ best pick: {top_pick['name']} R{top_pick['round']} ({top_pick['pts']:.0f} pts, VOE {top_pick['voe']:+.0f})")
            if worst_pick and worst_pick.get("voe", 0) < -20:
                lines.append(f"💀 biggest bust: {worst_pick['name']} R{worst_pick['round']} (VOE {worst_pick['voe']:+.0f})")

            emb.add_field(
                name=f"{rank_medal} {emoji} **{grade}** {gm_str}  {name}",
                value="\n".join(lines),
                inline=False,
            )

        emb.set_footer(text="Draft VOE = pts above round median - Lineup Eff = starter/optimal - Txn = recent adds/trades net pts")

        if os.path.exists(plot_path):
            mlb_plot_file = discord.File(plot_path, filename="gm_score_plot.png")
            emb.set_image(url="attachment://gm_score_plot.png")
            await _send(interaction, embed=emb, file=mlb_plot_file)
        else:
            await _send(interaction, embed=emb)

    @mlb_group.command(name="fantasystandings", description="World Sillies fantasy baseball standings")
    async def mlb_fantasystandings(interaction: discord.Interaction):
        await _defer(interaction)

        await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "worldSilliesStandings.py"))

        csv_path = os.path.join(op, "sports/mlb/fantasy/standings.csv")
        if not os.path.exists(csv_path):
            await _send(interaction, "couldn't fetch standings :(", ephemeral=True)
            return

        import csv
        with open(csv_path, newline="") as f:
            rows = list(csv.DictReader(f))

        ICONS = {
            1: "🏆", 2: "🥈", 3: "🥉",
            4: "4️⃣", 5: "5️⃣", 6: "6️⃣",
            7: "7️⃣", 8: "8️⃣", 9: "9️⃣", 10: "🔟",
        }

        embed = discord.Embed(
            title="⚾ World Sillies - Fantasy Standings",
            color=0x002D72,
        )

        rank_col   = ""
        team_col   = ""
        record_col = ""

        for row in rows:
            rank   = int(row["rank"])
            icon   = ICONS.get(rank, f"`{rank}`")
            rank_col   += f"{icon}\n"
            team_col   += f"**{row['team_name']}** - {row['owner']}\n"
            record_col += f"`{row['wins']}-{row['losses']}`\n"

        embed.add_field(name="Rank",      value=rank_col,   inline=True)
        embed.add_field(name="Team - Owner",   value=team_col,   inline=True)
        embed.add_field(name="Record", value=record_col, inline=True)
        embed.set_footer(text="Data via ESPN Fantasy API")

        await _send(interaction, embed=embed)

    @mlb_group.command(name="fantasymap", description="World Sillies fantasy analysis")
    @app_commands.describe(mode="Select visualization mode")
    @app_commands.choices(mode=[
        app_commands.Choice(name="Points Map (PF vs PA)", value="points"),
        app_commands.Choice(name="Risk Analysis (Mean vs Volatility)", value="risk"),
    ])
    async def mlb_fantasymap(
        interaction: discord.Interaction,
        mode: app_commands.Choice[str],
    ):
        await _defer(interaction)
        
        mode_value = mode.value
        
        if mode_value.lower() == "points":
            await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "worldSilliesMap.py"))
            await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "worldSilliesMap.R"))
            img = os.path.join(op, "sports/mlb/fantasy/fantasyMap.png")
        elif mode_value.lower() == "risk":
            await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "worldSilliesRisk.py"))
            await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "worldSilliesRisk.R"))
            img = os.path.join(op, "sports/mlb/fantasy/fantasyRisk.png")
        else:
            await _send(interaction, f"Unknown mode: {mode_value}. Use 'points' or 'risk'.", ephemeral=True)
            return
        
        if not os.path.exists(img):
            await _send(interaction, "couldn't generate the plot :(", ephemeral=True)
            return
        await _send(interaction, file=discord.File(img))

    @mlb_group.command(name="sharpe", description="Sharpe-ratio style consistency stats: ERA/WHIP (pitching) or OBP/OPS (hitting)")
    @app_commands.describe(stat="Select stat", scope="All players, or free agents only")
    @app_commands.choices(
        stat=[
            app_commands.Choice(name="ERA Sharpe (pitching)", value="era"),
            app_commands.Choice(name="WHIP Sharpe (pitching)", value="whip"),
            app_commands.Choice(name="OBP Sharpe (hitting)", value="obp"),
            app_commands.Choice(name="OPS Sharpe (hitting)", value="ops"),
        ],
        scope=[
            app_commands.Choice(name="All Players", value="all"),
            app_commands.Choice(name="Free Agents Only", value="fa"),
        ],
    )
    async def mlb_sharpe(
        interaction: discord.Interaction,
        stat: app_commands.Choice[str],
        scope: str = "all",
    ):
        await _defer(interaction)

        stat_value = stat.value
        fa_csv = os.path.join(op, "sports/mlb/fantasy/freeagents.csv")
        fa_names_arg = "ALL"

        if scope == "fa":
            import csv as _csv
            is_pitching = stat_value in ("era", "whip")
            positions = ["SP", "RP"] if is_pitching else ["C", "1B", "2B", "3B", "SS", "OF"]
            all_fa_names = []
            for pos in positions:
                await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "worldSilliesFA.py"), pos, "50")
                if os.path.exists(fa_csv):
                    with open(fa_csv, newline="") as f:
                        pos_names = [r["player_name"] for r in _csv.DictReader(f) if r.get("player_name")]
                    all_fa_names.extend(pos_names)
            seen = set()
            all_fa_names = [n for n in all_fa_names if not (n in seen or seen.add(n))]
            if not all_fa_names:
                await _send(interaction, "no free agents found.", ephemeral=True)
                return
            fa_names_arg = "|".join(all_fa_names)

        if stat_value == "era":
            img = os.path.join(op, "sports/mlb/fantasy/eraSharpe.png")
            await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "mlbERASharpe.R"), img, "8", "12", fa_names_arg)
        elif stat_value == "whip":
            img = os.path.join(op, "sports/mlb/fantasy/whipSharpe.png")
            await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "mlbWHIPSharpe.R"), img, "8", "12", fa_names_arg)
        else:  # obp or ops
            img = os.path.join(op, f"sports/mlb/fantasy/{stat_value}Sharpe.png")
            await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "mlbOBPSharpe.R"), img, stat_value, "20", fa_names_arg)

        if not os.path.exists(img):
            await _send(interaction, "couldn't generate the sharpe plot :(", ephemeral=True)
            return
        await _send(interaction, file=discord.File(img))

    @mlb_group.command(name="fantasyscoreboard", description="World Sillies live fantasy baseball scoreboard")
    async def mlb_fantasyscoreboard(interaction: discord.Interaction):
        await _defer(interaction)

        await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "worldSilliesScoreboard.py"))

        csv_path = os.path.join(op, "sports/mlb/fantasy/scoreboard.csv")
        if not os.path.exists(csv_path):
            await _send(interaction, "couldn't fetch the scoreboard :(", ephemeral=True)
            return

        import csv
        with open(csv_path, newline="") as f:
            rows = list(csv.DictReader(f))

        embed = discord.Embed(
            title="⚾ World Sillies - Scoreboard",
            color=0x002D72,
        )

        for row in rows:
            home      = row["home_team"].strip()
            away      = row["away_team"].strip()
            home_score = float(row["home_score"])
            away_score = float(row["away_score"])

            # trophy on the winning side, dash if tied
            if home_score > away_score:
                home_str = f"🏆 **{home}**"
                away_str = away
            elif away_score > home_score:
                home_str = home
                away_str = f"🏆 **{away}**"
            else:
                home_str = f"**{home}**"
                away_str = f"**{away}**"

            embed.add_field(
                name=f"{away_str}  vs  {home_str}",
                value=f"`{away_score:.1f}`  -  `{home_score:.1f}`",
                inline=False,
            )

        embed.set_footer(text="Data via ESPN Fantasy API")
        await _send(interaction, embed=embed)

        # team names for autocomplete - update if your league changes
    SILLIES_TEAMS = [
        "dock ellis fan club",
        "Chandler Simpson Worshipper",
        "UNCLE CUCKUS",
        "2 balls 1 bat",
        "Jose Caballero",
        "Zach's Baseball Classic",
        "Nolan Ryan's Right Hook",
        "JungHooLee is My Father",
    ]
 
    async def sillies_team_autocomplete(interaction: discord.Interaction, current: str):
        return [
            app_commands.Choice(name=t, value=t)
            for t in SILLIES_TEAMS if current.lower() in t.lower()
        ][:25]
 
    @mlb_group.command(name="fantasyroster", description="World Sillies roster & today's points for a team")
    @app_commands.describe(team="fantasy team name")
    @app_commands.autocomplete(team=sillies_team_autocomplete)
    async def mlb_fantasyroster(interaction: discord.Interaction, team: str):
        await _defer(interaction)

        print("DEBUG pp:", pp)
 
        await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "worldSilliesRoster.py"))
 
        csv_path = os.path.join(op, "sports/mlb/fantasy/roster.csv")
        if not os.path.exists(csv_path):
            await _send(interaction, "couldn't fetch roster data :(", ephemeral=True)
            return
 
        import csv as _csv
        with open(csv_path, newline="") as f:
            all_rows = list(_csv.DictReader(f))
 
        # fuzzy-ish match in case of trailing spaces (e.g. "JungHooLee is My Father ")
        team_rows = [r for r in all_rows if r["team_name"].strip().lower() == team.strip().lower()]
 
        if not team_rows:
            await _send(interaction, f"couldn't find team **{team}** in the roster data.", ephemeral=True)
            return
 
        active = [r for r in team_rows if r["slot_position"] not in ("BE", "IL")]
        bench  = [r for r in team_rows if r["slot_position"] == "BE"]
        il     = [r for r in team_rows if r["slot_position"] == "IL"]
 
        def fmt_player(r):
            pts = float(r["points"])
            pts_str = f"`{pts:+.1f}`" if pts != 0 else "`  0.0`"
            inj = " 🤕" if r["injury_status"] not in ("ACTIVE", "NORMAL", "") else ""
            return f"{pts_str} **{r['player_name']}**{inj} ({r['slot_position']} · {r['position']})"
 
        total_today = sum(float(r["points"]) for r in active)
 
        embed = discord.Embed(
            title=f"⚾ {team.strip()} - Today's Roster",
            description=f"**Points today (active): `{total_today:.1f}`**",
            color=0x002D72,
        )
 
        if active:
            embed.add_field(
                name="🟢 Active",
                value="\n".join(fmt_player(r) for r in active) or "-",
                inline=False,
            )
        if bench:
            embed.add_field(
                name="🪑 Bench",
                value="\n".join(fmt_player(r) for r in bench) or "-",
                inline=False,
            )
        if il:
            embed.add_field(
                name="🏥 IL",
                value="\n".join(fmt_player(r) for r in il) or "-",
                inline=False,
            )
 
        embed.set_footer(text="Data via ESPN Fantasy API")
        await _send(interaction, embed=embed)

    @mlb_group.command(name="fantasyfa", description="World Sillies top 10 free agents by position")
    @app_commands.describe(position="player position to look up")
    @app_commands.choices(position=[
        app_commands.Choice(name="PT - Probable Pitchers Today",    value="PT"),
        app_commands.Choice(name="PP - Probable Pitchers Tomorrow", value="PP"),
        app_commands.Choice(name="SP - Starting Pitcher", value="SP"),
        app_commands.Choice(name="RP - Relief Pitcher",   value="RP"),
        app_commands.Choice(name="C  - Catcher",          value="C"),
        app_commands.Choice(name="1B - First Base",       value="1B"),
        app_commands.Choice(name="2B - Second Base",      value="2B"),
        app_commands.Choice(name="3B - Third Base",       value="3B"),
        app_commands.Choice(name="SS - Shortstop",        value="SS"),
        app_commands.Choice(name="OF - Outfield",         value="OF"),
    ])
    async def mlb_fantasyfa(interaction: discord.Interaction, position: str):
        await _defer(interaction)

        await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "worldSilliesFA.py"), position)

        csv_path = os.path.join(op, "sports/mlb/fantasy/freeagents.csv")
        if not os.path.exists(csv_path):
            await _send(interaction, "couldn't fetch free agent data :(", ephemeral=True)
            return

        import csv as _csv
        with open(csv_path, newline="") as f:
            rows = list(_csv.DictReader(f))

        # for PT (probable today), filter FA list to only today's starters
        if position == "PT":
            import unicodedata
            def _norm(s): return unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode("ascii").strip().lower()
            prob_csv = os.path.join(op, "sports/mlb/probableStartersToday.csv")
            await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "mlbProbPitchers.py"), "today")
            if os.path.exists(prob_csv):
                with open(prob_csv, newline="") as f:
                    today_names = {_norm(r["pitcher_name"]) for r in _csv.DictReader(f) if r.get("pitcher_name")}
                rows = [r for r in rows if _norm(r.get("player_name", "")) in today_names]

        if not rows:
            await _send(interaction, f"no free agents found at position **{position}**.", ephemeral=True)
            return

        POSITION_EMOJI = {
            "SP": "🤾", "RP": "🔥", "C": "🎯",
            "1B": "1️⃣", "2B": "2️⃣", "3B": "3️⃣",
            "SS": "⚡", "OF": "🌿",
        }
        emoji = POSITION_EMOJI.get(position, "⚾")
        is_pitcher = position in ("SP", "RP", "PP", "PT")
        is_pp      = position == "PP"
        is_pt      = position == "PT"

        embed = discord.Embed(
            title=f"⚾ World Sillies - {'Probable Pitcher' if is_pp or is_pt else f'Top {position}'} Free Agents",
            description=("Starting today · Sorted by % owned" if is_pt else "Starting tomorrow · Sorted by % owned" if is_pp else "Sorted by % owned · Top 10 available" + (" · ⚾ = starting tomorrow" if is_pitcher else "")),
            color=0x002D72,
        )

        player_col = ""
        owned_col  = ""
        proj_col   = ""

        for i, row in enumerate(rows, start=1):
            inj      = " 🤕" if row["injury_status"] not in ("ACTIVE", "NORMAL", "") else ""
            starting = " ⚾" if row.get("starting_tomorrow") == "True" and is_pitcher else ""
            pct      = float(row["percent_owned"])
            proj     = float(row["projected_total_points"])
            player_col += f"`{i:>2}.` **{row['player_name']}**{starting}{inj} ({row['pro_team']})\n"
            owned_col  += f"`{pct:.1f}%`\n"
            proj_col   += f"`{proj:.0f} pts`\n"

        embed.add_field(name="Player",     value=player_col, inline=True)
        embed.add_field(name="% Owned",    value=owned_col,  inline=True)
        embed.add_field(name="Proj Total", value=proj_col,   inline=True)
        embed.set_footer(text="Data via ESPN Fantasy API + MLB Stats API")

        await _send(interaction, embed=embed)

    @mlb_group.command(name="whohits", description="Top 10 hitters vs. a pitcher (last 5 seasons)")
    @app_commands.describe(pitcher="Full name of the pitcher, e.g. 'Paul Skenes'")
    async def mlb_pitcherhitters(interaction: discord.Interaction, pitcher: str):
        await _defer(interaction)
        await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "whoHits.py"), pitcher, op)
 
        csv_path = os.path.join(op, "sports/mlb/top10_vs_pitcher.csv")
 
        try:
            df = pd.read_csv(csv_path)
        except FileNotFoundError:
            await _send(interaction, f"❌ No data found for **{pitcher}**. Check the spelling or the logs.")
            return
 
        if df.empty:
            await _send(interaction, f"No matchup data found for **{pitcher}** in the last 5 seasons (min. 5 PA).")
            return
 
        embed = discord.Embed(
            title=f"⚾ Top Hitters vs. {pitcher}",
            description="Sorted by OPS · Min. 5 PA · Last 5 seasons",
            color=0x002D72
        )
 
        for i, row in df.iterrows():
            def fmt(val):
                try:    return f"{float(val):.3f}"
                except: return "---"
 
            name = row['Batter']
            team = row.get('Team', '?')
            avg  = fmt(row.get('AVG'))
            obp  = fmt(row.get('OBP'))
            slg  = fmt(row.get('SLG'))
            ops  = fmt(row.get('OPS'))
            h    = int(row['H'])
            hr   = int(row['HR'])
            bb   = int(row['BB'])
            pa   = int(row['PA'])
 
            embed.add_field(
                name=f"{i+1}. {name} ({team})",
                value=f"`{avg} / {obp} / {slg}` · OPS: `{ops}` · {h}H {hr}HR {bb}BB in {pa}PA",
                inline=False
            )
 
        embed.set_footer(text="Data via Baseball Savant / Statcast")
        await _send(interaction, embed=embed)
    
    @mlb_group.command(name="mismatch", description="Top batter/pitcher mismatches for today's or tomorrow's games")
    @app_commands.describe(
        mode="Which mismatches to show (default: both)",
        day="Today's or tomorrow's games (default: tomorrow)"
    )
    @app_commands.choices(
        mode=[
            app_commands.Choice(name="Both (Top 5 each)",       value="both"),
            app_commands.Choice(name="Top 10 Batter Favored",   value="batters"),
            app_commands.Choice(name="Top 10 Pitcher Favored (Composite Lineup)", value="pitchers"),
        ],
        day=[
            app_commands.Choice(name="Tomorrow", value="tomorrow"),
            app_commands.Choice(name="Today",    value="today"),
        ]
    )
    async def mlb_mismatch(interaction: discord.Interaction, mode: str = "both", day: str = "tomorrow"):
        await _defer(interaction)
        print(f"[DEBUG] /mlb mismatch called with mode='{mode}' day='{day}'")

        csv_path         = os.path.join(op, "sports/mlb/mismatchToday.csv"        if day == "today" else "sports/mlb/mismatch.csv")
        pitcher_csv_path = os.path.join(op, "sports/mlb/mismatchPitcherToday.csv" if day == "today" else "sports/mlb/mismatchPitcher.csv")

        # Only regenerate if either needed CSV is missing or more than 3 hours old
        def csv_stale(path):
            if not os.path.exists(path):
                return True
            age_hours = (datetime.now() - datetime.fromtimestamp(os.path.getmtime(path))).total_seconds() / 3600
            return age_hours >= 3

        needs_refresh = csv_stale(csv_path) or csv_stale(pitcher_csv_path)
        if not needs_refresh:
            print(f"[DEBUG] Using cached CSVs")

        if needs_refresh:
            print("[DEBUG] Regenerating mismatch data...")
            await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "mlbProbPitchers.py"), day)
            await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "mlbMismatch.py"), day)

        date_str = datetime.today().strftime("%B %d, %Y") if day == "today" else (datetime.today() + timedelta(days=1)).strftime("%B %d, %Y")

        def fmt(val):
            try:    return f"{float(val):.3f}"
            except: return "---"

        # ML scores for pitchers (loaded once, used in both mode branches)
        try:
            import sys as _sys
            _sys.path.insert(0, pp)
            from predictFantasy import get_ml_scores as _gml
            _ml_pit = _gml("pitchers", ("daily",))
        except Exception:
            _ml_pit = {}
        def _pit_ml(name):
            import unicodedata as _ud
            k = _ud.normalize("NFD", str(name)).encode("ascii","ignore").decode().strip().lower()
            return _ml_pit.get(k, {}).get("ml_pts_daily")

        # ── Pitcher-favored: composite lineup score ───────────────────────────
        if mode == "pitchers":
            try:
                df = pd.read_csv(pitcher_csv_path)
            except FileNotFoundError:
                await _send(interaction, "❌ Could not generate pitcher data. Check the logs.")
                return
            if df.empty:
                await _send(interaction, "No pitcher composite scores found (need ≥3 batters with 5+ PA history).")
                return

            embed = discord.Embed(
                title=f"⚾ Best Pitchers by Lineup History - {date_str}",
                description="PA-weighted composite OPS-against across opposing batting order · Min. 5 PA · Min. 3 qualifying batters · Last 5 seasons",
                color=0x002D72
            )

            rows_text = ""
            for _, row in df.head(10).iterrows():
                ml = _pit_ml(row['pitcher'])
                ml_str = f"  🤖 `{ml:.1f}` pts" if ml is not None else ""
                rows_text += (
                    f"**{row['pitcher']}** vs {row['opposing_team']} *({row['matchup']})*\n"
                    f"OPS-against: `{fmt(row['composite_ops'])}` · batters: `{row['coverage']}` · `{int(row['total_pa'])}` PA{ml_str}\n"
                    f"Best: {row['best_batter']} `{fmt(row['best_ops'])}` · "
                    f"Toughest: {row['worst_batter']} `{fmt(row['worst_ops'])}`\n\n"
                )
                # Split into two fields if getting long
                if len(rows_text) > 900:
                    embed.add_field(name="\u200b", value=rows_text.strip(), inline=False)
                    rows_text = ""

            if rows_text.strip():
                embed.add_field(name="\u200b", value=rows_text.strip(), inline=False)

            embed.set_footer(text="Composite OPS-against: lower = tougher outing for batters - Data via Baseball Savant / Statcast")
            await _send(interaction, embed=embed)
            return

        # ── Batter-favored or both: per-pair CSV ──────────────────────────────
        try:
            df = pd.read_csv(csv_path)
        except FileNotFoundError:
            await _send(interaction, "❌ Could not generate mismatch data. Check the logs.")
            return

        if df.empty:
            await _send(interaction, "No matchup data found with sufficient PA history (min. 5 PA).")
            return

        embed = discord.Embed(
            title=f"⚾ Pitcher/Batter Mismatches - {date_str}",
            description="Based on last 5 seasons of Statcast data · Min. 5 PA",
            color=0x002D72
        )

        def format_batter_row(row):
            ml = row.get("ml_pts_daily")
            ml_str = f"  🤖`{float(ml):.1f}`" if ml is not None and str(ml) not in ("", "None") else ""
            return (
                f"**{row['batter']}** vs {row['pitcher']} *({row['matchup']})*\n"
                f"`{fmt(row['AVG'])} / {fmt(row['OBP'])} / {fmt(row['SLG'])}` · "
                f"OPS: `{fmt(row['OPS'])}` · "
                f"{int(row['H'])}H {int(row['HR'])}HR {int(row['BB'])}BB {int(row['K'])}K in {int(row['PA'])}PA{ml_str}\n\n"
            )

        def format_pitcher_row(row):
            ml = _pit_ml(row['pitcher'])
            ml_str = f"  🤖`{float(ml):.1f}`" if ml is not None else ""
            return (
                f"**{row['pitcher']}** vs {row['batter']} *({row['matchup']})*\n"
                f"`{fmt(row['AVG'])} / {fmt(row['OBP'])} / {fmt(row['SLG'])}` · "
                f"OPS: `{fmt(row['OPS'])}` · "
                f"{int(row['H'])}H {int(row['HR'])}HR {int(row['BB'])}BB {int(row['K'])}K in {int(row['PA'])}PA{ml_str}\n\n"
            )

        def add_fields(embed, rows, formatter, base_name, emoji):
            """Add rows as one or more fields, splitting by actual character length
            (not row count) to stay under Discord's 1024-char field value limit.
            BUG FIX (Aug 4 2026): the old version split strictly in half by row
            count, which crashed with HTTPException 400 'Must be 1024 or fewer in
            length' whenever formatted rows ran longer than average (long
            names/stat lines) - confirmed in bot.log for /mlb ml with
            position=all, scope=all, day=tomorrow. Splitting on rendered length
            instead of row count fixes it for any row-length distribution."""
            MAX_FIELD_LEN = 950  # headroom under Discord's 1024 hard cap
            chunks = []
            current = ""
            for _, row in rows.iterrows():
                piece = formatter(row)
                if current and len(current) + len(piece) > MAX_FIELD_LEN:
                    chunks.append(current)
                    current = piece
                else:
                    current += piece
            if current:
                chunks.append(current)

            if not chunks:
                return
            embed.add_field(name=f"{emoji} {base_name}", value=chunks[0].strip(), inline=False)
            for chunk in chunks[1:]:
                embed.add_field(name="\u200b", value=chunk.strip(), inline=False)

        if mode in ("both", "batters"):
            n = 5 if mode == "both" else 10
            add_fields(embed, df.head(n), format_batter_row, "Batter Favored (Highest OPS)", "🔥")

        if mode == "both":
            # Pitcher section: use composite lineup CSV (same format as pitcher-only mode)
            try:
                pit_df = pd.read_csv(pitcher_csv_path)
            except Exception:
                pit_df = pd.DataFrame()
            if not pit_df.empty:
                n_pit = 5
                rows_text = ""
                for _, row in pit_df.head(n_pit).iterrows():
                    ml = _pit_ml(row['pitcher'])
                    ml_str = f"  🤖 `{ml:.1f}` pts" if ml is not None else ""
                    rows_text += (
                        f"**{row['pitcher']}** vs {row['opposing_team']} *({row['matchup']})*\n"
                        f"OPS-against: `{fmt(row['composite_ops'])}` · batters: `{row['coverage']}` · `{int(row['total_pa'])}` PA{ml_str}\n"
                        f"Best: {row['best_batter']} `{fmt(row['best_ops'])}` · "
                        f"Toughest: {row['worst_batter']} `{fmt(row['worst_ops'])}`\n\n"
                    )
                if rows_text.strip():
                    embed.add_field(name="🧊 Pitcher Favored (Best Composite Lineup)", value=rows_text.strip(), inline=False)

        if mode == "pitchers":
            # pitcher-only is handled above via composite CSV with early return
            pass

        embed.set_footer(text="Data via Baseball Savant / Statcast")
        await _send(interaction, embed=embed)

    # ── /mlb ml ───────────────────────────────────────────────────────────────
    @mlb_group.command(name="ml", description="Top batters & pitchers by ML predicted fantasy score for today's or tomorrow's games")
    @app_commands.describe(
        position="Filter by position (default: all)",
        scope="All players, free agents only, or starting FAs (default: all)",
        day="Today's or tomorrow's games (default: tomorrow)"
    )
    @app_commands.choices(
        position=[
            app_commands.Choice(name="All Positions",      value="all"),
            app_commands.Choice(name="All Batters",        value="batters"),
            app_commands.Choice(name="C - Catcher",        value="C"),
            app_commands.Choice(name="1B - First Base",    value="1B"),
            app_commands.Choice(name="2B - Second Base",   value="2B"),
            app_commands.Choice(name="3B - Third Base",    value="3B"),
            app_commands.Choice(name="SS - Shortstop",     value="SS"),
            app_commands.Choice(name="OF - Outfield",      value="OF"),
            app_commands.Choice(name="SP - Starter",       value="SP"),
            app_commands.Choice(name="RP - Relief",        value="RP"),
        ],
        scope=[
            app_commands.Choice(name="All Players",               value="all"),
            app_commands.Choice(name="Free Agents Only",          value="fa"),
            app_commands.Choice(name="FA Starters (Today)",       value="fa_sp_today"),
            app_commands.Choice(name="FA Starters (Tomorrow)",    value="fa_sp_tomorrow"),
        ],
        day=[
            app_commands.Choice(name="Tomorrow", value="tomorrow"),
            app_commands.Choice(name="Today",    value="today"),
        ]
    )
    async def mlb_ml(interaction: discord.Interaction, position: str = "all", scope: str = "all", day: str = "tomorrow"):
        await _defer(interaction)
        print(f"[DEBUG] /mlb ml called with position='{position}' scope='{scope}' day='{day}'")

        # Derive mode from position: batters vs pitchers vs both
        BATTER_POS = {"C", "1B", "2B", "3B", "SS", "OF"}
        PITCHER_POS = {"SP", "RP"}
        if position == "batters":
            mode = "batters"   # "All Batters" choice - no fielding position filter
        elif position in BATTER_POS:
            mode = "batters"
        elif position in PITCHER_POS:
            mode = "pitchers"
        else:
            mode = "both"

        # Team abbreviation -> full name map (features CSV uses abbrevs, games CSV uses full names)
        TEAM_ABBREV = {
            "ARI": "Arizona Diamondbacks", "ATH": "Athletics",         "ATL": "Atlanta Braves",
            "BAL": "Baltimore Orioles",    "BOS": "Boston Red Sox",    "CHC": "Chicago Cubs",
            "CHW": "Chicago White Sox",    "CIN": "Cincinnati Reds",   "CLE": "Cleveland Guardians",
            "COL": "Colorado Rockies",     "DET": "Detroit Tigers",    "HOU": "Houston Astros",
            "KCR": "Kansas City Royals",   "LAA": "Los Angeles Angels","LAD": "Los Angeles Dodgers",
            "MIA": "Miami Marlins",        "MIL": "Milwaukee Brewers", "MIN": "Minnesota Twins",
            "NYM": "New York Mets",        "NYY": "New York Yankees",  "OAK": "Athletics",
            "PHI": "Philadelphia Phillies","PIT": "Pittsburgh Pirates","SDP": "San Diego Padres",
            "SEA": "Seattle Mariners",     "SFG": "San Francisco Giants","STL": "St. Louis Cardinals",
            "TBR": "Tampa Bay Rays",       "TEX": "Texas Rangers",     "TOR": "Toronto Blue Jays",
            "WSN": "Washington Nationals",
        }

        games_csv = os.path.join(op, "sports/mlb/gamesToday.csv" if day == "today" else "sports/mlb/gamesTomorrow.csv")
        starters_csv = os.path.join(op, "sports/mlb/probableStartersToday.csv" if day == "today" else "sports/mlb/probableStarters.csv")
        feat_dir  = os.path.join(op, "features/sports")
        fa_csv    = os.path.join(op, "sports/mlb/fantasy/freeagents.csv")
        roster_csv = os.path.join(op, "sports/mlb/fantasy/roster.csv")

        date_str = datetime.today().strftime("%B %d, %Y") if day == "today" else (datetime.today() + timedelta(days=1)).strftime("%B %d, %Y")

        try:
            import sys as _sys
            _sys.path.insert(0, pp)
            from predictFantasy import get_ml_scores as _gml
            if mode in ("both", "batters"):
                bat_scores = await asyncio.to_thread(_gml, "batters",  ("daily", "weekly"))
            else:
                bat_scores = {}
            if mode in ("both", "pitchers"):
                pit_scores = await asyncio.to_thread(_gml, "pitchers", ("daily",))
            else:
                pit_scores = {}
        except Exception as e:
            await _send(interaction, f"❌ Could not load ML models: {e}")
            return

        def norm(name):
            import unicodedata as _ud
            return _ud.normalize("NFD", str(name)).encode("ascii", "ignore").decode().strip().lower()

        # Build set of teams playing today/tomorrow from games CSV
        playing_teams = set()
        matchup_map   = {}   # team -> matchup string
        try:
            gdf = await asyncio.to_thread(pd.read_csv, games_csv)
            for _, row in gdf.iterrows():
                m = str(row["matchup"])
                if " @ " in m:
                    away, home = m.split(" @ ", 1)
                    playing_teams.add(away.strip())
                    playing_teams.add(home.strip())
                    matchup_map[away.strip()] = m
                    matchup_map[home.strip()] = m
        except Exception:
            pass

        if not playing_teams:
            await _send(interaction, f"❌ No games found for {date_str}. Check that the games CSV has been generated.")
            return

        # Build probable starters set (for pitchers)
        starting_pitchers = set()
        starting_pitcher_matchup = {}
        try:
            sdf = await asyncio.to_thread(pd.read_csv, starters_csv)
            for _, row in sdf.iterrows():
                k = norm(row["pitcher_name"])
                starting_pitchers.add(k)
                starting_pitcher_matchup[k] = str(row.get("matchup", ""))
        except Exception:
            pass

        # ── Roster & FA lookup (for scope filtering and status indicators) ──
        # owned_players: norm_name -> team_name (or "You" for team_id 4)
        # fa_players:    set of norm_name (free agents)
        # player_status: norm_name -> "INJ"/"SUSP"/"DTD"/"ACTIVE"/None
        owned_players = {}   # norm_name -> owning team name
        fa_players = set()
        player_status = {}   # norm_name -> status tag

        def _parse_injury(status_str):
            """Convert ESPN injury status to a compact tag."""
            s = str(status_str).upper().strip()
            if s in ("INJURY_RESERVE", "IL", "10-DAY-IL", "15-DAY-IL", "45-DAY-IL", "60-DAY-IL",
                     "FIFTEEN_DAY_DL", "SIXTY_DAY_DL", "TEN_DAY_DL"):
                return "IL"
            if s in ("SUSPENSION",):
                return "SUSP"
            if s in ("DAY-TO-DAY", "DTD", "Q", "QUESTIONABLE"):
                return "DTD"
            if s in ("OUT", "O"):
                return "OUT"
            if s == "ACTIVE" or s == "" or s == "NAN" or s == "NONE":
                return None
            return None

        # Always pre-load injury/suspension statuses from cached CSVs so suspended
        # players (e.g. Wander Franco) are filtered even in scope="all".
        import csv as _csv_mod
        for _status_csv in (fa_csv, roster_csv):
            try:
                if os.path.exists(_status_csv):
                    with open(_status_csv, newline="") as _sf:
                        for _r in _csv_mod.DictReader(_sf):
                            _nn = norm(_r.get("player_name", ""))
                            if not _nn:
                                continue
                            _st = _parse_injury(_r.get("injury_status", ""))
                            if _st:
                                player_status[_nn] = _st
            except Exception:
                pass

        # Hardcoded long-term suspensions not captured by ESPN CSV data.
        # Players here appear in batter_features.csv (historical data) but aren't
        # on any ESPN roster/FA list so they slip through status checks.
        _HARDCODED_SUSP = {
            "wander franco",       # suspended Aug 2023, indefinitely
        }
        for _hn in _HARDCODED_SUSP:
            player_status[_hn] = "SUSP"

        # Always fetch ESPN roster statuses (lightweight - no FA scan) to catch
        # current IL/suspension tags for any scope, including scope="all".
        try:
            from espn_api.baseball import League as _EsLeagueStatus

            def _fetch_roster_statuses():
                try:
                    league = _EsLeagueStatus(league_id=1858112591, year=2026)
                    for t in league.teams:
                        owner = "You" if t.team_id == 4 else t.team_name
                        for p in t.roster:
                            nn = norm(p.name)
                            owned_players[nn] = owner
                            st = _parse_injury(p.injuryStatus)
                            if st:
                                player_status[nn] = st
                except Exception:
                    pass

            if scope == "all":
                # Only do the quick roster pull - no FA scan needed
                await asyncio.to_thread(_fetch_roster_statuses)
        except Exception:
            pass

        if scope != "all":
            # Fetch ESPN league rosters + FA list
            try:
                import csv as _csv
                from espn_api.baseball import League as _EsLeague

                def _fetch_league_data():
                    league = _EsLeague(league_id=1858112591, year=2026)
                    owned = {}
                    for t in league.teams:
                        owner = "You" if t.team_id == 4 else t.team_name
                        for p in t.roster:
                            owned[norm(p.name)] = owner
                            st = _parse_injury(p.injuryStatus)
                            if st:
                                player_status[norm(p.name)] = st
                    return owned

                owned_players = await asyncio.to_thread(_fetch_league_data)

                # Fetch FA for relevant positions
                positions_to_fetch = []
                if mode in ("both", "batters"):
                    positions_to_fetch.extend(list(BATTER_POS) if position in ("all", "batters") else [position])
                if mode in ("both", "pitchers"):
                    positions_to_fetch.extend(list(PITCHER_POS) if position in ("all", "batters") else [position])

                for fa_pos in positions_to_fetch:
                    try:
                        await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "worldSilliesFA.py"), fa_pos, "100")
                        if os.path.exists(fa_csv):
                            with open(fa_csv, newline="") as f:
                                for r in _csv.DictReader(f):
                                    nn = norm(r.get("player_name", ""))
                                    if nn:
                                        fa_players.add(nn)
                                    st = _parse_injury(r.get("injury_status", ""))
                                    if st:
                                        player_status[nn] = st
                    except Exception:
                        pass
            except Exception as e:
                print(f"[WARN] /mlb ml FA fetch failed: {e}")
                # Fall back to no filtering rather than crashing
                scope = "all"

        def _status_icon(norm_name):
            """Return status indicator emoji for a player."""
            if norm_name in owned_players:
                owner = owned_players[norm_name]
                if owner == "You":
                    return "🏠"  # on your team
                return "🔒"  # rostered elsewhere
            st = player_status.get(norm_name)
            if st == "IL":
                return "🏥"
            if st == "SUSP":
                return "🚫"
            if st in ("OUT", "DTD"):
                return "⚠️"
            if scope != "all" and norm_name in fa_players:
                return "🟢"
            # scope=all: anyone not in owned_players is a FA - show green dot
            if scope == "all" and owned_players and norm_name not in owned_players:
                return "🟢"
            return ""

        # Load most-recent team per batter from features CSV
        batter_team = {}   # norm_name -> (team, fantasy_position, bat_order)
        if mode in ("both", "batters"):
            try:
                bdf = await asyncio.to_thread(
                    pd.read_csv,
                    os.path.join(feat_dir, "batter_features.csv"),
                    usecols=["player_name", "game_date", "team", "fantasy_position", "BatOrder"],
                    parse_dates=["game_date"],
                    low_memory=False
                )
                bdf = bdf.sort_values("game_date").groupby("player_name").last().reset_index()
                for _, row in bdf.iterrows():
                    full_team = TEAM_ABBREV.get(str(row["team"]), str(row["team"]))
                    batter_team[norm(row["player_name"])] = (
                        full_team,
                        str(row.get("fantasy_position", "")),
                        row.get("BatOrder", None)
                    )
            except Exception:
                pass

        # Load most-recent team per pitcher
        pitcher_team = {}  # norm_name -> team
        if mode in ("both", "pitchers"):
            try:
                pdf = await asyncio.to_thread(
                    pd.read_csv,
                    os.path.join(feat_dir, "pitcher_features.csv"),
                    usecols=["player_name", "game_date", "team", "fantasy_position"],
                    parse_dates=["game_date"],
                    low_memory=False
                )
                pdf = pdf.sort_values("game_date").groupby("player_name").last().reset_index()
                for _, row in pdf.iterrows():
                    full_team = TEAM_ABBREV.get(str(row["team"]), str(row["team"]))
                    pitcher_team[norm(row["player_name"])] = (full_team, str(row.get("fantasy_position", "")))
            except Exception:
                pass

        # Build scope description for embed
        scope_desc = {"all": "All Players", "fa": "Free Agents Only",
                      "fa_sp_today": "FA Starting Today", "fa_sp_tomorrow": "FA Starting Tomorrow"}.get(scope, scope)
        pos_desc = {"all": "All Positions", "batters": "All Batters"}.get(position, position)

        embed = discord.Embed(
            title=f"🤖 ML Predictions - {date_str}",
            description=f"{pos_desc} · {scope_desc}\nDaily = next game · Weekly = next 7 days",
            color=0x002D72
        )

        # ── Batters ───────────────────────────────────────────────────────────
        if mode in ("both", "batters"):
            n = 5 if mode == "both" else 10
            bat_rows = []
            for norm_name, scores in bat_scores.items():
                daily  = scores.get("ml_pts_daily")
                weekly = scores.get("ml_pts_weekly")
                if daily is None and weekly is None:
                    continue
                info = batter_team.get(norm_name)
                if info is None:
                    continue
                team, pos, bat_order = info
                if team not in playing_teams:
                    continue
                # Position filter
                if position != "all" and position != "batters" and position not in BATTER_POS:
                    continue  # pitcher-only filter, skip batters
                if position in BATTER_POS and pos != position:
                    continue
                # Scope filter
                if scope == "fa":
                    if norm_name in owned_players:
                        continue
                elif scope in ("fa_sp_today", "fa_sp_tomorrow"):
                    if norm_name in owned_players:
                        continue
                    # For batters, just being FA and playing is enough
                    # (the "starter" filter only applies to pitchers)
                # Filter out injured/suspended regardless of scope
                st = player_status.get(norm_name)
                if st in ("IL", "SUSP", "OUT"):
                    continue
                matchup = matchup_map.get(team, "")
                bat_rows.append({
                    "norm_name": norm_name,
                    "display":   norm_name.title(),
                    "team":      team,
                    "pos":       pos,
                    "bat_order": bat_order,
                    "daily":     daily,
                    "weekly":    weekly,
                    "matchup":   matchup,
                })
            bat_rows.sort(key=lambda x: (x["weekly"] or 0), reverse=True)

            if bat_rows:
                text = ""
                shown = 0
                for r in bat_rows:
                    if shown >= n:
                        break
                    icon = _status_icon(r["norm_name"])
                    d_str = f"`{r['daily']:.1f}`"  if r["daily"]  is not None else "---"
                    w_str = f"`{r['weekly']:.1f}`" if r["weekly"] is not None else "---"
                    order_str = f" · Bat #{int(r['bat_order'])}" if r["bat_order"] and str(r["bat_order"]) not in ("nan", "None") else ""
                    entry = (
                        f"{icon} **{r['display']}** ({r['pos']}) - {r['team']}{order_str}\n"
                        f"Daily: {d_str} pts · Weekly: {w_str} pts\n"
                        f"*{r['matchup']}*\n\n"
                    )
                    if len(text) + len(entry) > 1024:
                        break
                    text += entry
                    shown += 1
                pos_label = f" {position}" if position in BATTER_POS else (" (All Batters)" if position == "batters" else "")
                embed.add_field(name=f"🔥 Top Batters{pos_label} (by weekly)", value=text.strip()[:1024], inline=False)
            else:
                embed.add_field(name="🔥 Top Batters", value="No batter projections match your filters.", inline=False)

        # ── Pitchers ──────────────────────────────────────────────────────────
        if mode in ("both", "pitchers"):
            n = 5 if mode == "both" else 10
            pit_rows = []
            for norm_name, scores in pit_scores.items():
                daily = scores.get("ml_pts_daily")
                if daily is None:
                    continue
                info = pitcher_team.get(norm_name)
                if info is None:
                    continue
                team, pos = info
                if team not in playing_teams:
                    continue
                # Position filter
                if position in PITCHER_POS and pos != position:
                    continue
                # Scope filter
                if scope == "fa":
                    if norm_name in owned_players:
                        continue
                elif scope in ("fa_sp_today", "fa_sp_tomorrow"):
                    if norm_name in owned_players:
                        continue
                    if norm_name not in starting_pitchers:
                        continue
                elif scope == "all" and mode == "both":
                    # Original behavior: both mode only shows probable starters
                    if norm_name not in starting_pitchers:
                        continue
                # Filter out injured/suspended regardless of scope
                st = player_status.get(norm_name)
                if st in ("IL", "SUSP", "OUT"):
                    continue
                is_starter = norm_name in starting_pitchers
                matchup = starting_pitcher_matchup.get(norm_name, matchup_map.get(team, ""))
                pit_rows.append({
                    "norm_name":  norm_name,
                    "display":    norm_name.title(),
                    "team":       team,
                    "pos":        pos,
                    "daily":      daily,
                    "is_starter": is_starter,
                    "matchup":    matchup,
                })
            pit_rows.sort(key=lambda x: x["daily"], reverse=True)

            if pit_rows:
                text = ""
                shown = 0
                for r in pit_rows:
                    if shown >= n:
                        break
                    icon = _status_icon(r["norm_name"])
                    sp_tag = " `SP`" if r["is_starter"] else f" `{r['pos']}`"
                    entry = (
                        f"{icon} **{r['display']}**{sp_tag} - {r['team']}\n"
                        f"Daily: `{r['daily']:.1f}` pts\n"
                        f"*{r['matchup']}*\n\n"
                    )
                    if len(text) + len(entry) > 1024:
                        break
                    text += entry
                    shown += 1
                pos_label = f" {position}" if position in PITCHER_POS else ""
                scope_suffix = " (FA starters)" if scope in ("fa_sp_today", "fa_sp_tomorrow") else ""
                embed.add_field(name=f"🧊 Top Pitchers{pos_label} (by daily){scope_suffix}", value=text.strip()[:1024], inline=False)
            else:
                embed.add_field(name="🧊 Top Pitchers", value="No pitcher projections match your filters.", inline=False)

        # Legend for scope modes
        if scope != "all":
            embed.set_footer(text="🟢 FA · 🏠 Your team · 🔘 Rostered · ⚠️ DTD/OUT · ML model · World Sillies scoring")
        else:
            embed.set_footer(text="ML model trained on Statcast features · World Sillies scoring")
        await _send(interaction, embed=embed)

    # ── /mlb fantasyrisk ──────────────────────────────────────────────────────
    @mlb_group.command(name="fantasyrisk", description="Fantasy risk analysis plot for a position (World Sillies scoring)")
    @app_commands.describe(
        position="Position to analyze",
        scope="All players at this position, or free agents only"
    )
    @app_commands.choices(
        position=[
            app_commands.Choice(name="SP - Starting Pitcher", value="SP"),
            app_commands.Choice(name="RP - Relief Pitcher",   value="RP"),
            app_commands.Choice(name="C  - Catcher",          value="C"),
            app_commands.Choice(name="1B - First Base",       value="1B"),
            app_commands.Choice(name="2B - Second Base",      value="2B"),
            app_commands.Choice(name="3B - Third Base",       value="3B"),
            app_commands.Choice(name="SS - Shortstop",        value="SS"),
            app_commands.Choice(name="OF - Outfield",         value="OF"),
            app_commands.Choice(name="UTIL - All Batters (top 25)", value="UTIL"),
        ],
        scope=[
            app_commands.Choice(name="All Players",            value="all"),
            app_commands.Choice(name="Free Agents Only",       value="fa"),
            app_commands.Choice(name="Today's SP Starters",    value="today_sp"),
            app_commands.Choice(name="Tomorrow's SP Starters", value="tomorrow_sp"),
        ]
    )
    async def mlb_fantasyrisk(interaction: discord.Interaction, position: str, scope: str = "all"):
        await _defer(interaction)

        out_img  = os.path.join(op, "sports/mlb/fantasy/fantasyRisk.png")
        fa_csv   = os.path.join(op, "sports/mlb/fantasy/freeagents.csv")
        os.makedirs(os.path.dirname(out_img), exist_ok=True)

        # if FA only, refresh the free agents CSV first then extract names
        fa_names_arg = "ALL"
        if scope == "fa":
            import csv as _csv
            if position == "UTIL":
                # Run each batter position sequentially, collect top 10 per position
                BATTER_POSITIONS_LIST = ["C", "1B", "2B", "3B", "SS", "OF"]
                all_fa_names = []
                for pos in BATTER_POSITIONS_LIST:
                    await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "worldSilliesFA.py"), pos)
                    if os.path.exists(fa_csv):
                        with open(fa_csv, newline="") as f:
                            pos_names = [r["player_name"] for r in _csv.DictReader(f) if r.get("player_name")]
                        all_fa_names.extend(pos_names[:10])  # top 10 per position
                seen = set()
                all_fa_names = [n for n in all_fa_names if not (n in seen or seen.add(n))]
                if not all_fa_names:
                    await _send(interaction, "no free agents found for **UTIL**.", ephemeral=True)
                    return
                fa_names_arg = "|".join(all_fa_names)
            else:
                await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "worldSilliesFA.py"), position)
                if not os.path.exists(fa_csv):
                    await _send(interaction, "❌ couldn't fetch free agent data.", ephemeral=True)
                    return
                with open(fa_csv, newline="") as f:
                    fa_names = [r["player_name"] for r in _csv.DictReader(f) if r.get("player_name")]
                if not fa_names:
                    await _send(interaction, f"no free agents found at **{position}**.", ephemeral=True)
                    return
                fa_names_arg = "|".join(fa_names)

        elif scope in ("today_sp", "tomorrow_sp"):
            which = "today" if scope == "today_sp" else "tomorrow"
            # refresh FA list for SP - use a large pool so low-ownership streamers/
            # deep-waiver starters aren't truncated out before the starter filter runs
            await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "worldSilliesFA.py"), "SP", "300")
            if not os.path.exists(fa_csv):
                await _send(interaction, "❌ couldn't fetch free agent data.", ephemeral=True)
                return
            import csv as _csv
            with open(fa_csv, newline="") as f:
                fa_rows = [r for r in _csv.DictReader(f) if r.get("player_name")]

            if scope == "tomorrow_sp":
                # FA CSV already has starting_tomorrow flag - no extra API call needed
                sp_names = [r["player_name"] for r in fa_rows if r.get("starting_tomorrow") == "True"]
            else:
                # fetch today's starters and intersect with FA list
                prob_csv = os.path.join(op, "sports/mlb/probableStartersToday.csv")
                await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "mlbProbPitchers.py"), "today")
                if not os.path.exists(prob_csv):
                    await _send(interaction, "❌ couldn't fetch today's probable starters.", ephemeral=True)
                    return
                import unicodedata
                def _norm(s): return unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode("ascii").strip().lower()
                with open(prob_csv, newline="") as f:
                    today_starters = {r["pitcher_name"] for r in _csv.DictReader(f) if r.get("pitcher_name")}
                fa_norm = {_norm(r["player_name"]): r["player_name"] for r in fa_rows}
                sp_names = [fa_norm[_norm(n)] for n in today_starters if _norm(n) in fa_norm]

            if not sp_names:
                await _send(interaction, f"no FA probable starters found for {which}.", ephemeral=True)
                return
            fa_names_arg = "|".join(sp_names)

        await asyncio.to_thread(
            _run, "Rscript", os.path.join(rp, "mlbFantasyRiskPlotte.R"), position, out_img, fa_names_arg
        )

        if not os.path.exists(out_img):
            await _send(interaction, f"❌ couldn't generate the risk plot for **{position}** - check the R logs.", ephemeral=True)
            return

        scope_label = "Free Agents Only" if scope == "fa" else "Today's SP Starters" if scope == "today_sp" else "Tomorrow's SP Starters" if scope == "tomorrow_sp" else "All Players"
        await _send(
            interaction,
            f"📊 fantasy risk - **{position}** · {scope_label}",
            file=discord.File(out_img),
        )

    # ── /mlb modeldiagnostics ──────────────────────────────────────────────────
    @mlb_group.command(name="modeldiagnostics", description="Fantasy model diagnostics - residuals, loss curves, and validation errors")
    @app_commands.describe(regenerate="Re-run eval + replot from scratch (slower, default: use cached)")
    @app_commands.choices(regenerate=[
        app_commands.Choice(name="Use cached (fast)", value="no"),
        app_commands.Choice(name="Regenerate (slow)", value="yes"),
    ])
    async def mlb_modeldiagnostics(interaction: discord.Interaction, regenerate: str = "no"):
        await _defer(interaction)

        out_img  = os.path.join(op, "sports/mlb/fantasy/model_diagnostics.png")
        eval_sum = os.path.join(op, "..", "features/sports/eval_experiment_summary.csv")
        eval_sum = os.path.normpath(eval_sum)

        # Regenerate eval CSVs if requested or if they don't exist yet
        if regenerate == "yes" or not os.path.exists(eval_sum):
            await _send(interaction, "⏳ regenerating eval data - this takes ~30s...")
            await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "evalFantasyModel.py"))

        # Run the R diagnostics plot
        await asyncio.to_thread(_run, "Rscript", os.path.join(rp, "modelDiagnostics.R"), out_img)

        if not os.path.exists(out_img):
            await _send(interaction, "❌ couldn't generate diagnostics plot - check R logs.", ephemeral=True)
            return

        # Pull latest summary stats for the embed caption
        caption = "📉 **Fantasy Model Diagnostics**"
        try:
            import csv as _csv
            with open(eval_sum, newline="") as f:
                rows = list(_csv.DictReader(f))
            # Best model per combo
            best = {
                ("batters",  "weekly"): max((r for r in rows if r["player_type"]=="batters"  and r["horizon"]=="weekly"),  key=lambda r: float(r["val_spearman"])),
                ("batters",  "daily"):  max((r for r in rows if r["player_type"]=="batters"  and r["horizon"]=="daily"),   key=lambda r: float(r["val_spearman"])),
                ("pitchers", "daily"):  max((r for r in rows if r["player_type"]=="pitchers" and r["horizon"]=="daily"),   key=lambda r: float(r["val_spearman"])),
                ("pitchers", "weekly"): max((r for r in rows if r["player_type"]=="pitchers" and r["horizon"]=="weekly"),  key=lambda r: float(r["val_spearman"])),
            }
            lines = ["📉 **Fantasy Model Diagnostics**\n"]
            for (pt, hz), r in best.items():
                lines.append(
                    f"**{pt.title()} {hz.title()}** ({r['model_type'].upper()})  "
                    f"Spearman `{float(r['val_spearman']):.3f}`  "
                    f"RMSE `{float(r['val_rmse']):.2f}`  "
                    f"MAE `{float(r['val_mae']):.2f}`"
                )
            caption = "\n".join(lines)
        except Exception:
            pass

        await _send(interaction, caption, file=discord.File(out_img))


    @mlb_group.command(name="playertrends", description="Last 7 games vs season average for a player")
    @app_commands.describe(player="Player name (e.g. 'Paul Skenes', 'Ronald Acuna')")
    async def mlb_playertrends(interaction: discord.Interaction, player: str):
        await _defer(interaction)
        result = await asyncio.to_thread(
            lambda: subprocess.run(
                [PYTHON, os.path.join(pp, "mlbPlayerTrends.py"), player],
                capture_output=True, text=True, timeout=30
            )
        )
        csv_path = os.path.join(op, "sports/mlb/fantasy/playerTrends.csv")
        if result.returncode != 0 or not os.path.exists(csv_path):
            msg = result.stdout.strip() if result.stdout.strip() else f"couldn't find data for **{player}** - check spelling"
            await _send(interaction, f"❌ {msg}", ephemeral=True)
            return
        df = pd.read_csv(csv_path)
        if df.empty:
            await _send(interaction, f"no data found for **{player}**", ephemeral=True)
            return
        row = df.iloc[0]
        ptype      = str(row["player_type"])
        pname      = str(row["player_name"])
        avg_s      = float(row["avg_pts_season"]) if pd.notna(row.get("avg_pts_season")) else 0
        avg_7      = float(row["avg_pts_last7"])  if pd.notna(row.get("avg_pts_last7"))  else 0
        trend_pct  = float(row["pts_trend_pct"])  if pd.notna(row.get("pts_trend_pct"))  else 0
        games_tot  = int(row["games_total"])       if pd.notna(row.get("games_total"))    else 0
        games_7    = int(row["games_last7"])       if pd.notna(row.get("games_last7"))    else 0
        trend_arrow = "🔥" if trend_pct >= 15 else ("❄️" if trend_pct <= -15 else "➡️")
        trend_str   = f"{trend_arrow} **{trend_pct:+.1f}%** vs season avg"
        color = 0xFF4500 if trend_pct >= 15 else (0x1E90FF if trend_pct <= -15 else 0x888888)
        emb = discord.Embed(
            title=f"⚾ {pname} - Fantasy Trends",
            description=trend_str,
            color=color,
        )
        emb.add_field(name="📅 Last 7 Avg Pts",  value=f"**{avg_7:.1f}**",  inline=True)
        emb.add_field(name="📈 Season Avg Pts",  value=f"**{avg_s:.1f}**",  inline=True)
        emb.add_field(name="🎮 Games (7 / total)", value=f"{games_7} / {games_tot}", inline=True)
        if ptype == "batter":
            hr7  = row.get("hr_last7");   rbi7  = row.get("rbi_last7");  h7   = row.get("h_last7");   woba7 = row.get("woba_last7")
            hrs  = row.get("hr_season");  rbis  = row.get("rbi_season"); wobas = row.get("woba_season")
            emb.add_field(name="🔟 Last 7",   value=f"HR: {int(hr7) if pd.notna(hr7) else '-'}  RBI: {int(rbi7) if pd.notna(rbi7) else '-'}  H: {int(h7) if pd.notna(h7) else '-'}  wOBA: {float(woba7):.3f if pd.notna(woba7) else '-'}", inline=False)
            emb.add_field(name="📊 Season",   value=f"HR: {int(hrs) if pd.notna(hrs) else '-'}  RBI: {int(rbis) if pd.notna(rbis) else '-'}  wOBA: {float(wobas):.3f if pd.notna(wobas) else '-'}", inline=False)
        else:
            k7   = row.get("k_last7");   w7   = row.get("w_last7");   era7  = row.get("era_last7")
            ks   = row.get("k_season");  ws   = row.get("w_season");  eras  = row.get("era_season")
            emb.add_field(name="🔟 Last 7",  value=f"K: {int(k7) if pd.notna(k7) else '-'}  W: {int(w7) if pd.notna(w7) else '-'}  ERA: {float(era7):.2f if pd.notna(era7) else '-'}", inline=False)
            emb.add_field(name="📊 Season",  value=f"K: {int(ks) if pd.notna(ks) else '-'}  W: {int(ws) if pd.notna(ws) else '-'}  ERA: {float(eras):.2f if pd.notna(eras) else '-'}", inline=False)
        emb.set_footer(text="World Sillies scoring · data via Baseball Savant")
        # ML score
        ml_d = row.get("ml_pts_daily")
        ml_w = row.get("ml_pts_weekly")
        if pd.notna(ml_w) and ml_w != "":
            emb.add_field(name="🤖 ML Forecast", value=f"**{float(ml_w):.1f}** pts next 7 days  ·  **{float(ml_d):.1f}** pts next game", inline=False)
        elif pd.notna(ml_d) and ml_d != "":
            emb.add_field(name="🤖 ML Forecast", value=f"**{float(ml_d):.1f}** pts next game", inline=False)
        await _send(interaction, embed=emb)

    @mlb_group.command(name="hotcold", description="Who's hot and who's cold in the last 7 days")
    async def mlb_hotcold(interaction: discord.Interaction):
        await _defer(interaction)
        result = await asyncio.to_thread(
            lambda: subprocess.run(
                [PYTHON, os.path.join(pp, "mlbHotCold.py")],
                capture_output=True, text=True, timeout=60
            )
        )
        base = os.path.join(op, "sports/mlb/fantasy")
        def _load(fname):
            p = os.path.join(base, fname)
            return pd.read_csv(p) if os.path.exists(p) else pd.DataFrame()
        hot_b  = _load("hotBatters.csv")
        cold_b = _load("coldBatters.csv")
        hot_p  = _load("hotPitchers.csv")
        cold_p = _load("coldPitchers.csv")
        if all(df.empty for df in [hot_b, cold_b, hot_p, cold_p]):
            await _send(interaction, "couldn't generate hot/cold data :(", ephemeral=True)
            return
        def _fmt_row(r):
            trend = float(r["trend_pct"]) if pd.notna(r.get("trend_pct")) else 0
            arrow = f"{trend:+.0f}%"
            ml_w  = r.get("ml_pts_weekly")
            ml_str = f"  🤖`{float(ml_w):.1f}`wk" if pd.notna(ml_w) and ml_w != "" else ""
            return f"**{r['player_name']}** ({r['team']})  `{float(r['avg_pts_last7']):.1f} pts/g`  {arrow}{ml_str}"
        emb = discord.Embed(title="⚾ World Sillies - Hot & Cold Last 7 Days", color=0xFF4500)
        if not hot_b.empty:
            emb.add_field(name="🔥 Hot Bats",   value="\n".join(_fmt_row(r) for _, r in hot_b.iterrows()),  inline=False)
        if not cold_b.empty:
            emb.add_field(name="❄️ Cold Bats",  value="\n".join(_fmt_row(r) for _, r in cold_b.iterrows()), inline=False)
        if not hot_p.empty:
            emb.add_field(name="🔥 Hot Arms",   value="\n".join(_fmt_row(r) for _, r in hot_p.iterrows()),  inline=False)
        if not cold_p.empty:
            emb.add_field(name="❄️ Cold Arms",  value="\n".join(_fmt_row(r) for _, r in cold_p.iterrows()), inline=False)
        emb.set_footer(text="Min 5 games total · 3 games in last 7 · World Sillies scoring")
        await _send(interaction, embed=emb)

    @mlb_group.command(name="zonemap", description="Pitch location plot by pitch type for any pitcher")
    @app_commands.describe(
        pitcher="pitcher name",
        window="time window for pitch data (default: season)",
    )
    @app_commands.choices(window=[
        app_commands.Choice(name="Full season",  value="season"),
        app_commands.Choice(name="Last 30 days", value="last30"),
        app_commands.Choice(name="Last 7 days",  value="last7"),
    ])
    async def mlb_zonemap(interaction: discord.Interaction,
                          pitcher: str,
                          window:  str = "season"):
        await _defer(interaction)

        proc = await asyncio.create_subprocess_exec(
            PYTHON, os.path.join(pp, "pitchZoneMap.py"), pitcher, window,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.communicate()
            await _send(interaction, "⏱️ pitch data fetch timed out - Baseball Savant may be slow, try again", ephemeral=True)
            return

        out_text = stdout.decode().strip()
        if proc.returncode != 0 or "ok:" not in out_text:
            err = stderr.decode()[-400:] if stderr else out_text[-400:]
            await _send(interaction, f"❌ couldn't generate zone map\n```{err}```", ephemeral=True)
            return

        # parse output path from "ok: /path/to/file.png"
        img_path = out_text.split("ok:")[-1].strip()
        if not os.path.exists(img_path):
            await _send(interaction, "❌ image file not found after generation", ephemeral=True)
            return

        window_labels = {"season": f"{CURRENT_YEAR} season", "last30": "last 30 days", "last7": "last 7 days"}
        await _send(interaction,
            content=f"⚾ **{pitcher}** pitch locations - {window_labels.get(window, window)}",
            file=discord.File(img_path, filename="zonemap.png")
        )

    @mlb_group.command(name="fantasyownership", description="Fantasy points vs ownership % - spot underowned value and overowned duds")
    @app_commands.describe(
        position="Position group to display (default: all)",
        pool="All players or free agents only (default: all)",
    )
    @app_commands.choices(
        position=[
            app_commands.Choice(name="All Positions", value="all"),
            app_commands.Choice(name="Batters",       value="batters"),
            app_commands.Choice(name="Pitchers",      value="pitchers"),
            app_commands.Choice(name="SP",            value="SP"),
            app_commands.Choice(name="RP",            value="RP"),
            app_commands.Choice(name="C",             value="C"),
            app_commands.Choice(name="1B",            value="1B"),
            app_commands.Choice(name="2B",            value="2B"),
            app_commands.Choice(name="3B",            value="3B"),
            app_commands.Choice(name="SS",            value="SS"),
            app_commands.Choice(name="OF",            value="OF"),
        ],
        pool=[
            app_commands.Choice(name="All Players",       value="all"),
            app_commands.Choice(name="Free Agents Only",  value="fa"),
        ],
    )
    async def mlb_ownership(interaction: discord.Interaction, position: str = "all", pool: str = "all"):
        await _defer(interaction)

        out_img = os.path.join(op, "sports/mlb/fantasy/ownership_plot.png")

        # refresh ownership data
        proc = await asyncio.create_subprocess_exec(
            PYTHON, os.path.join(pp, "mlbOwnership.py"),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            _, _ = await asyncio.wait_for(proc.communicate(), timeout=120)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.communicate()
            await _send(interaction, "⏱️ ownership fetch timed out - try again in a moment", ephemeral=True)
            return

        # render plot - pass position and pool as separate args
        await asyncio.to_thread(
            _run, "Rscript", os.path.join(rp, "mlbOwnershipPlot.R"), position, pool, out_img
        )

        if not os.path.exists(out_img):
            await _send(interaction, "❌ couldn't generate ownership plot", ephemeral=True)
            return

        pos_label  = {"all": "All Positions", "batters": "Batters", "pitchers": "Pitchers"}.get(position, position)
        pool_label = "Free Agents Only" if pool == "fa" else "All Players"
        await _send(interaction,
            content=f"⚾ **Fantasy Points vs Ownership** - {pos_label} - {pool_label}",
            file=discord.File(out_img, filename="ownership_plot.png")
        )


    @mlb_group.command(name="lineup", description="Daily start/sit card for dock ellis fan club")
    @app_commands.describe(day="Today's games (default) or tomorrow's")
    @app_commands.choices(day=[
        app_commands.Choice(name="Today",    value="today"),
        app_commands.Choice(name="Tomorrow", value="tomorrow"),
    ])
    async def mlb_lineup(interaction: discord.Interaction, day: str = "today"):
        await _defer(interaction)

        result = await asyncio.to_thread(
            lambda: subprocess.run(
                [PYTHON, os.path.join(pp, "mlbLineup.py"), day],
                capture_output=True, text=True, timeout=240
            )
        )

        import json as _json
        lineup_path = os.path.join(op, "sports/mlb/fantasy/lineup.json")
        if not os.path.exists(lineup_path):
            await _send(interaction, "❌ couldn't generate lineup card", ephemeral=True)
            return

        with open(lineup_path) as f:
            data = _json.load(f)

        day_label = "Today" if day == "today" else "Tomorrow"

        SIGNAL_ORDER = {"START ✅": 0, "WATCH 👀": 1, "SIT ❌": 2, "BENCHED": 3}

        def fmt_player(p, show_matchup=True):
            sig   = p.get("signal", "-")
            name  = p["name"]
            slot  = p["slot"]
            score = p.get("score", 0)
            r_avg = p.get("recent_avg")
            trend = p.get("trend_pct")
            inj   = p.get("injury_status","")

            # injury badge
            inj_badge = ""
            if inj not in ("ACTIVE","NORMAL",""):
                inj_badge = " 🤕"

            # trend arrow
            if trend is not None:
                arrow = "🔥" if trend >= 15 else ("❄️" if trend <= -15 else "➡️")
                trend_str = f"{arrow} `{r_avg:.1f}` pts/g"
            else:
                trend_str = "`-`"

            # ML score badge
            ml_d = p.get("ml_pts_daily")
            ml_w = p.get("ml_pts_weekly")
            ml_str = ""
            if ml_w is not None:
                ml_str = f"  ·  🤖 `{ml_w:.1f}` wk"
            elif ml_d is not None:
                ml_str = f"  ·  🤖 `{ml_d:.1f}`"

            # matchup snippet
            matchup_str = ""
            if show_matchup:
                ops = p.get("matchup_ops")
                pa  = p.get("matchup_pa")
                pit = p.get("opponent_pitcher") or p.get("opponent")
                if ops is not None and pa and pa >= 5:
                    opp_str = f"vs {pit[:18]}" if pit else "matchup"
                    matchup_str = f"  ·  `{ops:.3f}` OPS/{pa}PA {opp_str}"
                elif pit:
                    matchup_str = f"  ·  vs {pit[:22]}"

            return f"{sig}{inj_badge} **{name}** `{slot}`  {trend_str}{ml_str}{matchup_str}"

        # ── batter embed ──────────────────────────────────────────────────────
        batters = sorted(data.get("batters", []), key=lambda x: SIGNAL_ORDER.get(x.get("signal",""), 9))
        emb_b = discord.Embed(
            title=f"⚾ dock ellis fan club - {day_label} Lineup",
            color=0x002D72,
        )
        if batters:
            emb_b.add_field(
                name="🏏 Batters",
                value="\n".join(fmt_player(p) for p in batters) or "-",
                inline=False,
            )

        # ── pitcher embed ─────────────────────────────────────────────────────
        pitchers = sorted(data.get("pitchers", []), key=lambda x: SIGNAL_ORDER.get(x.get("signal",""), 9))
        if pitchers:
            emb_b.add_field(
                name="⚾ Pitchers",
                value="\n".join(fmt_player(p, show_matchup=False) for p in pitchers) or "-",
                inline=False,
            )

        # ── bench / IL ────────────────────────────────────────────────────────
        bench = data.get("bench", [])
        if bench:
            bench_lines = []
            for p in bench:
                inj = p.get("injury_status","")
                badge = " 🤕" if inj not in ("ACTIVE","NORMAL","") else ""
                bench_lines.append(f"`{p['slot']}` **{p['name']}**{badge}")
            emb_b.add_field(
                name="🪑 Bench / IL",
                value="  ·  ".join(bench_lines) or "-",
                inline=False,
            )

        emb_b.set_footer(text="START ✅ ≥65  ·  WATCH 👀 42-64  ·  SIT ❌ <42  ·  trend = last 7 games  ·  World Sillies scoring")
        await _send(interaction, embed=emb_b)

    @mlb_group.command(name="compare", description="Sabermetric comparison of up to 4 players - stream & roster value")
    @app_commands.describe(
        player1="first player",
        player2="second player",
        player3="third player (optional)",
        player4="fourth player (optional)",
        day="today or tomorrow (default: today)",
        mode="rank by streaming value or long-term roster value (default: stream)",
    )
    @app_commands.choices(day=[
        app_commands.Choice(name="Today",    value="today"),
        app_commands.Choice(name="Tomorrow", value="tomorrow"),
    ])
    @app_commands.choices(mode=[
        app_commands.Choice(name="Stream",  value="stream"),
        app_commands.Choice(name="Roster",  value="roster"),
    ])
    async def mlb_compare(interaction: discord.Interaction,
                          player1: str,
                          player2: str,
                          player3: str = "",
                          player4: str = "",
                          day:     str = "today",
                          mode:    str = "stream"):
        await _defer(interaction)

        names = [p.strip() for p in [player1, player2, player3, player4] if p.strip()]

        # Use asyncio subprocess with hard 45s timeout - subprocess.run inside
        # to_thread can't be killed if a socket hangs inside the child process.
        try:
            proc = await asyncio.create_subprocess_exec(
                PYTHON, os.path.join(pp, "mlbCompare.py"), *names, day,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=45)
            except asyncio.TimeoutError:
                proc.kill()
                await proc.communicate()
                await _send(interaction, "⏱️ comparison timed out - Baseball stats API may be slow, try again in a moment", ephemeral=True)
                return
        except Exception as e:
            await _send(interaction, f"❌ failed to run comparison: {e}", ephemeral=True)
            return

        import json as _json, csv as _csv
        cmp_path = os.path.join(op, "sports/mlb/fantasy/compare.json")
        if not os.path.exists(cmp_path):
            err = stderr.decode()[-500:] if stderr else "no output"
            await _send(interaction, f"❌ couldn't run comparison\n```{err}```", ephemeral=True)
            return

        with open(cmp_path) as f:
            data = _json.load(f)

        # ── load my roster for drop suggestions ──────────────────────────────
        MY_TEAM      = "dock ellis fan club"
        roster_path  = os.path.join(op, "sports/mlb/fantasy/roster.csv")
        my_roster    = []
        if os.path.exists(roster_path):
            with open(roster_path, newline="") as rf:
                for row in _csv.DictReader(rf):
                    if row.get("team_name") == MY_TEAM:
                        my_roster.append(row)

        # build lookup dicts: player_name -> season stats
        _ptch_stats = {}
        _ptch_path  = os.path.join(op, "sports/mlb/fantasy/playerData/pitcher_season_summary.csv")
        if os.path.exists(_ptch_path):
            with open(_ptch_path, newline="") as pf:
                for row in _csv.DictReader(pf):
                    _ptch_stats[row["player_name"].lower()] = row

        _bat_stats  = {}
        _bat_path   = os.path.join(op, "sports/mlb/fantasy/playerData/batter_season_summary.csv")
        if os.path.exists(_bat_path):
            with open(_bat_path, newline="") as bf:
                for row in _csv.DictReader(bf):
                    _bat_stats[row["player_name"].lower()] = row

        def _drop_suggestion(cmp_player: dict) -> str:
            """Return a 'consider dropping: X' string or empty string."""
            if not my_roster:
                return ""
            signal = cmp_player.get("roster_signal", "") + cmp_player.get("stream_signal", "")
            # only suggest a drop when the verdict is positive
            if not any(kw in signal for kw in ("ADD", "START", "✅")):
                return ""

            is_pitcher  = cmp_player.get("is_pitcher", False)
            PITCHER_POS = {"SP", "RP", "P"}

            # candidates: same type, not on IL slot, not the player being compared
            cmp_name = cmp_player.get("name", "").lower()
            candidates = []
            for r in my_roster:
                if r.get("slot_position") == "IL":
                    continue
                rpos = r.get("position", "")
                if is_pitcher and rpos not in PITCHER_POS:
                    continue
                if not is_pitcher and rpos in PITCHER_POS:
                    continue
                if r.get("player_name", "").lower() == cmp_name:
                    continue
                # prefer season fantasy_pts over the daily/weekly roster snapshot (which can be 0 or negative)
                rname_key = r.get("player_name", "").lower()
                season_fpts = None
                if is_pitcher:
                    raw = _ptch_stats.get(rname_key, {}).get("fantasy_pts", "")
                    if raw:
                        try: season_fpts = float(raw)
                        except ValueError: pass
                else:
                    raw = _bat_stats.get(rname_key, {}).get("fantasy_pts", "")
                    if raw:
                        try: season_fpts = float(raw)
                        except ValueError: pass
                if season_fpts is not None:
                    pts = season_fpts
                else:
                    try:
                        pts = float(r.get("points", 0) or 0)
                    except ValueError:
                        pts = 0.0
                candidates.append((pts, r.get("slot_position", ""), r.get("player_name", ""), r.get("injury_status", "")))

            if not candidates:
                return ""

            # sort: bench (BE) first, then by points ascending
            candidates.sort(key=lambda x: (0 if x[1] == "BE" else 1, x[0]))
            pts, slot, name, inj = candidates[0]
            inj_tag = " ⚠️ injured" if inj not in ("ACTIVE", "") else ""

            # stat snippet from season summary
            key = name.lower()
            stat_snippet = ""
            if is_pitcher and key in _ptch_stats:
                s = _ptch_stats[key]
                era  = s.get("ERA",  "")
                whip = s.get("WHIP", "")
                fpts = s.get("fantasy_pts", "")
                parts = []
                if era:  parts.append(f"ERA {float(era):.2f}")
                if whip: parts.append(f"WHIP {float(whip):.2f}")
                if fpts: parts.append(f"{float(fpts):.0f} fpts")
                if parts:
                    stat_snippet = f" - {', '.join(parts)}"
            elif not is_pitcher and key in _bat_stats:
                s = _bat_stats[key]
                fpts = s.get("fantasy_pts", "")
                # compute OPS from summary columns if available
                ab  = float(s.get("AB",  0) or 0)
                h   = float(s.get("H",   0) or 0)
                bb  = float(s.get("BB",  0) or 0)
                tb  = float(s.get("TB",  0) or 0)
                pa  = ab + bb
                ops = ((h + bb) / pa + tb / ab) if ab > 0 and pa > 0 else None
                parts = []
                if ops:  parts.append(f"OPS {ops:.3f}")
                if fpts: parts.append(f"{float(fpts):.0f} fpts")
                if parts:
                    stat_snippet = f" - {', '.join(parts)}"

            return f"\n✂️ **drop candidate:** {name} ({slot}{inj_tag}{stat_snippet})"


        players   = data.get("players", [])
        day_label = "Today" if day == "today" else "Tomorrow"

        # re-sort by the requested mode (mlbCompare.py always sorts by stream_score)
        if mode == "roster":
            players = sorted(players, key=lambda x: -x.get("roster_score", 0))

        if not players:
            await _send(interaction, "❌ no results returned - check player name spelling", ephemeral=True)
            return

        # ── stream ranking embed ──────────────────────────────────────────────
        mode_label = "Stream" if mode == "stream" else "Roster"
        emb = discord.Embed(
            title=f"⚾ Player Comparison - {day_label} - {mode_label} View",
            description=f"Ranked by {'stream' if mode == 'stream' else 'roster'} score - {len(players)} players - {CURRENT_YEAR} season",
            color=0x002D72,
        )

        for i, p in enumerate(players):
            name    = p["name"]
            team    = p.get("team","?")
            pos     = p.get("pos","?")
            ss      = p["stream_score"]
            rs      = p["roster_score"]
            s_sig   = p["stream_signal"]
            r_sig   = p["roster_signal"]
            s_reas  = p.get("stream_reasons", [])
            r_reas  = p.get("roster_reasons", [])
            err     = p.get("error")

            if err:
                emb.add_field(
                    name=f"{'🥇🥈🥉4️⃣'[min(i,3)]} {p['input_name']}",
                    value=f"❓ {err}",
                    inline=False,
                )
                continue

            medal = ["🥇","🥈","🥉","4️⃣"][min(i, 3)]

            # stat line - use whatever keys are present
            pkey = name.lower()
            if not p.get("is_pitcher"):
                ops   = p.get("season_ops")
                iso   = p.get("season_iso")
                obp   = p.get("season_obp")
                r_ops = p.get("recent_ops")
                parts = []
                if ops:   parts.append(f"`OPS {ops:.3f}`")
                if iso:   parts.append(f"`ISO {iso:.3f}`")
                if obp:   parts.append(f"`OBP {obp:.3f}`")
                if r_ops: parts.append(f"`L14 OPS {r_ops:.3f}`")
                # season fantasy pts from summary
                _bfpts = _bat_stats.get(pkey, {}).get("fantasy_pts", "")
                if _bfpts: parts.append(f"`{float(_bfpts):.0f} fpts`")
                stat_line = "  ".join(parts)
            else:
                era  = p.get("season_era")
                whip = p.get("season_whip")
                k9   = p.get("season_k9")
                r_era = p.get("recent_era")
                parts = []
                if era:   parts.append(f"`ERA {era:.2f}`")
                if whip:  parts.append(f"`WHIP {whip:.2f}`")
                if k9:    parts.append(f"`K/9 {k9:.1f}`")
                if r_era: parts.append(f"`L14 ERA {r_era:.2f}`")
                # season fantasy pts from summary
                _pfpts = _ptch_stats.get(pkey, {}).get("fantasy_pts", "")
                if _pfpts: parts.append(f"`{float(_pfpts):.0f} fpts`")
                stat_line = "  ".join(parts)

            stream_block = "\n".join(f"  · {r}" for r in s_reas[:3]) if s_reas else "  · no data"
            roster_block = "\n".join(f"  · {r}" for r in r_reas[:3]) if r_reas else "  · no data"
            drop_line    = _drop_suggestion(p)

            if mode == "stream":
                val = (
                    f"**{team}  ·  {pos}**\n"
                    f"{stat_line or '-'}\n"
                    f"**Stream `{ss}`** - {s_sig}\n{stream_block}"
                    + (f"\n🤖 ML: `{p['ml_pts_daily']:.1f}` pts next game" if p.get("ml_pts_daily") is not None else "")
                    + drop_line
                )
            else:
                val = (
                    f"**{team}  ·  {pos}**\n"
                    f"{stat_line or '-'}\n"
                    f"**Roster `{rs}`** - {r_sig}\n{roster_block}"
                    + drop_line
                )

            emb.add_field(
                name=f"{medal} {name}",
                value=val,
                inline=False,
            )

        if mode == "stream":
            footer = f"Stream score - start value for {day_label}  -  data: Baseball Savant"
        else:
            footer = "Roster score - long-term add value  -  data: Baseball Savant"
        emb.set_footer(text=footer)
        await _send(interaction, embed=emb)

    @mlb_group.command(name="pickup", description="top free agent pickups for World Sillies - sabermetric ranked")
    @app_commands.describe(
        day="score pickups for today or tomorrow (default: today)",
        focus="batters only, pitchers only, or all (default: all)",
    )
    @app_commands.choices(day=[
        app_commands.Choice(name="Today",    value="today"),
        app_commands.Choice(name="Tomorrow", value="tomorrow"),
    ])
    @app_commands.choices(focus=[
        app_commands.Choice(name="All",      value="all"),
        app_commands.Choice(name="Batters",  value="batters"),
        app_commands.Choice(name="Pitchers", value="pitchers"),
    ])
    async def mlb_pickup(interaction: discord.Interaction,
                         day:   str = "today",
                         focus: str = "all"):
        await _defer(interaction)

        # refresh FA list first (covers all positions)
        positions = ["C","1B","2B","3B","SS","OF","SP","RP"] if focus in ("all","batters","pitchers") else []
        batter_pos  = ["C","1B","2B","3B","SS","OF"]
        pitcher_pos = ["SP","RP"]

        fetch_pos = []
        if focus in ("all", "batters"):
            fetch_pos += batter_pos
        if focus in ("all", "pitchers"):
            fetch_pos += pitcher_pos

        # run worldSilliesFA.py for each position group concurrently
        import tempfile, json as _json

        fa_combined_path = os.path.join(op, "sports/mlb/fantasy/freeagents_all.csv")

        async def _fetch_all_fas():
            import pandas as _pd
            frames = []
            for pos in fetch_pos:
                try:
                    r = await asyncio.to_thread(
                        lambda p=pos: subprocess.run(
                            [PYTHON, os.path.join(pp, "worldSilliesFA.py"), p, "30"],
                            capture_output=True, text=True, timeout=30
                        )
                    )
                    fa_csv = os.path.join(op, "sports/mlb/fantasy/freeagents.csv")
                    if os.path.exists(fa_csv):
                        frames.append(_pd.read_csv(fa_csv))
                except Exception:
                    pass
            if frames:
                combined = _pd.concat(frames).drop_duplicates(subset=["player_name"])
                combined.to_csv(fa_combined_path, index=False)
            return os.path.exists(fa_combined_path)

        await _fetch_all_fas()

        # now run the pickup scorer
        proc = await asyncio.create_subprocess_exec(
            PYTHON, os.path.join(pp, "mlbPickup.py"), day, focus,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            _, _ = await asyncio.wait_for(proc.communicate(), timeout=90)
        except asyncio.TimeoutError:
            proc.kill()
            await proc.communicate()
            await _send(interaction, "⏱️ pickup scan timed out - try again in a moment", ephemeral=True)
            return

        pickup_path = os.path.join(op, "sports/mlb/fantasy/pickup.json")
        if not os.path.exists(pickup_path):
            await _send(interaction, "❌ pickup scan failed - no output produced", ephemeral=True)
            return

        with open(pickup_path) as f:
            data = _json.load(f)

        day_label    = "Today" if day == "today" else "Tomorrow"
        top_batters  = data.get("top_batters",  [])[:3]
        top_pitchers = data.get("top_pitchers", [])[:3]
        total_scored = data.get("total_scored", 0)

        if not top_batters and not top_pitchers:
            await _send(interaction, "⚾ no free agents found to score - check that freeagents.csv is populated")
            return

        emb = discord.Embed(
            title=f"⚾ World Sillies Pickup Recommendations - {day_label}",
            description=f"Sabermetric scan of {total_scored} free agents - top adds ranked by stream + roster value",
            color=0x002D72,
        )

        medals = ["🥇", "🥈", "🥉"]

        if top_batters:
            emb.add_field(name="─── 🏏 Top Batter Adds ───", value="\u200b", inline=False)
            for i, p in enumerate(top_batters):
                ss   = p["stream_score"]
                rs   = p["roster_score"]
                name = p["name"]
                team = p.get("team", "")
                pos  = p.get("pos", "")
                pct  = p.get("pct_owned", 0)
                ops_s  = p.get("season_ops")
                ops_r  = p.get("recent_ops")
                s_sig  = p["stream_signal"]
                r_sig  = p["roster_signal"]
                reasons = p.get("stream_reasons", [])

                stat_line = ""
                if ops_s:
                    stat_line += f"`OPS {ops_s:.3f}`"
                if ops_r:
                    stat_line += f"  `L14 {ops_r:.3f}`"
                iso = p.get("season_iso")
                if iso:
                    stat_line += f"  `ISO {iso:.3f}`"

                reason_block = "\n".join(f"  · {r}" for r in reasons) if reasons else "  · no recent data"

                ml_line = ""
                if p.get("ml_pts_weekly") is not None:
                    ml_line = f"\n🤖 ML: `{p['ml_pts_weekly']:.1f}` pts/wk  ·  `{p['ml_pts_daily']:.1f}` pts/game" if p.get("ml_pts_daily") is not None else f"\n🤖 ML: `{p['ml_pts_weekly']:.1f}` pts/wk"

                val = (
                    f"**{team}  ·  {pos}**  ·  {pct:.0f}% owned\n"
                    f"{stat_line or '-'}\n"
                    f"**Stream `{ss}`** - {s_sig}\n"
                    f"**Roster `{rs}`** - {r_sig}\n"
                    f"{reason_block}"
                    f"{ml_line}"
                )
                emb.add_field(name=f"{medals[i]} {name}", value=val, inline=False)

        if top_pitchers:
            emb.add_field(name="─── 🎯 Top Pitcher Adds ───", value="\u200b", inline=False)
            for i, p in enumerate(top_pitchers):
                ss   = p["stream_score"]
                rs   = p["roster_score"]
                name = p["name"]
                team = p.get("team", "")
                pos  = p.get("pos", "")
                pct  = p.get("pct_owned", 0)
                era_s  = p.get("season_era")
                whip_s = p.get("season_whip")
                k9     = p.get("season_k9")
                opp    = p.get("opponent")
                starting = p.get("starting", False)
                s_sig  = p["stream_signal"]
                r_sig  = p["roster_signal"]
                reasons = p.get("stream_reasons", [])

                stat_line = ""
                if era_s:
                    stat_line += f"`ERA {era_s:.2f}`"
                if whip_s:
                    stat_line += f"  `WHIP {whip_s:.2f}`"
                if k9:
                    stat_line += f"  `K/9 {k9:.1f}`"

                start_tag = f"  🟢 starts {day_label.lower()}" if starting else ""
                opp_tag   = f" vs {opp}" if opp else ""
                reason_block = "\n".join(f"  · {r}" for r in reasons) if reasons else "  · no recent data"

                val = (
                    f"**{team}  ·  {pos}**  ·  {pct:.0f}% owned{start_tag}{opp_tag}\n"
                    f"{stat_line or '-'}\n"
                    f"**Stream `{ss}`** - {s_sig}\n"
                    f"**Roster `{rs}`** - {r_sig}\n"
                    f"{reason_block}"
                )
                emb.add_field(name=f"{medals[i]} {name}", value=val, inline=False)

        emb.set_footer(text=f"World Sillies league  ·  {CURRENT_YEAR} season stats  ·  stream = start value {day_label.lower()}")
        await _send(interaction, embed=emb)

    @mlb_group.command(name="standings", description="MLB standings by league")
    async def mlb_standings(interaction: discord.Interaction):
        await _defer(interaction)
        import aiohttp
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get("https://site.api.espn.com/apis/v2/sports/baseball/mlb/standings",
                                  timeout=aiohttp.ClientTimeout(total=10)) as r:
                    if r.status != 200:
                        raise RuntimeError(f"ESPN returned {r.status}")
                    data = await r.json()
        except Exception as ex:
            await _send(interaction, f"Could not fetch MLB standings: {ex}")
            return
        leagues = data.get("children", [])
        embeds = []
        for lg in leagues:
            lg_name = lg.get("name", "League")
            entries = lg.get("standings", {}).get("entries", [])
            # Sort by wins desc, then losses asc (best record first - natural standings order)
            entries.sort(key=lambda e: (
                -float(next((s["value"] for s in e.get("stats", []) if s["name"] == "wins"), 0)),
                float(next((s["value"] for s in e.get("stats", []) if s["name"] == "losses"), 0)),
            ))
            emb = discord.Embed(title=f"⚾ MLB - {lg_name}", color=0x002D72)
            emb.set_thumbnail(url="https://a.espncdn.com/i/teamlogos/leagues/500/mlb.png")
            lines = []
            for i, e in enumerate(entries, 1):
                team   = e.get("team", {})
                abbr   = team.get("abbreviation", "?")
                stats  = {s["name"]: s.get("value", s.get("displayValue", "?")) for s in e.get("stats", [])}
                w      = int(stats.get("wins", 0))
                l      = int(stats.get("losses", 0))
                pct    = f"{stats.get('winPercent', 0):.3f}".lstrip("0") or ".000"
                gb     = stats.get("gamesBehind", "-")
                streak = next((s["displayValue"] for s in e.get("stats", []) if s["name"] == "streak"), "")
                dgb    = float(stats.get("divisionGamesBehind", 99))
                div_leader = "★" if dgb == 0.0 else " "
                gb_str = f"  GB:{gb}" if str(gb) not in ("-", "", "0", "0.0") else ""
                streak_str = f"  {streak}" if streak else ""
                lines.append(f"`{i:>2}.` {div_leader}**{abbr}**  {w}-{l}  {pct}{gb_str}{streak_str}")
            emb.add_field(name="★ = div leader", value="\n".join(lines), inline=False)
            embeds.append(emb)
        if embeds:
            await _send(interaction, embeds=embeds)
        else:
            await _send(interaction, "No MLB standings data available.")

    # ── /mlb fantasyszn ───────────────────────────────────────────────────────
    @mlb_group.command(
        name="fantasyszn",
        description="World Sillies 2026 - fantasy points for all 8 teams by day, sorted by standings"
    )
    @app_commands.describe(
        mode="cumulative (default) or daily fantasy points",
        force_refresh="Re-fetch all data even if cache is fresh (default: no)",
    )
    @app_commands.choices(mode=[
        app_commands.Choice(name="cumulative", value="cumulative"),
        app_commands.Choice(name="daily",      value="daily"),
    ])
    async def mlb_fantasyszn(
        interaction: discord.Interaction,
        mode: str = "cumulative",
        force_refresh: bool = False,
    ):
        await _defer(interaction)
        csv_path  = os.path.join(op, "sports/mlb/fantasy/szn_daily.csv")
        plot_path = os.path.join(op, f"sports/mlb/fantasy/szn_plot_{mode}.png")
        py_script = os.path.join(pp, "worldSilliesSzn.py")
        r_script  = os.path.join(rp, "mlbFantasySzn.R")

        fetch_args = [PYTHON, py_script]
        if force_refresh:
            fetch_args.append("--force")
        fetch_result = await asyncio.to_thread(_run, *fetch_args)
        if fetch_result.returncode != 0:
            await _send(interaction, f"data fetch error: ```{fetch_result.stderr[:400]}```")
            return

        if not os.path.exists(csv_path) or os.path.getsize(csv_path) < 100:
            await _send(interaction, "no data available yet - try again later.")
            return

        plot_result = await asyncio.to_thread(
            _run, "Rscript", r_script, csv_path, plot_path, mode
        )
        if plot_result.returncode != 0:
            await _send(interaction, f"plot error: ```{plot_result.stderr[:400]}```")
            return
        if not os.path.exists(plot_path):
            await _send(interaction, "plot file not generated - check R script.")
            return

        mode_label = "cumulative" if mode == "cumulative" else "daily"
        await _send(
            interaction,
            f"⚾ **World Sillies 2026** - {mode_label} fantasy points by team",
            file=discord.File(plot_path, filename=f"szn_plot_{mode}.png"),
        )

    # ── /mlb fantasycumulative ─────────────────────────────────────────────────
    @mlb_group.command(
        name="fantasycumulative",
        description="World Sillies cumulative fantasy points per player over the season (default: your team)"
    )
    @app_commands.describe(
        team="Which team to show (default: dock ellis fan club)",
        force_refresh="Re-fetch all data even if cache is fresh (default: no)",
    )
    @app_commands.choices(team=[
        app_commands.Choice(name="dock ellis fan club",        value="4"),
        app_commands.Choice(name="Chandler Simpson Worshipper", value="1"),
        app_commands.Choice(name="Zach's Baseball Classic",    value="2"),
        app_commands.Choice(name="2 balls 1 bat",              value="3"),
        app_commands.Choice(name="Jose Caballero",             value="5"),
        app_commands.Choice(name="JungHooLee is My Father",    value="6"),
        app_commands.Choice(name="Nolan Ryan's Right Hook",    value="7"),
        app_commands.Choice(name="UNCLE CUCKUS",               value="8"),
    ])
    async def mlb_fantasycumulative(
        interaction: discord.Interaction,
        team: str = "4",
        force_refresh: bool = False,
    ):
        await _defer(interaction)

        _TEAM_NAMES = {
            "1": "Chandler Simpson Worshipper",
            "2": "Zach's Baseball Classic",
            "3": "2 balls 1 bat",
            "4": "dock ellis fan club",
            "5": "Jose Caballero",
            "6": "JungHooLee is My Father",
            "7": "Nolan Ryan's Right Hook",
            "8": "UNCLE CUCKUS",
        }
        team_name = _TEAM_NAMES.get(team, "dock ellis fan club")

        csv_path  = os.path.join(op, f"sports/mlb/fantasy/cumfp_t{team}.csv")
        plot_path = os.path.join(op, f"sports/mlb/fantasy/cumfp_t{team}.png")
        meta_path = os.path.join(op, f"sports/mlb/fantasy/cumfp_t{team}_meta.csv")
        py_script = os.path.join(pp, "worldSilliesCumFP.py")
        r_script  = os.path.join(rp, "mlbCumFantasyPts.R")

        # fetch data — first-time fetch can take ~3min; use a long timeout
        fetch_args = [PYTHON, py_script, "--team", team]
        if force_refresh:
            fetch_args.append("--force")
        fetch_result = await asyncio.to_thread(
            lambda: subprocess.run(fetch_args, capture_output=True, text=True,
                                   check=False, timeout=360)
        )
        if fetch_result.returncode != 0:
            await _send(interaction, f"data fetch error: ```{fetch_result.stderr[:400]}```")
            return

        if not os.path.exists(csv_path) or os.path.getsize(csv_path) < 100:
            await _send(interaction, "no fantasy points data available yet - try again later.")
            return

        # generate R plot
        plot_result = await asyncio.to_thread(
            _run, "Rscript", r_script, csv_path, plot_path, meta_path, team_name
        )
        if plot_result.returncode != 0:
            await _send(interaction, f"plot error: ```{plot_result.stderr[:400]}```")
            return
        if not os.path.exists(plot_path):
            await _send(interaction, "plot file not generated - check R script.")
            return

        await _send(
            interaction,
            f"⚾ **{team_name}** - cumulative fantasy points 2026",
            file=discord.File(plot_path, filename=f"cumfp_t{team}.png"),
        )

    # ── /mlb bets ─────────────────────────────────────────────────────────
    # HardRock Bet +EV monitor (read-only, no wagers placed). Runs
    # hardrockMlbEV.py fresh each call, picks the highest-EV rows from
    # whichever market has a real fair-probability model (espn_bpi /
    # draftkings_devig / mlbapi_poisson -- see that script's docstring for
    # what each means and what's deliberately left unmodeled/insufficient
    # sample), and posts them as an embed.
    @mlb_group.command(name="bets", description="Top +EV bets on HardRock Bet's current MLB slate (research only, no wagers placed)")
    @app_commands.describe(count="How many bets to show (default 5, max 10)")
    async def mlb_bets(interaction: discord.Interaction, count: int = 5):
        await _defer(interaction)
        count = min(max(count, 1), 10)
        try:
            proc = await asyncio.create_subprocess_exec(
                PYTHON, os.path.join(pp, "hardrockMlbEV.py"),
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=120)
            except asyncio.TimeoutError:
                proc.kill()
                await _send(interaction, "HardRock MLB scrape timed out.", ephemeral=True); return
            if proc.returncode != 0:
                await _send(interaction, f"❌ scrape failed:\n```{stderr.decode()[-500:]}```", ephemeral=True); return

            betting_dir = os.path.join(op, "sports/mlb/betting")
            csvs = sorted(
                (f for f in os.listdir(betting_dir) if f.startswith("hardrock_mlb_ev_") and f.endswith(".csv")),
                reverse=True,
            )
            if not csvs:
                await _send(interaction, "No hardrock_mlb_ev CSV was produced.", ephemeral=True); return
            df = pd.read_csv(os.path.join(betting_dir, csvs[0]))

            all_pos = df[df["expectedValue"] > 0]
            if "clvGate" in df.columns:
                pos_ev = all_pos[all_pos["clvGate"] == "PASS"]
            else:
                pos_ev = all_pos
            n_gated_out = len(all_pos) - len(pos_ev)
            pos_ev = pos_ev.sort_values("expectedValue", ascending=False).head(count)
            if pos_ev.empty:
                await _send(interaction, f"No +EV bets passed the CLV gate on the current HardRock MLB slate "
                                         f"({n_gated_out} +EV rows are in buckets with no proven closing-line value).")
                return

            model_labels = {
                "espn_bpi": "ESPN BPI model",
                "draftkings_devig": "vs. DraftKings",
                "mlbapi_poisson": "MLB season rate (Poisson)",
            }
            emb = discord.Embed(
                title=f"⚾ Top {len(pos_ev)} +EV Bets — HardRock Bet MLB",
                description="Research snapshot only — no wagers placed. EV = modeled profit per $1 staked.",
                color=0x002D72,
            )
            for i, (_, r) in enumerate(pos_ev.iterrows(), 1):
                model_tag = model_labels.get(r["modelStatus"], r["modelStatus"])
                emb.add_field(
                    name=f"{i}. {r['betDescription']}  ({int(r['payout']):+d})",
                    value=(f"{r['mlbGame']}\n"
                           f"Confidence: {r['confidence']:.1f}% | EV: +${r['expectedValue']:.2f} per $1 | {model_tag}"),
                    inline=False,
                )
            emb.set_footer(text=f"CLV-gated: only buckets with proven closing-line value (n>=50, t>=2). "
                                f"{n_gated_out} +EV rows hidden by the gate.")
            await _send(interaction, embed=emb)
        except Exception as e:
            await _send(interaction, f"❌ error: {e}", ephemeral=True)

    tree.add_command(mlb_group)


    # ── /spy group ────────────────────────────────────────────────────────────
    spy_group = app_commands.Group(name="spy", description="SPY ML model - signal, diagnostics, block gaps", guild_ids=[guild.id])

    @spy_group.command(name="signal", description="SPY ML model signal - next-day direction + 5-day outlook")
    @app_commands.describe(show_context="Show full macro context (VIX, yield curve, event calendar)")
    async def spy_signal(interaction: discord.Interaction, show_context: bool = False):
        await interaction.response.defer(thinking=True)
        import json as _json
        try:
            result = await asyncio.to_thread(
                lambda: __import__('subprocess').run(
                    [PYTHON, os.path.join(pp, "predictSpy.py")],
                    capture_output=True, text=True, timeout=30
                )
            )
            if result.returncode != 0:
                await _send(interaction, f"signal error: `{result.stderr[:300]}`")
                return
            data = _json.loads(result.stdout)
        except Exception as e:
            await _send(interaction, f"signal error: `{e}`")
            return

        nd  = data.get("next_day") or {}
        n5d = data.get("next_5d")  or {}
        ctx = data.get("macro_context") or {}
        sigs = data.get("top_signals", [])
        warns = data.get("warnings", [])
        sig_date = data.get("date", "unknown")
        pos_size = data.get("position_size", None)
        sizing_reason = data.get("sizing_reason", "")

        # direction emoji
        def dir_emoji(d): return "🟢" if d == "UP" else "🔴"
        def conf_emoji(c): return {"HIGH": "🔥", "MED": "⚡", "LOW": "💤"}.get(c, "")
        def vix_emoji(r): return {"LOW": "😴", "NORMAL": "😐", "ELEVATED": "😬", "FEAR": "😱"}.get(r, "")

        emb = discord.Embed(
            title=f"SPY Model Signal — {sig_date}",
            color=0x00ff99 if nd.get("direction") == "UP" else 0xff4444
        )

        # Next day
        nd_dir    = nd.get("direction", "N/A")
        nd_prob   = nd.get("probability", 0.5)
        nd_conf   = nd.get("confidence", "LOW")
        nd_regime = nd.get("regime")
        nd_model  = nd.get("model", "logistic")
        nd_regime_pred = nd.get("regime_pred", nd_regime)
        # Regime label + emoji for embed
        regime_emojis = {"bull": "🟢", "bear": "🔴", "chop": "🟡"}
        # Show predicted regime (used for routing) and current regime if different
        if nd_regime_pred and nd_regime_pred != nd_regime:
            regime_str = (f" | {regime_emojis.get(nd_regime_pred, '')} pred={nd_regime_pred.upper()}"
                          f" (now={nd_regime})")
        else:
            regime_str = (f" | {regime_emojis.get(nd_regime, '')} {nd_regime.upper()} regime"
                          if nd_regime else "")
        model_note = (f"regime-{nd_regime_pred} model" if nd_regime_pred and "regime" in nd_model
                      else "universal model")
        emb.add_field(
            name=f"{dir_emoji(nd_dir)} Next Day: {nd_dir}",
            value=f"Probability: **{nd_prob*100:.1f}%** {conf_emoji(nd_conf)} ({nd_conf}){regime_str}\n_{model_note}, WFCV dir acc: 53.5%_",
            inline=True
        )

        # Next 5 days
        n5_dir  = n5d.get("direction", "N/A")
        n5_ret  = n5d.get("expected_ret_pct", 0)
        n5_prob = n5d.get("probability", 0.5)
        n5_conf = n5d.get("confidence", "LOW")
        sign    = "+" if n5_ret >= 0 else ""
        emb.add_field(
            name=f"{dir_emoji(n5_dir)} Next 5 Days: {n5_dir}",
            value=f"Expected: **{sign}{n5_ret:.2f}%** | Prob: **{n5_prob*100:.1f}%** {conf_emoji(n5_conf)}\n_GBM model, 1yr val dir acc: 56.4%_",
            inline=True
        )

        # Key signals
        if sigs:
            emb.add_field(
                name="Key Signals",
                value="\n".join(f"- {s}" for s in sigs[:4]),
                inline=False
            )

        # Position sizing
        if pos_size is not None:
            size_pct = f"{pos_size * 100:.1f}"
            if pos_size == 0.0:
                size_emoji = "⛔"          # no signal / kill switch
            elif pos_size < 0.25:
                size_emoji = "🟡"          # small position
            elif pos_size < 0.60:
                size_emoji = "🟠"          # medium position (orange circle U+1F7E0)
            else:
                size_emoji = "✅"          # large position
            emb.add_field(
                name=f"{size_emoji} Position Size: {size_pct}%",
                value=f"_{sizing_reason}_",
                inline=False
            )

        # Event warning
        if ctx.get("is_event_window"):
            upcoming = []
            if ctx.get("fomc_in_days", 99) <= 1: upcoming.append("FOMC")
            if ctx.get("cpi_in_days", 99)  <= 1: upcoming.append("CPI")
            if ctx.get("nfp_in_days", 99)  <= 1: upcoming.append("NFP")
            if upcoming:
                emb.add_field(
                    name="⚠️ Macro Event Window",
                    value=f"{'/'.join(upcoming)} release today/tomorrow - elevated uncertainty, reduce confidence",
                    inline=False
                )

        # Macro context
        if show_context and ctx:
            vix_val = ctx.get("vix")
            vix_reg = ctx.get("vix_regime", "")
            yc      = ctx.get("yield_curve")
            ff      = ctx.get("fedfunds")
            ctx_lines = []
            if vix_val: ctx_lines.append(f"VIX: **{vix_val}** {vix_emoji(vix_reg)} ({vix_reg})")
            if yc is not None: ctx_lines.append(f"Yield Curve (10Y-2Y): **{yc:+.2f}pp**")
            if ff: ctx_lines.append(f"Fed Funds: **{ff:.2f}%**")
            for k, label in [("fomc_in_days","FOMC"), ("cpi_in_days","CPI"), ("nfp_in_days","NFP")]:
                d = ctx.get(k)
                if d is not None and d <= 14: ctx_lines.append(f"{label} in: **{d}d**")
            if ctx_lines:
                emb.add_field(name="Macro Context", value="\n".join(ctx_lines), inline=False)

        if warns:
            emb.set_footer(text=" | ".join(warns[:2]))
        else:
            emb.set_footer(text="Models retrain Monday 6am - options IV signal activates as data accumulates")

        await _send(interaction, embeds=[emb])


    # ── /spy diagnostics ─────────────────────────────────────────────────────
    @spy_group.command(name="diagnostics", description="SPY ML model diagnostics - residuals, calibration, rolling accuracy, run history")
    @app_commands.describe(regenerate="Re-run the eval pipeline before plotting (slow ~20s, default: no)")
    async def spy_diagnostics(interaction: discord.Interaction, regenerate: str = "no"):
        await interaction.response.defer(thinking=True)
        out_img = os.path.join(op, "markets/spy_diagnostics.png")
        try:
            if regenerate.lower() in ("yes", "y", "true", "1"):
                eval_result = await asyncio.to_thread(
                    _run, PYTHON, os.path.join(pp, "evalSpyModel.py")
                )
                if eval_result.returncode != 0:
                    await _send(interaction, f"eval error:\n```{eval_result.stderr[-800:]}```")
                    return
            r_result = await asyncio.to_thread(
                _run, "Rscript", os.path.join(rp, "spyModelDiagnostics.R"), out_img
            )
            if r_result.returncode != 0:
                await _send(interaction, f"plot error:\n```{r_result.stderr[-800:]}```")
                return
            if not os.path.exists(out_img):
                await _send(interaction, "diagnostics plot not found after render")
                return
            await _send(interaction, file=discord.File(out_img))
        except Exception as e:
            await _send(interaction, f"diagnostics error: `{e}`")


    # ── /spy gaps ─────────────────────────────────────────────────────────────
    @spy_group.command(name="gaps", description="Latest SPY block order gaps - size, exchange, direction, and implied move at each horizon")
    async def spy_gaps(interaction: discord.Interaction):
        await interaction.response.defer(thinking=True)
        import json as _json
        try:
            result = await asyncio.to_thread(
                lambda: __import__('subprocess').run(
                    [PYTHON, os.path.join(pp, "spyGaps.py")],
                    capture_output=True, text=True, timeout=20
                )
            )
            if result.returncode != 0:
                await _send(interaction, f"gaps error: `{result.stderr[:300]}`")
                return
            data = _json.loads(result.stdout)
        except Exception as e:
            await _send(interaction, f"gaps error: `{e}`")
            return

        if "error" in data:
            await _send(interaction, f"gaps: {data['error']}")
            return

        blocks      = data.get("blocks", [])
        mode        = data.get("mode", "")
        unfilled_n  = data.get("unfilled_count", 0)
        total_n     = data.get("total_events", 0)
        live_price  = data.get("current_price")

        if not blocks:
            await _send(interaction, "No block gap data available.")
            return

        def dir_emoji(direction):
            return "🟢" if direction == "above_market" else "🔴"

        def dir_label(direction):
            return "ABOVE market (bullish)" if direction == "above_market" else "BELOW market (bearish)"

        embeds = []
        for i, b in enumerate(blocks):
            direction    = b.get("direction", "")
            block_price  = b.get("block_price", 0)
            mkt_price    = b.get("market_price", 0)
            gap_pct      = b.get("gap_pct", 0)
            dev_pct      = b.get("deviation_pct", 0)
            dollar_str   = b.get("dollar_str", "?")
            size_shares  = b.get("size_shares", 0)
            exchange     = b.get("exchange", "?")
            exch_name    = b.get("exchange_name", exchange)
            trade_date   = b.get("trade_date", "?")
            high_dev     = b.get("high_deviation", False)
            is_filled    = b.get("is_filled", False)
            filled_today = b.get("filled_today", False)
            distance_pct = b.get("distance_pct")
            fwd          = b.get("forward_moves", {})

            # block time - strip timezone, just keep HH:MM ET
            raw_time = b.get("block_time", "")
            try:
                t = raw_time.split(".")[0]
                t = t.replace("T", " ")
                block_time_str = t[-8:-3] + " ET"
            except Exception:
                block_time_str = raw_time[:16]

            gap_sign     = "+" if gap_pct >= 0 else ""
            high_dev_tag = " ⚡ HIGH DEV" if high_dev else ""

            if filled_today:
                filled_tag = " (FILLED TODAY 🔔)"
                color      = 0xffaa00
            elif is_filled:
                filled_tag = " (FILLED)"
                color      = 0x888888
            else:
                filled_tag = " (OPEN)"
                color      = 0x00cc44 if direction == "above_market" else 0xff3333

            title = f"{dir_emoji(direction)} SPY Block Gap - {trade_date}{filled_tag}"

            # Current price / distance line
            if live_price and not is_filled:
                dist_sign = "+" if (distance_pct or 0) >= 0 else ""
                live_line = f"**SPY Now:** ${live_price:,.2f}  |  **Dist to gap:** {dist_sign}{distance_pct:.2f}% away"
            elif live_price and filled_today:
                live_line = f"**SPY Now:** ${live_price:,.2f}  - gap touched today"
            else:
                live_line = None

            desc_lines = [
                f"**Block Price:** ${block_price:,.4f}  |  **Market Price at print:** ${mkt_price:,.4f}",
                f"**Gap:** {gap_sign}{gap_pct:.4f}% from market  |  **Deviation:** {dev_pct:.4f}%{high_dev_tag}",
                f"**Direction:** {dir_label(direction)}",
                f"**Size:** {size_shares:,} shares  ({dollar_str})",
                f"**Exchange:** {exchange} - {exch_name}",
                f"**Printed:** {trade_date} at {block_time_str}",
            ]
            if live_line:
                desc_lines.append(live_line)

            emb = discord.Embed(
                title=title,
                description="\n".join(desc_lines),
                color=color
            )

            # Forward horizon fields - show "today" first if filled intraday, then historical
            HORIZ_ORDER = ["today", "1d", "3d", "1w", "2w", "1mo"] if "today" in fwd else ["1d", "3d", "1w", "2w", "1mo"]
            for h in HORIZ_ORDER:
                hd      = fwd.get(h, {})
                label   = hd.get("label", h)
                close   = hd.get("close")
                pct_mkt = hd.get("pct_from_market")
                pct_gap = hd.get("pct_toward_gap", 0.0)
                reached = hd.get("reached", False)
                filled  = hd.get("filled", False)

                if not filled:
                    val = "_pending_"
                else:
                    sign      = "+" if (pct_mkt or 0) >= 0 else ""
                    reach_tag = " - **reached gap** ✓" if reached else ""
                    val = (
                        f"Close: **${close:,.2f}**\n"
                        f"{sign}{pct_mkt:.2f}% from market{reach_tag}\n"
                        f"_{pct_gap:.1f}% toward gap_"
                    )

                emb.add_field(name=label, value=val, inline=True)

            # pad to multiple of 3 for clean Discord layout
            n_fields = len(HORIZ_ORDER)
            if n_fields % 3 != 0:
                for _ in range(3 - (n_fields % 3)):
                    emb.add_field(name="\u200b", value="\u200b", inline=True)

            if mode == "unfilled":
                footer_txt = f"Showing {len(blocks)} open gap(s) from last 90 days - {data.get('unfilled_total', unfilled_n)} total unfilled all-time - {total_n} total block events"
            else:
                footer_txt = f"No open gaps in last 90 days - showing most recent filled - {total_n} total block events"
            emb.set_footer(text=footer_txt)

            embeds.append(emb)

        await _send(interaction, embeds=embeds)


    # ── /spy trade ────────────────────────────────────────────────────────────
    @spy_group.command(name="trade", description="SPY paper trading - show signal + proposed order, optionally execute")
    @app_commands.describe(execute="Actually place the paper trade order (default: dry run preview only)")
    async def spy_trade(interaction: discord.Interaction, execute: bool = False):
        await interaction.response.defer(thinking=True)
        import json as _json
        try:
            cmd = [PYTHON, os.path.join(pp, "tradeSpy.py")]
            if execute:
                cmd.append("--execute")
            result = await asyncio.to_thread(
                lambda: __import__('subprocess').run(
                    cmd, capture_output=True, text=True, timeout=60
                )
            )
            if result.returncode != 0:
                await _send(interaction, f"tradeSpy error: `{result.stderr[:300]}`")
                return
            data = _json.loads(result.stdout)
        except Exception as e:
            await _send(interaction, f"trade error: `{e}`")
            return

        errors = data.get("errors", [])
        if errors and "not set in .env" in " ".join(errors):
            await _send(interaction, (
                "**Paper trading keys not configured.**\n"
                "1. Go to <https://app.alpaca.markets/paper-trading>\n"
                "2. Create/open a paper account and copy the API keys\n"
                "3. Add to `~/discordBot/.env`:\n"
                "```\nAPCA_PAPER_API_KEY_ID=PKxxxxxx\nAPCA_PAPER_API_SECRET_KEY=xxxxxxxxx\n```"
            ))
            return

        sig      = data.get("signal") or {}
        acct     = data.get("account") or {}
        pos      = data.get("current_position") or {}
        target   = data.get("target") or {}
        order    = data.get("order") or {}
        risk     = data.get("risk_checks") or {}
        nd       = sig.get("next_day") or {}
        executed = data.get("executed", False)
        order_id = data.get("order_id")

        def dir_emoji(d): return "🟢" if d == "UP" else "🔴" if d == "DOWN" else "⚪"
        def conf_emoji(c): return {"HIGH": "🔥", "MED": "⚡", "LOW": "💤"}.get(c or "", "")

        action     = order.get("action", "HOLD")
        order_shrs = order.get("shares", 0)
        action_color = 0x00ff99 if action == "BUY" else 0xff4444 if action == "SELL" else 0x888888

        title_tag = ""
        if executed:
            title_tag = " - EXECUTED ✅"
        elif execute and not risk.get("passed"):
            title_tag = " - BLOCKED ⛔"
        else:
            title_tag = " - DRY RUN 🔍"

        emb = discord.Embed(
            title=f"SPY Paper Trade{title_tag}",
            color=action_color
        )

        # Account summary
        equity       = acct.get("equity", 0)
        daily_pnl    = acct.get("daily_pnl", 0)
        daily_pct    = acct.get("daily_pct", 0)
        pnl_sign     = "+" if daily_pnl >= 0 else ""
        acct_lines = [
            f"Equity: **${equity:,.2f}**  |  Cash: **${acct.get('cash',0):,.2f}**",
            f"Daily P&L: **{pnl_sign}${daily_pnl:,.2f}** ({pnl_sign}{daily_pct:.2f}%)",
        ]
        emb.add_field(name="Paper Account", value="\n".join(acct_lines), inline=False)

        # Current position
        curr_shares = int(pos.get("shares", 0))
        if curr_shares > 0:
            unrl = pos.get("unrealized_pl", 0)
            unrl_pct = pos.get("unrealized_pct", 0)
            unrl_sign = "+" if unrl >= 0 else ""
            pos_lines = [
                f"**{curr_shares} shares** @ avg ${pos.get('avg_entry',0):,.2f}",
                f"Unrealized: {unrl_sign}${unrl:,.2f} ({unrl_sign}{unrl_pct:.2f}%)",
            ]
            emb.add_field(name="Current Position", value="\n".join(pos_lines), inline=True)
        else:
            emb.add_field(name="Current Position", value="_Flat (no SPY held)_", inline=True)

        # Signal summary
        nd_dir  = nd.get("direction", "N/A")
        nd_prob = nd.get("probability", 0.5)
        nd_conf = nd.get("confidence", "LOW")
        kelly   = target.get("position_size_kelly", 0)
        spy_px  = target.get("spy_price")
        sig_lines = [
            f"{dir_emoji(nd_dir)} **{nd_dir}** - {nd_prob*100:.1f}% {conf_emoji(nd_conf)} ({nd_conf})",
            f"Kelly size: **{kelly*100:.1f}%** of equity",
        ]
        if spy_px:
            sig_lines.append(f"SPY: **${spy_px:,.2f}**")
        emb.add_field(name="Signal", value="\n".join(sig_lines), inline=True)

        # Proposed order
        tgt_shares   = target.get("target_shares", 0)
        tgt_notional = target.get("target_notional", 0)
        order_lines  = [f"**{action}** {order_shrs} shares" if order_shrs > 0 else "**HOLD** (no change)"]
        if tgt_shares > 0:
            order_lines.append(f"Target: {tgt_shares} shares (~${tgt_notional:,.0f})")
        order_lines.append(f"_{order.get('reason', '')}_")
        emb.add_field(name="Order", value="\n".join(order_lines), inline=False)

        # Risk checks
        flags = risk.get("flags", [])
        blocks = [f for f in flags if f.startswith("BLOCK:")]
        warns  = [f for f in flags if f.startswith("WARN:")]
        if blocks:
            emb.add_field(name="⛔ Risk Blocks", value="\n".join(f"- {f[7:]}" for f in blocks), inline=False)
        if warns:
            emb.add_field(name="⚠️ Warnings", value="\n".join(f"- {f[6:]}" for f in warns), inline=False)

        # Executed confirmation
        if executed and order_id:
            emb.add_field(name="Order ID", value=f"`{order_id}`", inline=False)

        # Errors
        if errors:
            emb.add_field(name="Errors", value="\n".join(f"- {e}" for e in errors[:3]), inline=False)

        sizing_reason = sig.get("sizing_reason", "")
        footer_parts = []
        if sizing_reason:
            footer_parts.append(sizing_reason)
        if not execute:
            footer_parts.append("Dry run - use execute:True to place order")
        emb.set_footer(text=" | ".join(footer_parts) if footer_parts else "Paper trading only")

        await _send(interaction, embeds=[emb])


    # ── /spy status ───────────────────────────────────────────────────────────
    @spy_group.command(name="status", description="SPY paper account status - equity, position, recent orders, trade log")
    async def spy_status(interaction: discord.Interaction):
        await interaction.response.defer(thinking=True)
        import json as _json
        try:
            result = await asyncio.to_thread(
                lambda: __import__('subprocess').run(
                    [PYTHON, os.path.join(pp, "spyTradeState.py")],
                    capture_output=True, text=True, timeout=30
                )
            )
            if result.returncode != 0:
                await _send(interaction, f"spyTradeState error: `{result.stderr[:300]}`")
                return
            data = _json.loads(result.stdout)
        except Exception as e:
            await _send(interaction, f"status error: `{e}`")
            return

        err = data.get("error")
        if err:
            await _send(interaction, f"**Setup needed:** {err}")
            return

        acct  = data.get("account") or {}
        pos   = data.get("position") or {}
        log   = data.get("trade_log") or {}
        orders= data.get("orders", [])

        equity    = acct.get("equity", 0)
        daily_pnl = acct.get("daily_pnl", 0)
        daily_pct = acct.get("daily_pct", 0)
        pnl_sign  = "+" if daily_pnl >= 0 else ""
        color     = 0x00ff99 if daily_pnl >= 0 else 0xff4444

        emb = discord.Embed(title="SPY Paper Account Status", color=color)

        # Account
        emb.add_field(
            name="Account",
            value=(
                f"Equity: **${equity:,.2f}**  |  Cash: **${acct.get('cash',0):,.2f}**\n"
                f"Daily P&L: **{pnl_sign}${daily_pnl:,.2f}** ({pnl_sign}{daily_pct:.2f}%)"
            ),
            inline=False
        )

        # Position
        curr_shares = int(pos.get("shares", 0))
        if curr_shares > 0:
            unrl = pos.get("unrealized_pl", 0)
            unrl_pct = pos.get("unrealized_pct", 0)
            unrl_sign = "+" if unrl >= 0 else ""
            emb.add_field(
                name="Position",
                value=(
                    f"**{curr_shares} shares** @ avg ${pos.get('avg_entry',0):,.2f}\n"
                    f"Unrealized: {unrl_sign}${unrl:,.2f} ({unrl_sign}{unrl_pct:.2f}%)"
                ),
                inline=True
            )
        else:
            emb.add_field(name="Position", value="_Flat_", inline=True)

        # Trade log summary
        total_exec = log.get("total_executed", 0)
        buys       = log.get("total_buys", 0)
        sells      = log.get("total_sells", 0)
        emb.add_field(
            name="Trade Log",
            value=f"Total executed: **{total_exec}**  |  Buys: {buys}  |  Sells: {sells}",
            inline=True
        )

        # Recent trades
        recent = log.get("recent", [])[:5]
        if recent:
            lines = []
            for r in recent:
                exec_tag = "✅" if str(r.get("executed","")).lower() == "true" else "⬜"
                lines.append(
                    f"{exec_tag} {r.get('date','')} {r.get('action','')} {r.get('shares','')}sh "
                    f"{r.get('direction','')} {r.get('prob','')}"
                )
            emb.add_field(name="Recent Trades", value="\n".join(lines), inline=False)

        # Recent orders from broker
        if orders:
            order_lines = []
            for o in orders[:5]:
                order_lines.append(
                    f"{o.get('side','').upper()} {o.get('filled_qty','?')}sh "
                    f"@ ${o.get('filled_avg','?')} [{o.get('status','')}] {o.get('created_at','')}"
                )
            emb.add_field(name="Broker Orders (recent)", value="\n".join(order_lines), inline=False)

        errors = data.get("errors", [])
        if errors:
            emb.set_footer(text=" | ".join(errors[:2]))

        await _send(interaction, embeds=[emb])

    # ── /spy performance ──────────────────────────────────────────────────────
    @spy_group.command(name="performance", description="Live forward track record - equity vs B&H, hit rate vs backtest, drawdown, drift check")
    async def spy_performance(interaction: discord.Interaction):
        await interaction.response.defer(thinking=True)
        import json as _json

        # 1. Data layer - joins trade log with realized SPY returns
        try:
            proc = await asyncio.create_subprocess_exec(
                PYTHON, os.path.join(pp, "spyPerformance.py"),
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)
            except asyncio.TimeoutError:
                proc.kill(); await proc.communicate()
                await _send(interaction, "performance data step timed out, try again")
                return
            if proc.returncode != 0:
                await _send(interaction, f"spyPerformance error: `{stderr.decode()[:300]}`")
                return
            sm = _json.loads(stdout.decode())
        except Exception as e:
            await _send(interaction, f"performance error: `{e}`")
            return

        if not sm.get("log_exists") or sm.get("days_logged", 0) == 0:
            await _send(interaction, (
                "**No trade log yet.** The autopilot writes one row per trading day "
                "(EOD cron, 4:15 PM ET) once paper keys are set in `.env`. "
                "Run `/spy trade` once or wait for the next market close."
            ))
            return

        # 2. Plot layer
        img_path = os.path.join(op, "markets/spy_performance.png")
        try:
            rproc = await asyncio.create_subprocess_exec(
                "Rscript", os.path.join(rp, "spyPerformancePlot.R"),
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            try:
                await asyncio.wait_for(rproc.communicate(), timeout=120)
            except asyncio.TimeoutError:
                rproc.kill(); await rproc.communicate()
        except Exception:
            pass  # embed still useful without the chart

        n_res   = sm.get("days_resolved", 0)
        pending = sm.get("days_pending", 0)
        drift   = sm.get("drift_flag")
        color   = 0xff4444 if drift else 0x00ff99 if (sm.get("live_sharpe") or 0) > 0 else 0x4fc3f7

        emb = discord.Embed(title="SPY Model - Forward Track Record", color=color)

        # Record window
        window = f"{sm.get('first_date','?')} to {sm.get('last_date','?')}"
        emb.add_field(
            name="Record",
            value=(f"**{n_res}** resolved days ({pending} pending)\n{window}\n"
                   f"Executed trades: **{sm.get('executed_trades', 0)}**"),
            inline=True,
        )

        # Returns
        tot  = sm.get("total_return_pct")
        bht  = sm.get("bh_return_pct")
        mdd  = sm.get("max_drawdown_pct")
        ret_lines = []
        if tot is not None:
            ret_lines.append(f"Strategy: **{'+' if tot >= 0 else ''}{tot:.2f}%**")
        if bht is not None:
            ret_lines.append(f"SPY B&H: {'+' if bht >= 0 else ''}{bht:.2f}%")
        if mdd is not None:
            ret_lines.append(f"Max DD: {mdd:.2f}%")
        emb.add_field(name="Returns", value="\n".join(ret_lines) or "_pending_", inline=True)

        # Sharpe: live vs backtest
        ls, bs, ws = sm.get("live_sharpe"), sm.get("bh_sharpe"), sm.get("wfcv_sharpe")
        sh_lines = []
        if ls is not None: sh_lines.append(f"Live: **{ls:.2f}**")
        if bs is not None: sh_lines.append(f"B&H: {bs:.2f}")
        if ws is not None: sh_lines.append(f"WFCV backtest: {ws:.2f}")
        emb.add_field(name="Sharpe (ann.)", value="\n".join(sh_lines) or "_pending_", inline=True)

        # Hit rate + calibration
        hr, mc, gap = sm.get("hit_rate"), sm.get("mean_confidence"), sm.get("calibration_gap")
        rh, eh = sm.get("rolling_hit_20d"), sm.get("expected_hit")
        hit_lines = []
        if hr is not None:
            hit_lines.append(f"Overall: **{hr*100:.1f}%**")
        if rh is not None:
            hit_lines.append(f"Rolling 20d: {rh*100:.1f}%" + (f" (expected {eh*100:.0f}%)" if eh else ""))
        if mc is not None and gap is not None:
            sign = "+" if gap >= 0 else ""
            hit_lines.append(f"Calibration: predicted {mc*100:.1f}% vs actual, gap {sign}{gap*100:.1f}pp")
        emb.add_field(name="Hit Rate", value="\n".join(hit_lines) or "_pending_", inline=True)

        # Exposure
        dim, ak = sm.get("days_in_market"), sm.get("avg_kelly")
        exp_lines = []
        if dim is not None and n_res:
            exp_lines.append(f"In market: {dim}/{n_res} days ({dim/n_res*100:.0f}%)")
        if ak is not None:
            exp_lines.append(f"Avg Kelly size: {ak*100:.1f}%")
        emb.add_field(name="Exposure", value="\n".join(exp_lines) or "_pending_", inline=True)

        # Drift verdict
        if drift is True:
            emb.add_field(
                name="⚠️ DRIFT WARNING",
                value="Rolling 20d hit rate is below the backtest confidence band. "
                      "Model may be degrading - review before adding size.",
                inline=False,
            )
        elif drift is False:
            emb.add_field(name="Drift Check", value="✅ Live accuracy within backtest expectations", inline=False)

        note = sm.get("min_days_note")
        footer = []
        if note:
            footer.append(note)
        if not sm.get("broker_history"):
            footer.append("broker equity unavailable - using signal-based returns")
        elif sm.get("spy_strategy_pnl_usd") is not None:
            footer.append(f"SPY strategy P&L ${sm['spy_strategy_pnl_usd']:+,.0f} net of ${abs(sm.get('spy_fees_usd') or 0):.2f} fees (pnlLedger)")
        emb.set_footer(text=" | ".join(footer) if footer else "Signal-based returns: kelly x next-day SPY return")

        if os.path.exists(img_path):
            emb.set_image(url="attachment://spy_performance.png")
            await _send(interaction, embed=emb,
                        file=discord.File(img_path, filename="spy_performance.png"))
        else:
            await _send(interaction, embed=emb)

    tree.add_command(spy_group)


    # ── /mm group (market making / liquidity provision test bot) ───────────────
    mm_group = app_commands.Group(name="mm", description="Market-making/liquidity test bot (paper) - quote, status, flatten", guild_ids=[guild.id])

    MM_DISCLAIMER = ("Retail paper sim only - no rebates, no queue priority, no market impact modeled. "
                      "Treat P&L as an optimistic upper bound, not a live forecast.")

    @mm_group.command(name="quote", description="Run one MM quoting cycle - show/refresh two-sided quotes, optionally place real paper orders")
    @app_commands.describe(symbol="Ticker to quote (default SOXL)", qty="Shares per side (default 10)",
                            execute="Actually place/replace paper limit orders (default: dry run preview only)")
    async def mm_quote(interaction: discord.Interaction, symbol: str = "SOXL", qty: int = 10, execute: bool = False):
        await interaction.response.defer(thinking=True)
        import json as _json
        symbol = symbol.upper().strip()
        try:
            cmd = [PYTHON, os.path.join(pp, "marketMaker.py"), "--symbol", symbol, "--qty", str(qty)]
            if execute:
                cmd.append("--execute")
            result = await asyncio.to_thread(
                lambda: __import__('subprocess').run(cmd, capture_output=True, text=True, timeout=60)
            )
            if result.returncode != 0:
                await _send(interaction, f"marketMaker error: `{result.stderr[:300]}`")
                return
            data = _json.loads(result.stdout)
        except Exception as e:
            await _send(interaction, f"mm quote error: `{e}`")
            return

        errors = data.get("errors", [])
        if errors and "not set in .env" in " ".join(errors):
            await _send(interaction, (
                "**Paper trading keys not configured.**\n"
                "1. Go to <https://app.alpaca.markets/paper-trading>\n"
                "2. Create/open a paper account and copy the API keys\n"
                "3. Add to `~/discordBot/.env`:\n"
                "```\nAPCA_PAPER_API_KEY_ID=PKxxxxxx\nAPCA_PAPER_API_SECRET_KEY=xxxxxxxxx\n```"
            ))
            return

        q = data.get("quote") or {}
        acct = data.get("account") or {}
        pos = data.get("position") or {}
        oo = data.get("open_orders") or {}
        halted = data.get("halted", False)
        fills = data.get("new_fills", [])

        title_tag = " - HALTED ⛔" if halted else (" - EXECUTE ✅" if execute else " - DRY RUN 🔍")
        color = 0xff4444 if halted else (0x00ff99 if execute else 0x888888)
        emb = discord.Embed(title=f"MM Quote: {symbol}{title_tag}", color=color)

        if q:
            emb.add_field(
                name="Market",
                value=f"Bid **${q.get('bid')}** / Ask **${q.get('ask')}**  (spread {q.get('spread_bps')} bps)",
                inline=False,
            )

        curr_shares = pos.get("shares", 0)
        pos_val = f"**{curr_shares} shares** @ avg ${pos.get('avg_entry', 0):,.2f}" if curr_shares else "_Flat_"
        emb.add_field(
            name="Inventory",
            value=f"{pos_val}\nUnrealized: ${pos.get('unrealized_pl', 0):,.2f}",
            inline=True,
        )
        emb.add_field(
            name="Account",
            value=f"Equity: **${acct.get('equity', 0):,.2f}**\nDaily P&L: {data.get('daily_pnl_pct', 0):.2f}%",
            inline=True,
        )

        buy_o, sell_o = oo.get("buy"), oo.get("sell")
        quote_lines = []
        quote_lines.append(f"BUY  {buy_o['qty']}sh @ ${buy_o['price']}" if buy_o else "BUY  skipped (inventory cap)")
        quote_lines.append(f"SELL {sell_o['qty']}sh @ ${sell_o['price']}" if sell_o else "SELL skipped (inventory cap)")
        emb.add_field(name="Quotes", value="\n".join(quote_lines), inline=False)

        if fills:
            lines = [f"{f['side'].upper()} {f['qty']}sh @ ${f['filled_avg_price']}" for f in fills]
            emb.add_field(name="🎯 New Fills", value="\n".join(lines), inline=False)

        actions = data.get("actions", [])
        if actions:
            emb.add_field(name="Actions", value="\n".join(f"- {a}" for a in actions[:6]), inline=False)

        if errors:
            emb.add_field(name="Errors", value="\n".join(f"- {e}" for e in errors[:3]), inline=False)

        footer = MM_DISCLAIMER if execute else f"{MM_DISCLAIMER} | Dry run - use execute:True to place orders"
        emb.set_footer(text=footer)
        await _send(interaction, embeds=[emb])

    @mm_group.command(name="status", description="MM bot status - inventory, cycle log summary, recent fills")
    @app_commands.describe(symbol="Ticker to check (default SOXL)")
    async def mm_status(interaction: discord.Interaction, symbol: str = "SOXL"):
        await interaction.response.defer(thinking=True)
        import csv as _csv
        symbol = symbol.upper().strip()
        cycle_log = os.path.expanduser(f"~/discordBot/outputs/markets/mm_cycle_log_{symbol}.csv")
        fills_log = os.path.expanduser(f"~/discordBot/outputs/markets/mm_fills_log_{symbol}.csv")
        state_file = os.path.expanduser(f"~/discordBot/outputs/markets/mm_state_{symbol}.json")

        if not os.path.exists(cycle_log):
            await _send(interaction, (
                f"**No MM cycle log yet for {symbol}.** Run `/mm quote symbol:{symbol}` at least once "
                "(or wait for the cron cycle) to generate data."
            ))
            return

        try:
            with open(cycle_log) as f:
                rows = list(_csv.DictReader(f))
        except Exception as e:
            await _send(interaction, f"status error reading cycle log: `{e}`")
            return

        last = rows[-1] if rows else {}
        fills = []
        if os.path.exists(fills_log):
            with open(fills_log) as f:
                fills = list(_csv.DictReader(f))

        cum_fills = len(fills)
        buy_fills = sum(1 for r in fills if r.get("side") == "buy")
        sell_fills = sum(1 for r in fills if r.get("side") == "sell")

        # realized/unrealized P&L via marketMaker.py --pnl (isolates this
        # symbol's own P&L from the account-wide equity, which is shared
        # with the SPY bot and therefore not a valid proxy for MM P&L)
        pnl_data = None
        try:
            import json as _json
            cmd = [PYTHON, os.path.join(pp, "marketMaker.py"), "--symbol", symbol, "--pnl"]
            result = await asyncio.to_thread(
                lambda: __import__('subprocess').run(cmd, capture_output=True, text=True, timeout=30)
            )
            if result.returncode == 0:
                pnl_data = _json.loads(result.stdout)
        except Exception:
            pnl_data = None

        emb = discord.Embed(title=f"MM Bot Status: {symbol}", color=0x00ff99)
        emb.add_field(
            name="Last Cycle",
            value=(f"{last.get('timestamp','?')}\n"
                   f"Bid/Ask: ${last.get('bid','?')} / ${last.get('ask','?')} ({last.get('spread_bps','?')} bps)\n"
                   f"Position: {last.get('position_shares','0')} shares | Halted: {last.get('halted','?')}"),
            inline=False,
        )
        emb.add_field(
            name="Fills (all-time, this symbol)",
            value=f"Total: **{cum_fills}**  |  Buys: {buy_fills}  |  Sells: {sell_fills}",
            inline=True,
        )
        emb.add_field(
            name="Cycles Logged",
            value=f"**{len(rows)}**",
            inline=True,
        )
        if pnl_data and "realized_pl" in pnl_data:
            realized = pnl_data.get("realized_pl", 0)
            unreal = pnl_data.get("broker_unrealized_pl")
            total = pnl_data.get("total_pl")
            pnl_lines = [f"Realized: **${realized:,.2f}**"]
            if unreal is not None:
                pnl_lines.append(f"Unrealized: ${unreal:,.2f}")
            if total is not None:
                pnl_lines.append(f"Total: **${total:,.2f}**")
            emb.add_field(
                name="P&L (this symbol only, isolated from account equity)",
                value="\n".join(pnl_lines),
                inline=False,
            )
        if fills:
            recent_lines = []
            for r in fills[-5:]:
                recent_lines.append(f"{r.get('side','').upper()} {r.get('qty','?')}sh @ ${r.get('filled_avg_price','?')} ({r.get('filled_at','')})")
            emb.add_field(name="Recent Fills", value="\n".join(recent_lines), inline=False)
        footer = MM_DISCLAIMER + " | Account equity is shared with the SPY bot - use the P&L field above, not account equity, for this symbol's real return."
        emb.set_footer(text=footer)
        await _send(interaction, embeds=[emb])

    @mm_group.command(name="flatten", description="Cancel resting MM orders and market-close any open position (EOD safety)")
    @app_commands.describe(symbol="Ticker to flatten (default SOXL)",
                            execute="Actually cancel orders / place the flatten order (default: dry run preview)")
    async def mm_flatten(interaction: discord.Interaction, symbol: str = "SOXL", execute: bool = False):
        await interaction.response.defer(thinking=True)
        import json as _json
        symbol = symbol.upper().strip()
        try:
            cmd = [PYTHON, os.path.join(pp, "marketMaker.py"), "--symbol", symbol, "--flatten"]
            if execute:
                cmd.append("--execute")
            result = await asyncio.to_thread(
                lambda: __import__('subprocess').run(cmd, capture_output=True, text=True, timeout=60)
            )
            if result.returncode != 0:
                await _send(interaction, f"marketMaker error: `{result.stderr[:300]}`")
                return
            data = _json.loads(result.stdout)
        except Exception as e:
            await _send(interaction, f"mm flatten error: `{e}`")
            return

        actions = data.get("actions", [])
        errors = data.get("errors", [])
        title_tag = " - EXECUTED ✅" if data.get("flattened") else " - DRY RUN 🔍"
        emb = discord.Embed(title=f"MM Flatten: {symbol}{title_tag}", color=0xffaa00)
        emb.add_field(name="Actions", value="\n".join(f"- {a}" for a in actions) if actions else "_Nothing to do_", inline=False)
        if errors:
            emb.add_field(name="Errors", value="\n".join(f"- {e}" for e in errors[:3]), inline=False)
        emb.set_footer(text=MM_DISCLAIMER)
        await _send(interaction, embeds=[emb])

    tree.add_command(mm_group)


    # ── /markets gex ─────────────────────────────────────────────────────────
    @markets_group.command(name="gex", description="Dealer GEX + DIX chart - gamma exposure regime and dark pool buying pressure")
    @app_commands.describe(timeframe="Chart lookback window (default: 1Y)")
    @app_commands.choices(timeframe=[
        app_commands.Choice(name="3 Months",  value="3M"),
        app_commands.Choice(name="6 Months",  value="6M"),
        app_commands.Choice(name="1 Year",    value="1Y"),
        app_commands.Choice(name="3 Years",   value="3Y"),
        app_commands.Choice(name="Full History (2011)", value="ALL"),
    ])
    async def gex_chart(interaction: discord.Interaction, timeframe: str = "1Y"):
        await interaction.response.defer(thinking=True)
        days_map = {"3M": 90, "6M": 180, "1Y": 365, "3Y": 1095, "ALL": 9999}
        days = days_map.get(timeframe, 365)
        out_img = os.path.join(op, "markets", f"gexChart_{timeframe}.png")
        try:
            # Refresh data first (incremental, fast if already fresh)
            fetch_result = await asyncio.to_thread(
                _run, PYTHON, os.path.join(pp, "fetchGexDaily.py")
            )
            if fetch_result.returncode != 0:
                await _send(interaction, f"GEX fetch error: `{fetch_result.stderr[:300]}`")
                return
            r_result = await asyncio.to_thread(
                _run, "Rscript", os.path.join(rp, "gexChart.R"), out_img, str(days)
            )
            if r_result.returncode != 0:
                await _send(interaction, f"GEX plot error:\n```{r_result.stderr[-800:]}```")
                return
            if not os.path.exists(out_img):
                await _send(interaction, "GEX chart not found after render")
                return
            await _send(interaction, file=discord.File(out_img))
        except Exception as e:
            await _send(interaction, f"gex error: `{e}`")


    # ── /btcsignal ────────────────────────────────────────────────────────────
    @tree.command(name="btcsignal", description="BTC ML model signal - next-day direction + 5-day outlook + on-chain context", guild=guild)
    async def btc_signal(interaction: discord.Interaction):
        await interaction.response.defer(thinking=True)
        try:
            result = await asyncio.to_thread(
                _run, PYTHON, os.path.join(pp, "predictBtc.py")
            )
            if result.returncode != 0:
                await _send(interaction, f"predict error:\n```{result.stderr[-800:]}```")
                return
            import json as _json
            data = _json.loads(result.stdout)
            if "error" in data:
                await _send(interaction, f"model error: {data['error']}")
                return

            nd  = data.get("next_day", {})
            fd  = data.get("next_5d", {})
            oc  = data.get("onchain_context", {})
            mac = data.get("macro_context", {})

            dir_emoji = {"UP": "🟢", "DOWN": "🔴"}.get(nd.get("direction", ""), "⚪")
            fdir_emoji = {"UP": "🟢", "DOWN": "🔴"}.get(fd.get("direction", ""), "⚪")

            emb = discord.Embed(
                title=f"BTC ML Signal - {data.get('date', '')}",
                color=0xf7931a,
            )

            nd_prob = nd.get("probability", 0.5)
            nd_conf = nd.get("confidence", "")
            fd_ret  = fd.get("expected_ret_pct", 0)
            emb.add_field(
                name="Next Day",
                value=(f"{dir_emoji} **{nd.get('direction', 'N/A')}** "
                       f"({nd_prob*100:.1f}% up) - {nd_conf}"),
                inline=True
            )
            emb.add_field(
                name="Next 5 Days",
                value=(f"{fdir_emoji} **{fd.get('direction', 'N/A')}** "
                       f"({fd_ret:+.2f}%)"),
                inline=True
            )

            # On-chain context
            mvrv      = oc.get("mvrv")
            nupl      = oc.get("nupl")
            mvrv_zone = oc.get("mvrv_zone", "")
            cycle_pct = oc.get("halving_cycle_pct")
            cycle_ph  = oc.get("cycle_phase", "")
            dom       = oc.get("btc_dominance")
            hr_grow   = oc.get("hashrate_growth_21d")

            onchain_lines = []
            if mvrv is not None:
                onchain_lines.append(f"MVRV: **{mvrv:.2f}** ({mvrv_zone})")
            if nupl is not None:
                onchain_lines.append(f"NUPL: **{nupl:.3f}**")
            if cycle_pct is not None:
                onchain_lines.append(f"Halving cycle: **{cycle_pct*100:.1f}%** ({cycle_ph})")
            if dom is not None:
                onchain_lines.append(f"BTC dominance: **{dom:.1f}%**")
            if hr_grow is not None:
                sign = "+" if hr_grow >= 0 else ""
                onchain_lines.append(f"Hashrate growth 21d: **{sign}{hr_grow:.3f}** (log)")

            if onchain_lines:
                emb.add_field(name="On-Chain", value="\n".join(onchain_lines), inline=False)

            # Macro context
            macro_lines = []
            fed = mac.get("fedfunds")
            yc  = mac.get("yield_curve")
            dxy = mac.get("dxy_level")
            rv  = mac.get("realized_vol_21d")
            if fed is not None:
                macro_lines.append(f"Fed funds: **{fed:.2f}%**")
            if yc is not None:
                inv = " (inverted)" if yc < 0 else ""
                macro_lines.append(f"Yield curve: **{yc:.3f}**{inv}")
            if dxy is not None:
                macro_lines.append(f"DXY: **{dxy:.1f}**")
            if rv is not None:
                macro_lines.append(f"Realized vol 21d: **{rv*100:.1f}%** ann")

            if macro_lines:
                emb.add_field(name="Macro", value="\n".join(macro_lines), inline=False)

            # Top signals
            signals = data.get("top_signals", [])
            if signals:
                emb.add_field(name="Key Signals", value="\n".join(f"- {s}" for s in signals), inline=False)

            emb.set_footer(text="BTC ML model - Run 1 baseline | on-chain: CoinMetrics + blockchain.info")
            await _send(interaction, embed=emb)
        except Exception as e:
            await _send(interaction, f"btcsignal error: `{e}`")


    # ── /btcdiagnostics ───────────────────────────────────────────────────────
    @tree.command(name="btcdiagnostics", description="BTC ML model diagnostics - residuals, MVRV accuracy, rolling accuracy, run history", guild=guild)
    @app_commands.describe(regenerate="Re-run the eval pipeline before plotting (slow ~15s, default: no)")
    async def btc_diagnostics(interaction: discord.Interaction, regenerate: str = "no"):
        await interaction.response.defer(thinking=True)
        out_img = os.path.join(op, "markets/btc_diagnostics.png")
        try:
            if regenerate.lower() in ("yes", "y", "true", "1"):
                eval_result = await asyncio.to_thread(
                    _run, PYTHON, os.path.join(pp, "evalBtcModel.py")
                )
                if eval_result.returncode != 0:
                    await _send(interaction, f"eval error:\n```{eval_result.stderr[-800:]}```")
                    return
            r_result = await asyncio.to_thread(
                _run, "Rscript", os.path.join(rp, "btcModelDiagnostics.R"), out_img
            )
            if r_result.returncode != 0:
                await _send(interaction, f"plot error:\n```{r_result.stderr[-800:]}```")
                return
            if not os.path.exists(out_img):
                await _send(interaction, "diagnostics plot not found after render")
                return
            await _send(interaction, file=discord.File(out_img))
        except Exception as e:
            await _send(interaction, f"btcdiagnostics error: `{e}`")


    # ── /game ─────────────────────────────────────────────────────────────────
    # Keeps a voice channel's "status" (the little text banner under the
    # channel name) in sync with a live ESPN scorebug while people are
    # watching a game in VC - replaces James manually retyping it by hand.
    # Keyed by voice channel id: {'task': asyncio.Task, 'sport', 'team',
    # 'last_bug': str|None}. One watch per channel at a time.
    game_group = app_commands.Group(name="scorebug", description="live scorebug on a voice channel's status", guild_ids=[guild.id])

    _GAME_POLL_SECONDS = 25
    _LIVE_SENTINEL = "__live__"

    _LEAGUE_DISPLAY_NAME = {"nfl": "NFL", "mlb": "MLB", "nhl": "NHL", "nba": "NBA"}

    async def _game_sport_autocomplete(interaction: discord.Interaction, current: str):
        """Only offer leagues that actually have a game today (reads the
        local gamesToday.csv snapshots - see gameWatch.leagues_with_games_today)."""
        import gameWatch
        leagues = await asyncio.to_thread(gameWatch.leagues_with_games_today)
        current = current.lower().strip()
        return [
            app_commands.Choice(name=_LEAGUE_DISPLAY_NAME.get(s, s.upper()), value=s)
            for s in leagues
            if current in s or current in _LEAGUE_DISPLAY_NAME.get(s, s.upper()).lower()
        ][:25]

    async def _game_matchup_autocomplete(interaction: discord.Interaction, current: str):
        """Offer today's games for whichever league the user already picked
        in the 'sport' option of this same (not-yet-submitted) command, plus
        a 'Live games only' pseudo-choice (see _LIVE_SENTINEL) that rotates
        the status through whatever's currently in-progress instead of
        pinning to one team."""
        import gameWatch
        sport = (interaction.namespace.sport or "").lower().strip()
        if not sport:
            return []
        games = await asyncio.to_thread(gameWatch.list_games_today, sport)
        current = current.lower().strip()
        choices = []
        live_label = "🔴 Live games only (rotates)"
        if not current or current in live_label.lower() or "live" in current:
            choices.append(app_commands.Choice(name=live_label, value=_LIVE_SENTINEL))
        for g in games:
            label = f"{g['matchup']} ({g['time']})" if g.get("time") else g["matchup"]
            if current and current not in label.lower():
                continue
            # Discord choice names are capped at 100 chars
            choices.append(app_commands.Choice(name=label[:100], value=g["matchup"]))
        return choices[:25]

    def _no_live_bug(sport: str) -> str:
        import gameWatch
        emoji = gameWatch.LEAGUE_EMOJI.get(sport, "")
        name = gameWatch.LEAGUE_NAME.get(sport, sport.upper())
        prefix = f"{emoji} |" if emoji else f"{name} |"
        return f"{prefix} no live {name} games right now"

    async def _game_watch_loop(channel: discord.VoiceChannel, sport: str, team: str):
        import gameWatch
        state = _game_watch_state[channel.id]
        try:
            while True:
                try:
                    event = await asyncio.to_thread(gameWatch.find_game, sport, team)
                except Exception as e:
                    print(f"[gameWatch] fetch error for {sport}/{team}: {e}")
                    await asyncio.sleep(_GAME_POLL_SECONDS)
                    continue

                if event is None:
                    print(f"[gameWatch] no game found for {sport}/{team}, stopping watch")
                    return

                parsed = gameWatch.parse_event(event, sport)
                bug = gameWatch.format_scorebug(parsed)

                if bug != state.get("last_bug"):
                    try:
                        await channel.edit(status=bug, reason="gameWatch scorebug update")
                        state["last_bug"] = bug
                        print(f"[gameWatch] {channel.name}: {bug}")
                    except discord.Forbidden:
                        print(f"[gameWatch] missing 'Set Voice Channel Status' permission in #{channel.name} - stopping watch")
                        return
                    except Exception as e:
                        print(f"[gameWatch] status edit failed: {e}")

                if parsed["state"] == "post":
                    print(f"[gameWatch] {sport}/{team} final - stopping watch")
                    return

                await asyncio.sleep(_GAME_POLL_SECONDS)
        finally:
            _game_watch_state.pop(channel.id, None)
            gameWatch.clear_watch(channel.id)

    async def _game_watch_loop_live(channel: discord.VoiceChannel, sport: str):
        """Like _game_watch_loop, but instead of one pinned team this
        rotates the channel status through every currently in-progress game
        in `sport`, re-deriving the live set on the same poll cadence
        (finished games drop out, newly-kicked-off games get picked up).
        Never auto-stops on its own - a league's live set naturally goes
        empty between windows, which isn't "done for the day" - only
        /scorebug unwatch ends it."""
        import gameWatch
        state = _game_watch_state[channel.id]
        idx = 0
        try:
            while True:
                try:
                    live = await asyncio.to_thread(gameWatch.list_live_events, sport)
                except Exception as e:
                    print(f"[gameWatch] live fetch error for {sport}: {e}")
                    await asyncio.sleep(_GAME_POLL_SECONDS)
                    continue

                if live:
                    idx = idx % len(live)
                    bug = gameWatch.format_scorebug(live[idx])
                    idx += 1
                else:
                    bug = _no_live_bug(sport)
                    idx = 0

                if bug != state.get("last_bug"):
                    try:
                        await channel.edit(status=bug, reason="gameWatch live-rotation update")
                        state["last_bug"] = bug
                        print(f"[gameWatch] {channel.name} (live {sport}): {bug}")
                    except discord.Forbidden:
                        print(f"[gameWatch] missing 'Set Voice Channel Status' permission in #{channel.name} - stopping watch")
                        return
                    except Exception as e:
                        print(f"[gameWatch] status edit failed: {e}")

                await asyncio.sleep(_GAME_POLL_SECONDS)
        finally:
            _game_watch_state.pop(channel.id, None)
            gameWatch.clear_watch(channel.id)

    def _start_game_watch(channel: discord.VoiceChannel, sport: str, mode: str = "single",
                           team: str | None = None, last_bug: str | None = None):
        """Register and launch a watch loop for `channel`, persisting it to
        disk so it can be resumed across a bot restart (see
        gameWatch.persist_watch / restore_game_watches below). Shared by
        /scorebug watch and the on_ready() restore path. mode='single' pins
        one team (`team` required); mode='live' rotates through whatever's
        currently in-progress in `sport` (`team` unused)."""
        import gameWatch
        if mode == "live":
            task = asyncio.create_task(_game_watch_loop_live(channel, sport))
        else:
            task = asyncio.create_task(_game_watch_loop(channel, sport, team))
        _game_watch_state[channel.id] = {"task": task, "mode": mode, "sport": sport, "team": team, "last_bug": last_bug}
        gameWatch.persist_watch(channel.id, sport, mode=mode, team=team)

    async def restore_game_watches(client: discord.Client):
        """Called once from main.py's on_ready() - relaunches any watch
        that was still active when the bot last went down (restart for an
        update, crash, etc.) so a mid-game restart doesn't silently kill
        the scorebug. Channels that no longer exist, or whose game already
        finished/vanished from today's slate, are dropped quietly."""
        import gameWatch
        pending = gameWatch.restorable_watches()
        if not pending:
            return
        restored = 0
        for channel_id, info in pending.items():
            channel = client.get_channel(channel_id)
            if not isinstance(channel, discord.VoiceChannel):
                gameWatch.clear_watch(channel_id)
                continue
            sport, mode, team = info["sport"], info.get("mode", "single"), info["team"]

            if mode == "live":
                try:
                    live = await asyncio.to_thread(gameWatch.list_live_events, sport)
                except Exception as e:
                    print(f"[gameWatch] restore live-fetch error for {sport}: {e}")
                    live = []
                bug = gameWatch.format_scorebug(live[0]) if live else _no_live_bug(sport)
                try:
                    await channel.edit(status=bug, reason="gameWatch scorebug restored after restart")
                except Exception as e:
                    print(f"[gameWatch] restore: couldn't set status on #{channel.name}: {e}")
                    gameWatch.clear_watch(channel_id)
                    continue
                _start_game_watch(channel, sport, mode="live", last_bug=bug)
                restored += 1
                print(f"[gameWatch] restored live-rotation watch on #{channel.name}: {sport}")
                continue

            try:
                event = await asyncio.to_thread(gameWatch.find_game, sport, team)
            except Exception as e:
                print(f"[gameWatch] restore fetch error for {sport}/{team}: {e}")
                gameWatch.clear_watch(channel_id)
                continue
            if event is None:
                print(f"[gameWatch] restore: no game found for {sport}/{team} - dropping")
                gameWatch.clear_watch(channel_id)
                continue
            parsed = gameWatch.parse_event(event, sport)
            if parsed["state"] == "post":
                print(f"[gameWatch] restore: {sport}/{team} already final - dropping")
                gameWatch.clear_watch(channel_id)
                continue
            bug = gameWatch.format_scorebug(parsed)
            try:
                await channel.edit(status=bug, reason="gameWatch scorebug restored after restart")
            except Exception as e:
                print(f"[gameWatch] restore: couldn't set status on #{channel.name}: {e}")
                gameWatch.clear_watch(channel_id)
                continue
            _start_game_watch(channel, sport, mode="single", team=team, last_bug=bug)
            restored += 1
            print(f"[gameWatch] restored watch on #{channel.name}: {sport}/{team}")
        if restored:
            print(f"[gameWatch] restored {restored} watch(es) after restart")

    @game_group.command(name="watch", description="track a live game's score on this voice channel's status")
    @app_commands.describe(sport="which league (only leagues with a game today are shown)",
                            game="which game today in that league")
    @app_commands.autocomplete(sport=_game_sport_autocomplete, game=_game_matchup_autocomplete)
    async def game_watch(interaction: discord.Interaction, sport: str, game: str):
        if not interaction.user.voice or not interaction.user.voice.channel:
            await _quick(interaction, "you gotta be in a voice channel first", ephemeral=True)
            return
        channel = interaction.user.voice.channel
        if channel.id in _game_watch_state:
            await _quick(interaction, f"already watching a game on **{channel.name}** - `/scorebug unwatch` first", ephemeral=True)
            return

        await _defer(interaction)
        import gameWatch
        sport = sport.lower().strip()

        if game == _LIVE_SENTINEL:
            try:
                live = await asyncio.to_thread(gameWatch.list_live_events, sport)
            except Exception as e:
                await _send(interaction, f"❌ couldn't reach ESPN: `{e}`", ephemeral=True)
                return
            bug = gameWatch.format_scorebug(live[0]) if live else _no_live_bug(sport)
            try:
                await channel.edit(status=bug, reason="gameWatch live-rotation start")
            except discord.Forbidden:
                await _send(
                    interaction,
                    "❌ I don't have the **Set Voice Channel Status** permission for this channel "
                    "(separate from Manage Channels - check the channel's permission overrides)",
                    ephemeral=True,
                )
                return
            except Exception as e:
                await _send(interaction, f"❌ couldn't set channel status: `{e}`", ephemeral=True)
                return

            _start_game_watch(channel, sport, mode="live", last_bug=bug)
            note = f"{len(live)} live right now" if live else "none live yet - will pick games up as they start"
            await _send(interaction, f"📺 rotating **live {sport.upper()} games** on **{channel.name}** ({note})\n{bug}")
            return

        team = gameWatch.team_query_from_matchup(game)
        try:
            event = await asyncio.to_thread(gameWatch.find_game, sport, team)
        except Exception as e:
            await _send(interaction, f"❌ couldn't reach ESPN: `{e}`", ephemeral=True)
            return
        if event is None:
            await _send(interaction, f"couldn't find **{game}** today - try picking from the dropdown again", ephemeral=True)
            return

        parsed = gameWatch.parse_event(event, sport)
        bug = gameWatch.format_scorebug(parsed)
        try:
            await channel.edit(status=bug, reason="gameWatch scorebug start")
        except discord.Forbidden:
            await _send(
                interaction,
                "❌ I don't have the **Set Voice Channel Status** permission for this channel "
                "(separate from Manage Channels - check the channel's permission overrides)",
                ephemeral=True,
            )
            return
        except Exception as e:
            await _send(interaction, f"❌ couldn't set channel status: `{e}`", ephemeral=True)
            return

        _start_game_watch(channel, sport, mode="single", team=team, last_bug=bug)
        await _send(interaction, f"📺 watching **{game}** ({sport.upper()}) on **{channel.name}**\n{bug}")

    @game_group.command(name="unwatch", description="stop tracking and clear the scorebug on your voice channel")
    async def game_unwatch(interaction: discord.Interaction):
        if not interaction.user.voice or not interaction.user.voice.channel:
            await _quick(interaction, "you gotta be in a voice channel first", ephemeral=True)
            return
        channel = interaction.user.voice.channel
        state = _game_watch_state.get(channel.id)
        if not state:
            await _quick(interaction, f"not currently watching a game on **{channel.name}**", ephemeral=True)
            return
        state["task"].cancel()
        _game_watch_state.pop(channel.id, None)
        import gameWatch
        gameWatch.clear_watch(channel.id)
        await _defer(interaction)
        try:
            await channel.edit(status=None, reason="gameWatch stopped")
        except Exception as e:
            print(f"[gameWatch] clear status failed: {e}")
        await _send(interaction, f"stopped watching - cleared status on **{channel.name}**")

    tree.add_command(game_group)
    tree._scorebug_restore_func = restore_game_watches

    # ── /dj ───────────────────────────────────────────────────────────────────
    dj_group = app_commands.Group(name="dj", description="let DJ several bots spin a few tunes", guild_ids=[guild.id])

    @dj_group.command(name="join", description="Bot joins your voice channel")
    async def dj_join(interaction: discord.Interaction):
        if not interaction.user.voice or not interaction.user.voice.channel:
            await _quick(interaction, "you gotta be in a voice channel first", ephemeral=True)
            return
        await _defer(interaction)
        channel = interaction.user.voice.channel
        state = _dj_state.setdefault(interaction.guild_id, {"vc": None, "queue": [], "now_playing": None})
        vc = state.get("vc")
        try:
            if vc and vc.is_connected():
                if vc.channel.id == channel.id:
                    await _send(interaction, f"already in **{channel.name}**", ephemeral=True)
                    return
                await vc.move_to(channel)
            else:
                state["vc"] = await channel.connect(timeout=30.0, reconnect=False, self_deaf=False, self_mute=False)
        except Exception as e:
            print(f"[DJ] connect error: {type(e).__name__}: {e}")
            await _send(interaction, f"failed to join: {e}", ephemeral=True)
            return
        print(f"[DJ] joined {channel.name}")
        await _send(interaction, f"joined **{channel.name}** - use `/dj genre`, `/dj playlist`, or `/dj mix`")

    @dj_group.command(name="leave", description="Bot leaves the voice channel and clears queue")
    async def dj_leave(interaction: discord.Interaction):
        state = _dj_state.get(interaction.guild_id)
        vc = state.get("vc") if state else None
        if not vc or not vc.is_connected():
            await _quick(interaction, "not in a voice channel", ephemeral=True)
            return
        await vc.disconnect()
        _dj_state.pop(interaction.guild_id, None)
        await _quick(interaction, "later")

    # ── /dj genre ─────────────────────────────────────────────────────────────
    @dj_group.command(name="genre", description="Queue all tracks for a genre, shuffled")
    @app_commands.describe(name="Genre name - start typing to search")
    async def dj_genre(interaction: discord.Interaction, name: str):
        state = _dj_state.get(interaction.guild_id)
        vc = state.get("vc") if state else None
        if not vc or not vc.is_connected():
            await _quick(interaction, "use `/dj join` first", ephemeral=True)
            return
        await _defer(interaction)
        genres = await asyncio.to_thread(_dj_genres)
        # case-insensitive match
        match = next((g for g in genres if g.lower() == name.lower()), None)
        if not match:
            await _send(interaction, f"genre **{name}** not found - available: {', '.join(sorted(genres))}", ephemeral=True)
            return
        tracks = genres[match].copy()
        random.shuffle(tracks)
        state["queue"].extend(tracks)
        was_idle = not vc.is_playing() and state["now_playing"] is None
        if was_idle:
            await _send(interaction, f"playing **{match}** - {len(tracks)} tracks queued")
            await _dj_advance(interaction.guild_id)
        else:
            await _send(interaction, f"added {len(tracks)} **{match}** tracks to queue")

    @dj_genre.autocomplete("name")
    async def dj_genre_autocomplete(interaction: discord.Interaction, current: str) -> list[app_commands.Choice[str]]:
        genres = await asyncio.to_thread(_dj_genres)
        matches = [g for g in sorted(genres) if current.lower() in g.lower()][:25]
        return [app_commands.Choice(name=g, value=g) for g in matches]

    # ── /dj artist ────────────────────────────────────────────────────────────
    @dj_group.command(name="artist", description="Queue all tracks by an artist, shuffled")
    @app_commands.describe(name="Artist name - start typing to search")
    async def dj_artist(interaction: discord.Interaction, name: str):
        state = _dj_state.get(interaction.guild_id)
        vc = state.get("vc") if state else None
        if not vc or not vc.is_connected():
            await _quick(interaction, "use `/dj join` first", ephemeral=True)
            return
        await _defer(interaction)
        artists = await asyncio.to_thread(_dj_artists)
        # exact match first, then case-insensitive
        match = next((a for a in artists if a == name), None) or \
                next((a for a in artists if a.lower() == name.lower()), None)
        if not match:
            await _send(interaction, f"artist **{name}** not found - start typing to see suggestions", ephemeral=True)
            return
        tracks = artists[match].copy()
        random.shuffle(tracks)
        state["queue"].extend(tracks)
        was_idle = not vc.is_playing() and state["now_playing"] is None
        if was_idle:
            await _send(interaction, f"playing **{match}** - {len(tracks)} track{'s' if len(tracks) != 1 else ''} queued")
            await _dj_advance(interaction.guild_id)
        else:
            await _send(interaction, f"added {len(tracks)} track{'s' if len(tracks) != 1 else ''} by **{match}** to queue")

    @dj_artist.autocomplete("name")
    async def dj_artist_autocomplete(interaction: discord.Interaction, current: str) -> list[app_commands.Choice[str]]:
        artists = await asyncio.to_thread(_dj_artists)
        matches = [a for a in sorted(artists) if current.lower() in a.lower()][:25]
        return [app_commands.Choice(name=f"{a} ({len(artists[a])} track{'s' if len(artists[a]) != 1 else ''})"[:100], value=a) for a in matches]

    # ── /dj playlist ──────────────────────────────────────────────────────────
    @dj_group.command(name="playlist", description="Queue a rekordbox playlist in order")
    @app_commands.describe(name="Playlist name - start typing to search")
    async def dj_playlist(interaction: discord.Interaction, name: str):
        state = _dj_state.get(interaction.guild_id)
        vc = state.get("vc") if state else None
        if not vc or not vc.is_connected():
            await _quick(interaction, "use `/dj join` first", ephemeral=True)
            return
        if not _DJ_XML.exists():
            await _quick(interaction, "no rekordbox.xml found - export your collection from rekordbox (File → Export Collection in xml format) and place it at `outputs/dj/rekordbox.xml`", ephemeral=True)
            return
        await _defer(interaction)
        playlists = await asyncio.to_thread(_dj_playlists)
        match = next((p for p in playlists if p.lower() == name.lower()), None)
        if not match:
            names = ', '.join(sorted(playlists)) if playlists else "none found"
            await _send(interaction, f"playlist **{name}** not found - available: {names}", ephemeral=True)
            return
        tracks = playlists[match]
        state["queue"].extend(tracks)
        was_idle = not vc.is_playing() and state["now_playing"] is None
        if was_idle:
            await _send(interaction, f"playing playlist **{match}** - {len(tracks)} tracks")
            await _dj_advance(interaction.guild_id)
        else:
            await _send(interaction, f"added {len(tracks)} tracks from **{match}** to queue")

    @dj_playlist.autocomplete("name")
    async def dj_playlist_autocomplete(interaction: discord.Interaction, current: str) -> list[app_commands.Choice[str]]:
        if not _DJ_XML.exists():
            return []
        playlists = await asyncio.to_thread(_dj_playlists)
        matches = [p for p in sorted(playlists) if current.lower() in p.lower()][:25]
        return [app_commands.Choice(name=p, value=p) for p in matches]

    # ── /dj mix ───────────────────────────────────────────────────────────────
    @dj_group.command(name="mix", description="Play a prerecorded DJ set")
    @app_commands.describe(name="Mix name - start typing to search")
    async def dj_mix(interaction: discord.Interaction, name: str):
        state = _dj_state.get(interaction.guild_id)
        vc = state.get("vc") if state else None
        if not vc or not vc.is_connected():
            await _quick(interaction, "use `/dj join` first", ephemeral=True)
            return
        mixes = _dj_mixes()
        match = next((m for m in mixes if m.stem.lower() == name.lower() or m.name.lower() == name.lower()), None)
        if not match:
            stems = ', '.join(m.stem for m in mixes) if mixes else "none found"
            await _quick(interaction, f"mix **{name}** not found - available: {stems}", ephemeral=True)
            return
        state["queue"].insert(0, match)
        state["queue"] = [match] + [t for t in state["queue"] if t != match][1:]
        was_idle = not vc.is_playing() and state["now_playing"] is None
        if was_idle:
            await _quick(interaction, f"playing mix **{match.stem}**")
            await _dj_advance(interaction.guild_id)
        else:
            # stop current and play mix immediately
            state["queue"] = [match]
            state["now_playing"] = None
            vc.stop()
            await _quick(interaction, f"switching to mix **{match.stem}**")

    @dj_mix.autocomplete("name")
    async def dj_mix_autocomplete(interaction: discord.Interaction, current: str) -> list[app_commands.Choice[str]]:
        mixes = _dj_mixes()
        matches = [m for m in mixes if current.lower() in m.stem.lower()][:25]
        return [app_commands.Choice(name=m.stem[:100], value=m.stem) for m in matches]

    @dj_group.command(name="skip", description="Skip the current track")
    async def dj_skip(interaction: discord.Interaction):
        state = _dj_state.get(interaction.guild_id)
        vc = state.get("vc") if state else None
        if not vc or not vc.is_connected() or not vc.is_playing():
            await _quick(interaction, "nothing is playing", ephemeral=True)
            return
        current = state.get("now_playing")
        vc.stop()  # triggers the after callback which advances the queue
        label = current.stem if current else "track"
        await _quick(interaction, f"skipped **{label}**")

    @dj_group.command(name="pause", description="Pause playback - queue stays intact")
    async def dj_pause(interaction: discord.Interaction):
        state = _dj_state.get(interaction.guild_id)
        vc = state.get("vc") if state else None
        if not vc or not vc.is_connected():
            await _quick(interaction, "not in a voice channel", ephemeral=True)
            return
        if vc.is_paused():
            await _quick(interaction, "already paused - use `/dj play` to resume", ephemeral=True)
            return
        if not vc.is_playing():
            await _quick(interaction, "nothing is playing", ephemeral=True)
            return
        vc.pause()
        now = state.get("now_playing")
        label = now.stem if now else "track"
        await _quick(interaction, f"paused **{label}**")

    @dj_group.command(name="play", description="Resume after a pause")
    async def dj_play(interaction: discord.Interaction):
        state = _dj_state.get(interaction.guild_id)
        vc = state.get("vc") if state else None
        if not vc or not vc.is_connected():
            await _quick(interaction, "not in a voice channel", ephemeral=True)
            return
        if vc.is_paused():
            vc.resume()
            now = state.get("now_playing")
            label = now.stem if now else "track"
            await _quick(interaction, f"resumed **{label}**")
        elif not vc.is_playing() and state and state.get("queue"):
            # nothing playing but queue has tracks - kick it off
            await _quick(interaction, "starting queue")
            await _dj_advance(interaction.guild_id)
        else:
            await _quick(interaction, "nothing is paused", ephemeral=True)

    @dj_group.command(name="stop", description="Stop playing and clear the queue (stays in channel)")
    async def dj_stop(interaction: discord.Interaction):
        state = _dj_state.get(interaction.guild_id)
        vc = state.get("vc") if state else None
        if not vc or not vc.is_connected():
            await _quick(interaction, "not in a voice channel", ephemeral=True)
            return
        state["queue"].clear()
        state["now_playing"] = None
        if vc.is_playing():
            vc.stop()
        await _quick(interaction, "stopped and queue cleared")

    @dj_group.command(name="nowplaying", description="Show the current track")
    async def dj_nowplaying(interaction: discord.Interaction):
        state = _dj_state.get(interaction.guild_id)
        now = state.get("now_playing") if state else None
        if not now:
            await _quick(interaction, "nothing is playing right now")
        else:
            await _quick(interaction, f"now playing: **{now.stem}**")

    @dj_group.command(name="queue", description="Show the current queue")
    async def dj_queue(interaction: discord.Interaction):
        state = _dj_state.get(interaction.guild_id)
        if not state:
            await _quick(interaction, "nothing queued", ephemeral=True)
            return
        now = state.get("now_playing")
        queue: list[Path] = state.get("queue", [])
        lines = []
        if now:
            lines.append(f"**now playing:** {now.stem}")
        if queue:
            lines.append(f"**up next ({len(queue)} tracks):**")
            lines += [f"{i+1}. {t.stem}" for i, t in enumerate(queue[:20])]
            if len(queue) > 20:
                lines.append(f"*...and {len(queue) - 20} more*")
        if not lines:
            await _quick(interaction, "queue is empty", ephemeral=True)
        else:
            await _quick(interaction, "\n".join(lines))

    @dj_group.command(name="backspin", description="Restart the current track from the beginning")
    async def dj_backspin(interaction: discord.Interaction):
        state = _dj_state.get(interaction.guild_id)
        vc = state.get("vc") if state else None
        if not vc or not vc.is_connected():
            await _quick(interaction, "not in a voice channel", ephemeral=True)
            return
        current = state.get("now_playing")
        if not current:
            await _quick(interaction, "nothing is playing", ephemeral=True)
            return
        # re-insert current track at front of queue so _after callback replays it
        state["queue"].insert(0, current)
        state["now_playing"] = None
        vc.stop()
        await _quick(interaction, f"rewinding **{current.stem}**")

    @dj_group.command(name="yoink", description="Grab the currently playing track as a file")
    async def dj_yoink(interaction: discord.Interaction):
        state = _dj_state.get(interaction.guild_id)
        current: Path | None = state.get("now_playing") if state else None
        if not current:
            await _quick(interaction, "nothing is playing", ephemeral=True)
            return
        await _defer(interaction)
        size_mb = current.stat().st_size / (1024 * 1024)
        if size_mb > 25:
            await _send(interaction, f"**{current.stem}** is {size_mb:.1f}MB - too big for Discord (25MB limit)", ephemeral=True)
            return
        await _send(interaction, f"here ya go - **{current.stem}**", file=discord.File(str(current)))

    # ── /dj mic ───────────────────────────────────────────────────────────────
    @dj_group.command(name="mic", description="Say something over the music via robot text-to-speech")
    @app_commands.describe(message="What to say")
    async def dj_mic(interaction: discord.Interaction, message: str):
        import tempfile

        state = _dj_state.get(interaction.guild_id)
        vc = state.get("vc") if state else None
        if not vc or not vc.is_connected():
            await _quick(interaction, "use `/dj join` first", ephemeral=True)
            return

        await _defer(interaction)

        tts_path = Path(tempfile.mktemp(suffix=".wav"))
        try:
            await asyncio.to_thread(
                subprocess.run,
                ["espeak-ng", "-w", str(tts_path), message],
                check=True, timeout=10
            )
        except FileNotFoundError:
            await _send(interaction, "espeak-ng not installed - run `sudo apt install espeak-ng` on the Pi", ephemeral=True)
            return
        except Exception as e:
            await _send(interaction, f"TTS failed: {e}", ephemeral=True)
            return

        # Re-insert current track at front so music resumes after TTS
        current = state.get("now_playing")
        if current:
            state["queue"].insert(0, current)
            state["now_playing"] = None

        # Stop music - _after fires but _dj_advance will see vc.is_playing()=True
        # (from the TTS we're about to start) and bail out
        if vc.is_playing() or vc.is_paused():
            vc.stop()

        loop = asyncio.get_running_loop()
        source = discord.FFmpegPCMAudio(str(tts_path))

        def after_tts(err):
            tts_path.unlink(missing_ok=True)
            asyncio.run_coroutine_threadsafe(_dj_advance(interaction.guild_id), loop)

        vc.play(source, after=after_tts)
        await _send(interaction, f"🎤 *\"{message}\"*")

    tree.add_command(dj_group)

    # ── /spotify  connect | submit | disconnect | genres | artists ──────────
    # Resurrected from cissel/tuneR (R + spotifyr + ggwordcloud) as a Python
    # equivalent: pulls Spotify "top artists" (and their genre tags) per
    # timeframe and renders a wordcloud, diamond-masked, ggplot2 hue-palette
    # colored, navy-chromed. Each discord user authorizes their OWN Spotify
    # account (spotifyAuth.py) so genres/artists reflect whoever runs the
    # command, not just James - see python/spotifyAuth.py for the OAuth flow
    # and the Development Mode tester-allowlist caveat.
    import secrets as _secrets
    spotify_group = app_commands.Group(name="spotify", description="Spotify taste wordclouds", guild_ids=[guild.id])

    _SPOTIFY_TIMEFRAMES = [
        app_commands.Choice(name="last 4 weeks", value="short"),
        app_commands.Choice(name="last 6 months", value="medium"),
        app_commands.Choice(name="all-time", value="long"),
    ]

    # user_id (str) -> {"state": str, "expires": float}; pending /spotify connect flows
    _spotify_pending: dict[str, dict] = {}

    async def _spotify_wordcloud(interaction: discord.Interaction, mode: str, timeframe: app_commands.Choice[str] = None):
        await _defer(interaction)
        tf = timeframe.value if timeframe else "long"
        uid = str(interaction.user.id)
        result = await asyncio.to_thread(
            lambda: subprocess.run(
                [PYTHON, os.path.join(pp, "spotifyWordcloud.py"), mode, tf, uid],
                capture_output=True, text=True, timeout=60
            )
        )
        if "NOT_CONNECTED" in (result.stderr or ""):
            await _send(interaction,
                "🎧 you haven't connected Spotify yet - run `/spotify connect` first "
                "(takes about 30 seconds), then try this again.",
                ephemeral=True)
            return
        img = os.path.join(op, "spotify", f"{mode}_{tf}_{uid}.png")
        if result.returncode != 0 or not os.path.exists(img):
            err = (result.stderr or "no output")[-400:]
            await _send(interaction, f"❌ wordcloud failed\n```{err}```", ephemeral=True)
            return
        await _send(interaction, file=discord.File(img, filename=f"{mode}_{tf}.png"))

    @spotify_group.command(name="genres", description="word cloud of your top genres")
    @app_commands.choices(timeframe=_SPOTIFY_TIMEFRAMES)
    async def spotify_genres(interaction: discord.Interaction, timeframe: app_commands.Choice[str] = None):
        await _spotify_wordcloud(interaction, "genres", timeframe)

    @spotify_group.command(name="artists", description="word cloud of your top artists")
    @app_commands.choices(timeframe=_SPOTIFY_TIMEFRAMES)
    async def spotify_artists(interaction: discord.Interaction, timeframe: app_commands.Choice[str] = None):
        await _spotify_wordcloud(interaction, "artists", timeframe)

    @spotify_group.command(name="connect", description="link your own Spotify account for /spotify genres & artists")
    async def spotify_connect(interaction: discord.Interaction):
        uid = str(interaction.user.id)
        state = _secrets.token_urlsafe(16)
        _spotify_pending[uid] = {"state": state, "expires": time.time() + 600}

        url = spotifyAuth.build_authorize_url(state)
        await _quick(interaction,
            "🎧 **connect your Spotify**\n"
            f"1. Open this link and log in with the Spotify account you want word clouds for:\n{url}\n"
            "2. Click **Agree**.\n"
            "3. Your browser will then try to load a `127.0.0.1` page and fail - that's expected, "
            "nothing is running there. Copy the **full address bar URL** (or just the `code=...` part) "
            "from that failed page.\n"
            "4. Run `/spotify submit` and paste it in.\n"
            "_link expires in 10 minutes_",
            ephemeral=True)

    @spotify_group.command(name="submit", description="paste the code/URL from /spotify connect to finish linking")
    @app_commands.describe(code="the code=... value, or the whole failed redirect URL")
    async def spotify_submit(interaction: discord.Interaction, code: str):
        await _defer(interaction, ephemeral=True)
        uid = str(interaction.user.id)
        pending = _spotify_pending.get(uid)
        if not pending or pending["expires"] < time.time():
            await _send(interaction, "❌ no pending `/spotify connect` request (or it expired) - run `/spotify connect` again.", ephemeral=True)
            return

        def _do_exchange():
            auth_code = spotifyAuth.extract_code(code)
            pasted_state = spotifyAuth.extract_state(code)
            if pasted_state and pasted_state != pending["state"]:
                raise ValueError("state mismatch - that link doesn't match your last /spotify connect. Run /spotify connect again.")
            return spotifyAuth.exchange_code(uid, auth_code)

        try:
            profile = await asyncio.to_thread(_do_exchange)
        except ValueError as e:
            await _send(interaction, f"❌ {e}", ephemeral=True)
            return
        except Exception as e:
            await _send(interaction, f"❌ couldn't complete that - the code may be expired/already used. Run `/spotify connect` again.\n```{e}```", ephemeral=True)
            return

        _spotify_pending.pop(uid, None)
        name = profile.get("display_name") or profile.get("id") or "your account"
        await _send(interaction, f"✅ connected as **{name}** - try `/spotify genres` or `/spotify artists`.", ephemeral=True)

    @spotify_group.command(name="disconnect", description="unlink your Spotify account")
    async def spotify_disconnect(interaction: discord.Interaction):
        uid = str(interaction.user.id)

        def _do_delete():
            return spotifyAuth.delete_user_token(uid)

        removed = await asyncio.to_thread(_do_delete)
        await _quick(interaction, "🔌 disconnected." if removed else "you weren't connected.", ephemeral=True)

    tree.add_command(spotify_group)

    # ── /jaxships ─────────────────────────────────────────────────────────────
    @tree.command(name="jaxships", description="ships in and around Jacksonville / JAXPORT right now", guild=guild)
    async def jaxships(interaction: discord.Interaction):
        await _defer(interaction)
        ais_key = os.environ.get("AISSTREAM_API_KEY", "")
        if not ais_key:
            await _send(interaction, "⚠️ AISSTREAM_API_KEY env var not set - grab a free key at https://aisstream.io (sign in via GitHub, then API Keys page)", ephemeral=True)
            return
        env = {**os.environ, "AISSTREAM_API_KEY": ais_key}
        await asyncio.to_thread(
            lambda: subprocess.run(
                [PYTHON, os.path.join(pp, "jaxShips.py")],
                check=False, timeout=60, env=env
            )
        )
        img = os.path.join(op, "maritime/jaxShips.png")
        if not os.path.exists(img):
            await _send(interaction, "couldn't generate the ship plot :(", ephemeral=True)
            return
        await _send(interaction, "⚓ here's what's on the water around jax right now:",
                    file=discord.File(img))

    # ── /jaxplanes ────────────────────────────────────────────────────────────
    @tree.command(name="jaxplanes", description="planes over Jacksonville right now", guild=guild)
    @app_commands.describe(radius="display radius in nautical miles (default 50, max 250)")
    async def jaxplanes(interaction: discord.Interaction, radius: int = 50):
        radius = max(10, min(radius, 250))  # clamp to sane range
        await _defer(interaction)
        await asyncio.to_thread(_run, PYTHON, os.path.join(pp, "overJax.py"), "--radius", str(radius))
        img = os.path.join(op, "aerospace/jaxPlanes.png")
        if not os.path.exists(img):
            await _send(interaction, "couldn't generate the plot :(", ephemeral=True)
            return
        await _send(interaction, f"✈ here's what's flying over jax right now (within {radius}nm):",
                    file=discord.File(img))

    # ── /track ────────────────────────────────────────────────────────────────
    @tree.command(name="track", description="live flight track by tail/callsign; auto-watches it if not airborne yet", guild=guild)
    @app_commands.describe(tail="Tail/registration (e.g. N508KD) or callsign/flight number (e.g. EJA781, DAL123)")
    async def track(interaction: discord.Interaction, tail: str):
        import json as _json
        from datetime import timezone as _tz
        await _defer(interaction)
        tail_clean = "".join(ch for ch in tail.strip().upper() if ch.isalnum())
        if not tail_clean:
            await _send(interaction, "that doesn't look like a valid tail number", ephemeral=True)
            return
        proc = await asyncio.to_thread(
            _run, PYTHON, os.path.join(pp, "trackPlane.py"), "--tail", tail_clean
        )
        if "NOT_FOUND" in (proc.stdout or ""):
            # Not airborne/broadcasting right now - register a PENDING watch
            # instead of just erroring out, so e.g. a tail number grabbed
            # before the plane even powers on still gets tracked. Background
            # loop polls by registration and pings the moment it shows up.
            emb = discord.Embed(
                title=f"👀 Watching for {tail_clean}",
                description=(
                    f"**{tail_clean}** isn't broadcasting ADS-B right now (plane's likely off / on the ground "
                    f"with the transponder in standby). I'll check every ~3 min and ping here as soon as it "
                    f"powers on, then again on takeoff and landing."
                ),
                color=0x00bfff,
            )
            emb.set_footer(text="React 🔔 to get pinged for this watch")
            msg = await interaction.followup.send(embed=emb)

            watch_path = os.path.expanduser("~/discordBot/outputs/aerospace/flight_watches.json")
            os.makedirs(os.path.dirname(watch_path), exist_ok=True)
            try:
                if os.path.exists(watch_path):
                    with open(watch_path) as f:
                        watch_state = _json.load(f)
                else:
                    watch_state = {"watches": {}}
                watch_state.setdefault("watches", {})[str(msg.id)] = {
                    "tail_query": tail_clean,
                    "callsign": tail_clean,
                    "registration": tail_clean,
                    "hex": None,
                    "channel_id": interaction.channel_id,
                    "guild_id": interaction.guild_id,
                    "last_on_ground": None,
                    "reactors": [interaction.user.id],
                    "active": True,
                    "pending": True,
                    "miss_count": 0,
                    "created_utc": datetime.now(_tz.utc).isoformat(),
                }
                with open(watch_path, "w") as f:
                    _json.dump(watch_state, f, indent=2)
                await msg.add_reaction("🔔")
            except Exception as e:
                print(f"[track] failed to register pending flight watch: {e}")
            return
        img = os.path.join(op, f"aerospace/track_{tail_clean}.png")
        stats_path = os.path.join(op, f"aerospace/track_{tail_clean}.json")
        if not os.path.exists(img):
            await _send(interaction, "couldn't generate the track plot :(", ephemeral=True)
            return

        stats = {}
        if os.path.exists(stats_path):
            try:
                with open(stats_path) as f:
                    stats = _json.load(f)
            except Exception:
                stats = {}


        callsign     = stats.get("callsign") or tail_clean
        registration = stats.get("registration") or tail_clean
        on_ground    = stats.get("on_ground", False)
        alt_ft       = stats.get("altitude_ft")
        gs           = stats.get("ground_speed_kt")
        vs_str       = stats.get("vertical_rate_str", "unknown")
        heading      = stats.get("heading_deg")
        actype       = stats.get("aircraft_type", "unknown type")
        operator     = stats.get("operator", "")
        squawk       = stats.get("squawk")

        alt_str = "on ground" if on_ground else (f"{alt_ft:,} ft" if alt_ft is not None else "unknown")
        gs_str  = f"{gs:.0f} kt" if isinstance(gs, (int, float)) else "unknown"
        hdg_str = f"{heading:.0f}°" if isinstance(heading, (int, float)) else "unknown"

        emb = discord.Embed(
            title=f"✈ {callsign}" + (f"  ({registration})" if registration != callsign else ""),
            description=actype,
            color=0x00bfff,
        )
        emb.add_field(name="Altitude", value=alt_str, inline=True)
        emb.add_field(name="Ground Speed", value=gs_str, inline=True)
        emb.add_field(name="Vertical Rate", value=vs_str, inline=True)
        emb.add_field(name="Heading", value=hdg_str, inline=True)
        if squawk:
            emb.add_field(name="Squawk", value=str(squawk), inline=True)
        if operator:
            emb.add_field(name="Operator", value=operator, inline=False)
        emb.set_footer(text="React 🔔 to get takeoff/landing alerts for this flight")
        emb.set_image(url=f"attachment://track_{tail_clean}.png")

        msg = await interaction.followup.send(embed=emb, file=discord.File(img, filename=f"track_{tail_clean}.png"))

        # register / update the flight watch entry so a background loop can
        # detect takeoff/landing state changes, and reactors get pinged.
        hex_id = stats.get("hex")
        if hex_id:
            watch_path = os.path.expanduser("~/discordBot/outputs/aerospace/flight_watches.json")
            os.makedirs(os.path.dirname(watch_path), exist_ok=True)
            try:
                if os.path.exists(watch_path):
                    with open(watch_path) as f:
                        watch_state = _json.load(f)
                else:
                    watch_state = {"watches": {}}
                watch_state.setdefault("watches", {})[str(msg.id)] = {
                    "tail_query": tail_clean,
                    "callsign": callsign,
                    "registration": registration,
                    "hex": hex_id,
                    "channel_id": interaction.channel_id,
                    "guild_id": interaction.guild_id,
                    "last_on_ground": on_ground,
                    "reactors": [],
                    "active": True,
                    "created_utc": datetime.now(_tz.utc).isoformat(),
                }
                with open(watch_path, "w") as f:
                    _json.dump(watch_state, f, indent=2)
                await msg.add_reaction("🔔")
            except Exception as e:
                print(f"[track] failed to register flight watch: {e}")

    # ── /jax group ────────────────────────────────────────────────────────────
    jax_group = app_commands.Group(name="jax", description="Jacksonville local data", guild_ids=[guild.id])

    @jax_group.command(name="realestate", description="recent Duval County single family home sales scatter plot")
    @app_commands.describe(view="which chart to show")
    @app_commands.choices(view=[
        app_commands.Choice(name="Price vs Square Feet", value="sqft"),
        app_commands.Choice(name="Price Over Time",      value="time"),
    ])
    async def jax_realestate(interaction: discord.Interaction, view: str = "sqft"):
        await _defer(interaction)

        # Step 1: fetch/refresh the sales data (~90s on cold run, fast if cached today)
        csv_path = os.path.expanduser("~/discordBot/outputs/jax/realestate_sales.csv")
        needs_refresh = True
        if os.path.exists(csv_path):
            age_hours = (datetime.now().timestamp() - os.path.getmtime(csv_path)) / 3600
            needs_refresh = age_hours > 12  # refresh if older than 12 hours

        if needs_refresh:
            await interaction.followup.send("fetching latest sales data from Duval County PAO... (this takes ~90s on first run)", ephemeral=True)
            try:
                proc = await asyncio.create_subprocess_exec(
                    PYTHON, os.path.join(pp, "jaxRealestate.py"),
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                try:
                    stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=180)
                except asyncio.TimeoutError:
                    proc.kill()
                    await proc.communicate()
                    await _send(interaction, "⏱️ data fetch timed out, try again", ephemeral=True)
                    return
            except Exception as e:
                await _send(interaction, f"❌ data fetch failed: {e}", ephemeral=True)
                return

            if proc.returncode != 0 or b"error" in stdout.lower():
                err = stderr.decode()[-300:] if stderr else stdout.decode()[-300:]
                await _send(interaction, f"❌ sales data error\n```{err}```", ephemeral=True)
                return

        if not os.path.exists(csv_path):
            await _send(interaction, "❌ no sales data found", ephemeral=True)
            return

        # Step 2: render the R plot
        r_script = "jaxRealestateSqft.R" if view == "sqft" else "jaxRealestateTime.R"
        img_path  = os.path.expanduser(
            "~/discordBot/outputs/jax/realestate_sqft.png" if view == "sqft"
            else "~/discordBot/outputs/jax/realestate_time.png"
        )

        try:
            proc2 = await asyncio.create_subprocess_exec(
                "Rscript", os.path.join(rp, r_script),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                stdout2, stderr2 = await asyncio.wait_for(proc2.communicate(), timeout=60)
            except asyncio.TimeoutError:
                proc2.kill()
                await proc2.communicate()
                await _send(interaction, "⏱️ R plot timed out", ephemeral=True)
                return
        except Exception as e:
            await _send(interaction, f"❌ plot failed: {e}", ephemeral=True)
            return

        if not os.path.exists(img_path):
            err = stderr2.decode()[-300:] if stderr2 else "no output"
            await _send(interaction, f"❌ plot not generated\n```{err}```", ephemeral=True)
            return

        label = "Price vs Square Feet" if view == "sqft" else "Price Over Time"
        await _send(interaction, f"🏠 JAX real estate - {label}:", file=discord.File(img_path))

    tree.add_command(jax_group)

    # ── /worldcup ─────────────────────────────────────────────────────────────
    worldcup_group = app_commands.Group(name="worldcup", description="2026 FIFA World Cup", guild_ids=[guild.id])

    async def _wc_schedule_embed(date_str: str, label: str) -> discord.Embed:
        """Fetch ESPN scoreboard + DraftKings odds for a given YYYYMMDD date and return an embed."""
        import aiohttp, datetime as _dt, pytz

        url = "https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.world/scoreboard"
        params = {"dates": date_str} if date_str else {}
        eastern = pytz.timezone("America/New_York")

        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                if resp.status != 200:
                    raise RuntimeError(f"ESPN returned {resp.status}")
                data = await resp.json()

            events = data.get("events", [])
            if not events:
                embed = discord.Embed(
                    title=f"🏆 World Cup - {label}",
                    description="No matches scheduled.",
                    color=0x1a6b3a,
                )
                embed.set_thumbnail(url="https://a.espncdn.com/i/leaguelogos/soccer/500-dark/4.png")
                return embed

            # Fetch odds concurrently for all events
            async def _fetch_odds(session, event_id: str) -> dict:
                odds_url = (
                    f"https://sports.core.api.espn.com/v2/sports/soccer/leagues/fifa.world"
                    f"/events/{event_id}/competitions/{event_id}/odds/100"
                )
                try:
                    async with session.get(odds_url, timeout=aiohttp.ClientTimeout(total=10)) as r:
                        if r.status == 200:
                            return await r.json()
                except Exception:
                    pass
                return {}

            odds_results = await asyncio.gather(
                *[_fetch_odds(session, e["id"]) for e in events],
                return_exceptions=True
            )

        # Build embed
        embed = discord.Embed(
            title=f"🏆 2026 FIFA World Cup - {label}",
            color=0x1a6b3a,
        )
        embed.set_thumbnail(url="https://a.espncdn.com/i/leaguelogos/soccer/500-dark/4.png")
        embed.set_footer(text="Lines: DraftKings via ESPN | Times in ET")

        def _fmt_ml(val) -> str:
            """Format American moneyline: +350, -110, EVEN."""
            try:
                v = int(float(val))
                return f"+{v}" if v > 0 else str(v)
            except Exception:
                return str(val)

        for event, odds_data in zip(events, odds_results):
            comp = event["competitions"][0]
            competitors = comp["competitors"]
            home = next((c for c in competitors if c["homeAway"] == "home"), competitors[0])
            away = next((c for c in competitors if c["homeAway"] == "away"), competitors[1])

            home_name = home["team"]["displayName"]
            away_name = away["team"]["displayName"]
            home_score = home.get("score", "")
            away_score = away.get("score", "")

            status_state = comp["status"]["type"]["state"]
            status_detail = comp["status"]["type"].get("detail", "")
            display_clock = comp["status"].get("displayClock", "")

            # Format kickoff time
            raw_time = event.get("date", "")
            if raw_time:
                try:
                    utc_dt = _dt.datetime.strptime(raw_time, "%Y-%m-%dT%H:%MZ").replace(tzinfo=pytz.utc)
                    et_dt = utc_dt.astimezone(eastern)
                    time_str = et_dt.strftime("%-I:%M %p ET")
                except Exception:
                    time_str = raw_time
            else:
                time_str = "TBD"

            group_note = comp.get("altGameNote", "")
            venue_obj = comp.get("venue", {})
            venue = venue_obj.get("fullName", "")
            city = venue_obj.get("address", {}).get("city", "")
            venue_str = f"{venue}, {city}" if city else venue

            # Status line
            if status_state == "post":
                status_icon = "✅"
                score_str = f"**{away_score} - {home_score}**  (FT)"
            elif status_state == "in":
                status_icon = "🔴"
                clock = display_clock or status_detail
                score_str = f"**{away_score} - {home_score}**  ({clock})"
            else:
                status_icon = "🕐"
                score_str = time_str

            field_name = f"{status_icon} {away_name} vs {home_name}"
            if group_note:
                field_name += f"  |  {group_note}"

            lines = [score_str]
            if venue_str:
                lines.append(venue_str)

            # Odds block (only for pre/live matches where odds are meaningful)
            if isinstance(odds_data, dict) and odds_data and status_state in ("pre", "in"):
                try:
                    home_odds_obj = odds_data.get("homeTeamOdds", {})
                    away_odds_obj = odds_data.get("awayTeamOdds", {})
                    draw_obj = odds_data.get("drawOdds", {})

                    home_ml = home_odds_obj.get("moneyLine")
                    away_ml = away_odds_obj.get("moneyLine")
                    draw_ml = draw_obj.get("moneyLine")

                    spread = odds_data.get("spread")
                    spread_details = odds_data.get("details", "")
                    over_under = odds_data.get("overUnder")
                    over_odds = odds_data.get("overOdds")
                    under_odds = odds_data.get("underOdds")

                    odds_parts = []
                    if away_ml is not None and home_ml is not None:
                        away_ml_str = _fmt_ml(away_ml)
                        draw_str = _fmt_ml(draw_ml) if draw_ml is not None else "N/A"
                        home_ml_str = _fmt_ml(home_ml)
                        odds_parts.append(
                            f"ML: `{away_name.split()[-1]} {away_ml_str}`  Draw `{draw_str}`  `{home_name.split()[-1]} {home_ml_str}`"
                        )
                    if spread is not None and spread_details:
                        odds_parts.append(f"Spread: `{spread_details}`")
                    if over_under is not None:
                        o_str = _fmt_ml(over_odds) if over_odds is not None else ""
                        u_str = _fmt_ml(under_odds) if under_odds is not None else ""
                        ou_line = f"O/U: `{over_under}`"
                        if o_str and u_str:
                            ou_line += f"  (O {o_str} / U {u_str})"
                        odds_parts.append(ou_line)

                    if odds_parts:
                        lines.append("\n".join(odds_parts))
                except Exception:
                    pass

            embed.add_field(name=field_name, value="\n".join(lines), inline=False)

        return embed

    @worldcup_group.command(name="today", description="World Cup matches today")
    async def wc_today(interaction: discord.Interaction):
        await _defer(interaction)
        import datetime as _dt, pytz
        today_str = _dt.datetime.now(_dt.timezone.utc).astimezone(pytz.timezone("America/New_York")).strftime("%Y%m%d")
        label = "Today"
        try:
            embed = await _wc_schedule_embed(today_str, label)
            await _send(interaction, embed=embed)
        except Exception as e:
            await _send(interaction, f"❌ failed to fetch schedule: {e}", ephemeral=True)

    @worldcup_group.command(name="tomorrow", description="World Cup matches tomorrow")
    async def wc_tomorrow(interaction: discord.Interaction):
        await _defer(interaction)
        import datetime as _dt, pytz
        eastern = pytz.timezone("America/New_York")
        now_et = _dt.datetime.now(_dt.timezone.utc).astimezone(eastern)
        tomorrow_str = (now_et + _dt.timedelta(days=1)).strftime("%Y%m%d")
        label = "Tomorrow"
        try:
            embed = await _wc_schedule_embed(tomorrow_str, label)
            await _send(interaction, embed=embed)
        except Exception as e:
            await _send(interaction, f"❌ failed to fetch schedule: {e}", ephemeral=True)

    @worldcup_group.command(name="standings", description="World Cup group standings")
    @app_commands.describe(group="Filter to a specific group (A-L), or leave blank for all")
    async def wc_standings(interaction: discord.Interaction, group: str = None):
        await _defer(interaction)
        import aiohttp

        url = "https://site.api.espn.com/apis/v2/sports/soccer/fifa.world/standings"
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                    if resp.status != 200:
                        raise RuntimeError(f"ESPN returned {resp.status}")
                    data = await resp.json()
        except Exception as e:
            await _send(interaction, f"❌ failed to fetch standings: {e}", ephemeral=True)
            return

        groups_data = data.get("children", [])
        if not groups_data:
            await _send(interaction, "❌ no standings data available", ephemeral=True)
            return

        # Filter if group specified
        if group:
            group_upper = group.strip().upper()
            groups_data = [g for g in groups_data if g.get("name", "").upper().endswith(group_upper)]
            if not groups_data:
                await _send(interaction, f"❌ group '{group}' not found - use A through L", ephemeral=True)
                return

        STAT_KEYS = {
            "gamesPlayed": "P",
            "wins": "W",
            "ties": "D",
            "losses": "L",
            "pointsFor": "GF",
            "pointsAgainst": "GA",
            "points": "Pts",
        }

        embed = discord.Embed(
            title="🏆 2026 FIFA World Cup - Group Standings",
            color=0x1a6b3a,
        )
        embed.set_thumbnail(url="https://a.espncdn.com/i/leaguelogos/soccer/500-dark/4.png")
        embed.set_footer(text="Source: ESPN  |  P W D L GF GA Pts")

        for group_obj in groups_data:
            group_name = group_obj.get("name", "Unknown Group")
            entries = group_obj.get("standings", {}).get("entries", [])

            lines = []
            for i, entry in enumerate(entries, 1):
                team_name = entry.get("team", {}).get("displayName", "Unknown")
                stats_list = entry.get("stats", [])
                stat_map = {s["name"]: s.get("displayValue", s.get("value", 0)) for s in stats_list}

                p   = stat_map.get("gamesPlayed", "0")
                w   = stat_map.get("wins", "0")
                d   = stat_map.get("ties", "0")
                l   = stat_map.get("losses", "0")
                gf  = stat_map.get("pointsFor", "0")
                ga  = stat_map.get("pointsAgainst", "0")
                pts = stat_map.get("points", "0")

                medal = ["🥇", "🥈", "🥉", "4."][i - 1] if i <= 4 else f"{i}."
                lines.append(f"{medal} **{team_name}** - {p} {w}/{d}/{l}  GF:{gf} GA:{ga}  **{pts}pts**")

            embed.add_field(name=group_name, value="\n".join(lines) if lines else "No data", inline=True)

        await _send(interaction, embed=embed)

    tree.add_command(worldcup_group)

    # ── /nascar ───────────────────────────────────────────────────────────────
    _FOX_KEY = "jE7yBJVRNAwdDesMgTzTXUUSx1It41Fq"
    nascar_group = app_commands.Group(name="nascar", description="NASCAR Cup Series events & standings", guild_ids=[guild.id])

    @nascar_group.command(name="nextevent", description="Next upcoming NASCAR Cup Series race")
    async def nascar_nextevent(interaction: discord.Interaction):
        await _defer(interaction)
        import aiohttp, datetime as _dt2, pytz as _pytz3

        eastern3 = _pytz3.timezone("America/New_York")
        today    = _dt2.date.today()
        months_to_check = []
        for offset in range(3):
            d = (today.replace(day=1) + _dt2.timedelta(days=32 * offset))
            months_to_check.append(d.strftime("%Y%m"))

        ev = None
        try:
            async with aiohttp.ClientSession(headers={"User-Agent": "Mozilla/5.0"}) as session:
                for ym in months_to_check:
                    url = (f"https://api.foxsports.com/bifrost/v1/nascar/league"
                           f"/scores-segment/{ym}?groupId=2&apikey={_FOX_KEY}")
                    async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as r:
                        if r.status != 200:
                            continue
                        data = await r.json()
                    for sec in data.get("sectionList", []):
                        for event in sec.get("events", []):
                            if event.get("eventStatus") in (1, 2):
                                ev_date_str = event.get("eventTime", "")[:10]
                                try:
                                    ev_date = _dt2.date.fromisoformat(ev_date_str)
                                    if ev_date >= today:
                                        ev = event
                                        break
                                except Exception:
                                    ev = event
                                    break
                        if ev:
                            break
        except Exception as ex:
            await _send(interaction, f"Could not fetch NASCAR schedule: {ex}")
            return

        if not ev:
            await _send(interaction, "No upcoming NASCAR Cup Series races found.")
            return

        ev_time_str = ev.get("eventTime", "")
        ev_title    = ev.get("title", "NASCAR Race")
        ev_track    = ev.get("subtitle", "")
        ev_location = ev.get("subtitle2", "")
        ev_tv       = ev.get("tvStation", "")
        ev_status   = ev.get("eventStatus", 2)

        try:
            dt_utc   = _dt2.datetime.fromisoformat(ev_time_str.replace("Z", "+00:00"))
            dt_et    = dt_utc.astimezone(eastern3)
            time_fmt = dt_et.strftime("%A, %B %-d, %Y - %-I:%M %p ET")
            days_away = (dt_et.date() - today).days
        except Exception:
            time_fmt  = ev_time_str[:10]
            days_away = None

        embed = discord.Embed(title=f"🏁 {ev_title}", color=0xe8b42e)
        embed.add_field(name="📅 Date", value=time_fmt, inline=False)
        if ev_track:
            loc = f"{ev_track}{', ' + ev_location if ev_location else ''}"
            embed.add_field(name="🏟️ Track", value=loc, inline=True)
        if ev_tv:
            embed.add_field(name="📺 Broadcast", value=ev_tv, inline=True)
        if days_away is not None:
            label = "🔴 LIVE NOW" if ev_status == 1 else f"In {days_away} day{'s' if days_away != 1 else ''}"
            embed.add_field(name="", value=label, inline=True)
        embed.set_thumbnail(url="attachment://nascar.png")
        embed.set_footer(text="Source: Fox Sports")
        nascar_logo = os.path.expanduser("~/discordBot/stickers/nascar.png")
        await interaction.followup.send(embed=embed, file=discord.File(nascar_logo, filename="nascar.png"))

    @nascar_group.command(name="standings", description="NASCAR Cup Series driver standings")
    async def nascar_standings(interaction: discord.Interaction):
        await _defer(interaction)
        import aiohttp

        try:
            async with aiohttp.ClientSession(headers={"User-Agent": "Mozilla/5.0"}) as session:
                url = f"https://api.foxsports.com/bifrost/v1/nascar/league/standings?apikey={_FOX_KEY}"
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=12)) as r:
                    if r.status != 200:
                        raise RuntimeError(f"Fox Sports returned {r.status}")
                    data = await r.json()
        except Exception as ex:
            await _send(interaction, f"Could not fetch NASCAR standings: {ex}")
            return

        try:
            table    = data["standingsSections"][0]["standings"][0]
            col_hdrs = table.get("headers", [{}])[0].get("columns", [])
            col_names = [c.get("text", f"c{i}") for i, c in enumerate(col_hdrs)]
            rows     = table.get("rows", [])
        except (KeyError, IndexError) as ex:
            await _send(interaction, f"Could not parse standings: {ex}")
            return

        if not rows:
            await _send(interaction, "No standings data available.")
            return

        embed = discord.Embed(title="🏁 NASCAR Cup Series - Driver Standings", color=0xe8b42e)

        lines = []
        for row in rows[:15]:
            cols = {col_names[i]: c.get("text", "") for i, c in enumerate(row.get("columns", [])) if i < len(col_names)}
            rank   = cols.get("DRIVER", "?")
            driver = cols.get("c1", cols.get("", "?"))
            pts    = cols.get("POINTS", "?")
            wins   = cols.get("WINS", "")
            t5     = cols.get("TOP 5", "")
            medal  = {1: "🥇", 2: "🥈", 3: "🥉"}.get(int(rank) if str(rank).isdigit() else 0, "")
            win_str = f" | W:{wins}" if wins and wins != "0" else ""
            t5_str  = f" T5:{t5}" if t5 else ""
            lines.append(f"{medal}**{rank}.** {driver} - **{pts} pts**{win_str}{t5_str}")

        embed.add_field(name="Top 15 Drivers", value="\n".join(lines), inline=False)
        embed.set_thumbnail(url="attachment://nascar.png")
        embed.set_footer(text="Source: Fox Sports")
        nascar_logo = os.path.expanduser("~/discordBot/stickers/nascar.png")
        await interaction.followup.send(embed=embed, file=discord.File(nascar_logo, filename="nascar.png"))

    tree.add_command(nascar_group)

    # ── /ufc ──────────────────────────────────────────────────────────────────
    ufc_group = app_commands.Group(name="ufc", description="UFC events & rankings", guild_ids=[guild.id])

    @ufc_group.command(name="nextevent", description="Next upcoming UFC event and main card")
    async def ufc_nextevent(interaction: discord.Interaction):
        await _defer(interaction)
        import aiohttp, datetime as _dt, pytz

        eastern = pytz.timezone("America/New_York")
        today = _dt.date.today()
        future = today + _dt.timedelta(days=120)
        url = (
            f"https://site.api.espn.com/apis/site/v2/sports/mma/ufc/scoreboard"
            f"?dates={today.strftime('%Y%m%d')}-{future.strftime('%Y%m%d')}"
        )
        headers = {"User-Agent": "Mozilla/5.0"}

        try:
            async with aiohttp.ClientSession(headers=headers) as session:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=12)) as resp:
                    if resp.status != 200:
                        raise RuntimeError(f"ESPN returned {resp.status}")
                    data = await resp.json()
        except Exception as ex:
            await _send(interaction, f"Could not fetch UFC schedule: {ex}")
            return

        events = data.get("events", [])
        # Find first upcoming (not finished) event
        next_event = None
        for ev in events:
            stype = ev.get("status", {}).get("type", {}).get("name", "")
            if stype not in ("STATUS_FINAL", "STATUS_POSTPONED"):
                next_event = ev
                break

        if not next_event:
            await _send(interaction, "No upcoming UFC events found.")
            return

        # Parse event details
        event_name = next_event.get("name", "UFC Event")
        raw_date = next_event.get("date", "")
        try:
            dt_utc = _dt.datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
            dt_et = dt_utc.astimezone(eastern)
            date_str = dt_et.strftime("%A, %B %-d, %Y - %-I:%M %p ET")
        except Exception:
            date_str = raw_date[:10]

        comps = next_event.get("competitions", [])
        venue_name, city, country, broadcast = "TBD", "", "", "TBD"
        main_card_fights = []

        if comps:
            # Venue from first comp
            v = comps[0].get("venue", {})
            venue_name = v.get("fullName", "TBD")
            addr = v.get("address", {})
            city = addr.get("city", "")
            country = addr.get("country", "")
            # Broadcast
            geo = comps[0].get("geoBroadcasts", [])
            if geo:
                broadcast = geo[0].get("media", {}).get("shortName", "TBD")
            elif comps[0].get("broadcast"):
                broadcast = comps[0]["broadcast"]

            # Build fight list - main event is last comp, show main card fights
            # ESPN orders fights: first bouts first, main event last
            total = len(comps)
            # Show up to 5 fights (main card approx), reversed so main event is first
            show = min(total, 5)
            for c in reversed(comps[-show:]):
                fighters = []
                for comp in c.get("competitors", []):
                    ath = comp.get("athlete", {})
                    fighters.append(ath.get("displayName", ath.get("shortName", "?")))
                wt = c.get("type", {}).get("abbreviation", "")
                label = " vs ".join(fighters[:2]) if fighters else "TBD"
                main_card_fights.append((label, wt))

        # Build embed
        loc_parts = [p for p in [venue_name, city, country] if p]
        location = ", ".join(loc_parts) if loc_parts else "TBD"

        embed = discord.Embed(
            title=f"🥊 {event_name}",
            color=0xd4281c,
        )
        embed.add_field(name="📅 Date", value=date_str, inline=False)
        embed.add_field(name="🏟️ Location", value=location, inline=True)
        embed.add_field(name="📺 Broadcast", value=broadcast, inline=True)

        if main_card_fights:
            card_lines = []
            for i, (matchup, wt) in enumerate(main_card_fights):
                prefix = "🔴 MAIN" if i == 0 else ("⚡ CO-MAIN" if i == 1 else "•")
                wt_str = f" ({wt})" if wt else ""
                card_lines.append(f"{prefix}  {matchup}{wt_str}")
            embed.add_field(name="🥋 Main Card", value="\n".join(card_lines), inline=False)

        embed.set_thumbnail(url="attachment://ufc.png")
        embed.set_footer(text="Source: ESPN | Times in ET")
        ufc_logo = os.path.expanduser("~/discordBot/stickers/ufc.png")
        await interaction.followup.send(embed=embed, file=discord.File(ufc_logo, filename="ufc.png"))

    @ufc_group.command(name="standings", description="UFC rankings by weight class")
    @app_commands.describe(
        division="Weight class to show rankings for",
        gender="Men's or Women's divisions (default: Men's)",
    )
    @app_commands.choices(division=[
        app_commands.Choice(name="P4P",             value="pound-for-pound"),
        app_commands.Choice(name="Heavyweight",     value="heavyweight"),
        app_commands.Choice(name="Light Heavyweight", value="light heavyweight"),
        app_commands.Choice(name="Middleweight",    value="middleweight"),
        app_commands.Choice(name="Welterweight",    value="welterweight"),
        app_commands.Choice(name="Lightweight",     value="lightweight"),
        app_commands.Choice(name="Featherweight",   value="featherweight"),
        app_commands.Choice(name="Bantamweight",    value="bantamweight"),
        app_commands.Choice(name="Flyweight",       value="flyweight"),
        app_commands.Choice(name="Strawweight",     value="strawweight"),
    ])
    @app_commands.choices(gender=[
        app_commands.Choice(name="Men's",   value="mens"),
        app_commands.Choice(name="Women's", value="womens"),
    ])
    async def ufc_standings(interaction: discord.Interaction,
                            division: app_commands.Choice[str] = None,
                            gender: app_commands.Choice[str] = None):
        await _defer(interaction)
        import aiohttp
        from bs4 import BeautifulSoup

        div_val    = division.value if division else "pound-for-pound"
        is_womens  = (gender and gender.value == "womens")

        # Strawweight is women's only
        if div_val == "strawweight":
            is_womens = True

        # Build search string to match UFC.com grouping headers
        if div_val == "pound-for-pound":
            target_div = "women's pound-for-pound" if is_womens else "men's pound-for-pound"
        elif is_womens:
            target_div = f"women's {div_val}"
        else:
            target_div = div_val

        headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"}

        try:
            async with aiohttp.ClientSession(headers=headers) as session:
                async with session.get("https://www.ufc.com/rankings", timeout=aiohttp.ClientTimeout(total=12)) as resp:
                    if resp.status != 200:
                        raise RuntimeError(f"UFC.com returned {resp.status}")
                    html = await resp.text()
        except Exception as ex:
            await _send(interaction, f"Could not fetch UFC rankings: {ex}")
            return

        soup = BeautifulSoup(html, "html.parser")
        groups = soup.find_all("div", class_="view-grouping")

        if not groups:
            await _send(interaction, "Could not parse UFC rankings page.")
            return

        # Find matching group by substring of target_div in header text
        matched_group = None
        for grp in groups:
            header = grp.find("div", class_="view-grouping-header")
            hdr_text = header.get_text(strip=True) if header else ""
            if target_div in hdr_text.lower():
                matched_group = (hdr_text, grp)
                break

        if not matched_group:
            await _send(interaction, "Could not find that division in the rankings.")
            return

        hdr_text, grp = matched_group

        # Extract champion
        champ_name = None
        champ_el = grp.find(class_="views-field-title")
        if champ_el:
            champ_name = champ_el.get_text(strip=True)

        # Extract ranked fighters
        rows = grp.find_all("tr")
        ranked = []
        for row in rows:
            rank_td = row.find("td", class_=lambda x: x and "rank" in str(x))
            name_a = row.find("a")
            if rank_td and name_a:
                rank_num = rank_td.get_text(strip=True).replace("#", "").strip()
                name = name_a.get_text(strip=True)
                ranked.append((rank_num, name))

        # Clean up header text (remove "Top Rank" suffix added by Drupal)
        clean_hdr = hdr_text.replace("Top Rank", "").strip()
        embed = discord.Embed(
            title=f"🥊 UFC Rankings - {clean_hdr}",
            color=0xd4281c,
        )

        if "pound" not in hdr_text.lower() and champ_name:
            embed.add_field(name="🏆 Champion", value=champ_name, inline=False)

        if ranked:
            lines = [f"**{r}.** {n}" for r, n in ranked[:10]]
            embed.add_field(name="Top Ranked", value="\n".join(lines), inline=False)
        else:
            embed.add_field(name="Rankings", value="No ranked fighters found.", inline=False)

        embed.set_thumbnail(url="attachment://ufc.png")
        embed.set_footer(text="Source: UFC.com")
        ufc_logo = os.path.expanduser("~/discordBot/stickers/ufc.png")
        await interaction.followup.send(embed=embed, file=discord.File(ufc_logo, filename="ufc.png"))

    tree.add_command(ufc_group)

    # ─────────────────────────────────────────────────────────────────────────
    # /billboard  - Apple Music / iTunes Top Charts
    # ─────────────────────────────────────────────────────────────────────────
    @tree.command(
        name="billboard",
        description="Top music charts right now - add a genre to filter, artists mode to rank by artist",
        guild=guild,
    )
    @app_commands.describe(
        mode="Songs (default) or Artists",
        genre="Optional: filter to a specific genre",
    )
    @app_commands.choices(mode=[
        app_commands.Choice(name="Songs   - top 10 songs right now",   value="songs"),
        app_commands.Choice(name="Artists - top 10 artists right now", value="artists"),
    ])
    @app_commands.choices(genre=[
        app_commands.Choice(name="Pop",               value="14"),
        app_commands.Choice(name="Hip-Hop / Rap",     value="18"),
        app_commands.Choice(name="Rock",              value="21"),
        app_commands.Choice(name="Alternative",       value="20"),
        app_commands.Choice(name="Country",           value="6"),
        app_commands.Choice(name="R&B / Soul",        value="15"),
        app_commands.Choice(name="Electronic",        value="7"),
        app_commands.Choice(name="Dance",             value="17"),
        app_commands.Choice(name="Latin",             value="12"),
        app_commands.Choice(name="K-Pop",             value="51"),
        app_commands.Choice(name="J-Pop",             value="27"),
        app_commands.Choice(name="Reggae",            value="24"),
        app_commands.Choice(name="Christian / Gospel", value="22"),
        app_commands.Choice(name="Classical",         value="5"),
        app_commands.Choice(name="Jazz",              value="11"),
        app_commands.Choice(name="Soundtrack",        value="16"),
    ])
    async def billboard(
        interaction: discord.Interaction,
        mode: app_commands.Choice[str] = None,
        genre: app_commands.Choice[str] = None,
    ):
        await _defer(interaction)
        import aiohttp

        mode_val   = mode.value if mode else "songs"
        genre_id   = genre.value if genre else None
        genre_name = genre.name  if genre else None

        # Build iTunes URL - genre scoped if provided, otherwise overall
        if genre_id:
            base_url = f"https://itunes.apple.com/us/rss/topsongs/limit=200/genre={genre_id}/json"
        else:
            base_url = "https://itunes.apple.com/us/rss/topsongs/limit=200/json"

        async def _fetch_itunes(url: str):
            headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
            async with aiohttp.ClientSession(headers=headers) as session:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                    if resp.status != 200:
                        raise RuntimeError(f"iTunes RSS returned HTTP {resp.status}")
                    # iTunes returns text/javascript MIME - bypass aiohttp strict type check
                    return await resp.json(content_type=None)

        try:
            data    = await _fetch_itunes(base_url)
            feed    = data.get("feed", {})
            raw     = feed.get("entry", [])
            # API returns a dict (not list) when only 1 result comes back
            entries = [raw] if isinstance(raw, dict) else raw
            updated = feed.get("updated", {}).get("label", "")[:10]

            genre_label = f" in {genre_name}" if genre_name else ""
            footer_src  = f"Source: Apple Music / iTunes"
            if updated:
                footer_src += f"  |  Updated {updated}"

            if mode_val == "songs":
                lines = []
                for i, e in enumerate(entries[:10], 1):
                    title  = e.get("im:name",   {}).get("label", "?")
                    artist = e.get("im:artist", {}).get("label", "?")
                    lines.append(f"**{i}.** {title} - {artist}")

                thumbnail = None
                if entries:
                    imgs = entries[0].get("im:image", [])
                    if isinstance(imgs, list) and imgs:
                        thumbnail = imgs[-1].get("label")

                embed = discord.Embed(
                    title=f"🎵 Top 10 Songs{genre_label}",
                    description="\n".join(lines) if lines else "No chart data available.",
                    color=0x1DB954,
                )
                embed.set_footer(text=footer_src)
                if thumbnail:
                    embed.set_thumbnail(url=thumbnail)
                await _send(interaction, embed=embed)

            elif mode_val == "artists":
                artist_songs: dict = {}
                for e in entries:
                    artist = e.get("im:artist", {}).get("label", "Unknown")
                    # Normalise "feat." collaborations - take the lead artist
                    base_artist = artist.split(" feat.")[0].split(" & ")[0].strip()
                    if base_artist not in artist_songs:
                        artist_songs[base_artist] = {"count": 0, "songs": []}
                    artist_songs[base_artist]["count"] += 1
                    title = e.get("im:name", {}).get("label", "?")
                    if len(artist_songs[base_artist]["songs"]) < 2:
                        artist_songs[base_artist]["songs"].append(title)

                sorted_artists = sorted(artist_songs.items(), key=lambda x: -x[1]["count"])
                lines = []
                for i, (name, info) in enumerate(sorted_artists[:10], 1):
                    song_list = ", ".join(f'"{s}"' for s in info["songs"])
                    suffix = f" ({info['count']} songs: {song_list})" if info["count"] > 1 else f" - {song_list}"
                    lines.append(f"**{i}.** {name}{suffix}")

                note = f"Ranked by songs in the iTunes top {len(entries)}{genre_label}"
                embed = discord.Embed(
                    title=f"🎤 Top 10 Artists{genre_label}",
                    description="\n".join(lines) if lines else "No data available.",
                    color=0x7B2FBE,
                )
                embed.set_footer(text=f"{footer_src}  |  {note}")
                await _send(interaction, embed=embed)

        except Exception as ex:
            await _send(interaction, f"Could not fetch chart data: {ex}")

    # ─────────────────────────────────────────────────────────────────────────
    # /usa
    # ─────────────────────────────────────────────────────────────────────────
    @tree.command(
        name="usa",
        description="USA! USA! USA!",
        guild=guild,
    )
    async def usa(interaction: discord.Interaction):
        await _quick(interaction, "WE NEED USA RIGHT NOW", tts=True)
        await asyncio.sleep(1)
        await interaction.channel.send("USA", tts=True)
        await asyncio.sleep(1)
        await interaction.channel.send("USA", tts=True)
        await asyncio.sleep(1)
        await interaction.channel.send("USA", tts=True)
        await asyncio.sleep(1)
        await interaction.channel.send("🦅🦅🦅")
        await asyncio.sleep(1)
        await interaction.channel.send("💥🎆🔫🎇💣🎆💥")
        await asyncio.sleep(1)
        await interaction.channel.send("🇺🇸 🇺🇸 🇺🇸")
        await asyncio.sleep(1)
        await interaction.channel.send(file=discord.File("/home/jhcv/discordBot/outputs/misc/lane_pittman.gif"))

    # ── /navy_seal (misc easter egg) ──────────────────────────────────────────
    @tree.command(
        name="navy_seal",
        description="😤",
        guild=guild,
    )
    async def navy_seal(interaction: discord.Interaction):
        copypasta = """What the fuck did you just fucking say about me, you little bitch? I'll have you know I graduated top of my class in the Navy Seals, and I've been involved in numerous secret raids on Al-Quaeda, and I have over 300 confirmed kills. I am trained in gorilla warfare and I'm the top sniper in the entire US armed forces. You are nothing to me but just another target. I will wipe you the fuck out with precision the likes of which has never been seen before on this Earth, mark my fucking words. You think you can get away with saying that shit to me over the Internet? Think again, fucker. As we speak I am contacting my secret network of spies across the USA and your IP is being traced right now so you better prepare for the storm, maggot. The storm that wipes out the pathetic little thing you call your life. You're fucking dead, kid. I can be anywhere, anytime, and I can kill you in over seven hundred ways, and that's just with my bare hands. Not only am I extensively trained in unarmed combat, but I have access to the entire arsenal of the United States Marine Corps and I will use it to its full extent to wipe your miserable ass off the face of the continent, you little shit. If only you could have known what unholy retribution your little "clever" comment was about to bring down upon you, maybe you would have held your fucking tongue. But you couldn't, you didn't, and now you're paying the price, you goddamn idiot. I will shit fury all over you and you will drown in it. You're fucking dead, kiddo."""
        await _quick(interaction, copypasta)

    # ── /snapshot ─────────────────────────────────────────────────────────────
    # Markets overview: equities / bonds / forex - 3-row patchwork dashboard.
    # Standalone top-level command (markets_group is at the 25-cmd Discord limit).
    # ──────────────────────────────────────────────────────────────────────────
    SNAPSHOT_TF_CHOICES = [
        app_commands.Choice(name="Intraday  - today 1min bars",   value="intraday"),
        app_commands.Choice(name="1 Week    - 5min bars",         value="1w"),
        app_commands.Choice(name="1 Month",                       value="1mo"),
        app_commands.Choice(name="3 Months",                      value="3mo"),
        app_commands.Choice(name="6 Months",                      value="6mo"),
        app_commands.Choice(name="1 Year",                        value="1y"),
    ]

    @tree.command(
        name="snapshot",
        description="Markets overview - equities, bonds, forex/DXY in one 3-row chart",
        guild=guild,
    )
    @app_commands.describe(timeframe="Time window (default: 1 Month)")
    @app_commands.choices(timeframe=SNAPSHOT_TF_CHOICES)
    async def snapshot(
        interaction: discord.Interaction,
        timeframe: app_commands.Choice[str] = None,
    ):
        tf = timeframe.value if timeframe else "1mo"
        tf_label = {
            "intraday": "Intraday",
            "1w":  "1 Week",
            "1mo": "1 Month",
            "3mo": "3 Months",
            "6mo": "6 Months",
            "1y":  "1 Year",
        }.get(tf, tf)

        await interaction.response.defer()

        # Step 1 - fetch bar data (Alpaca multi-symbol + Frankfurter FX)
        fetch_result = await asyncio.to_thread(
            _run,
            PYTHON,
            os.path.join(pp, "fetchSnapshotBars.py"),
            tf,
        )
        if fetch_result.returncode != 0:
            await interaction.followup.send(
                f"Error fetching snapshot data.\n```{fetch_result.stderr[-1500:]}```"
            )
            print("[snapshot] FETCH ERROR:", fetch_result.stderr[-2000:])
            return

        # Step 2 - render chart
        png_out = os.path.join(op, f"markets/snapshot/marketsSnapshot_{tf}.png")
        render_result = await asyncio.to_thread(
            _run,
            "Rscript",
            os.path.join(rp, "marketsSnapshot.R"),
            tf,
            png_out,
        )
        if render_result.returncode != 0:
            await interaction.followup.send(
                f"Error rendering snapshot chart.\n```{render_result.stderr[-1500:]}```"
            )
            print("[snapshot] RENDER ERROR:", render_result.stderr[-2000:])
            return

        if not os.path.exists(png_out):
            await interaction.followup.send("Chart file not found after render.")
            return

        await interaction.followup.send(
            content=f"**Markets Snapshot - {tf_label}**",
            file=discord.File(png_out),
        )