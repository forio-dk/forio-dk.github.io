"""Atlas Hunt's challenge page, /atlashunt/challenge/: what a challenge link shows when the app is not installed, and
its script, run in Node against the rendered page's own elements."""
import json
import re
import shutil
import subprocess
import unittest

from assets import Picture
from config import ATLAS_HUNT
from render import render_challenge
from strings import load_strings
from tests.test_render import Tags, fake

CODES = ("en", "da", "it", "ro", "ru", "uk")
STRINGS = load_strings(CODES, ATLAS_HUNT.strings)
PLAY = "https://play.google.com/store/apps/details?id=dk.forio.atlashunt"
QUERY = "g=europe-capitals&v=130&s=41&o=48&t=192"
WITH_REFERRER = PLAY + "&referrer=g%3Deurope-capitals%26v%3D130%26s%3D41%26o%3D48%26t%3D192"
ANDROID = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 "
           "Mobile Safari/537.36")
WINDOWS = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 "
           "Safari/537.36")
IPHONE = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
          "Version/18.1 Mobile/15E148 Safari/604.1")
HERO = ("hero_left", "hero_centre", "hero_right")


def render() -> str:
    shared = {key: fake(f"/atlashunt/assets/img/{key}-1.webp") for key in ("icon", "forio")}
    pictures = {code: {key: fake(f"/atlashunt/assets/img/{code}/{key}-200.webp") for key in HERO}
                | {"badge": Picture(f"/assets/badges/{code}.png", "", 646, 250)} for code in CODES}
    return render_challenge(ATLAS_HUNT, STRINGS, shared, pictures)


def blocks(html: str) -> dict[str, str]:
    """Each language's part of the hero, by its lang, from its start to the next language's."""
    main = html.split("<main>", 1)[1].split("</main>", 1)[0]
    parts = re.split(r'(?=<div lang="\w+" data-lang=)', main)[1:]
    return {re.match(r'<div lang="(\w+)"', part)[1]: part for part in parts}


class ChallengeRenderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = render()
        cls.tags = Tags(cls.html)

    def meta(self, **attrs) -> list[str]:
        return [a["content"] for a in self.tags.find("meta", **attrs)]

    def test_not_indexed(self):
        self.assertEqual(self.meta(name="robots"), ["noindex"])
        self.assertEqual(self.tags.find("link", rel="canonical"), [])
        self.assertEqual(self.tags.find("link", rel="alternate"), [])
        self.assertNotIn("application/ld+json", self.html)

    def test_one_share_preview_in_english(self):
        # Chat apps don't run scripts: every link shows the app's title, its en-US short description and the feature
        # graphic.
        description = "Geography quiz: find countries, capitals and rivers on a map. Flags quiz too."
        image = "https://forio-dk.github.io/atlashunt/assets/img/en/og.jpg"
        expected = {"og:title": "Atlas Hunt: Map Quiz", "og:description": description,
                    "og:url": "https://forio-dk.github.io/atlashunt/challenge/", "og:image": image,
                    "og:image:width": "1024", "og:image:height": "500"}
        for prop, value in expected.items():
            with self.subTest(prop=prop):
                self.assertEqual(self.meta(property=prop), [value])
        twitter = {"twitter:card": "summary_large_image", "twitter:title": "Atlas Hunt: Map Quiz",
                   "twitter:description": description, "twitter:image": image}
        for name, value in twitter.items():
            with self.subTest(name=name):
                self.assertEqual(self.meta(name=name), [value])
        self.assertEqual(self.meta(property="og:locale:alternate"), [])

    def test_a_hero_block_per_language_english_shown(self):
        self.assertEqual(len(self.tags.find("section")), 1)
        found = [(a["lang"], a["data-lang"], "hidden" in a) for a in self.tags.find("div") if "data-lang" in a]
        self.assertEqual(found, [("en", "en", False), ("da", "da", True), ("it", "it", True), ("ro", "ro", True),
                                 ("ru", "ru", True), ("uk", "uk", True)])

    def test_each_block_in_its_own_language(self):
        found = blocks(self.html)
        self.assertEqual(list(found), list(CODES))
        for code, html in found.items():
            s = STRINGS[code]
            with self.subTest(code=code):
                self.assertIn(f"<h1>{s['challenge']['heading']}</h1>", html)
                self.assertIn(s["challenge"]["lead"], html)
                self.assertIn(f'src="/assets/badges/{code}.png"', html)
                self.assertIn(f'alt="{s["hero"]["badge_alt"]}"', html)
                self.assertIn(f"/atlashunt/assets/img/{code}/hero_centre-200.webp", html)
                self.assertEqual(re.findall(r"/img/(\w+)/", html), [code] * 6)

    def test_badges_lead_to_play_without_a_script(self):
        # Without the script the badges still lead to Google Play, without the challenge; the script adds it.
        links = [a for a in self.tags.find("a") if "data-play" in a]
        self.assertEqual([a["href"] for a in links], [PLAY] * 6)

    def test_hidden_languages_fetch_no_pictures(self):
        # A lazy picture in a hidden section is never fetched: only the shown language's are.
        pictures = [a for a in self.tags.find("img") if "/badges/" in a["src"] or "/hero_" in a["src"]]
        self.assertEqual(len(pictures), 24)
        self.assertEqual({a.get("loading") for a in pictures}, {"lazy"})

    def test_footer_per_language(self):
        found = [(a["lang"], "hidden" in a) for a in self.tags.find("span") if "data-lang" in a]
        self.assertEqual(found, [("en", False), ("da", True), ("it", True), ("ro", True), ("ru", True),
                                 ("uk", True)])
        self.assertEqual(len(self.tags.find("a", href="/atlashunt/privacy-policy.html", hreflang="en")), 6)
        self.assertIn(STRINGS["ru"]["footer"]["privacy"], self.html)

    def test_no_language_menus(self):
        # The page picks the language itself; the app pages' menus would lead away from the challenge.
        self.assertEqual(self.tags.find("details"), [])
        self.assertEqual(self.tags.find("nav"), [])

    def test_top_bar(self):
        self.assertEqual(len(self.tags.find("a", href="/", hreflang="en")), 1)
        self.assertEqual(len(self.tags.find("a", href="/atlashunt/")), 1)


SCRIPT_HARNESS = """
const input = JSON.parse(require("fs").readFileSync(0, "utf8"));
const elements = input.elements.map((attrs) => ({
  attrs,
  hidden: "hidden" in attrs,
  href: attrs.href,
  dataset: Object.fromEntries(Object.entries(attrs).filter(([key]) => key.startsWith("data-"))
    .map(([key, value]) => [key.slice(5), value])),
}));
const document = {
  documentElement: {lang: input.lang},
  querySelectorAll(selector) {
    const match = /^\\[([a-z-]+)\\]$/.exec(selector);
    if (!match) throw new Error("the harness supports only [attribute] selectors: " + selector);
    return elements.filter((element) => match[1] in element.attrs);
  },
};
let replaced = null;
const location = {search: input.search, replace(url) { replaced = url; }};
const navigator = {userAgent: input.userAgent, languages: input.languages, language: input.language};
new Function("document", "location", "navigator", input.script)(document, location, navigator);
console.log(JSON.stringify({
  replaced,
  lang: document.documentElement.lang,
  shown: elements.filter((e) => "data-lang" in e.attrs && !e.hidden).map((e) => e.dataset.lang),
  links: elements.filter((e) => "data-play" in e.attrs).map((e) => e.href),
}));
"""


@unittest.skipUnless(shutil.which("node"), "needs Node")
class ChallengeScriptTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        html = render()
        scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
        assert len(scripts) == 1, scripts
        cls.script = scripts[0]
        cls.elements = [attrs for _, attrs in Tags(html).tags if "data-lang" in attrs or "data-play" in attrs]
        cls.lang = re.search(r'<html lang="(\w+)">', html)[1]

    def run_script(self, user_agent: str, languages: list[str], search: str = "?" + QUERY,
                   language: str | None = None) -> dict:
        state = {"script": self.script, "elements": self.elements, "lang": self.lang, "search": search,
                 "userAgent": user_agent, "languages": languages,
                 "language": language if language is not None else (languages or [""])[0]}
        result = subprocess.run(["node", "-e", SCRIPT_HARNESS], input=json.dumps(state), capture_output=True,
                                text=True, encoding="utf-8", check=True)
        return json.loads(result.stdout)

    def test_android_forwards_to_play_with_the_challenge(self):
        result = self.run_script(ANDROID, ["ru-RU", "en-US"])
        self.assertEqual(result["replaced"], WITH_REFERRER)
        self.assertEqual(result["lang"], "ru")
        self.assertEqual(result["links"], [WITH_REFERRER] * 6)

    def test_desktop_picks_the_browsers_first_language_the_page_has(self):
        result = self.run_script(WINDOWS, ["de-DE", "IT-it", "en"])
        self.assertIsNone(result["replaced"])
        self.assertEqual(result["lang"], "it")
        self.assertEqual(result["shown"], ["it", "it"])  # the hero and the footer
        self.assertEqual(result["links"], [WITH_REFERRER] * 6)

    def test_iphone_in_another_language_gets_english(self):
        result = self.run_script(IPHONE, ["fr-FR"])
        self.assertIsNone(result["replaced"])
        self.assertEqual(result["lang"], "en")
        self.assertEqual(result["shown"], ["en", "en"])

    def test_without_a_challenge_no_referrer(self):
        result = self.run_script(ANDROID, ["en-US"], search="")
        self.assertEqual(result["replaced"], PLAY)
        self.assertEqual(result["links"], [PLAY] * 6)

    def test_language_when_the_list_is_empty(self):
        # Some WebViews give no navigator.languages, only navigator.language.
        result = self.run_script(WINDOWS, [], language="uk-UA")
        self.assertEqual(result["lang"], "uk")
        self.assertEqual(result["shown"], ["uk", "uk"])
