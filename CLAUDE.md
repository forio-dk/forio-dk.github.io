# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

The GitHub Pages site `https://forio-dk.github.io` is the homepage for Forio's Android apps. Each app's source code
lives in a sibling repo:

| App | Repo | Application IDs | Policy here | Published URL (`privacyPolicyUrl`) |
|-----|------|-----------------|-------------|------------------------------------|
| Art Widget | `../art_widget` | `dk.forio.artwidget` | `artwidget/privacy-policy.md` | `https://forio-dk.github.io/artwidget/privacy-policy.html` |
| Atlas Hunt | `../atlas_hunt` | `dk.forio.atlashunt` | `atlashunt/privacy-policy.md` | `https://forio-dk.github.io/atlashunt/privacy-policy.html` |
| Stavebi, Syllabee, Silabina, Складарик, Слогарик | `../learn_to_read` | `dk.forio.stavebi`, `.syllabee`, `.silabina`, `.skladaryk`, `.slogarik` | `syllabee/privacy-policy.md` | `https://forio-dk.github.io/syllabee/privacy-policy.html` (one URL for all five flavours) |

Pushing to `main` publishes the site. The home page, the Art Widget page and the site icons have a build step and tests
(see below); everything else is published as it is.

## Policies are copies: edit them in the app repo

Each `<app>/privacy-policy.md` here is a verbatim copy of `docs/privacy-policy.md` in that app's repo. The copy in the
app repo is the source of truth, and the app repo's `/update-docs` command checks it against the code, the ads SDK
version and the Play Console answers. Make every change there first, then copy the whole file here. Don't edit a policy
here on its own.

To check that the copies match their sources (in Git Bash; `tr` strips CRLF line endings):

```bash
diff <(tr -d '\r' < ../art_widget/docs/privacy-policy.md)    <(tr -d '\r' < artwidget/privacy-policy.md)
diff <(tr -d '\r' < ../atlas_hunt/docs/privacy-policy.md)    <(tr -d '\r' < atlashunt/privacy-policy.md)
diff <(tr -d '\r' < ../learn_to_read/docs/privacy-policy.md) <(tr -d '\r' < syllabee/privacy-policy.md)
```

## How the site is served, and who depends on it

- **Jekyll is on.** The `.nojekyll` file was deleted on purpose. Jekyll is what turns `privacy-policy.md` into
  `privacy-policy.html`, and that `.html` URL is the one the apps' Settings screens and Play Console link to (it is
  `privacyPolicyUrl` in each app's `gradle.properties`). The `.md` URL is served as raw `text/markdown`.
- **Jekyll publishes every file it isn't told to skip.** Any file that isn't part of the site, such as this
  `CLAUDE.md`, goes in `exclude` in `_config.yml`. Leave `README.md` served: it is the policies' contact page.
- **Policy paths must not change.** Each policy also promises that new versions "will be published at this address".
- **`README.md`** holds the contact email and the list of apps. Every policy's **Contact** line links to
  `https://forio-dk.github.io/README.md`, where it is still served raw; keep it.
- **`index.html`** is the generated home page: a card per app, linking the app's page. The cards have no Google Play
  or privacy policy links; the app pages have them.
- **The site root** is the developer website in Play Console and the home page on Atlas Hunt's OAuth consent screen.
- **`google3f02f6a48fbc475d.html`** verifies `https://forio-dk.github.io/` as a Search Console property. Atlas Hunt's
  OAuth branding verification needs it, so it must stay at the root unchanged (see `../atlas_hunt/docs/play-console.md`).
- **`app-ads.txt`** is the AdMob publisher declaration. AdMob reads it from the domain root for every app's ads.
- **`.well-known/assetlinks.json`** (Digital Asset Links) lets Atlas Hunt (`dk.forio.atlashunt`) open the site's links
  as App Links; the app claims only `/atlashunt/challenge`. Android fetches it from the domain root, so it must stay
  there, served without a redirect. Jekyll would skip the dot folder: `_config.yml` includes it. It lists the SHA-256
  fingerprints of the certificates allowed to sign the app: the debug key, Play's app signing key (Play Console,
  App integrity), which signs every build installed from Google Play, and the upload key, which signs the release
  builds installed by hand. A new signing or upload key must be added here before a build signed with it ships.
- **`sitemap.xml` and `robots.txt`** at the root are generated; the sitemap lists the home page, the six language
  versions of the Art Widget and Atlas Hunt pages and the five of the Syllabee pages.
- **`/atlashunt/challenge/`** is where Atlas Hunt's "Challenge a friend" links point
  (`/atlashunt/challenge/?g=europe-capitals&v=130&s=41&o=48&t=192`). The app claims every path starting with
  `/atlashunt/challenge` as its App Links, so on Android with the app installed the link opens the app and the page is
  never loaded; never put another file under that prefix (`test_site.py` checks). The page is `noindex` and stays out of
  the sitemap.

## Generated pages: the home page and the app pages

`/` is the site's home page. `/artwidget/` and `/atlashunt/` (English) and `/<app>/{da,it,ro,ru,uk}/`, and
`/syllabee/` (English) and `/syllabee/{da,ro,ru,uk}/`, are landing pages that present an app and link to Google Play.
All of them are generated; never edit them by hand.

- **Generator:** `python -X utf8 _build/site/build.py` from the repo root (needs Jinja2, Pillow and ffmpeg; see
  `_build/site/requirements.txt`; `--art-widget`, `--atlas-hunt` and `--learn-to-read` name a repo elsewhere than its
  sibling folder). It reads each app's store listings in its sibling repo (`../art_widget`, `../atlas_hunt`:
  `docs/listings/<listing>/graphics` and `video.mp4`; `../learn_to_read`: `docs/store/<code>/`) plus the committed
  downloads in `_build/site/vendor/`, and writes only what changed: run it twice and `git status` stays clean. A video is
  re-encoded only when its output is missing or the source video is newer.
- **Apps:** `config.py` describes each app with an `App` (slug, name, package, repo, theme colour, schema.org
  category, heading font; its languages, a `Flavour` per language where each language is its own Play app, and where
  its store listings and graphics are); `artwidget.py`, `atlashunt.py` and `syllabee.py` build their pages; `build.py`
  runs them, then the home page, sitemap and robots.txt.
- **Syllabee's pages:** five Play apps, one per language (Syllabee, Stavebi, Silabina, Слогарик, Складарик), each page
  with its own app's name, Play link, store screenshots (`phone-1` … `phone-6` and `phone-8`, and for Sentences, which
  has no phone shot, `tablet-7-sentences` in a tablet frame), video and feature graphic. The pictures are the app's own
  drawings, converted from its VectorDrawables to SVG in `syllabee/assets/img/art/` by
  `../learn_to_read/tools/vd2svg.py` through `tools/store_assets.py`, which also gives the hero's split word and cards
  (the feature graphic's `WORDS` and `CARDS`) and the theme colours. Each theme's drawing is one that every language's
  pack uses in that theme (`tests/test_syllabee.py` checks), and never the pigeon or the
  pepper, whose licences ask for an attribution. Before writing anything, the build stops on a store file, drawing or
  theme colour that is missing, or on `store_assets.py` failing to load or lacking a language.
- **Atlas Hunt's pictures:** each language's page shows its own listing's Play screenshots (`phone-2/3/4/5/6/8`),
  `feature-graphic.png` (the share image) and `video.mp4`; the level tiles use the en-US `leaderboard-*-512.png` icons
  (they have no text). The `home-N-<screen>.png` shots appear as the "A closer look" gallery on a page only when that
  page's listing has them (every listing does, the same 18 screens), in N order. The build stops on a `home-*.png` not named that way
  (`<screen>` in lowercase letters, digits and hyphens), on two shots of the same screen, and on a screen without a
  caption in that language's `gallery.captions`; it deletes the images of shots no longer in the listing. Counted
  strings such as `gallery.sub` have a form per plural category (`plural.py`). Each shot opens enlarged in a popover (`popovertarget`, no script); the enlarged
  shot is a background image so that browsers fetch it only when it is opened. The footer's credits are the app's
  `credits` string in each language, line by line (`app/src/main/res/values*/strings.xml`; `tests/test_strings.py`
  checks), without its pointer to the licence text below.
- **Atlas Hunt's challenge page:** `atlashunt/challenge/index.html`, from `apps/atlashunt/challenge.html` (extending
  `base.html`, whose blocks it replaces: no hreflang, no language menu) and every language's `[challenge]` strings. Its
  share preview is one for every link, in English (chat apps don't run scripts): the title, the en-US short
  description (`hero.lead`) and the en-US `og.jpg`. Every language's hero is in the page, all but English `hidden`; its
  inline script shows the browser's first language the page has, adds the link's query to the badges' Play URL as
  `&referrer=` (Play's install referrer, which the app reads once installed) and, on Android, forwards to that URL at
  once with `location.replace`. It uses the https Play URL, not `market://`, which a WebView without a handler shows as
  an error page; should an in-app browser block the forwarding, the badge is there to tap. The hero's phones are each
  language's page's own (the `stage` macro in `apps/atlashunt/stage.html`, shared with `template.html`), lazy so that
  only the shown language's are fetched. `tests/test_challenge.py` runs the script in Node against the rendered page's
  elements (skipped without Node).
- **Atlas Hunt's level cards:** each tile of "A whole atlas to play" opens a card (a popover, no script) with its
  level's detailed text, the blocks of `levels.items[i].card` in the strings. Its screenshot is the first of the
  level's screens in `SHOTS` (`atlashunt.py`) that the language's listing has, a `home-N` shot before a `phone-N`
  one, and none otherwise; it is a background image, fetched only when the card opens. Earth's card lists the
  countries with regions of their own from `../atlas_hunt`'s `content/content.json` (the parts of the world are
  `world`'s children) and their names in `app/src/main/assets/content/names/<code>.json`; City maps' card lists each
  city map (an area with `"city": true`) with its games' places, under each game's title as the card's `cities` names
  it (the app's `category_<title>`, which `tests/test_strings.py` checks). The page shows what that repo holds when the
  site is built: build it after releasing the app. The build stops on a missing file or name, or an unnamed title.
- **Tests:** `(cd _build/site && python -X utf8 -m unittest -v)`. `tests/test_site.py` checks the committed
  output, the home page included: links resolve, no third-party requests, hreflang is reciprocal per app, and all
  three `privacy-policy.md` files are untouched (their git blobs are pinned).
- **Edited by hand:** `_build/site/base.html` and `macros.html` (what every app page shares: head, top bar, footer,
  the closing sections), `_build/site/apps/<app>/template.html` (each page's own sections; Atlas Hunt's also
  `challenge.html` and `stage.html`),
  `_build/site/apps/<app>/strings/<code>.toml` (every language has English's keys; facts come from that language's
  store listing; translations made for a page end in `# new` until the owner reviews them), `_build/site/home.html`
  (the home page, English only; its card texts are the apps' en-US store short descriptions), `assets/site.css`
  (shared by all generated pages, with the colour tokens in `:root`) and each app's `<app>/assets/theme.css`.
- **Generated:** `<app>/**/index.html`, `<app>/assets/{img,video}/`, `assets/{fonts,badges,img}/`, the root
  `index.html` (from `_build/site/home.html`), `favicon.ico`, `apple-touch-icon.png`, `sitemap.xml`, `robots.txt`.
- **The Forio logo** (a cream serif F hung in a gold frame on the navy wall) is drawn by `forio_mark()` in
  `_build/site/assets.py` from the vendored Playfair Display TTF. The root `favicon.ico` and
  `apple-touch-icon.png` are what browsers show for every page that names no icon of its own, `README.md` and the
  policies included; each app's pages keep the app's icon. In every app page's top bar, left of the app's icon and
  name, the logo links the home page (`base.html`); `build.py` draws it before the app pages and hands it to each
  app's builder.
- **`_build/` is never published:** Jekyll skips folders starting with `_`.
- **No third-party requests:** fonts, images, badges and videos are served from `/assets/` and `/<app>/assets/`. Keep
  it so; the pages advertise apps whose policies say they collect nothing themselves.
- **Vendor files** (fonts, Google Play badges and the two Commons paintings) are fetched once by
  `_build/site/fetch_vendor.py`, with their sources in `vendor/SOURCES.md`. The home page's icons are read from the
  apps' repos at build time.

## Adding an app

1. Copy the app repo's `docs/privacy-policy.md` to `<app>/privacy-policy.md`.
2. Add the app's name to the list in `README.md`.
3. In the app repo's `gradle.properties`, set `privacyPolicyUrl=https://forio-dk.github.io/<app>/privacy-policy.html`.
4. Add a card to `_build/site/home.html`, linking the app's page (or, with no page yet, its policy),
   with the app's icon (add it to `LOCAL_VENDOR` in `_build/site/config.py` and run `fetch_vendor.py`). Update
   `HomeTest`'s expected headings and links, add the policy's blob to `POLICY_BLOBS` in `tests/test_site.py`, then
   rebuild.
5. Optionally give it a landing page like the other apps': an `App` in `config.py` (and in `APPS`; with `langs`,
   `flavours` and its store layout when they differ from the defaults),
   `_build/site/apps/<app>/template.html` extending `base.html`, its `strings/<code>.toml`, a builder module added to
   `BUILDERS` in `build.py`, and `<app>/assets/theme.css`. Its home card's icon then comes from its repo in
   `build_home()`, and leaves `LOCAL_VENDOR`.
