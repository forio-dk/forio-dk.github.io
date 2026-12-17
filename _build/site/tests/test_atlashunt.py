import json
import tempfile
import unittest
from functools import partial
from pathlib import Path

from assets import Picture
from atlashunt import (CONTENT, NAMES, SHOTS, City, CityGame, Group, Regions, card_source, city_maps, city_problems,
                       collation_key, gallery_problems, gallery_shots, regions, regions_problems, retina)
from config import ATLAS_HUNT, LANGS
from output import prune
from strings import load_strings

STRINGS = load_strings([lang.code for lang in LANGS], ATLAS_HUNT.strings)


def temporary_folder(test: unittest.TestCase) -> Path:
    folder = tempfile.TemporaryDirectory()
    test.addCleanup(folder.cleanup)
    return Path(folder.name)


def touch(folder: Path, *names: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        (folder / name).write_bytes(b"")


AREAS = [{"id": "world", "qid": "Q2", "children": ["europe", "asia"]},
         {"id": "europe", "qid": "Q46", "children": ["germany", "russia"]},
         {"id": "asia", "qid": "Q48", "children": ["russia", "japan"]},
         {"id": "germany", "qid": "Q183", "children": []},
         {"id": "russia", "qid": "Q159", "children": []},
         {"id": "japan", "qid": "Q17", "children": []}]
AREA_NAMES = {"Q46": "Europe", "Q48": "Asia", "Q183": "Germany", "Q159": "Russia", "Q17": "Japan"}


def fake_atlas_content(repo: Path, names: dict[str, dict[str, str]] | None = None) -> None:
    """The app's area tree (Russia in both Europe and Asia) and a names file per language, English's names unless
    names gives a language its own."""
    (repo / CONTENT).parent.mkdir(parents=True, exist_ok=True)
    (repo / CONTENT).write_text(json.dumps({"areas": AREAS}), encoding="utf-8")
    (repo / NAMES).mkdir(parents=True, exist_ok=True)
    for lang in LANGS:
        own = (names or {}).get(lang.code, AREA_NAMES)
        (repo / NAMES / f"{lang.code}.json").write_text(
            json.dumps({qid: {"name": name} for qid, name in own.items()}, ensure_ascii=False), encoding="utf-8")


def drop_name(repo: Path, code: str, qid: str) -> None:
    path = repo / NAMES / f"{code}.json"
    names = json.loads(path.read_text(encoding="utf-8"))
    del names[qid]
    path.write_text(json.dumps(names, ensure_ascii=False), encoding="utf-8")


class RegionsTest(unittest.TestCase):
    def test_groups_and_count(self):
        # Russia is in both parts, as in the app, and counted once.
        repo = temporary_folder(self)
        fake_atlas_content(repo)
        self.assertEqual(regions(repo, "en"), Regions(3, (Group("Europe", ("Germany", "Russia")),
                                                          Group("Asia", ("Japan", "Russia")))))

    def test_names_in_the_language(self):
        repo = temporary_folder(self)
        fake_atlas_content(repo, {"da": {"Q46": "Europa", "Q48": "Asien", "Q183": "Tyskland", "Q159": "Rusland",
                                         "Q17": "Japan"}})
        self.assertEqual(regions(repo, "da"), Regions(3, (Group("Europa", ("Rusland", "Tyskland")),
                                                          Group("Asien", ("Japan", "Rusland")))))

    def test_danish_order(self):
        self.assertEqual(sorted(["Åland", "Østrig", "Zambia", "Ægypten", "Danmark"], key=partial(collation_key, "da")),
                         ["Danmark", "Zambia", "Ægypten", "Østrig", "Åland"])

    def test_ukrainian_order(self):
        names = ["Китай", "Італія", "Єгипет", "Естонія", "Індія", "Ґамбія", "Гана"]
        self.assertEqual(sorted(names, key=partial(collation_key, "uk")),
                         ["Гана", "Ґамбія", "Естонія", "Єгипет", "Індія", "Італія", "Китай"])

    def test_romanian_order(self):
        names = ["Țările de Jos", "Turcia", "Statele Unite", "Spania", "Șri Lanka"]
        self.assertEqual(sorted(names, key=partial(collation_key, "ro")),
                         ["Spania", "Statele Unite", "Șri Lanka", "Turcia", "Țările de Jos"])

    def test_accents_sort_with_their_letter(self):
        self.assertEqual(sorted(["Cuba", "Côte d'Ivoire", "Comoros"], key=partial(collation_key, "en")),
                         ["Comoros", "Côte d'Ivoire", "Cuba"])


class RegionsProblemsTest(unittest.TestCase):
    def setUp(self):
        self.repo = temporary_folder(self)
        fake_atlas_content(self.repo)

    def test_fine(self):
        self.assertEqual(regions_problems(self.repo), [])

    def test_missing_content(self):
        (self.repo / CONTENT).unlink()
        self.assertEqual(regions_problems(self.repo), ["content/content.json: missing"])

    def test_missing_names_file(self):
        (self.repo / NAMES / "uk.json").unlink()
        self.assertEqual(regions_problems(self.repo), ["app/src/main/assets/content/names/uk.json: missing"])

    def test_missing_name(self):
        drop_name(self.repo, "da", "Q17")
        self.assertEqual(regions_problems(self.repo),
                         ["app/src/main/assets/content/names/da.json: no name for japan (Q17)"])

    def test_missing_part_name(self):
        drop_name(self.repo, "it", "Q48")
        self.assertEqual(regions_problems(self.repo),
                         ["app/src/main/assets/content/names/it.json: no name for asia (Q48)"])


CITY_AREAS = [{"id": "copenhagen", "qid": "Q1748", "city": True, "children": []},
              {"id": "new-york-city", "qid": "Q60", "city": True, "children": []}]
CITY_GAMES = [{"id": "copenhagen-divisions", "area": "copenhagen", "title": "copenhagen_districts",
               "select": {"items": ["Q308345", "Q367402"]}},
              {"id": "copenhagen-landmarks", "area": "copenhagen", "title": "landmarks",
               "select": {"items": ["Q33003", "Q214619"]}},
              {"id": "new-york-city-divisions", "area": "new-york-city", "title": "boroughs",
               "select": {"items": ["Q11299", "Q18419"]}},
              {"id": "germany-cities", "area": "germany", "title": "cities", "select": {"items": ["Q64"]}}]
CITY_NAMES = {"Q1748": "Copenhagen", "Q60": "New York City", "Q308345": "Østerbro", "Q367402": "Indre By",
              "Q33003": "Tivoli Gardens", "Q214619": "Amalienborg", "Q11299": "Manhattan", "Q18419": "Brooklyn",
              "Q64": "Berlin"}


def fake_city_content(repo: Path, names: dict[str, dict[str, str]] | None = None) -> None:
    """Two city maps after the area tree, their games and a country's, and the names in every language."""
    fake_atlas_content(repo, {code: AREA_NAMES | CITY_NAMES | (names or {}).get(code, {}) for code in
                              (lang.code for lang in LANGS)})
    (repo / CONTENT).write_text(json.dumps({"areas": AREAS + CITY_AREAS, "games": CITY_GAMES}), encoding="utf-8")


class CityMapsTest(unittest.TestCase):
    def test_cities_and_their_games(self):
        # The app's order of cities and games; each game's places sorted in the language; a country's game left out.
        repo = temporary_folder(self)
        fake_city_content(repo)
        self.assertEqual(city_maps(repo, "en"), (
            City("Copenhagen", (CityGame("copenhagen_districts", ("Indre By", "Østerbro")),
                                CityGame("landmarks", ("Amalienborg", "Tivoli Gardens")))),
            City("New York City", (CityGame("boroughs", ("Brooklyn", "Manhattan")),))))

    def test_names_in_the_language(self):
        repo = temporary_folder(self)
        fake_city_content(repo, {"da": {"Q1748": "København", "Q33003": "Tivoli", "Q214619": "Amalienborg Slot"}})
        self.assertEqual(city_maps(repo, "da")[0].name, "København")
        self.assertEqual(city_maps(repo, "da")[0].games[1].places, ("Amalienborg Slot", "Tivoli"))

    def test_a_city_map_inside_another_takes_its_name(self):
        # As Rome's Historical Center opens from Rome's map, which the app names "Historical Center" alone.
        repo = temporary_folder(self)
        fake_city_content(repo, {"da": {"Q1748": "København"}})
        content = json.loads((repo / CONTENT).read_text(encoding="utf-8"))
        content["areas"][-2]["children"] = ["indre-by"]
        content["areas"].insert(-1, {"id": "indre-by", "qid": "Q367402", "city": True, "children": []})
        content["games"].append({"id": "indre-by-landmarks", "area": "indre-by", "title": "landmarks",
                                 "select": {"items": ["Q33003"]}})
        (repo / CONTENT).write_text(json.dumps(content), encoding="utf-8")
        self.assertEqual([city.name for city in city_maps(repo, "en")],
                         ["Copenhagen", "Copenhagen: Indre By", "New York City"])
        self.assertEqual(city_maps(repo, "da")[1], City("København: Indre By",
                                                        (CityGame("landmarks", ("Tivoli Gardens",)),)))

    def test_no_cities(self):
        repo = temporary_folder(self)
        fake_atlas_content(repo)
        self.assertEqual(city_maps(repo, "en"), ())


class CityProblemsTest(unittest.TestCase):
    def setUp(self):
        self.repo = temporary_folder(self)
        fake_city_content(self.repo)

    def test_fine(self):
        self.assertEqual(city_problems(self.repo, STRINGS), [])

    def test_missing_place_name(self):
        drop_name(self.repo, "ro", "Q214619")
        self.assertEqual(city_problems(self.repo, STRINGS),
                         ["app/src/main/assets/content/names/ro.json: no name for Q214619"])

    def test_missing_city_name(self):
        drop_name(self.repo, "uk", "Q60")
        self.assertEqual(city_problems(self.repo, STRINGS),
                         ["app/src/main/assets/content/names/uk.json: no name for Q60"])

    def test_places_not_listed(self):
        content = json.loads((self.repo / CONTENT).read_text(encoding="utf-8"))
        del content["games"][2]["select"]["items"]
        (self.repo / CONTENT).write_text(json.dumps(content), encoding="utf-8")
        self.assertEqual(city_problems(self.repo, STRINGS),
                         ["content/content.json: new-york-city-divisions lists no places"])

    def test_title_without_string(self):
        content = json.loads((self.repo / CONTENT).read_text(encoding="utf-8"))
        content["games"][2]["title"] = "districts"
        (self.repo / CONTENT).write_text(json.dumps(content), encoding="utf-8")
        self.assertEqual(city_problems(self.repo, STRINGS),
                         [f"apps/atlashunt/strings/{lang.code}.toml: the City maps card names no districts"
                          for lang in LANGS])


class CardSourceTest(unittest.TestCase):
    def graphics(self, *names: str) -> Path:
        folder = temporary_folder(self)
        touch(folder, *names)
        return folder

    def test_home_before_phone(self):
        g = self.graphics("home-3-capitals.png", "phone-2-europe.png")
        self.assertEqual(card_source(g, "earth"), ("capitals", g / "home-3-capitals.png"))

    def test_phone_when_no_home(self):
        g = self.graphics("phone-2-europe.png")
        self.assertEqual(card_source(g, "earth"), ("europe", g / "phone-2-europe.png"))

    def test_screen_order_first(self):
        g = self.graphics("phone-4-flags.png", "home-14-view-answers.png")
        self.assertEqual(card_source(g, "flags"), ("view-answers", g / "home-14-view-answers.png"))

    def test_screen_order_before_home(self):
        # The level's first screen wins even as a Play screenshot over its second as a shot taken for the page.
        g = self.graphics("home-9-europe.png", "phone-3-capitals.png")
        self.assertEqual(card_source(g, "earth"), ("capitals", g / "phone-3-capitals.png"))

    def test_none(self):
        self.assertIsNone(card_source(self.graphics("phone-2-europe.png"), "history"))

    def test_misnamed_ignored(self):
        self.assertIsNone(card_source(self.graphics("home-x-capitals.png", "phone-2-Europe.png"), "earth"))

    def test_every_level_has_screens(self):
        # In the levels' order; Shapes has none, as the listings have no shot of it.
        self.assertEqual(list(SHOTS), ["earth", "space", "flags", "currencies", "shapes", "crossword", "history", "daily",
                                       "city-maps"])
        self.assertEqual([level for level, screens in SHOTS.items() if not screens], ["shapes", "daily"])

    def test_retina(self):
        picture = Picture("/a/earth-200.webp", "/a/earth-200.webp 200w, /a/earth-400.webp 400w", 200, 356)
        self.assertEqual(retina(picture), ("/a/earth-200.webp", "/a/earth-400.webp"))


class GalleryShotsTest(unittest.TestCase):
    def test_gallery_order(self):
        folder = temporary_folder(self)
        touch(folder, "home-10-b.png", "home-9-a.png", "home-2-c.png", "phone-1-x.png", "notes.txt")
        self.assertEqual(gallery_shots(folder),
                         [("c", folder / "home-2-c.png"), ("a", folder / "home-9-a.png"),
                          ("b", folder / "home-10-b.png")])

    def test_no_shots(self):
        folder = temporary_folder(self)
        touch(folder, "phone-1-x.png")
        self.assertEqual(gallery_shots(folder), [])


class GalleryProblemsTest(unittest.TestCase):
    def repo(self, *names: str) -> Path:
        repo = temporary_folder(self)
        for lang in LANGS:
            touch(repo / "docs" / "listings" / lang.listing / "graphics")
        touch(repo / "docs" / "listings" / "en-US" / "graphics", *names)
        return repo

    def test_shot_without_caption(self):
        repo = self.repo("home-1-explore-names.png", "home-16-oceans.png")
        self.assertEqual(gallery_problems(repo, STRINGS),
                         ["apps/atlashunt/strings/en.toml: no caption for home-16-oceans.png"])

    def test_captioned_shots(self):
        self.assertEqual(gallery_problems(self.repo("home-1-explore-names.png", "home-15-dark.png"), STRINGS), [])

    def test_misnamed_shots(self):
        repo = self.repo("home-1-explore-names.png", "home-16-Oceans.png", "home-17_seas.png", "home-x-seas.png")
        self.assertEqual(gallery_problems(repo, STRINGS),
                         [f"docs/listings/en-US/graphics/{name}: name it home-<N>-<screen>.png, <screen> in lowercase "
                          "letters, digits and hyphens" for name in ("home-16-Oceans.png", "home-17_seas.png",
                                                                     "home-x-seas.png")])

    def test_duplicate_screens(self):
        repo = self.repo("home-1-dark.png", "home-15-dark.png")
        self.assertEqual(gallery_problems(repo, STRINGS),
                         ["docs/listings/en-US/graphics: home-1-dark.png and home-15-dark.png are the same screen, dark"])


class PruneTest(unittest.TestCase):
    def test_removes_only_what_the_build_did_not_write(self):
        folder = temporary_folder(self)
        touch(folder, "a-160.webp", "old-160.webp", "old-320.webp")
        prune(folder, {folder / "a-160.webp"})
        self.assertEqual(sorted(path.name for path in folder.iterdir()), ["a-160.webp"])

    def test_missing_folder(self):
        prune(temporary_folder(self) / "none", set())
