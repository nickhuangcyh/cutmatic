"""Signing in to YouTube for youtube-publish and youtube-analytics (OAuth, installed-app flow).

The user creates their own Google Cloud project and a *Desktop app* OAuth client and saves
its JSON as `client_secret.json` in the config folder (default `~/.config/cutmatic/youtube/`,
`$EDITKIT_YOUTUBE_DIR` overrides; the pre-rename `~/.config/nickhuangcyh-skills/youtube/` is still
used when only it exists). The first sign-in opens the browser; the refresh token is
kept in that folder (mode 0600) — never in the footage or channel folder, which may be synced
or shared. Each purpose has its own token, with only the scopes it needs.

The Google libraries are imported lazily: only the scripts that sign in declare them.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

SCOPES = {
    "publish": ["https://www.googleapis.com/auth/youtube.upload",
                "https://www.googleapis.com/auth/youtube.force-ssl"],
    "analytics": ["https://www.googleapis.com/auth/yt-analytics.readonly",
                  "https://www.googleapis.com/auth/youtube.readonly"],
}
SETUP_HELP = """To let these skills talk to YouTube, once:
  1. https://console.cloud.google.com/ → create a project (any name).
  2. APIs & Services → Library → enable "YouTube Data API v3" (and "YouTube Analytics API" for analytics).
  3. APIs & Services → OAuth consent screen → External, add your own Google account as a test user.
  4. Credentials → Create credentials → OAuth client ID → Desktop app → Download JSON.
  5. Save it as {path}"""


class AuthError(RuntimeError):
    pass


DEFAULT_DIR = "~/.config/cutmatic/youtube"
LEGACY_DIR = "~/.config/nickhuangcyh-skills/youtube"  # before the repo was renamed to cutmatic


def config_dir() -> Path:
    if "EDITKIT_YOUTUBE_DIR" in os.environ:
        return Path(os.environ["EDITKIT_YOUTUBE_DIR"]).expanduser()
    new, legacy = Path(DEFAULT_DIR).expanduser(), Path(LEGACY_DIR).expanduser()
    return legacy if legacy.is_dir() and not new.exists() else new


def client_secret() -> Path:
    return config_dir() / "client_secret.json"


def token_path(purpose: str) -> Path:
    return config_dir() / f"token-{purpose}.json"


def has_token(purpose: str) -> bool:
    return token_path(purpose).exists()


def _save(path: Path, data: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path.parent, 0o700)
    except OSError:
        pass
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(data)


def credentials(purpose: str, interactive: bool = True):
    """Valid credentials for `purpose` ('publish' or 'analytics'); signs in through the browser
    when there is no usable token and `interactive` is true."""
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    scopes = SCOPES[purpose]
    tp = token_path(purpose)
    creds = None
    if tp.exists():
        creds = Credentials.from_authorized_user_info(json.loads(tp.read_text(encoding="utf-8")), scopes)
        if creds and not creds.valid and creds.refresh_token:
            try:
                creds.refresh(Request())
                _save(tp, creds.to_json())
            except RefreshError:
                creds = None
    if creds and creds.valid and set(scopes) <= set(creds.scopes or scopes):
        return creds
    if not interactive:
        raise AuthError(f"not signed in for {purpose} — run the skill's sign-in step (it opens the browser)")
    cs = client_secret()
    if not cs.exists():
        raise AuthError(SETUP_HELP.format(path=cs))
    from google_auth_oauthlib.flow import InstalledAppFlow
    flow = InstalledAppFlow.from_client_secrets_file(str(cs), scopes)
    creds = flow.run_local_server(port=0, open_browser=True, prompt="consent",
                                  authorization_prompt_message="Opening the browser to sign in to YouTube: {url}")
    _save(tp, creds.to_json())
    return creds


def sign_out(purpose: str) -> bool:
    tp = token_path(purpose)
    if tp.exists():
        tp.unlink()
        return True
    return False
