# Changelog

All notable changes to the Silvora backend are recorded here, newest first.
This file starts 2026-09-07 - it is not a retroactive rewrite of the full
project history. For anything earlier, `git log` is the source of truth.

---

## 2026-12-17

### Security
- **Django 5.2.9 to 5.2.20, the newest release of the 5.2 long-term line** (security fixes until April 2028, longer than 6.0 or 6.1). 5.2.20 is the 2 Dec 2026 security release: SQL injection through `range` and `in` lookups, XSS in `truncatechars_html`, cache poisoning through dot segments in paths, two admin changelist leaks and a GIS overflow. No code here builds lookup names from outside text, uses `truncatechars_html`, page caching or GIS, so no path to them was found, but the fixes are owed.
- **Every other package to its newest release:** cryptography 51.0.1, gunicorn 27.0.1, django-axes 9.1.0, Django REST framework 3.18.3, boto3 1.45.2, pillow 13.0.0, PyJWT 2.15.1 and the rest of `requirements.txt`. None of them adds a database migration, so the deploy changes no tables.
- **Python 3.12.4 to 3.13.14 on Render, in CI and in `.python-version`**, the version the suite passes on. Several of the new packages need 3.11 or newer, and the two cron jobs had no `PYTHON_VERSION` at all, so they built on Render's default; now every service in `render.yaml` sets it.
- **Then 3.13.14 to 3.13.18 on Render, in CI and in `.python-version`.** 3.13.14 was picked because the laptop runs it, but 3.13 has been on security fixes only since October and 3.13.15 to 3.13.18 are those fixes. They come as source only, so the laptop can't follow past 3.13.17; Render and CI build from source and can. The suite passed on 3.13.18 in a Linux container before this went in.

### Fixed
- **The GitHub check uses actions/checkout v7 and actions/setup-python v7** (were v4 and v5). The old ones run on Node 20, which GitHub is retiring: every run carried a warning and was being forced onto Node 24. None of the inputs v6 or v7 removed are used here.
- **`manage.py test` always stores uploads on local disk, even when `.env` holds the R2 keys.** The storage gateway picks R2 whenever `R2_ACCOUNT_ID` is set, so a local test run with real keys would have written its test uploads into the live bucket. The local `.env` had those keys empty, so nothing went there. Test: `silvora_backend/tests_test_storage.py` (fails on the old settings).

### Added
- **`manage.py storage_smoke_test`: the R2 adapter checked end to end against a real test bucket.** No test covered the adapter against R2 itself, and a boto3 upgrade is exactly what can break it. The command runs every call the uploads and downloads make (put 3 chunks and a manifest, read them back byte for byte, head a key that is and one that isn't, list, sizes, total, delete), all under `smoke/<random>/`, and deletes it all at the end, pass or fail. It refuses any bucket whose name has no "test" in it, before making a single call, so it can't touch the live bucket. `--local` runs the same checks on local disk. Tests: `files/tests/test_storage_smoke.py`. First run, 17 Dec 2026, on the new R2 bucket `silvora-test` with boto3 1.45.2: 8 of 8 passed, nothing left behind, and the test bucket's token is refused by the live bucket (AccessDenied).

---

## 2026-10-10

### Fixed
- **The staff tester-email tool died with a server error on a 31-person send-out.** It sent every email inside the web request, one by one, and the request ran into gunicorn's 30-second limit after the 30th email, so the last tester never got it and the page showed an internal server error. Sending now runs in the background: the form records one row per recipient (new `TesterEmail` and `TesterEmailRecipient` models in the `feedback` app) and returns at once to a status page that refreshes until it is done. Emails are paced 0.6 s apart for the mail provider's rate limit. Each row is claimed before sending, so a double click or a retry can never email someone twice; anyone who already received the same subject is skipped, and an "already received" box lets you skip addresses by hand. A "send again to the ones not sent" button retries only the failed rows and any a stopped attempt left behind. 13 new tests (`silvora_backend/tests_admin_tools.py`).

### Changed
- **The public pages now say the app is on Google Play in early access**, instead of "Join Android Beta" and "currently in closed testing". The button text is "Get Silvora on Android" (and "Get the app" in the navigation bars), and it opens the store listing. Google approved app version 1.0.7 for open testing on 2026-10-10, so the store page is live.

---

## 2026-10-08

### Docs
- README brought up to date: login with `login_auth_key`, Google Play Billing beside Razorpay, the `feedback` app, the public site and its shared page list, Play Billing environment variables, 188 tests, and a current known-gaps list (the old dead-code and stale-spec warnings were already fixed).
- Privacy policy: the password line now says what happens since 31 Aug 2026 (the password is never sent; only a hash of a derived login value is stored). Last updated 8 Oct 2026.

### Added
- **Two public pages: `/security/` and `/vs-google-drive/`.** Security explains, in plain words and then in detail, how files are locked on the phone, the key family (master key, password and recovery paths, per-file keys), login without sending the password, what the server can and can't see (matches the privacy policy), tamper checks, device protections and honest limits (metadata, a hacked phone, weak passwords, Android only, no independent audit yet). The comparison is fair to Drive (features, free space, platforms, recovery) and says where Silvora differs. Both share `templates/landing/_info_base.html` and carry FAQ structured data matching the visible questions. Footer links on every public page.

### Changed
- **One Play Store link for every download button:** `settings.PLAY_STORE_URL` through a `site_links` context processor, now the store listing (`details?id=cloud.silvora.app`) instead of the closed-testing join page hard-coded in five places. Ship this with the open testing release.
- **One list of public pages,** `PUBLIC_PAGES` in `silvora_backend/pages.py`, read by both `sitemap.xml` and `robots.txt`. Tests: `silvora_backend/tests_public_pages.py` (every page served, listed, allowed; no template hard-codes the testing link; FAQ schema matches).

---

## 2026-09-12

### Added
- **A beta-tester feedback form at `/beta-feedback/`.** Google Play rejected production access, asking for more closed-testing engagement and evidence of gathering/acting on tester feedback. New `feedback` app: a plain form (days used, what they tried, bugs, confusion points, would-they-keep-using, a 1-5 rating), saved to a `TesterFeedback` model, viewable read-only in Django admin. No third-party dependency, no Google account needed by testers.

---

## 2026-09-11

### Fixed
- **The marketing homepage had no og:image or twitter:image at all** - every shared link (WhatsApp, Twitter, LinkedIn, Slack) rendered as a bare text card with no visual, undercutting a product whose whole pitch is trust and polish. Added a real 1200x630 share image built from the actual unlock screen.
- **Zero images anywhere on the page** - only a canvas-drawn animation, nothing for Google Images and nothing proving the product looks like what the copy claims. Added a "See It In Action" section with two real screenshots (vault unlock, file list), both with descriptive alt text.

---

## 2026-09-07

### Fixed
- **Every visitor sharing one django-axes lockout bucket behind Render's proxy** - real production incident: a brand-new user's very first login attempt, seconds after successfully registering, failed with "Account made, but sign-in failed." Nothing was wrong with that account. Behind Render's reverse proxy, `request.META['REMOTE_ADDR']` is always Render's own internal proxy address, never the real visitor's IP, and axes has no built-in fallback for this (it only checks `django-ipware`, which isn't installed here, before falling back to `REMOTE_ADDR`). Every visitor to the whole platform was being tracked as the exact same "client" for lockout purposes, so five failed login attempts from anyone, anywhere, against any account, locked every real user out of logging in for the next hour. Same bug class already found and fixed once before in Rasova, a sibling project (`core.utils.get_client_ip`), adapted here for Render's proxy instead of Cloudflare + Nginx. Wired via `AXES_CLIENT_IP_CALLABLE`.
- **`/api/auth/token/refresh/` crashing with a 500 instead of a clean 401** - a user deleted their own account while the app still held a valid refresh token from that session. The app's background polling then tried to silently refresh it, and the stock SimpleJWT `TokenRefreshSerializer` does an unguarded `User.objects.get()` on the token's embedded user id; with that user gone, it raised `User.DoesNotExist` uncaught. `SafeTokenRefreshSerializer` catches this and returns the 401 the client already knows how to handle (log out, show the login screen).
- 6 new tests across both fixes, full suite 178/178 passing.

---

## Recent history

A condensed summary of earlier shipped work, grouped by theme rather than
commit-by-commit. See `git log` for the exact commits.

- Upgraded Django 5.0.4 to 5.2 LTS and reconciled drifted `requirements.txt` pins.
- Required the current password before allowing a logged-in password change (a stolen session alone was previously enough to lock the real owner out permanently).
- Rejected a Google Play purchase token already bound to a different account.
- Fingerprinted the integrity manifest and commit manifest to close a rollback gap.
- Fixed three medium-severity findings: admin lockout, upload-time quota enforcement, and a path traversal issue.
- Separated login authentication from KEK derivation (the server now never sees anything from which the vault key could be reconstructed, even in principle).
- Brought the privacy and terms pages in line with the landing page's UI; added `robots.txt` and `sitemap.xml`; fixed two recurring 404s from AdsBot and browsers.

---

*For anything before this file started, see the full commit history: `git log`.*
