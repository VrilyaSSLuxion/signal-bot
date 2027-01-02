"""Stream-Liste (streams.yaml) laden und prüfen, welche Streams gerade online sind.

python -m signalbot.pool
"""
from __future__ import annotations

import html
import json
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor

import yaml

from .common import ROOT, STATE_DIR, read_json, write_json
from .titel import markets


POOL_FILE = ROOT / "streams.yaml"
MAX_NR = 99  # die Nummer steht zweistellig am Ende der Magic Number
CHECK_SECONDS = 45  # so lange darf eine Prüfung bei langsamem Internet höchstens dauern
WATCH = "https://www.youtube.com/watch?v="
SHORT = {"BTCUSD": "BTC", "XAUUSD": "XAU", "XAGUSD": "XAG", "ETHUSD": "ETH", "SOLUSD": "SOL", "XRPUSD": "XRP", "ADAUSD": "ADA", "DOGEUSD": "DOGE"}
VIDEO_ID = re.compile(r"[\w-]{11}")


def all_streams() -> list[dict]:
    """Alle Einträge, auch ausgeschaltete. nr bleibt immer gleich, auch wenn andere Streams gelöscht werden."""
    streams = yaml.safe_load(POOL_FILE.read_text(encoding="utf-8"))["streams"] or []
    for s in streams:
        s.setdefault("nr", next_nr(streams))
    return streams


def next_nr(streams: list[dict]) -> int:
    used = {s.get("nr", 0) for s in streams}
    high = max(used, default=0) + 1
    return high if high <= MAX_NR else next(n for n in range(1, MAX_NR + 2) if n not in used)


def load_pool() -> list[dict]:
    return [s for s in all_streams() if s.get("aktiv", True)]


def save_streams(streams: list[dict]) -> None:
    """streams.yaml neu schreiben, die Erklärung oben bleibt stehen."""
    text = POOL_FILE.read_text(encoding="utf-8")
    head = text[:re.search(r"^streams:", text, re.M).start()]
    body = yaml.safe_dump({"streams": sorted(streams, key=lambda s: s["nr"])}, allow_unicode=True, sort_keys=False,
                          default_flow_style=None, width=1000)
    tmp = POOL_FILE.with_suffix(".tmp")
    tmp.write_text(head + body, encoding="utf-8")
    tmp.replace(POOL_FILE)


def clean_url(text: str) -> str | None:
    """YouTube-Link aus der Eingabe, sonst None. Versteht Video-, Kurz-, Live- und Kanal-Links."""
    text = text.strip()
    u = urllib.parse.urlparse(text if "://" in text else "https://" + text)
    host, parts = (u.hostname or "").removeprefix("www.").removeprefix("m."), [p for p in u.path.split("/") if p]
    if host == "youtu.be" and parts:
        video = parts[0]
    elif host == "youtube.com" and parts and parts[0] in ("live", "embed") and len(parts) > 1:
        video = parts[1]
    elif host == "youtube.com" and parts == ["watch"]:
        video = urllib.parse.parse_qs(u.query).get("v", [""])[0]
    elif host == "youtube.com" and parts and re.fullmatch(r"@[\w.\-%]+", parts[0]):
        return f"https://www.youtube.com/{parts[0]}/live"
    elif host == "youtube.com" and len(parts) > 1 and parts[0] == "channel" and re.fullmatch(r"[\w-]+", parts[1]):
        return f"https://www.youtube.com/channel/{parts[1]}/live"
    else:
        return None
    return f"https://www.youtube.com/watch?v={video}" if VIDEO_ID.fullmatch(video) else None


class Brake:
    """YouTube sagt „Too Many Requests“: dann gar nicht mehr fragen, erst 15, dann 30, dann 60 Minuten lang. Danach fragt zuerst nur einer.

    Die Pause steht in einer Datei, damit ein Neustart sie nicht vergisst."""

    def __init__(self) -> None:
        d = read_json(BRAKE_FILE, {})
        self.until, self.step, self.lock, self.trying = d.get("bis", 0.0), d.get("stufe", 0), threading.Lock(), 0.0

    def active(self) -> bool:
        return time.time() < self.until

    def enter(self) -> None:
        with self.lock:
            now = time.time()
            if now < self.until or (self.step and now - self.trying < 30):  # der erste Versuch nach der Pause läuft noch
                raise OSError(f"YouTube bremst, Pause bis {time.strftime('%H:%M', time.localtime(max(self.until, now)))}")
            if self.step:
                self.trying = now

    def hit(self, wait: str | None) -> None:
        with self.lock:
            if time.time() < self.until:
                return  # mehrere Antworten derselben Runde zählen einmal
            self.step += 1
            minutes = max(min(60, 15 * 2 ** (self.step - 1)), min(360, int(wait) / 60 if wait and wait.isdigit() else 0))
            self.until, self.trying = time.time() + 60 * minutes, 0.0
            write_json(BRAKE_FILE, {"bis": self.until, "stufe": self.step})

    def free(self) -> None:
        with self.lock:
            if self.step:
                self.until, self.step, self.trying = 0.0, 0, 0.0
                write_json(BRAKE_FILE, {})


BRAKE_FILE = STATE_DIR / "bremse.json"
brake = Brake()


def load_page(url: str, seconds: float = CHECK_SECONDS) -> str:
    """Seite von YouTube als Text. Fehler: OSError oder zlib.error."""
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0", "Accept-Language": "en", "Accept-Encoding": "gzip",  # gepackt: ein Bruchteil
        "Cookie": "SOCS=CAI",  # Cookie-Hinweis: nur notwendige Cookies
    })
    brake.enter()
    try:
        answer = urllib.request.urlopen(req, timeout=min(20, seconds))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            brake.hit(e.headers.get("Retry-After"))
        raise
    brake.free()
    with answer as r:
        end, raw = time.time() + seconds, b""
        while part := r.read1(65536):
            raw += part
            if time.time() > end:
                raise TimeoutError("Internet zu langsam")
        if r.headers.get("Content-Encoding") == "gzip":
            raw = zlib.decompress(raw, 31)
    return raw.decode("utf-8", "replace")


def live_videos(channel: str) -> list[tuple[str, str]]:
    """[(Video-ID, Titel)] aller Streams, die auf dem Kanal gerade live sind. channel = „@name“ oder Kanal-ID „UC...“."""
    page = load_page(f"https://www.youtube.com/{channel if channel.startswith('@') else 'channel/' + channel}/streams")
    found = re.search(r"ytInitialData\s*=\s*(\{.*?\});\s*</script>", page, re.S)
    out: dict[str, str] = {}

    def text(x) -> str:
        return x if isinstance(x, str) else x.get("content") or x.get("simpleText") or "".join(r.get("text", "") for r in x.get("runs", [])) if isinstance(x, (str, dict)) else ""

    def walk(x) -> None:
        if isinstance(x, list):
            for y in x:
                walk(y)
        elif isinstance(x, dict):
            for kind in ("videoRenderer", "lockupViewModel"):
                if isinstance(v := x.get(kind), dict):
                    raw, vid = json.dumps(v), v.get("videoId") or v.get("contentId") or ""
                    title = text(v.get("title") or v.get("metadata", {}).get("lockupMetadataViewModel", {}).get("title") or "")
                    if VIDEO_ID.fullmatch(vid) and re.search(r'"style": "LIVE"|BADGE_STYLE_LIVE|BADGE_STYLE_TYPE_LIVE|"text": "LIVE"', raw):
                        out[vid] = title
            for y in x.values():
                walk(y)
    if found:
        walk(json.loads(found[1]))
    return list(out.items())


def check(stream: dict, seconds: float = CHECK_SECONDS) -> dict:
    """status: online | offline | fehler. Bei Kanal-Links steht in video die aktuelle Video-ID."""
    asked = stream["url"]
    try:
        if (m := re.search(r"youtube\.com/(@[^/]+|channel/UC[\w-]{22})/live$", stream["url"])):  # Kanal: alle laufenden Streams ansehen
            mine = {SHORT[c] for c in stream.get("charts", []) if c in SHORT}
            found = [v for v, t in live_videos(m[1].removeprefix("channel/")) if not mine or not markets(t) or markets(t) & mine]
            if not found:
                return {**stream, "status": "offline", "video": None, "info": "Auf dem Kanal läuft gerade kein passender Livestream"}
            stream = {**stream, "url": WATCH + (stream["video"] if stream.get("video") in found else min(found))}
        page = load_page(stream["url"], seconds)
    except (OSError, zlib.error) as e:
        return {**stream, "status": "fehler", "info": str(e)}
    if "ytInitialPlayerResponse" not in page:
        # Kanal ohne laufenden Stream zeigt die Kanalseite statt eines Videos
        on_channel = "/watch" not in stream["url"] and "ytInitialData" in page
        return {**stream, "status": "offline" if on_channel else "fehler", "info": "kein Video auf der Seite"}
    live = '"isLiveNow":true' in page
    vid = re.search(r'<link rel="canonical" href="https://www\.youtube\.com/watch\?v=([\w-]{11})"', page)
    owner = re.search(r'"ownerChannelName":"((?:[^"\\]|\\.)*)"', page)
    title = re.search(r"<title>(.*?)</title>", page, re.S)
    channel = re.search(r'"externalChannelId":"(UC[\w-]{22})"', page) or re.search(r'"channelId":"(UC[\w-]{22})"', page)
    return {**stream, "url": asked, "status": "online" if live else "offline", "video": vid.group(1) if vid else None, "kanal_id": channel.group(1) if channel else None,
            "kanal": json.loads(f'"{owner.group(1)}"') if owner else stream.get("kanal", ""),
            "info": html.unescape(title.group(1)).removesuffix(" - YouTube").strip() if title else ""}


def check_all(pool: list[dict] | None = None) -> list[dict]:
    with ThreadPoolExecutor(5) as ex:
        return list(ex.map(check, load_pool() if pool is None else pool))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    results = check_all()
    for r in results:
        print(f"{r['status']:8} {r['timeframe']:4} {'+'.join(r['charts']):14} {r['name']:28} {r['info'][:70]}")
    print(f"\n{sum(r['status'] == 'online' for r in results)} von {len(results)} online")
