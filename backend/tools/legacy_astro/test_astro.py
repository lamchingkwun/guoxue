"""Astronomy: angles, ephemeris, houses, aspects, essential dignity.

The ephemeris tests compare our vendored pure-Python PyMeeus against Swiss
Ephemeris and skip when it is absent. Everything else is pure logic.
"""

from __future__ import annotations

import unittest
from datetime import datetime, timezone

from _aspects import find_aspects, find_patterns
from _astro_core import (
    angular_sep, all_positions, body_position, circular_midpoint,
    compute_angles, format_position, jd_from_datetime, norm360, sign_of, signed_delta,
)
from _dignities import dignity_of, face_ruler, term_ruler
from _houses import compute_houses, house_of
from _test_support import (
    EPOCHS as _EPOCHS, FAR_EPOCHS as _FAR_EPOCHS,
    FAR_TOLERANCE_ARCSEC as _FAR_TOLERANCE_ARCSEC, HAS_ORACLE, PLACES as _PLACES,
    TOLERANCE_ARCSEC as _TOLERANCE_ARCSEC, requires_oracle,
)

if HAS_ORACLE:
    import swisseph as swe


# ==========================================================================
# Angle helpers
# ==========================================================================

class TestAngleMath(unittest.TestCase):
    def test_norm360_wraps_into_range(self):
        for raw, expected in ((0, 0), (360, 0), (370, 10), (-10, 350), (720.5, 0.5)):
            self.assertAlmostEqual(norm360(raw), expected, places=9)

    def test_signed_delta_takes_short_way_round(self):
        self.assertAlmostEqual(signed_delta(10, 350), 20.0, places=9)
        self.assertAlmostEqual(signed_delta(350, 10), -20.0, places=9)

    def test_circular_midpoint_crosses_zero_correctly(self):
        # Arrange: two points 20 deg apart, straddling 0 deg.
        # Act / Assert: the naive mean would say 180 -- the wrong side of the sky.
        self.assertAlmostEqual(circular_midpoint(350.0, 10.0), 0.0, places=9)
        self.assertAlmostEqual(circular_midpoint(10.0, 350.0), 0.0, places=9)

    def test_circular_midpoint_classic_example(self):
        # 5 deg Libra (185) and 5 deg Leo (125) -> 5 deg Virgo (155)
        self.assertAlmostEqual(circular_midpoint(185.0, 125.0), 155.0, places=9)

    def test_sign_of_boundaries(self):
        self.assertEqual(sign_of(0.0), (0, 0.0))
        self.assertEqual(sign_of(29.999)[0], 0)
        self.assertEqual(sign_of(30.0), (1, 0.0))
        self.assertEqual(sign_of(359.9)[0], 11)

    def test_format_position_never_prints_sixty_minutes(self):
        self.assertEqual(format_position(0.0), "0°00' 白羊座")
        # 29.9999 deg rounds to 60 minutes -> must carry into the next degree
        self.assertNotIn("60'", format_position(29.9999))


# ==========================================================================
# Ephemeris, validated against Swiss Ephemeris
# ==========================================================================

@requires_oracle
class TestEphemerisAgainstOracle(unittest.TestCase):
    def test_planet_longitudes_match(self):
        codes = {"Sun": swe.SUN, "Moon": swe.MOON, "Mercury": swe.MERCURY,
                 "Venus": swe.VENUS, "Mars": swe.MARS, "Jupiter": swe.JUPITER,
                 "Saturn": swe.SATURN, "Uranus": swe.URANUS,
                 "Neptune": swe.NEPTUNE, "Pluto": swe.PLUTO}
        for moment in _EPOCHS:
            jd = jd_from_datetime(moment)
            for name, code in codes.items():
                with self.subTest(body=name, epoch=moment.year):
                    mine, _ = body_position(name, jd)
                    reference = swe.calc_ut(jd, code)[0][0]
                    error = angular_sep(mine, reference) * 3600.0
                    self.assertLess(error, _TOLERANCE_ARCSEC[name],
                                    f"{name} off by {error:.1f}\" at {moment}")

    def test_far_future_accuracy_matches_the_documented_bounds(self):
        """The skill supports charts to 2098, so test there -- not only to 2026.

        Nothing used to exercise 2030-2098, so `VERIFIED_YEAR_RANGE` and the
        NOTICE's accuracy table were claims rather than facts. The bounds here
        are ΔT-dominated and deliberately looser; they still pin the claim.
        """
        codes = {"Sun": swe.SUN, "Moon": swe.MOON, "Mercury": swe.MERCURY,
                 "Venus": swe.VENUS, "Mars": swe.MARS, "Jupiter": swe.JUPITER,
                 "Saturn": swe.SATURN, "Uranus": swe.URANUS,
                 "Neptune": swe.NEPTUNE, "Pluto": swe.PLUTO}
        for moment in _FAR_EPOCHS:
            jd = jd_from_datetime(moment)
            for name, code in codes.items():
                with self.subTest(body=name, epoch=moment.year):
                    mine, _ = body_position(name, jd)
                    error = angular_sep(mine, swe.calc_ut(jd, code)[0][0]) * 3600.0
                    self.assertLess(error, _FAR_TOLERANCE_ARCSEC[name],
                                    f"{name} off by {error:.1f}\" at {moment.year}")

    def test_pluto_precession_is_applied(self):
        """Without the J2000->date precession Pluto drifts ~50\"/yr. Catch that."""
        jd = jd_from_datetime(datetime(2026, 7, 10, tzinfo=timezone.utc))
        mine, _ = body_position("Pluto", jd)
        of_date = swe.calc_ut(jd, swe.PLUTO)[0][0]
        j2000 = swe.calc_ut(jd, swe.PLUTO, swe.FLG_SWIEPH | swe.FLG_J2000)[0][0]
        # The two frames differ by ~22' in 2026; we must match the of-date one.
        self.assertGreater(angular_sep(of_date, j2000) * 60.0, 5.0)
        self.assertLess(angular_sep(mine, of_date) * 3600.0, _TOLERANCE_ARCSEC["Pluto"])

    def test_pluto_matches_apparent_not_astrometric(self):
        """Pluto must carry nutation and annual aberration like its siblings.

        Swiss Ephemeris' astrometric Pluto differs from its apparent Pluto by the
        aberration we add. If we ever drop that term, we would match astrometric
        instead -- so assert we are closer to apparent than to astrometric.
        """
        for year in (1910, 1975, 2026, 2090):
            jd = jd_from_datetime(datetime(year, 3, 15, tzinfo=timezone.utc))
            mine, _ = body_position("Pluto", jd)
            apparent = swe.calc_ut(jd, swe.PLUTO)[0][0]
            astrometric = swe.calc_ut(
                jd, swe.PLUTO, swe.FLG_SWIEPH | swe.FLG_NOABERR | swe.FLG_NOGDEFL)[0][0]
            with self.subTest(year=year):
                self.assertLess(angular_sep(mine, apparent),
                                angular_sep(mine, astrometric),
                                "Pluto looks astrometric -- aberration term lost?")

    def test_pluto_outside_its_series_raises_clearly(self):
        """Meeus ch.37 is fitted to 1885-2098; refuse rather than emit garbage."""
        from _astro_core import PLUTO_YEAR_RANGE, AstroError
        low, high = PLUTO_YEAR_RANGE
        for year in (low - 1, high + 1):
            with self.subTest(year=year), self.assertRaises(AstroError):
                body_position("Pluto",
                              jd_from_datetime(datetime(year, 6, 1, tzinfo=timezone.utc)))
        for year in (low, high):
            with self.subTest(year=year):
                body_position("Pluto",
                              jd_from_datetime(datetime(year, 6, 1, tzinfo=timezone.utc)))

    def test_retrograde_flags_match(self):
        codes = {"Mercury": swe.MERCURY, "Venus": swe.VENUS, "Mars": swe.MARS,
                 "Jupiter": swe.JUPITER, "Saturn": swe.SATURN}
        for moment in _EPOCHS:
            jd = jd_from_datetime(moment)
            positions = all_positions(jd, tuple(codes))
            for name, code in codes.items():
                with self.subTest(body=name, epoch=moment.year):
                    self.assertEqual(positions[name]["retrograde"],
                                     swe.calc_ut(jd, code)[0][3] < 0)

    def test_retrograde_agrees_with_oracle_except_at_stations(self):
        """Direction is meaningless at a station -- so we must flag stations, and
        our flag must agree with the oracle on every day that is not one."""
        from datetime import timedelta

        codes = {"Mercury": swe.MERCURY, "Venus": swe.VENUS, "Mars": swe.MARS,
                 "Pluto": swe.PLUTO}
        for name, code in codes.items():
            day = datetime(2026, 1, 1, tzinfo=timezone.utc)
            while day < datetime(2027, 1, 1, tzinfo=timezone.utc):
                jd = jd_from_datetime(day)
                body = all_positions(jd, (name,))[name]
                if not body["stationary"]:
                    with self.subTest(body=name, day=day.date()):
                        self.assertEqual(body["retrograde"],
                                         swe.calc_ut(jd, code)[0][3] < 0)
                day += timedelta(days=1)

    def test_angles_match(self):
        for moment in _EPOCHS:
            jd = jd_from_datetime(moment)
            for lat, lon in _PLACES:
                with self.subTest(epoch=moment.year, lat=lat):
                    mine = compute_angles(jd, lat, lon)
                    _, ascmc = swe.houses(jd, lat, lon, b"P")
                    self.assertLess(angular_sep(mine["ASC"], ascmc[0]) * 3600.0, 5.0)
                    self.assertLess(angular_sep(mine["MC"], ascmc[1]) * 3600.0, 5.0)

    def test_house_cusps_match_for_every_system(self):
        codes = {"placidus": b"P", "whole_sign": b"W", "equal": b"A", "porphyry": b"O"}
        for moment in _EPOCHS:
            jd = jd_from_datetime(moment)
            for lat, lon in _PLACES:
                for system, code in codes.items():
                    with self.subTest(system=system, epoch=moment.year, lat=lat):
                        mine = compute_houses(jd, lat, lon, system)
                        reference, _ = swe.houses(jd, lat, lon, code)
                        for i in range(12):
                            error = angular_sep(mine["cusps"][i], reference[i]) * 3600.0
                            self.assertLess(error, 5.0, f"{system} cusp {i + 1}")


# ==========================================================================
# Houses: closed-form and degradation, no oracle needed
# ==========================================================================

class TestHouses(unittest.TestCase):
    def setUp(self):
        self.jd = jd_from_datetime(datetime(1988, 6, 14, 22, 30, tzinfo=timezone.utc))

    def test_whole_sign_cusps_start_at_sign_boundaries(self):
        houses = compute_houses(self.jd, 39.9, 116.4, "whole_sign")
        for cusp in houses["cusps"]:
            self.assertAlmostEqual(cusp % 30.0, 0.0, places=9)

    def test_equal_cusps_are_thirty_degrees_apart(self):
        houses = compute_houses(self.jd, 39.9, 116.4, "equal")
        for i in range(12):
            gap = norm360(houses["cusps"][(i + 1) % 12] - houses["cusps"][i])
            self.assertAlmostEqual(gap, 30.0, places=6)

    def test_opposite_cusps_are_opposed(self):
        for system in ("placidus", "porphyry", "equal", "whole_sign"):
            houses = compute_houses(self.jd, 39.9, 116.4, system)
            for i in range(6):
                gap = angular_sep(houses["cusps"][i], houses["cusps"][i + 6])
                self.assertAlmostEqual(gap, 180.0, places=6, msg=system)

    def test_placidus_degrades_to_whole_sign_inside_polar_circle(self):
        # Arrange: Svalbard, where a degree of the ecliptic never rises.
        houses = compute_houses(self.jd, 78.2, 15.6, "placidus")
        # Assert: it degrades, and says so, rather than raising or lying.
        self.assertEqual(houses["system"], "whole_sign")
        self.assertEqual(houses["requested_system"], "placidus")
        self.assertIn("polar", houses["fallback_reason"])

    def test_placidus_survives_just_outside_polar_circle(self):
        houses = compute_houses(self.jd, 65.0, 25.0, "placidus")
        self.assertEqual(houses["system"], "placidus")

    def test_house_of_assigns_each_cusp_to_its_own_house(self):
        cusps = compute_houses(self.jd, 39.9, 116.4, "placidus")["cusps"]
        for i in range(12):
            self.assertEqual(house_of(cusps[i] + 0.001, cusps), i + 1)

    def test_house_of_wraps_across_zero(self):
        cusps = [350.0 + 30.0 * i for i in range(12)]
        cusps = [norm360(c) for c in cusps]
        self.assertEqual(house_of(355.0, cusps), 1)
        self.assertEqual(house_of(5.0, cusps), 1)
        self.assertEqual(house_of(25.0, cusps), 2)

    def test_unknown_system_raises(self):
        with self.assertRaises(Exception):
            compute_houses(self.jd, 39.9, 116.4, "vehlow")


# ==========================================================================
# Aspects
# ==========================================================================

class TestAspects(unittest.TestCase):
    def test_exact_aspects_are_found(self):
        for angle, expected in ((0.0, "合相"), (60.0, "六分相"), (90.0, "四分相"),
                                (120.0, "三分相"), (180.0, "对分相")):
            points = {"A": {"lon": 10.0}, "B": {"lon": norm360(10.0 + angle)}}
            found = find_aspects(points, preset="modern")
            self.assertEqual(len(found), 1, f"{angle}°")
            self.assertEqual(found[0]["aspect"], expected)
            self.assertAlmostEqual(found[0]["orb"], 0.0, places=6)

    def test_orb_boundary_is_respected(self):
        # square orb is 7 deg between two non-luminaries
        inside = {"A": {"lon": 0.0}, "B": {"lon": 96.9}}
        outside = {"A": {"lon": 0.0}, "B": {"lon": 97.1}}
        self.assertEqual(len(find_aspects(inside, preset="modern")), 1)
        self.assertEqual(len(find_aspects(outside, preset="modern")), 0)

    def test_luminaries_get_a_wider_orb(self):
        points = {"Sun": {"lon": 0.0}, "Mars": {"lon": 98.5}}   # 8.5 deg orb square
        self.assertEqual(len(find_aspects(points, preset="modern")), 1)
        renamed = {"Venus": {"lon": 0.0}, "Mars": {"lon": 98.5}}
        self.assertEqual(len(find_aspects(renamed, preset="modern")), 0)

    def test_traditional_preset_drops_aversions(self):
        """30 deg and 150 deg are aversions in classical astrology, not aspects."""
        for angle in (30.0, 150.0):
            points = {"Sun": {"lon": 0.0}, "Mars": {"lon": angle}}
            self.assertEqual(len(find_aspects(points, preset="modern")), 1)
            self.assertEqual(len(find_aspects(points, preset="traditional")), 0,
                             f"{angle}° must not be an aspect traditionally")

    def test_traditional_preset_keeps_ptolemaic_aspects(self):
        points = {"Sun": {"lon": 0.0}, "Mars": {"lon": 120.0}}
        self.assertEqual(len(find_aspects(points, preset="traditional")), 1)

    def test_applying_and_separating(self):
        # Arrange: Mars at 8 deg closing on a conjunction with Saturn at 10 deg.
        applying = {"Mars": {"lon": 8.0, "speed": 0.5},
                    "Saturn": {"lon": 10.0, "speed": 0.1}}
        self.assertEqual(find_aspects(applying)[0]["phase"], "入相位")

        separating = {"Mars": {"lon": 12.0, "speed": 0.5},
                      "Saturn": {"lon": 10.0, "speed": 0.1}}
        self.assertEqual(find_aspects(separating)[0]["phase"], "出相位")

    def test_phase_is_none_without_speeds(self):
        points = {"A": {"lon": 0.0}, "B": {"lon": 0.5}}
        self.assertIsNone(find_aspects(points)[0]["phase"])

    def test_each_pair_reports_at_most_one_aspect(self):
        points = {"A": {"lon": 0.0}, "B": {"lon": 0.1}}
        self.assertEqual(len(find_aspects(points)), 1)

    def test_self_pairs_are_never_reported(self):
        points = {"A": {"lon": 0.0}}
        self.assertEqual(find_aspects(points), [])

    def test_grand_trine_detected(self):
        points = {"A": {"lon": 0.0}, "B": {"lon": 120.0}, "C": {"lon": 240.0}}
        patterns = find_patterns(points, find_aspects(points))
        self.assertIn("Grand Trine", [p["pattern_en"] for p in patterns])

    def test_t_square_detected_with_correct_apex(self):
        points = {"A": {"lon": 0.0}, "B": {"lon": 180.0}, "Apex": {"lon": 90.0}}
        patterns = find_patterns(points, find_aspects(points))
        t_squares = [p for p in patterns if p["pattern_en"] == "T-Square"]
        self.assertEqual(len(t_squares), 1)
        self.assertEqual(t_squares[0]["apex"], "Apex")

    def test_unknown_preset_raises(self):
        with self.assertRaises(ValueError):
            find_aspects({"A": {"lon": 0.0}}, preset="vedic")



# ==========================================================================
# Essential dignity
# ==========================================================================

class TestDignities(unittest.TestCase):
    def test_sun_is_at_home_in_leo(self):
        result = dignity_of("Sun", 4, 15.0, is_day=True)
        self.assertIn("domicile", result["dignities"])

    def test_saturn_is_exalted_in_libra_and_falls_in_aries(self):
        self.assertIn("exaltation", dignity_of("Saturn", 6, 21.0, True)["dignities"])
        self.assertIn("fall", dignity_of("Saturn", 0, 21.0, True)["debilities"])

    def test_detriment_is_opposite_domicile(self):
        # Mars rules Aries, so Mars is in detriment in Libra.
        self.assertIn("detriment", dignity_of("Mars", 6, 5.0, True)["debilities"])

    def test_peregrine_when_no_dignity_at_all(self):
        result = dignity_of("Jupiter", 1, 22.65, is_day=True)   # 22°39' Taurus
        self.assertTrue(result["peregrine"])
        self.assertEqual(result["score"], -5)

    def test_triplicity_depends_on_sect(self):
        day = dignity_of("Sun", 0, 5.0, is_day=True)      # fire day ruler
        night = dignity_of("Sun", 0, 5.0, is_day=False)
        self.assertIn("triplicity", day["dignities"])
        self.assertNotIn("triplicity", night["dignities"])

    def test_triplicity_undetermined_when_sect_unknown(self):
        unknown = dignity_of("Sun", 0, 5.0, is_day=None)
        self.assertTrue(unknown["triplicity_undetermined"])
        self.assertNotIn("triplicity", unknown["dignities"])
        self.assertFalse(unknown["peregrine"])

    def test_outer_planets_have_no_essential_dignity(self):
        for planet in ("Uranus", "Neptune", "Pluto"):
            result = dignity_of(planet, 0, 5.0, True)
            self.assertFalse(result["applicable"])
            self.assertIsNone(result["score"])

    def test_egyptian_terms_partition_each_sign(self):
        from _dignities import TERMS_EGYPTIAN
        for sign_index, bounds in TERMS_EGYPTIAN.items():
            self.assertEqual(bounds[0][1], 0, sign_index)
            self.assertEqual(bounds[-1][2], 30, sign_index)
            for earlier, later in zip(bounds, bounds[1:]):
                self.assertEqual(earlier[2], later[1], sign_index)

    def test_term_ruler_at_boundaries(self):
        # Aries: Jupiter [0,6), Venus [6,12)
        self.assertEqual(term_ruler(0, 5.999), "Jupiter")
        self.assertEqual(term_ruler(0, 6.0), "Venus")

    def test_face_ruler_matches_chaldean_decans(self):
        # Aries 0-10 = Mars; Taurus 0-10 = Mercury; Gemini 0-10 = Jupiter
        self.assertEqual(face_ruler(0, 5.0), "Mars")
        self.assertEqual(face_ruler(1, 5.0), "Mercury")
        self.assertEqual(face_ruler(2, 5.0), "Jupiter")
        self.assertEqual(face_ruler(0, 29.99), "Venus")




if __name__ == "__main__":
    unittest.main(verbosity=2)
