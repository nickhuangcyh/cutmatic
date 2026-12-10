# Connecting to YouTube (once per computer)

These skills talk to YouTube with the user's **own** Google Cloud project, so no one else
holds a key to their channel. It takes about 10 minutes. Guide the user through it step by
step, in their language.

1. Open https://console.cloud.google.com/ while signed in with the Google account that owns
   the channel (or a manager of it). Create a project, for example "my-youtube-tools".
2. **APIs & Services → Library**: enable **YouTube Data API v3**. Enable **YouTube
   Analytics API** too, for youtube-analytics.
3. **APIs & Services → OAuth consent screen** (Google Auth Platform → Branding / Audience):
   - User type **External**, app name anything, the user's own email as support and
     developer contact.
   - **Audience → Test users**: add the Google account that owns the channel. While the
     app is in "Testing", only test users can sign in. That is fine and stays private.
4. **Credentials → Create credentials → OAuth client ID → Application type: Desktop app.**
   Download the JSON.
5. Save it as `~/.config/nickhuangcyh-skills/youtube/client_secret.json` (create the
   folder). `$EDITKIT_YOUTUBE_DIR` can point somewhere else.
6. Run `uv run scripts/publish.py setup`. The browser opens. Pick the account, then the
   **channel** (a brand account if the channel is one). Google warns "app isn't verified":
   that is the user's own app, so choose Continue. Allow the permissions.

The token is saved next to the client secret (readable only by the user).
`publish.py signout` deletes it. Revoke access entirely at
https://myaccount.google.com/permissions.

## Notes

- **Testing-mode tokens expire after 7 days.** Google expires refresh tokens of apps in
  "Testing" weekly, so `setup` may need to run again before publishing. Publishing the app
  (Audience → Publish app) removes the 7-day limit without a review for personal use, but
  shows the "unverified" warning at sign-in.
- **Uploads from an unaudited project are locked private.** Google's policy applies to
  every API project that hasn't passed the YouTube API compliance audit. That is why
  `attach` (the user uploads in Studio) is the default. The audit is a form at
  https://support.google.com/youtube/contact/yt_api_form.
- **Custom thumbnails** need a verified channel (phone verification, in Studio → Settings →
  Channel → Feature eligibility).
- **Quota**: 10,000 units a day per project, reset at midnight Pacific time. Updating
  metadata costs ~50, a thumbnail 50, each caption track 400 (450 to replace), an upload 1600.
