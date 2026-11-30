"""Was gerade läuft (Spotify, YouTube im Browser, …) über die Windows-Mediensteuerung."""
from __future__ import annotations

import asyncio
import datetime as dt
import threading
import time

from core.activity import BACKGROUND
from core.plugin import Plugin
from ui.fx import PURPLE

PLAYING, PAUSED = 4, 5


def app_name(aumid: str) -> str:
    name = aumid.split("!")[-1]
    name = name.removesuffix(".exe").split(".")[-1].split("_")[0]
    known = {"chrome": "Chrome", "msedge": "Edge", "spotify": "Spotify", "firefox": "Firefox",
             "zunemusic": "Media Player", "308046B0AF4A39CB": "Firefox"}
    return known.get(name.lower(), known.get(name, name)).upper()


class MediaPlugin(Plugin):
    name = "media"
    title = "Musik & Medien"
    description = "Aktueller Titel mit Steuerung"
    default_config = {"hide_paused_after": 8}

    def start(self) -> None:
        self.loop = asyncio.new_event_loop()
        self.running = True
        self.session = None
        self.last_key = None
        self.thumb: bytes | None = None
        self.last_playing = 0.0
        self.last_error = ""
        threading.Thread(target=self._run, daemon=True, name="media").start()

    def stop(self) -> None:
        self.running = False
        self.loop.call_soon_threadsafe(self.loop.stop)

    def _run(self) -> None:
        asyncio.set_event_loop(self.loop)
        self.loop.create_task(self._poll_forever())
        self.loop.run_forever()

    async def _poll_forever(self) -> None:
        try:
            from winrt.windows.media.control import \
                GlobalSystemMediaTransportControlsSessionManager as Manager
            mgr = await Manager.request_async()
        except Exception:
            self.log.exception("Windows-Mediensteuerung nicht verfügbar")
            return
        self.log.info("Mediensteuerung bereit")
        while self.running:
            try:
                await self._poll(mgr)
            except Exception as exc:
                if str(exc) != self.last_error:
                    self.last_error = str(exc)
                    self.log.warning("Medien-Abfrage: %s", exc)
            await asyncio.sleep(1.0)

    async def _read_thumb(self, props) -> bytes | None:
        if not props.thumbnail:
            return None
        from winrt.windows.storage.streams import Buffer, DataReader, InputStreamOptions
        stream = await props.thumbnail.open_read_async()
        size = int(stream.size)
        if not size or size > 5_000_000:
            return None
        buf = Buffer(size)
        await stream.read_async(buf, size, InputStreamOptions.READ_AHEAD)
        reader = DataReader.from_buffer(buf)
        data = bytearray(buf.length)
        reader.read_bytes(data)
        return bytes(data)

    async def _poll(self, mgr) -> None:
        s = mgr.get_current_session()
        self.session = s
        if s is None:
            self.clear()
            return
        status = int(s.get_playback_info().playback_status)
        playing = status == PLAYING
        now = time.time()
        if playing:
            self.last_playing = now
        elif now - self.last_playing > float(self.config.get("hide_paused_after", 8)):
            self.clear()
            return
        props = await s.try_get_media_properties_async()
        title = props.title or "Unbekannt"
        artist = props.artist or ""
        key = (title, artist)
        if key != self.last_key:
            self.last_key = key
            try:
                self.thumb = await self._read_thumb(props)
            except Exception as exc:
                self.log.debug("thumb: %s", exc)
                self.thumb = None

        progress = None
        try:
            tl = s.get_timeline_properties()
            end = tl.end_time.total_seconds()
            pos = tl.position.total_seconds()
            if playing and tl.last_updated_time:
                last = tl.last_updated_time
                if last.tzinfo is None:
                    last = last.replace(tzinfo=dt.timezone.utc)
                pos += max(0.0, (dt.datetime.now(dt.timezone.utc) - last).total_seconds())
            if end > 1:
                progress = max(0.0, min(1.0, pos / end))
        except Exception:
            pass

        self.push(title=title, subtitle=artist or app_name(s.source_app_user_model_id),
                  label=app_name(s.source_app_user_model_id) + ("" if playing else " // PAUSE"),
                  compact_title=f"{title} · {artist}" if artist else title,
                  icon="music", color=PURPLE, priority=BACKGROUND, busy=playing,
                  progress=progress, image=self.thumb,
                  actions=[{"id": "prev", "icon": "prev"},
                           {"id": "toggle", "icon": "pause" if playing else "play"},
                           {"id": "next", "icon": "next"}])

    def on_action(self, act_id: str, action_id: str) -> None:
        async def do() -> None:
            s = self.session
            if s is None:
                return
            if action_id == "toggle":
                await s.try_toggle_play_pause_async()
            elif action_id == "next":
                await s.try_skip_next_async()
            elif action_id == "prev":
                await s.try_skip_previous_async()
        asyncio.run_coroutine_threadsafe(do(), self.loop)

    def on_click(self, act_id: str) -> None:
        self.on_action(act_id, "toggle")
