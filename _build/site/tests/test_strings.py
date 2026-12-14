import html
import re
import unittest

from atlashunt import SHOTS
from config import ART_WIDGET, ATLAS_HUNT, LANGS, ROOT, SYLLABEE, App
from plural import CATEGORIES
from strings import load_strings, shape_errors


class ShapeTest(unittest.TestCase):
    def test_same_shape(self):
        self.assertEqual(shape_errors({"a": 1, "b": [{"x": "s"}]}, {"a": 2, "b": [{"x": "t"}]}), [])

    def test_missing(self):
        self.assertEqual(shape_errors({"a": "", "b": ""}, {"a": ""}), ["b: missing"])

    def test_unexpected(self):
        self.assertEqual(shape_errors({"a": ""}, {"a": "", "c": ""}), ["c: unexpected"])

    def test_list_length(self):
        self.assertEqual(shape_errors({"b": ["", "", ""]}, {"b": ["", ""]}), ["b: 2 items, expected 3"])

    def test_type(self):
        self.assertEqual(shape_errors({"a": ""}, {"a": []}), ["a: list, expected str"])

    def test_nested_path(self):
        self.assertEqual(shape_errors({"m": {"t": ""}}, {"m": {}}), ["m.t: missing"])

    def test_english_loads(self):
        en = load_strings(["en"], ART_WIDGET.strings)["en"]
        self.assertEqual(en["meta"]["title"], "Art Widget: Artwork of the Day")
        self.assertEqual(len(en["how"]["steps"]), 3)
        self.assertEqual(len(en["features"]["items"]), 6)


CODES = [lang.code for lang in LANGS]
COUNTS = {"en": "9,500", "da": "1.300", "it": "7.200", "ro": "1100", "ru": "4700", "uk": "1800"}
ART = {  # code: (starry.title, pearl.year), from the app's library and its year_circa format
    "en": ("The Starry Night", "c. 1665"),
    "da": ("Stjernenatten", "ca. 1665"),
    "it": ("Notte stellata", "1665 circa"),
    "ro": ("Noapte înstelată", "cca 1665"),
    "ru": ("Звёздная ночь", "ок. 1665"),
    "uk": ("Зоряна ніч", "бл. 1665"),
}
MARKER = '# Strings ending in "# new"'


def listing_block(md: str, heading: str) -> str:
    """The first ```text block after the line starting with "## <heading>"."""
    after = md.split(f"\n## {heading}", 1)[1]
    return after.split("```text\n", 1)[1].split("\n```", 1)[0]


class TranslationChecks:
    """What every app page's translations must hold: English's keys in every language, the review marker on each
    translation, and the title and lead of the language's store listing. A test case mixes this in and names its app."""
    app: App

    @classmethod
    def setUpClass(cls):
        cls.codes = [lang.code for lang in cls.app.langs]
        cls.strings = load_strings(cls.codes, cls.app.strings)

    def test_all_languages_match_english(self):
        for code in self.codes[1:]:
            with self.subTest(code=code):
                self.assertEqual(shape_errors(self.strings["en"], self.strings[code]), [])

    def test_review_markers(self):
        for code in self.codes[1:]:
            with self.subTest(code=code):
                self.assertTrue((self.app.strings / f"{code}.toml").read_text(encoding="utf-8").startswith(MARKER))

    def test_shared_words_match_art_widget(self):
        # The words every app page shares (the badge, the language menu, the footer) read the same on every page.
        art = load_strings(self.codes, ART_WIDGET.strings)
        for code in self.codes:
            with self.subTest(code=code):
                s, a = self.strings[code], art[code]
                self.assertEqual((s["hero"]["badge_alt"], s["nav"]["languages"], s["footer"]["privacy"],
                                  s["footer"]["contact"]),
                                 (a["hero"]["badge_alt"], a["nav"]["languages"], a["footer"]["privacy"],
                                  a["footer"]["contact"]))

    def test_title_and_lead_from_listing(self):
        sibling = ROOT.parent / self.app.repo
        if not sibling.is_dir():
            self.skipTest(f"needs ../{self.app.repo}")
        for lang in self.app.langs:
            md = (self.app.listing(sibling, lang) / "listing.md").read_text(encoding="utf-8")
            with self.subTest(code=lang.code):
                self.assertEqual(self.strings[lang.code]["meta"]["title"], listing_block(md, "App name"))
                self.assertEqual(self.strings[lang.code]["hero"]["lead"], listing_block(md, "Short description"))


class TranslationTest(TranslationChecks, unittest.TestCase):
    app = ART_WIDGET

    def test_collection_count(self):
        for code in CODES:
            with self.subTest(code=code):
                self.assertIn(COUNTS[code], self.strings[code]["features"]["items"][0]["heading"])

    def test_art_names(self):
        for code in CODES:
            with self.subTest(code=code):
                art = self.strings[code]["art"]
                self.assertEqual((art["starry"]["title"], art["pearl"]["year"]), ART[code])


class EnglishClaimsTest(unittest.TestCase):
    """English copy must not claim more than the privacy policy and the store listing say."""

    @classmethod
    def setUpClass(cls):
        cls.en = load_strings(["en"], ART_WIDGET.strings)["en"]

    def test_privacy_names_only_what_the_policy_names(self):
        # Policy: "stores only the current artwork, its image and introduction and your language choice"
        text = self.en["privacy"]["text"]
        self.assertIn("your language choice", text)
        self.assertNotIn("your choices", text)

    def test_choosing_types_mentions_the_full_version(self):
        # Listing: sculptures, drawings, tapestries and the rest come only with the full version
        self.assertIn("full version", self.en["how"]["steps"][2]["text"])


def card_blocks(s: dict, level: str, key: str) -> list[dict]:
    """The blocks of a level's card that hold key."""
    item = next(item for item in s["levels"]["items"] if item["key"] == level)
    return [block for block in item["card"] if key in block]


def all_strings(value: object) -> list[str]:
    """Every string in a parsed strings file."""
    if isinstance(value, dict):
        return [s for v in value.values() for s in all_strings(v)]
    if isinstance(value, list):
        return [s for v in value for s in all_strings(v)]
    return [value] if isinstance(value, str) else []


SCREENS = ["explore-names", "rivers", "capitals", "ranges", "seas", "germany", "currencies", "crossword-solving",
           "history-1816", "history-game", "jupiter", "moon", "view-answers", "dark", "new-york", "winds", "currents",
           "volcanoes"]


class AtlasEnglishTest(unittest.TestCase):
    """The Atlas Hunt page's English copy: the spec's appendix, which the store listing and the policy back."""

    @classmethod
    def setUpClass(cls):
        cls.en = load_strings(["en"], ATLAS_HUNT.strings)["en"]

    def test_counts_never_go_stale(self):
        self.assertIn("300+", self.en["hero"]["facts"])
        self.assertIn("300+", self.en["levels"]["sub"])
        for text in all_strings(self.en):
            for exact in ("139", "160", "183", "36", "42", "47", "207", "304", "52"):  # the listings' counts, then and now
                self.assertNotIn(exact, text)

    def test_privacy_names_the_policys_services(self):
        self.assertIn("Wikimedia Commons", self.en["privacy"]["text"])
        self.assertIn("AdMob", self.en["privacy"]["text"])

    def test_crossword_sizes(self):
        self.assertTrue(any("10 and 15" in item for item in self.en["plans"]["free"]["items"]))
        self.assertTrue(any("20, 30 and 50" in item for item in self.en["plans"]["full"]["items"]))

    def test_levels(self):
        self.assertEqual([item["key"] for item in self.en["levels"]["items"]],
                         ["earth", "space", "flags", "currencies", "shapes", "crossword", "history", "daily",
                          "city-maps"])

    def test_every_level_has_a_card(self):
        for item in self.en["levels"]["items"]:
            with self.subTest(level=item["key"]):
                self.assertTrue(item["card"])

    def test_history_dates(self):
        self.assertEqual([year for year, _ in card_blocks(self.en, "history", "dates")[0]["dates"]],
                         ["117", "1279", "1492", "1816", "1914", "1989"])

    def test_earth_regions_forms(self):
        blocks = card_blocks(self.en, "earth", "regions")
        self.assertEqual(len(blocks), 1)
        forms = blocks[0]["regions"]
        self.assertEqual(list(forms), list(CATEGORIES))
        self.assertTrue(all("{count}" in form for form in forms.values()))
        self.assertEqual(forms["other"], "Regions of {count} countries")

    def test_gallery_captions(self):
        self.assertEqual(list(self.en["gallery"]["captions"]), SCREENS)
        self.assertEqual(list(self.en["gallery"]["sub"]), list(CATEGORIES))
        self.assertTrue(all("{count}" in form for form in self.en["gallery"]["sub"].values()))
        self.assertEqual(self.en["gallery"]["close"], "Close")


class AtlasTranslationTest(TranslationChecks, unittest.TestCase):
    """Every language of the Atlas Hunt page also has the same counts, placeholders and shared words."""
    app = ATLAS_HUNT

    def test_counts_and_placeholders(self):
        for code in CODES:
            with self.subTest(code=code):
                s = self.strings[code]
                self.assertIn("300+", s["hero"]["facts"])
                self.assertIn("300+", s["levels"]["sub"])
                self.assertIn("50+", s["levels"]["items"][0]["text"])
                self.assertTrue(all("{count}" in form for form in s["gallery"]["sub"].values()))
                self.assertEqual(s["cta"]["write"].count("{email}"), 1)
                self.assertEqual([item["key"] for item in s["levels"]["items"]],
                                 [item["key"] for item in self.strings["en"]["levels"]["items"]])
                for text in all_strings(s):
                    self.assertNotIn("139", text)

    def test_romanian_numbers_take_de(self):
        # Romanian puts "de" between a number of 20 or more and its noun, as the ro listing does ("160 de jocuri").
        ro = self.strings["ro"]
        self.assertIn("de ecrane", ro["gallery"]["sub"]["other"])
        self.assertNotIn("de ecrane", ro["gallery"]["sub"]["few"])
        self.assertIn("300+ de jocuri", ro["hero"]["facts"])
        self.assertIn("300+ de jocuri", ro["levels"]["sub"])
        self.assertIn("50+ de țări", ro["levels"]["items"][0]["text"])

    def test_streaks_say_many_days(self):
        # "Daily streaks": games on many days in a row, as the listings put the 7- and 30-day achievements.
        streaks = {"en": "daily streaks", "da": "spil mange dage i træk", "it": "partite per più giorni di fila",
                   "ro": "jocuri mai multe zile la rând", "ru": "игры много дней подряд", "uk": "ігри багато днів поспіль"}
        for code, words in streaks.items():
            with self.subTest(code=code):
                self.assertIn(words, self.strings[code]["features"]["items"][6]["text"])

    def test_card_shot_alts(self):
        # Every screen a level's card may show has its alt text: the gallery's caption, or one of levels.shots.
        for code in CODES:
            s = self.strings[code]
            for screen in {screen for screens in SHOTS.values() for screen in screens}:
                with self.subTest(code=code, screen=screen):
                    self.assertTrue(screen in s["gallery"]["captions"] or screen in s["levels"]["shots"])

    def test_card_years_and_counts(self):
        english_years = [year for year, _ in card_blocks(self.strings["en"], "history", "dates")[0]["dates"]]
        for code in CODES:
            with self.subTest(code=code):
                s = self.strings[code]
                self.assertEqual([year for year, _ in card_blocks(s, "history", "dates")[0]["dates"]], english_years)
                forms = card_blocks(s, "earth", "regions")[0]["regions"]
                self.assertTrue(all("{count}" in form for form in forms.values()))

    def test_russian_regions_forms(self):
        # "Регионы 41 страны", "Регионы 43 стран": the genitive singular after one, the genitive plural otherwise.
        forms = card_blocks(self.strings["ru"], "earth", "regions")[0]["regions"]
        self.assertIn("страны", forms["one"])
        for category in ("few", "many", "other"):
            with self.subTest(category=category):
                self.assertIn("стран", forms[category])
                self.assertNotIn("страны", forms[category])

    def test_danish_hero_alt_says_what_the_colours_mean(self):
        self.assertIn("hvor mange forsøg det tog", self.strings["da"]["hero"]["alts"][1])

    def test_city_titles_are_the_apps(self):
        # City maps' card names each city game as the app does: its category_<title> string.
        res = ROOT.parent / self.app.repo / "app" / "src" / "main" / "res"
        if not res.is_dir():
            self.skipTest(f"needs ../{self.app.repo}")
        for code in self.codes:
            with self.subTest(code=code):
                xml = (res / ("values" if code == "en" else f"values-{code}") / "strings.xml").read_text(encoding="utf-8")
                titles = card_blocks(self.strings[code], "city-maps", "cities")[0]["cities"]
                for title, name in titles.items():
                    app = re.search(rf'<string name="category_{title}">(.*?)</string>', xml)[1]
                    self.assertEqual(name, html.unescape(app).replace("\\'", "'"))

    def test_credits_are_the_apps(self):
        # The footer's credits are the app's own, line by line, in each language, without the app's pointer to the
        # licence text below them.
        below = {"en": ", below", "da": ", nedenfor", "it": ", sotto", "ro": ", mai jos", "ru": ", ниже", "uk": ", нижче"}
        res = ROOT.parent / self.app.repo / "app" / "src" / "main" / "res"
        if not res.is_dir():
            self.skipTest(f"needs ../{self.app.repo}")
        for code in self.codes:
            with self.subTest(code=code):
                xml = (res / ("values" if code == "en" else f"values-{code}") / "strings.xml").read_text(encoding="utf-8")
                raw = re.search(r'<string name="credits">(.*?)</string>', xml, re.S).group(1)
                lines = html.unescape(raw).replace("\\'", "'").replace('\\"', '"').split("\\n")
                self.assertEqual(self.strings[code]["footer"]["credits"],
                                 [line.replace(below[code] + ")", ")") for line in lines])



def app_names(code: str) -> dict[str, str] | None:
    """The reading app's own strings (cat_*, game_*) in a language, or None without ../learn_to_read."""
    xml = ROOT.parent / SYLLABEE.repo / "app" / "src" / code / "res" / "values" / "strings.xml"
    if not xml.is_file():
        return None
    return dict(re.findall(r'<string name="(\w+)">([^<]*)</string>', xml.read_text(encoding="utf-8")))


class SyllabeeEnglishTest(unittest.TestCase):
    """The Syllabee page's English copy: the spec's appendix, backed by the listing and the privacy policy."""

    @classmethod
    def setUpClass(cls):
        cls.en = load_strings(["en"], SYLLABEE.strings)["en"]

    def test_titles(self):
        self.assertEqual(self.en["meta"]["title"], "Syllabee: Read by Syllables")
        self.assertLessEqual(len(self.en["meta"]["description"]), 160)
        self.assertEqual(self.en["games"]["heading"], "Six gentle games")
        self.assertEqual(self.en["cta"]["heading"], "Read the first word together")

    def test_privacy_claims(self):
        text = self.en["privacy"]["text"]
        self.assertIn("AdMob", text)
        self.assertIn("directed at children", text)
        self.assertNotIn("consent", text)  # the policy: the app asks no one for consent

    def test_plans(self):
        self.assertEqual(len(self.en["plans"]["free"]["items"]), 4)
        self.assertEqual(len(self.en["plans"]["full"]["items"]), 3)
        self.assertIn("ten shapes", self.en["plans"]["free"]["items"][2])
        self.assertIn("Nine more shapes", self.en["plans"]["full"]["items"][2])

    def test_no_stale_words(self):
        # A "New" tag goes stale with the next release; Mixed's "New words every time" is about the words.
        self.assertEqual(self.en["colouring"]["free"], "Free")
        stale = [t for t in all_strings(self.en) if t.startswith("New ") and t != self.en["themes"]["notes"]["mixed"]]
        self.assertEqual(stale, [])


class SyllabeeTranslationTest(TranslationChecks, unittest.TestCase):
    """Every language of the Syllabee page: the same keys, counts and order, and the app's own names."""
    app = SYLLABEE

    def test_names_are_the_apps(self):
        for code, s in self.strings.items():
            names = app_names(code)
            if names is None:
                self.skipTest("needs ../learn_to_read")
            with self.subTest(code=code):
                self.assertEqual(s["themes"]["names"], {key: names[f"cat_{key}"] for key in s["themes"]["names"]})
                self.assertEqual([item["heading"] for item in s["colouring"]["items"]],
                                 [names[f"cat_{item['key']}"] for item in s["colouring"]["items"]])
                self.assertEqual([item["heading"] for item in s["games"]["items"]],
                                 [names[f"game_{item['key']}"] for item in s["games"]["items"]])
                self.assertEqual(s["colouring"]["heading"], names["game_colouring"])

    def test_counts_order_and_english_alphabet(self):
        alphabet = {"da": "engelske alfabet", "ro": "alfabetul englez", "ru": "английский алфавит", "uk": "англійськ"}
        for code, s in self.strings.items():
            with self.subTest(code=code):
                self.assertIn("14", s["hero"]["facts"])
                self.assertIn("32", s["themes"]["notes"]["countries"])
                self.assertEqual(len(s["themes"]["names"]), 16)
                self.assertEqual([item["key"] for item in s["games"]["items"]], ["syllables", "sentences", "pick", "memo", "build", "colouring"])
                self.assertEqual([item["key"] for item in s["colouring"]["items"]], ["letters", "numbers", "shapes", "math"])
                if code in alphabet:
                    self.assertIn(alphabet[code], s["colouring"]["items"][0]["text"].lower())
                    self.assertIn(alphabet[code], s["plans"]["full"]["items"][-1].lower())

