"""Builds the Atlas Hunt pages, atlashunt/index.html and atlashunt/<code>/index.html, with their images and videos
under atlashunt/assets/, from the Atlas Hunt repository's store graphics and preview videos.

Every page shows its own listing's Play screenshots and video. The home-N-<screen>.png shots (taken for this page)
appear as a gallery on a page only when that page's listing has them, each with its caption from the strings. Earth's
card lists the countries with regions of their own from the app's area tree and its names in each language; the City
maps card lists each city's districts and landmarks from its games, named in each language too.

Also the challenge page, atlashunt/challenge/index.html, which a "Challenge a friend" link opens without the app: every
language's text and hero phones, the same pictures as the language's page.
"""
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from assets import Picture
from config import ATLAS_HUNT, LANGS, Lang, challenge_file
from output import app_webp, badge, prune, write_text
from pages import app_icon, language_video, phone_shots, write_page
from render import render_challenge

ASSETS = ATLAS_HUNT.assets
# Picture key: the listing's Play screenshot it shows.
HERO = {"hero_left": "phone-4-flags.png", "hero_centre": "phone-3-game.png", "hero_right": "phone-8-night-sky.png"}
STEPS = {"step_1": "phone-2-europe.png", "step_2": "phone-5-card.png", "step_3": "phone-6-results.png"}
# Picture key: the en-US leaderboard icon that stands for the level (the icons have no text).
LEVELS = {"level_earth": "leaderboard-world-512.png", "level_space": "leaderboard-space-512.png",
          "level_flags": "leaderboard-flags-512.png", "level_currencies": "leaderboard-currencies-512.png",
          "level_shapes": "leaderboard-shapes-512.png", "level_daily": "leaderboard-daily-512.png"}
HOME_SHOT = re.compile(r"home-(\d+)-([a-z0-9-]+)\.png")
THUMB_WIDTHS, LARGE_WIDTHS = (160, 320), (540, 1080)
# Each level's card shows the first of its screens that the page's listing has, a home-N shot before a Play one; the
# listings have no shot of Shapes or the Daily challenge, so their cards have none. In the levels' order.
SHOTS: dict[str, tuple[str, ...]] = {"earth": ("capitals", "europe"), "space": ("jupiter", "space"),
                                     "flags": ("view-answers", "flags"), "currencies": ("currencies",), "shapes": (),
                                     "crossword": ("crossword-solving",), "history": ("history-1816",), "daily": (),
                                     "city-maps": ("new-york",)}
CARD_SHOT = re.compile(r"(home|phone)-\d+-([a-z0-9-]+)\.png")
CARD_WIDTHS = (200, 400)
# In the app's repository: its areas (world, the parts of the world, their countries, ...) and their names by language.
CONTENT = Path("content/content.json")
NAMES = Path("app/src/main/assets/content/names")
# Each language's alphabet, in its order, for sorting names as its readers expect.
LATIN = "abcdefghijklmnopqrstuvwxyz"
ALPHABETS = {"en": LATIN, "it": LATIN, "da": LATIN + "æøå", "ro": "aăâbcdefghiîjklmnopqrsștțuvwxyz",
             "ru": "абвгдеёжзийклмнопрстуфхцчшщъыьэюя", "uk": "абвгґдеєжзиіїйклмнопрстуфхцчшщьюя"}


@dataclass(frozen=True)
class CardShot:
    """A shot shown large in a popover, a level's card or the gallery's: a background image at 1x and 2x, which
    browsers fetch only once the popover is open."""
    screen: str
    large_1x: str
    large_2x: str


@dataclass(frozen=True)
class Group:
    """A part of the world and its countries with regions of their own, named in one language."""
    part: str
    countries: tuple[str, ...]


@dataclass(frozen=True)
class Regions:
    """Earth's countries with regions of their own: how many different ones, and by part of the world."""
    count: int
    groups: tuple[Group, ...]


@dataclass(frozen=True)
class CityGame:
    """A city map's game: its title in the app (boroughs, copenhagen_districts, landmarks), which the City maps card's
    strings name, and its places, named in one language and sorted in it."""
    title: str
    places: tuple[str, ...]


@dataclass(frozen=True)
class City:
    """A city map, named in one language, and its games in the app's order."""
    name: str
    games: tuple[CityGame, ...]


@dataclass(frozen=True)
class Shot(CardShot):
    """A gallery shot: also its thumbnail in the strip."""
    thumb: Picture


def gallery_shots(graphics: Path) -> list[tuple[str, Path]]:
    """The listing's home-N-<screen>.png shots as (screen, file), in N order."""
    found = [(int(match[1]), match[2], path) for path in graphics.glob("home-*.png")
             if (match := HOME_SHOT.fullmatch(path.name))]
    return [(screen, path) for _, screen, path in sorted(found)]


def gallery_problems(repo: Path, strings: dict[str, dict]) -> list[str]:
    """What stops the build in a listing's gallery shots: a home-*.png file not named home-<N>-<screen>.png (it would
    be left out), two shots of the same screen (one would overwrite the other's images), or a screen without a caption
    in that language's strings."""
    errors = []
    for lang in ATLAS_HUNT.langs:
        graphics = ATLAS_HUNT.graphics(repo, lang)
        where = graphics.relative_to(repo).as_posix()
        errors += [f"{where}/{path.name}: name it home-<N>-<screen>.png, <screen> in lowercase letters, digits and "
                   "hyphens" for path in sorted(graphics.glob("home-*.png")) if not HOME_SHOT.fullmatch(path.name)]
        first: dict[str, Path] = {}
        for screen, path in gallery_shots(graphics):
            if screen in first:
                errors.append(f"{where}: {first[screen].name} and {path.name} are the same screen, {screen}")
            first.setdefault(screen, path)
        errors += [f"apps/atlashunt/strings/{lang.code}.toml: no caption for {path.name}"
                   for screen, path in gallery_shots(graphics) if screen not in strings[lang.code]["gallery"]["captions"]]
    return errors


def collation_key(code: str, name: str) -> tuple[int, ...]:
    """Sorts names in the language's alphabetical order: each letter by its place in the language's alphabet, a letter
    outside it (an accented one) as its base letter, anything else after the alphabet. Spaces and punctuation don't
    count."""
    alphabet = ALPHABETS[code]

    def place(letter: str) -> int:
        base = unicodedata.normalize("NFD", letter)[0]
        if letter in alphabet:
            return alphabet.index(letter)
        return alphabet.index(base) if base in alphabet else len(alphabet) + ord(letter)

    return tuple(place(letter) for letter in name.casefold() if letter.isalpha())


def world_parts(repo: Path) -> tuple[dict[str, dict], list[str]]:
    """The app's areas by id, and the ids of the parts of the world in the app's order."""
    areas = {area["id"]: area for area in json.loads((repo / CONTENT).read_text(encoding="utf-8"))["areas"]}
    return areas, areas["world"]["children"]


def regions(repo: Path, code: str) -> Regions:
    """The countries with regions of their own, by part of the world in the app's order, named in the language and
    sorted alphabetically in it. A country in two parts is in both groups and counted once."""
    areas, parts = world_parts(repo)
    names = json.loads((repo / NAMES / f"{code}.json").read_text(encoding="utf-8"))

    def name(area_id: str) -> str:
        return names[areas[area_id]["qid"]]["name"]

    groups = tuple(Group(name(part), tuple(sorted((name(c) for c in areas[part]["children"]),
                                                  key=lambda n: collation_key(code, n)))) for part in parts)
    return Regions(len({c for part in parts for c in areas[part]["children"]}), groups)


def city_games(content: dict) -> list[tuple[dict, list[dict]]]:
    """The app's city maps in its order, each with its games in the app's order."""
    return [(area, [game for game in content.get("games", []) if game["area"] == area["id"]])
            for area in content["areas"] if area.get("city")]


def city_maps(repo: Path, code: str) -> tuple[City, ...]:
    """The city maps with their games' places (a city's districts, its landmarks), named in the language and sorted
    alphabetically in it. A city map inside another's, which the app names alone ("Historical Center"), takes that
    city's name before its own ("Rome: Historical Center")."""
    content = json.loads((repo / CONTENT).read_text(encoding="utf-8"))
    names = json.loads((repo / NAMES / f"{code}.json").read_text(encoding="utf-8"))
    within = {child: area for area in content["areas"] if area.get("city") for child in area.get("children", [])}

    def name(area: dict) -> str:
        own = names[area["qid"]]["name"]
        return f"{name(within[area['id']])}: {own}" if area["id"] in within else own

    def places(game: dict) -> tuple[str, ...]:
        named = (names[qid]["name"] for qid in game["select"]["items"])
        return tuple(sorted(named, key=lambda n: collation_key(code, n)))

    return tuple(City(name(area), tuple(CityGame(game["title"], places(game)) for game in games))
                 for area, games in city_games(content))


def city_problems(repo: Path, strings: dict[str, dict]) -> list[str]:
    """What stops the build in the City maps card's data: a city game whose places the app doesn't list, a city or a
    place without a name in a language, or a game's title the language's card doesn't name. Needs content.json and the
    names files, which regions_problems checks."""
    content = json.loads((repo / CONTENT).read_text(encoding="utf-8"))
    errors = []
    games = [game for _, city in city_games(content) for game in city]
    errors += [f"{CONTENT.as_posix()}: {game['id']} lists no places" for game in games
               if "items" not in game.get("select", {})]
    for lang in LANGS:
        path = NAMES / f"{lang.code}.json"
        names = json.loads((repo / path).read_text(encoding="utf-8"))
        qids = [area["qid"] for area, _ in city_games(content)]
        qids += [qid for game in games for qid in game.get("select", {}).get("items", [])]
        errors += [f"{path.as_posix()}: no name for {qid}" for qid in dict.fromkeys(qids)
                   if "name" not in names.get(qid, {})]
        titles = next((block["cities"] for item in strings[lang.code]["levels"]["items"] for block in item["card"]
                       if "cities" in block), {})
        errors += [f"apps/atlashunt/strings/{lang.code}.toml: the City maps card names no {title}"
                   for title in dict.fromkeys(game["title"] for game in games) if title not in titles]
    return errors


def regions_problems(repo: Path) -> list[str]:
    """What stops the build in the app's data for Earth's card: no area tree, or a language without a names file or
    without a name for a part of the world or one of its countries."""
    if not (repo / CONTENT).is_file():
        return [f"{CONTENT.as_posix()}: missing"]
    areas, parts = world_parts(repo)
    needed = list(dict.fromkeys(area_id for part in parts for area_id in (part, *areas[part]["children"])))
    errors = []
    for lang in LANGS:
        path = NAMES / f"{lang.code}.json"
        if not (repo / path).is_file():
            errors.append(f"{path.as_posix()}: missing")
            continue
        names = json.loads((repo / path).read_text(encoding="utf-8"))
        errors += [f"{path.as_posix()}: no name for {area_id} ({areas[area_id]['qid']})" for area_id in needed
                   if "name" not in names.get(areas[area_id]["qid"], {})]
    return errors


def store_problems(repo: Path, strings: dict[str, dict]) -> list[str]:
    """What stops the build in the Atlas Hunt repository: the gallery's shots and the data of Earth's and the City
    maps' cards."""
    errors = regions_problems(repo)
    return gallery_problems(repo, strings) + errors + ([] if errors else city_problems(repo, strings))


def retina(picture: Picture) -> tuple[str, str]:
    """The 1x and 2x URLs of a WebP set of two widths."""
    return picture.src, picture.srcset.split(", ")[1].split()[0]


def gallery_shot(screen: str, path: Path, folder: str) -> Shot:
    """The strip's thumbnail at 160 and 320 px, and the popover's shot at 540 and 1080 px wide."""
    large = app_webp(ATLAS_HUNT, path, folder, screen, LARGE_WIDTHS)
    return Shot(screen, *retina(large), thumb=app_webp(ATLAS_HUNT, path, folder, screen, THUMB_WIDTHS))


def card_source(graphics: Path, level: str) -> tuple[str, Path] | None:
    """The screen a level's card shows and its file: the first of the level's screens the listing has, as a home-N
    shot or else a Play screenshot; None when it has none of them."""
    found = {(match[1], match[2]): path for path in sorted(graphics.glob("*.png"))
             if (match := CARD_SHOT.fullmatch(path.name))}
    for screen in SHOTS[level]:
        for kind in ("home", "phone"):
            if (kind, screen) in found:
                return screen, found[kind, screen]
    return None


def card_shots(graphics: Path, lang: Lang) -> dict[str, CardShot | None]:
    """Each level's card screenshot in the language, as WebP at 200 and 400 px wide in img/<code>/levels/, or None;
    the folder keeps nothing else."""
    folder = f"img/{lang.code}/levels"
    shots: dict[str, CardShot | None] = {}
    for level in SHOTS:
        source = card_source(graphics, level)
        shots[level] = source and CardShot(source[0], *retina(app_webp(ATLAS_HUNT, source[1], folder, level,
                                                                       CARD_WIDTHS)))
    prune(ASSETS / folder, {ASSETS / folder / f"{level}-{width}.webp" for level, shot in shots.items() if shot
                            for width in CARD_WIDTHS})
    return shots


def build_pages(repo: Path, strings: dict[str, dict], logo: Picture) -> None:
    default = ATLAS_HUNT.graphics(repo, LANGS[0])
    shared = {"icon": app_icon(ATLAS_HUNT, default), "forio": logo}
    for key, name in LEVELS.items():
        shared[key] = app_webp(ATLAS_HUNT, default / name, "img/levels", key.removeprefix("level_"), (64, 128))

    challenge: dict[str, dict[str, Picture]] = {}
    for lang in ATLAS_HUNT.langs:
        graphics = ATLAS_HUNT.graphics(repo, lang)
        pictures = shared | phone_shots(ATLAS_HUNT, graphics, lang, HERO | STEPS) | {"badge": badge(lang)}
        challenge[lang.code] = {key: pictures[key] for key in (*HERO, "badge")}
        gallery = [gallery_shot(screen, path, f"img/{lang.code}/gallery") for screen, path in gallery_shots(graphics)]
        folder = ASSETS / "img" / lang.code / "gallery"
        prune(folder, {folder / f"{shot.screen}-{width}.webp" for shot in gallery
                       for width in THUMB_WIDTHS + LARGE_WIDTHS})
        write_page(ATLAS_HUNT, lang, graphics, strings[lang.code], pictures, gallery=gallery,
                   cards=card_shots(graphics, lang), regions=regions(repo, lang.code),
                   cities=city_maps(repo, lang.code),
                   **language_video(ATLAS_HUNT, ATLAS_HUNT.listing(repo, lang), lang))
    write_text(challenge_file(ATLAS_HUNT), render_challenge(ATLAS_HUNT, strings, shared, challenge))
