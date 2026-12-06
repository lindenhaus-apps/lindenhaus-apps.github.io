# lindenhaus-apps.github.io

Static pages for Lindenhaus Player: the pawprint landing page (`/paw/`), the daily "Fresh catnip" list (`/catnip.json`) and the Android app-link file (`/.well-known/assetlinks.json`). No server logic, no cookies, no trackers.

**Never give this site a custom domain (no `CNAME` file, nothing in Settings › Pages).** GitHub would then redirect every address
here – the player's signed lists, charts and pawprint links that live apps fetch every day – to that domain. Lindenhaus Apps' own
domain lives in [lindenhaus-apps/home](https://github.com/lindenhaus-apps/home), which publishes the home page, `family/` and
`player/privacy.html` from this repository (the one source) on the domain.
