# /// script
# requires-python = ">=3.11"
# dependencies = ["jsonschema>=4.22", "google-api-python-client>=2.130", "google-auth-oauthlib>=1.2",
#                 "google-auth-httplib2>=0.2"]
# ///
"""Check that this machine can run youtube-publish.   uv run scripts/check_setup.py"""

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_shared"))
from editkit import doctor, youtube_auth  # noqa: E402

r = doctor.Report("youtube-publish")
r.add(True, "machine", doctor.machine())
r.add(bool(shutil.which("uv")), "uv", "runs the scripts", "https://docs.astral.sh/uv/")
doctor.check_module(r, "googleapiclient", "calling the YouTube Data API")
doctor.check_module(r, "google_auth_oauthlib", "signing in")
cs = youtube_auth.client_secret()
r.add(cs.exists(), "OAuth client", str(cs) if cs.exists() else "no client_secret.json",
      youtube_auth.SETUP_HELP.format(path=cs).replace("\n", "\n         "))
r.add(youtube_auth.has_token("publish"), "signed in", "token saved" if youtube_auth.has_token("publish")
      else "not yet", "uv run scripts/publish.py setup (opens the browser)", required=False)
r.finish()
