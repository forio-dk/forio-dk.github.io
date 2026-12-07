"""The site's Digital Asset Links, /.well-known/assetlinks.json: which apps may open the site's links (Atlas Hunt's
challenge links, /atlashunt/challenge) as App Links. Android fetches it from the domain root."""
import json
import re
import unittest

from config import ROOT

ASSETLINKS = ROOT / ".well-known" / "assetlinks.json"
FINGERPRINT = re.compile(r"[0-9A-F]{2}(:[0-9A-F]{2}){31}")
DEBUG_KEY = "A4:8B:BB:98:FA:57:5F:CC:C0:23:BC:14:D9:C0:3E:91:90:2F:C1:5D:1E:CA:6D:FA:BA:6B:C1:7A:AC:94:67:0C"
# Play app signing (Play Console, App integrity): signs every build installed from Google Play, test tracks included
PLAY_SIGNING_KEY = "60:F4:E8:5A:4E:D9:FD:45:81:D9:BF:D5:5B:7A:E6:53:06:57:9E:2F:B5:00:BA:09:2C:C5:B7:44:19:DC:62:03"
# The upload key (Play Console, App integrity): signs the release builds that go to Play, and any installed by hand
UPLOAD_KEY = "B2:0A:21:44:37:E6:EF:97:86:6C:6A:AA:AD:D2:F1:08:77:EC:E3:3C:6D:E9:36:D7:E4:F1:FA:6A:30:C2:F1:02"


def config_list(key: str) -> list[str]:
    """The items of a top-level list in _config.yml, written one "  - item" per line."""
    items, inside = [], False
    for line in (ROOT / "_config.yml").read_text(encoding="utf-8").splitlines():
        if not line.startswith(" "):
            inside = line.strip() == f"{key}:"
        elif inside and line.strip().startswith("- "):
            items.append(line.strip()[2:].strip())
    return items


class AssetLinksTest(unittest.TestCase):
    def test_atlas_hunt_handles_the_sites_links(self):
        statements = json.loads(ASSETLINKS.read_text(encoding="utf-8"))
        self.assertEqual(len(statements), 1)
        self.assertEqual(statements[0]["relation"], ["delegate_permission/common.handle_all_urls"])
        target = statements[0]["target"]
        self.assertEqual((target["namespace"], target["package_name"]), ("android_app", "dk.forio.atlashunt"))
        for key in (DEBUG_KEY, PLAY_SIGNING_KEY, UPLOAD_KEY):
            with self.subTest(key=key):
                self.assertIn(key, target["sha256_cert_fingerprints"])

    def test_fingerprints_are_sha256(self):
        # Android compares the colon-separated upper-case hex of the signing certificate's SHA-256 digest.
        fingerprints = json.loads(ASSETLINKS.read_text(encoding="utf-8"))[0]["target"]["sha256_cert_fingerprints"]
        self.assertEqual(len(fingerprints), len(set(fingerprints)))
        for fingerprint in fingerprints:
            with self.subTest(fingerprint=fingerprint):
                self.assertRegex(fingerprint, f"^{FINGERPRINT.pattern}$")

    def test_jekyll_publishes_it(self):
        # Jekyll skips folders starting with a dot unless _config.yml includes them.
        self.assertIn(".well-known", config_list("include"))
        self.assertNotIn(".well-known", config_list("exclude"))

    def test_config_list(self):
        self.assertEqual(config_list("exclude"), ["_build/", "docs/", "CLAUDE.md"])
