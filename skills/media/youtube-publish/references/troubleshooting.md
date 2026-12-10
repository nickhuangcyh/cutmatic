# When a send fails

`send` stops at the failed step. Everything before it is in `publish.json`. Fix the cause,
then run `plan` and `send` again: only the rest is planned.

| Error (in the FAILED line) | Meaning | What to do |
|---|---|---|
| `invalid_grant`, `Token has been expired or revoked` | the sign-in expired (7 days in Testing mode) or was revoked | `publish.py setup` again |
| `forbidden` / `The authenticated user doesn't have permissions to upload and set custom video thumbnails` | the channel can't use custom thumbnails yet | verify the channel by phone (Studio → Settings → Channel → Feature eligibility), then send again |
| `videoNotFound`, `video … not found on this channel` | wrong id, or signed in to another channel | check the id; `setup` to switch channel (pick the brand account) |
| `quotaExceeded` | the project's 10,000 daily units are used | wait for midnight Pacific time; send captions another day |
| `uploadLimitExceeded` | YouTube's daily upload limit for the channel | upload tomorrow, or in Studio |
| `invalidTitle`, `invalidDescription`, `invalidTags` | a limit YouTube enforces | youtube-metadata `check` should catch it; fix, check, approve, plan |
| `invalidPublishAt` | the schedule time is in the past, or the video is already public | choose a future time; scheduling works only on private videos |
| `captionExists` | a track with that language and name exists | the plan replaces tracks it sent; one added by hand in Studio: delete it there, or keep it |
| `insufficientPermissions` | the token was made without a needed scope | `publish.py signout`, then `setup` |

A video uploaded by API and **locked private** ("This video has been locked as private") is
the unaudited-project restriction. It can't be changed through the API. Re-upload it in
Studio and use `attach`.
