import json
import threading
import urllib.error
import urllib.request

from utils import import_json


def _get_api_config() -> tuple[str, int]:
    """Returns (base_url, timeout_seconds) from config/config.json."""
    config = import_json()
    api_cfg = config.get("api", {})
    url = str(api_cfg.get("url", "")).rstrip("/")
    timeout = int(api_cfg.get("timeout", 15))
    return url, timeout


def _wake_server() -> None:
    """Pings /health in the background so Render wakes up while the player is playing."""
    url, _ = _get_api_config()
    if not url or "your-app.onrender.com" in url:
        return
    try:
        req = urllib.request.Request(f"{url}/health", method="GET")
        with urllib.request.urlopen(req, timeout=65):
            pass
    except Exception as err:
        print(f"[API] Warmup ping failed: {err}")


def init_db() -> bool:
    """Starts a non-blocking background warmup ping to the leaderboard API."""
    threading.Thread(target=_wake_server, daemon=True).start()
    return True


def save_score(player_name: str, score: int) -> bool:
    """Sends a player's score to the leaderboard API. Returns True on success."""
    url, timeout = _get_api_config()
    if not url:
        return False
    clean_name = (player_name or "").strip()[:64] or "Anonymous"
    payload = json.dumps({"player_name": clean_name, "score": int(score)}).encode("utf-8")
    req = urllib.request.Request(
        f"{url}/scores",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except (urllib.error.URLError, TimeoutError, Exception) as err:
        print(f"[API] Failed to save score: {err}")
        return False


def get_top_scores(limit: int = 5) -> list[tuple[str, int]]:
    """Fetches the top high scores from the leaderboard API."""
    url, timeout = _get_api_config()
    if not url:
        return []
    req = urllib.request.Request(f"{url}/scores?limit={int(limit)}", method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return [(str(item["player_name"]), int(item["score"])) for item in data.get("scores", [])]
    except (urllib.error.URLError, TimeoutError, Exception) as err:
        print(f"[API] Failed to fetch high scores: {err}")
        return []
