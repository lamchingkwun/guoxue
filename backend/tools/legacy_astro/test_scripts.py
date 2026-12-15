"""CLI error contract, and script <-> reference consistency.

Run the whole suite with:

    python -m pytest backend/tools/legacy_astro

Reference-consistency tests exist because a drifted card name or decan makes the
reading model cite the wrong page -- a silent, plausible-looking wrong answer.
"""

from __future__ import annotations

import json
import re
import subprocess
import unittest
from tempfile import TemporaryDirectory
from contextlib import contextmanager
from pathlib import Path

from _correspondences import correspondence
from _tarot_common import DECK
from _test_support import GUIDE, REFERENCES, SCRIPTS_DIR, run_script as _run


# ==========================================================================
# CLI contract: errors are loud, parseable and non-zero
# ==========================================================================

class TestErrorPaths(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory(prefix="astro-cli-")
        self.addCleanup(folder.cleanup)
        self.inputs = Path(folder.name)

    def _assert_error(self, result: subprocess.CompletedProcess):
        self.assertNotEqual(result.returncode, 0)
        payload = json.loads(result.stdout)
        self.assertIn("error", payload)
        self.assertTrue(result.stderr.strip())

    def test_bad_date_format(self):
        self._assert_error(_run("natal_chart.py", "1988-13-45", "--json"))

    def test_bad_time_format(self):
        self._assert_error(_run("natal_chart.py", "1988-06-15", "--time", "25:99", "--json"))

    def test_unknown_timezone(self):
        self._assert_error(_run("natal_chart.py", "1988-06-15", "--time", "07:30",
                                "--lat", "39.9", "--lon", "116.4", "--tz", "Mars/Olympus", "--json"))

    def test_partial_coordinates_rejected(self):
        self._assert_error(_run("natal_chart.py", "1988-06-15", "--lat", "39.9", "--json"))

    def test_missing_natal_file(self):
        self._assert_error(_run("transit.py", "--natal", "/nonexistent.json",
                                "--date", "2026-07-10", "--json"))

    def test_unknown_card_token(self):
        self._assert_error(_run("tarot_astro_link.py", "wands-11", "--json"))

    def test_lone_timezone_is_rejected_not_silently_dropped(self):
        """--tz alone used to be discarded, then warn '无时区' -- a false statement
        about input the user supplied, shifting the chart by up to 14 hours."""
        self._assert_error(_run("natal_chart.py", "1988-06-15", "--time", "07:30",
                                "--tz", "Asia/Shanghai", "--json"))

    def test_wrong_file_to_chart_fails_loudly_not_as_zero_resonance(self):
        """A wrong --chart must not look like the honest 'no contact' result."""
        not_a_chart = self.inputs / "_test_notachart.json"
        not_a_chart.write_text(json.dumps({"jd_ut": 2451545.0, "transiting_planets": {}}),
                               encoding="utf-8")
        try:
            self._assert_error(_run("tarot_astro_link.py", "major-16",
                                    "--chart", str(not_a_chart), "--json"))
            self._assert_error(_run("solar_arc.py", "--natal", str(not_a_chart),
                                    "--date", "2026-07-10", "--json"))
            self._assert_error(_run("dignities.py", "--natal", str(not_a_chart), "--json"))
        finally:
            not_a_chart.unlink(missing_ok=True)

    def test_chart_missing_a_classical_planet_is_rejected(self):
        natal = _run("natal_chart.py", "1988-06-15", "--time", "07:30", "--lat", "39.9",
                     "--lon", "116.4", "--tz", "Asia/Shanghai", "--json")
        chart = json.loads(natal.stdout)
        del chart["planets"]["Saturn"]
        path = self.inputs / "_test_nosaturn.json"
        path.write_text(json.dumps(chart), encoding="utf-8")
        try:
            self._assert_error(_run("dignities.py", "--natal", str(path), "--json"))
        finally:
            path.unlink(missing_ok=True)

    def test_empty_spread_is_distinguished_from_missing_field(self):
        empty = self.inputs / "_test_empty.json"
        empty.write_text(json.dumps({"cards": []}), encoding="utf-8")
        try:
            result = _run("tally.py", "--spread", str(empty), "--json")
            self._assert_error(result)
            self.assertIn("一张牌也没有", json.loads(result.stdout)["error"])
        finally:
            empty.unlink(missing_ok=True)

    def test_geocode_rejects_result_without_coordinates(self):
        from geocode import _to_place
        with self.assertRaises(RuntimeError):
            _to_place({"name": "Nowhere", "timezone": "UTC"})

    def test_solar_arc_before_birth_is_rejected(self):
        natal = _run("natal_chart.py", "1988-06-15", "--time", "07:30", "--lat", "39.9",
                     "--lon", "116.4", "--tz", "Asia/Shanghai", "--json")
        self.assertEqual(natal.returncode, 0)
        chart = self.inputs / "_test_natal.json"
        chart.write_text(natal.stdout, encoding="utf-8")
        try:
            self._assert_error(_run("solar_arc.py", "--natal", str(chart),
                                    "--date", "1980-01-01", "--json"))
        finally:
            chart.unlink(missing_ok=True)


# ==========================================================================
# Geocoding: the variant ladder and the Photon fallback.
# Open-Meteo's Chinese alias index is inconsistent -- "扬州" misses where
# "扬州市" hits, and "苏州" hits where "苏州市" misses -- so the ladder tries
# both spellings. Every test here stubs the network seam; none reaches out.
# ==========================================================================

class TestGeocodeVariants(unittest.TestCase):
    def test_bare_name_gains_administrative_suffixes(self):
        import geocode
        self.assertEqual(geocode._query_variants("扬州"),
                         ["扬州", "扬州市", "扬州区", "扬州县"])

    def test_suffixed_name_also_tries_the_bare_form(self):
        import geocode
        self.assertEqual(geocode._query_variants("扬州市"), ["扬州市", "扬州"])
        self.assertEqual(geocode._query_variants("海淀区"), ["海淀区", "海淀"])

    def test_longest_suffix_wins_over_its_own_tail(self):
        # "自治州" must be stripped whole; matching the trailing "州" would
        # leave "西双版纳自治", which is not a place.
        import geocode
        self.assertEqual(geocode._query_variants("西双版纳自治州")[1], "西双版纳")

    def test_variants_are_deduplicated_and_capped(self):
        import geocode
        variants = geocode._query_variants("扬州")
        self.assertEqual(len(variants), len(set(variants)))
        self.assertLessEqual(len(variants), geocode._MAX_VARIANTS)

    def test_raw_query_leads_so_working_names_cannot_regress(self):
        """A name that resolves today must resolve identically, in one call."""
        import geocode
        calls: list[str] = []

        def stub(url, params):
            calls.append(params.get("name"))
            return {"results": [{"name": "苏州", "latitude": 31.3, "longitude": 120.6,
                                 "timezone": "Asia/Shanghai", "country": "中国",
                                 "population": 6715559}]}

        with _stub_network(stub):
            found = geocode.geocode("苏州")

        self.assertEqual(calls, ["苏州"])  # no extra spellings were tried
        self.assertEqual(found["matched_query"], "苏州")
        self.assertEqual(found["warnings"], [])  # and the user is not nagged

    def test_ladder_rescues_a_name_open_meteo_indexes_only_with_a_suffix(self):
        """The 扬州 bug: bare name empty, 扬州市 hits, and we say so."""
        import geocode

        def stub(url, params):
            if params.get("name") == "扬州市":
                return {"results": [{"name": "扬州市", "latitude": 32.39722,
                                     "longitude": 119.43583, "timezone": "Asia/Shanghai",
                                     "admin1": "江苏", "country": "中国",
                                     "population": 1584237}]}
            return {"results": []}

        with _stub_network(stub):
            found = geocode.geocode("扬州")

        self.assertEqual(found["matched_query"], "扬州市")
        self.assertEqual(found["geocoder"], "open-meteo")
        self.assertAlmostEqual(found["lat"], 32.39722)
        self.assertTrue(any("扬州市" in w for w in found["warnings"]),
                        "a rewritten query must be disclosed, not applied silently")

    def test_candidates_are_ranked_by_population(self):
        """Open-Meteo returns namesakes unranked; the city must beat the hamlet."""
        import geocode

        def stub(url, params):
            return {"results": [
                {"name": "北京", "admin1": "重庆市", "latitude": 29.0, "longitude": 107.0,
                 "timezone": "Asia/Shanghai", "population": 0},
                {"name": "北京", "admin1": "北京市", "latitude": 39.9075, "longitude": 116.39723,
                 "timezone": "Asia/Shanghai", "population": 18960744},
            ]}

        with _stub_network(stub):
            found = geocode.geocode("北京")

        self.assertEqual(found["admin1"], "北京市")
        self.assertAlmostEqual(found["lat"], 39.9075)

    def test_population_zero_hit_defers_to_photon(self):
        """The 昆山 case.

        Open-Meteo's index has no Jiangsu 昆山 at all -- only pop=0 namesake
        hamlets in Fujian. Accepting one would put the birthplace ~1000km away
        in the wrong province, so a populationless hit must yield to Photon,
        which does know the city.
        """
        import geocode

        def stub(url, params):
            if url == geocode._GEOCODE_ENDPOINT:
                return {"results": [{"name": "昆山", "admin1": "福建省", "latitude": 25.73,
                                     "longitude": 117.94, "timezone": "Asia/Shanghai",
                                     "population": 0}]}
            if url == geocode._PHOTON_ENDPOINT:
                return {"features": [{"geometry": {"coordinates": [120.9764683, 31.3869323]},
                                      "properties": {"name": "昆山市", "state": "江苏省",
                                                     "osm_key": "place"}}]}
            return {"timezone": "Asia/Shanghai"}

        with _stub_network(stub):
            found = geocode.geocode("昆山")

        self.assertEqual(found["geocoder"], "photon")
        self.assertAlmostEqual(found["lat"], 31.3869323)  # Jiangsu, not Fujian
        self.assertTrue(any("同名小地名" in w for w in found["warnings"]))

    def test_populationless_hit_is_still_used_when_photon_also_fails(self):
        """A weak hit beats no hit -- but it must be flagged, never passed off as solid."""
        import geocode

        def stub(url, params):
            if url == geocode._GEOCODE_ENDPOINT:
                return {"results": [{"name": "昆山", "admin1": "福建省", "latitude": 25.73,
                                     "longitude": 117.94, "timezone": "Asia/Shanghai",
                                     "population": 0}]}
            raise RuntimeError("photon down")

        with _stub_network(stub):
            found = geocode.geocode("昆山")

        self.assertEqual(found["geocoder"], "open-meteo")
        self.assertTrue(any("同名小地名" in w for w in found["warnings"]))

    def test_photon_prefers_the_settlement_over_its_railway_station(self):
        import geocode
        ranked = sorted([
            {"properties": {"name": "扬州站", "osm_key": "railway", "osm_value": "station"}},
            {"properties": {"name": "扬州市", "osm_key": "place", "osm_value": "city"}},
        ], key=geocode._photon_rank)
        self.assertEqual(ranked[0]["properties"]["name"], "扬州市")

    def test_photon_prefers_a_city_over_a_village_of_the_same_name(self):
        import geocode
        ranked = sorted([
            {"properties": {"name": "昆山村", "osm_key": "place", "osm_value": "village"}},
            {"properties": {"name": "昆山市", "osm_key": "place", "osm_value": "city"}},
        ], key=geocode._photon_rank)
        self.assertEqual(ranked[0]["properties"]["name"], "昆山市")

    def test_photon_coordinates_are_lon_lat_not_lat_lon(self):
        # GeoJSON order. Reversed, this drops 扬州 into the Indian Ocean.
        import geocode
        place = geocode._photon_to_place({
            "geometry": {"coordinates": [119.4, 32.4]},
            "properties": {"name": "扬州", "state": "江苏省", "country": "中国"},
        })
        self.assertAlmostEqual(place["lat"], 32.4)
        self.assertAlmostEqual(place["lon"], 119.4)

    def test_photon_takes_over_when_every_open_meteo_variant_misses(self):
        import geocode

        def stub(url, params):
            if url == geocode._GEOCODE_ENDPOINT:
                return {"results": []}
            if url == geocode._PHOTON_ENDPOINT:
                return {"features": [{"geometry": {"coordinates": [119.4, 32.4]},
                                      "properties": {"name": "文昌阁", "city": "扬州市"}}]}
            return {"timezone": "Asia/Shanghai"}  # forecast timezone=auto

        with _stub_network(stub):
            found = geocode.geocode("文昌阁")

        self.assertEqual(found["geocoder"], "photon")
        self.assertEqual(found["timezone"], "Asia/Shanghai")
        self.assertTrue(any("模糊匹配" in w for w in found["warnings"]))

    def test_out_of_range_coordinates_are_rejected_not_returned(self):
        import geocode
        with self.assertRaises(RuntimeError):
            geocode._to_place({"name": "Nowhere", "latitude": 999, "longitude": 0,
                               "timezone": "UTC"})

    def test_error_names_every_source_tried(self):
        import geocode

        def stub(url, params):
            return {"results": [], "features": []}

        with _stub_network(stub), self.assertRaises(RuntimeError) as caught:
            geocode.geocode("这不是一个地名")

        message = str(caught.exception)
        self.assertIn("open-meteo", message)
        self.assertIn("photon", message)


@contextmanager
def _stub_network(handler):
    """Swap geocode's single network seam for `handler`. Nothing else does I/O."""
    import geocode
    original = geocode._get_json
    geocode._get_json = handler
    try:
        yield
    finally:
        geocode._get_json = original


# ==========================================================================
# Script <-> reference consistency.
# A drifted card name makes the reading model cite the wrong page.
# ==========================================================================

class TestReferenceConsistency(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.golden_dawn = REFERENCES / "correspondences" / "golden-dawn.md"

    def test_references_directory_exists(self):
        self.assertTrue(REFERENCES.is_dir(), "knowledge_base/astrology_tarot/ is missing")

    def test_every_card_name_appears_in_some_reference(self):
        pages = list(REFERENCES.rglob("*.md")) if REFERENCES.is_dir() else []
        if not pages:
            self.skipTest("references not written yet")
        corpus = "\n".join(path.read_text(encoding="utf-8") for path in pages)
        missing = [card["name_zh"] for card in DECK if card["name_zh"] not in corpus]
        self.assertEqual(missing, [], f"cards absent from references: {missing}")

    def test_golden_dawn_decan_table_matches_derived_table(self):
        if not self.golden_dawn.exists():
            self.skipTest("golden-dawn.md not written yet")
        text = self.golden_dawn.read_text(encoding="utf-8")
        rows = re.findall(
            r"^\|\s*(\S+?)\s+(\d+) of (\w+)\s*\|\s*(\S+?)\s*(\d+)°–(\d+)°\s*\|\s*(\S+?)\s+\w+\s*\|",
            text, re.M)
        self.assertEqual(len(rows), 36,
                         f"expected 36 decan rows in golden-dawn.md, found {len(rows)}")

        suits = {"Wands": "wands", "Cups": "cups", "Swords": "swords",
                 "Disks": "pentacles", "Pentacles": "pentacles"}
        for _zh, number, suit_en, sign, start, _end, ruler in rows:
            card_id = f"{suits[suit_en]}-{int(number):02d}"
            derived = correspondence(card_id)
            with self.subTest(card=card_id):
                self.assertEqual(derived["sign"], sign)
                self.assertEqual(derived["start_deg"], float(start))
                self.assertEqual(derived["ruler"], ruler)

    def test_reference_files_have_purpose_headers(self):
        pages = list(REFERENCES.rglob("*.md")) if REFERENCES.is_dir() else []
        if not pages:
            self.skipTest("references not written yet")
        for path in pages:
            with self.subTest(reference=path.name):
                self.assertRegex(path.read_text(encoding="utf-8")[:600],
                                 r"(?m)^> (?:用途|说明|\*\*典籍说明\*\*)：\S+")

    def test_exaltation_degrees_agree_with_dignities_reference(self):
        page = REFERENCES / "astrology" / "dignities.md"
        if not page.exists():
            self.skipTest("dignities.md not written yet")
        from _astro_core import SIGNS
        from _dignities import EXALTATION

        text = page.read_text(encoding="utf-8")
        for sign_index, (_planet, degree) in EXALTATION.items():
            sign = SIGNS[sign_index][:2]      # 白羊座 -> 白羊
            rows = [line for line in text.splitlines()
                    if line.startswith("|") and sign in line]
            with self.subTest(sign=sign):
                self.assertTrue(rows, f"no table row for {sign}")
                self.assertTrue(any(f"{int(degree)}°" in row for row in rows),
                                f"{sign} exaltation degree {int(degree)}° missing")

    def test_faces_table_agrees_with_decan_table_across_files(self):
        """The astrological 'faces' and the tarot decans are the same Chaldean
        cycle. They live in two different reference files; they must not drift."""
        dignities = REFERENCES / "astrology" / "dignities.md"
        golden_dawn = REFERENCES / "correspondences" / "golden-dawn.md"
        if not (dignities.exists() and golden_dawn.exists()):
            self.skipTest("references not written yet")

        from _dignities import face_ruler

        signs = ("白羊", "金牛", "双子", "巨蟹", "狮子", "处女",
                 "天秤", "天蝎", "射手", "摩羯", "水瓶", "双鱼")
        zh = {"Sun": "太阳", "Moon": "月亮", "Mercury": "水星", "Venus": "金星",
              "Mars": "火星", "Jupiter": "木星", "Saturn": "土星"}

        rows = re.findall(
            r"^\|\s*\S+\s+\d+ of \w+\s*\|\s*(\S+?)\s*(\d+)°–\d+°\s*\|\s*(\S+?)\s+\w+\s*\|",
            golden_dawn.read_text(encoding="utf-8"), re.M)
        self.assertEqual(len(rows), 36)

        for sign, start, ruler in rows:
            index, decan = signs.index(sign), int(start) // 10
            with self.subTest(sign=sign, decan=decan):
                self.assertEqual(ruler, zh[face_ruler(index, decan * 10 + 5)])

    def test_traditional_orb_table_matches_the_code(self):
        """`aspects.md` once listed moieties at double the code's values, and its
        own worked example contradicted its own table. Pin the table to _MOIETIES."""
        page = REFERENCES / "astrology" / "aspects.md"
        if not page.exists():
            self.skipTest("aspects.md not written yet")

        from _aspects import _MOIETIES

        text = page.read_text(encoding="utf-8")
        for planet, symbol in (("Sun", "☉"), ("Moon", "☽"), ("Mercury", "☿"),
                               ("Venus", "♀"), ("Mars", "♂"), ("Jupiter", "♃"),
                               ("Saturn", "♄")):
            moiety = _MOIETIES[planet]
            # 6.0 may legitimately be written "6°" or "6.0°"
            spellings = {f"{moiety:g}°", f"{moiety:.1f}°"}
            row = [line for line in text.splitlines()
                   if line.startswith("|") and symbol in line]
            with self.subTest(planet=planet):
                self.assertTrue(row, f"no orb row for {planet}")
                self.assertTrue(
                    any(spelling in line for line in row for spelling in spellings),
                    f"{planet} moiety {sorted(spellings)} absent from aspects.md")

    def test_composite_degenerate_branch_is_documented_correctly(self):
        """The doc must name the branch the code actually takes (A-90, not A+90)."""
        page = REFERENCES / "astrology" / "synastry.md"
        if not page.exists():
            self.skipTest("synastry.md not written yet")

        from _astro_core import circular_midpoint, norm360

        # Establish the truth from the code, then assert the doc agrees.
        self.assertAlmostEqual(circular_midpoint(0.0, 180.0), norm360(0.0 - 90.0),
                               places=9)
        text = page.read_text(encoding="utf-8")
        self.assertIn("A−90", text)
        self.assertNotIn("取 A+90", text)

    def test_guide_documents_every_script(self):
        guide = GUIDE
        self.assertTrue(guide.exists())
        text = guide.read_text(encoding="utf-8")
        public = [p.name for p in SCRIPTS_DIR.glob("*.py")
                  if not p.name.startswith("_")]
        missing = [name for name in public if name not in text]
        self.assertEqual(missing, [], f"README.md does not mention: {missing}")

    def test_guide_references_only_files_that_exist(self):
        guide = GUIDE
        text = guide.read_text(encoding="utf-8")
        cited = set(re.findall(r"\(\.\./\.\./\.\./knowledge_base/astrology_tarot/([\w\-/]+\.md)\)", text))
        self.assertTrue(cited, "README.md should link to the current knowledge base")
        missing = sorted(name for name in cited if not (REFERENCES / name).exists())
        self.assertEqual(missing, [], f"README.md cites missing references: {missing}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
