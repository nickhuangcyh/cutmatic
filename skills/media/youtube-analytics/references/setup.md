# Connecting to YouTube (once per computer)

These skills talk to YouTube with the user's **own** Google Cloud project, so no one else
holds a key to their channel. It takes about 10 minutes. Guide the user through it step by
step, in their language.

1. Open https://console.cloud.google.com/ while signed in with the Google account that owns
   the channel (or a manager of it). Create a project, for example "my-youtube-tools".
2. **APIs & Services → Library**: enable **YouTube Data API v3**. Enable **YouTube
   Analytics API** too: youtube-analytics needs both.
3. **APIs & Services → OAuth consent screen** (Google Auth Platform → Branding / Audience):
   - User type **External**, app name anything, the user's own email as support and
     developer contact.
   - **Audience → Test users**: add the Google account that owns the channel. While the
     app is in "Testing", only test users can sign in. That is fine and stays private.
4. **Credentials → Create credentials → OAuth client ID → Application type: Desktop app.**
   Download the JSON.
5. Save it as `~/.config/nickhuangcyh-skills/youtube/client_secret.json` (create the
   folder). `$EDITKIT_YOUTUBE_DIR` can point somewhere else.
6. Run `uv run scripts/analytics.py setup`. The browser opens. Pick the account, then the
   **channel** (a brand account if the channel is one). Google warns "app isn't verified":
   that is the user's own app, so choose Continue. Allow the permissions.

The token is saved next to the client secret (readable only by the user).
`analytics.py signout` deletes it. Revoke access entirely at
https://myaccount.google.com/permissions.

## Notes

- youtube-publish uses the same project and client secret. Each skill keeps its own token,
  and this one asks only for read-only scopes (`yt-analytics.readonly`, `youtube.readonly`).
- **Testing-mode tokens expire after 7 days.** Run `setup` again when a fetch says the
  sign-in expired.
- **Quota.** Analytics reports don't count against the Data API's 10,000 units. A fetch uses
  a few units of the Data API for the video's details.
