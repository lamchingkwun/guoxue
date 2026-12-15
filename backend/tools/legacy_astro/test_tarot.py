"""Tarot: deck integrity, draw determinism, Golden Dawn correspondences,
and the guarantee that every one of the 78 cards can reach the chart."""

from __future__ import annotations

import unittest

from _correspondences import CHALDEAN, all_decans, correspondence, elemental_dignity
from _tarot_common import DECK, deck_fingerprint, resolve_card
from draw_cards import draw


# ==========================================================================
# Deck and draw
# ==========================================================================

class TestDeck(unittest.TestCase):
    def test_deck_has_seventy_eight_unique_cards(self):
        self.assertEqual(len(DECK), 78)
        self.assertEqual(len({card["id"] for card in DECK}), 78)

    def test_deck_composition(self):
        majors = [c for c in DECK if c["arcana"] == "major"]
        courts = [c for c in DECK if c["is_court"]]
        self.assertEqual(len(majors), 22)
        self.assertEqual(len(courts), 16)
        for suit in ("wands", "cups", "swords", "pentacles"):
            self.assertEqual(len([c for c in DECK if c["suit"] == suit]), 14)

    def test_fingerprint_is_stable(self):
        self.assertEqual(deck_fingerprint(), deck_fingerprint())
        self.assertEqual(len(deck_fingerprint()), 12)

    def test_resolve_card_by_id_name_and_english(self):
        self.assertEqual(resolve_card("major-16")["name_zh"], "高塔")
        self.assertEqual(resolve_card("高塔")["id"], "major-16")
        self.assertEqual(resolve_card("the tower")["id"], "major-16")
        self.assertEqual(resolve_card("The Tower")["id"], "major-16")
        self.assertIsNone(resolve_card("不存在的牌"))


class TestDraw(unittest.TestCase):
    def test_same_seed_gives_same_draw(self):
        first = draw("situation-action-outcome", seed="换工作")
        second = draw("situation-action-outcome", seed="换工作")
        self.assertEqual(first["cards"], second["cards"])

    def test_different_seeds_usually_differ(self):
        a = draw("situation-action-outcome", seed="a")
        b = draw("situation-action-outcome", seed="b")
        self.assertNotEqual([c["card_id"] for c in a["cards"]],
                            [c["card_id"] for c in b["cards"]])

    def test_seed_is_always_echoed(self):
        entropy = draw("situation-action-outcome", seed=None)
        self.assertEqual(entropy["seed_source"], "entropy")
        self.assertTrue(entropy["seed"])
        # and the echoed seed reproduces the draw
        replay = draw("situation-action-outcome", seed=entropy["seed"])
        self.assertEqual(entropy["cards"], replay["cards"])

    def test_no_card_is_drawn_twice(self):
        for spread, size in (("situation-action-outcome", 3), ("celtic-cross", 10),
                             ("zodiac-12", 12)):
            result = draw(spread, seed="x")
            ids = [card["card_id"] for card in result["cards"]]
            self.assertEqual(len(ids), size)
            self.assertEqual(len(set(ids)), size)

    def test_upright_only_suppresses_reversals(self):
        result = draw("celtic-cross", seed="x", allow_reversed=False)
        self.assertTrue(all(not card["reversed"] for card in result["cards"]))

    def test_reversal_rate_is_about_half(self):
        reversed_count = total = 0
        for i in range(500):
            for card in draw("situation-action-outcome", seed=str(i))["cards"]:
                total += 1
                reversed_count += card["reversed"]
        self.assertAlmostEqual(reversed_count / total, 0.5, delta=0.06)

    def test_unknown_spread_raises(self):
        with self.assertRaises(ValueError):
            draw("tree-of-life", seed="x")


# ==========================================================================
# Correspondences: derivation must reproduce the tradition
# ==========================================================================

class TestCorrespondences(unittest.TestCase):
    def test_thirty_six_decans_exist_and_tile_the_zodiac(self):
        decans = all_decans()
        self.assertEqual(len(decans), 36)
        arcs = sorted((d["lon_start"], d["lon_end"]) for d in decans)
        for index, (start, end) in enumerate(arcs):
            self.assertAlmostEqual(start, index * 10.0, places=9)
            self.assertAlmostEqual(end, index * 10.0 + 10.0, places=9)

    def test_decan_rulers_follow_chaldean_order(self):
        by_zodiac = sorted(all_decans(), key=lambda d: d["lon_start"])
        expected = [CHALDEAN[i % 7] for i in range(36)]
        self.assertEqual([d["ruler"] for d in by_zodiac], expected)

    def test_first_decan_of_aries_is_two_of_wands_ruled_by_mars(self):
        card = correspondence("wands-02")
        self.assertEqual((card["sign"], card["start_deg"], card["ruler"]),
                         ("白羊", 0.0, "火星"))
        self.assertEqual(card["book_t_name"], "Lord of Dominion")

    def test_all_twenty_two_majors_resolve(self):
        for number in range(22):
            card = correspondence(f"major-{number:02d}")
            self.assertIn(card["kind"], ("element", "planet", "sign"))
            self.assertTrue(card["hebrew"])
            self.assertIn(card["path"], range(11, 33))

    def test_majors_split_three_seven_twelve(self):
        kinds = [correspondence(f"major-{n:02d}")["kind"] for n in range(22)]
        self.assertEqual(kinds.count("element"), 3)
        self.assertEqual(kinds.count("planet"), 7)
        self.assertEqual(kinds.count("sign"), 12)

    def test_tower_is_mars_not_strength(self):
        self.assertEqual(correspondence("major-16")["value"], "火星")
        self.assertEqual(correspondence("major-08")["value"], "狮子")

    def test_emperor_and_star_keep_their_signs_but_swap_letters_in_thoth(self):
        emperor, star = correspondence("major-04"), correspondence("major-17")
        self.assertEqual(emperor["value"], "白羊")
        self.assertEqual(star["value"], "水瓶")
        self.assertEqual(emperor["thoth_override"]["hebrew"], "צ Tzaddi")
        self.assertEqual(star["thoth_override"]["hebrew"], "ה Heh")

    def test_strength_and_justice_carry_the_numbering_dispute(self):
        self.assertIn("number_dispute", correspondence("major-08"))
        self.assertIn("number_dispute", correspondence("major-11"))

    def test_queen_of_wands_spans_pisces20_to_aries20(self):
        queen = correspondence("wands-queen")
        self.assertEqual(queen["span"], "双鱼20°–白羊20°")
        self.assertEqual(queen["element_of_element"], "水中之火")
        self.assertFalse(queen["disputed"])

    def test_king_and_knight_return_both_schools_without_choosing(self):
        for rank in ("king", "knight"):
            card = correspondence(f"wands-{rank}")
            self.assertTrue(card["disputed"])
            self.assertEqual(set(card["schools"]), {"A", "B"})
            self.assertNotEqual(card["schools"]["A"]["span"], card["schools"]["B"]["span"])

    def test_page_rules_a_quadrant_not_a_decan(self):
        page = correspondence("wands-page")
        self.assertEqual(page["quadrant"], ["巨蟹", "狮子", "处女"])
        self.assertIsNone(page["lon_start"])


class TestBridgeCoversEveryCard(unittest.TestCase):
    """The 16 cards without a single zodiac span (4 Aces, 4 Pages, 8 disputed
    courts) must still be able to resonate, or the bridge silently under-reports."""

    @classmethod
    def setUpClass(cls):
        from natal_chart import build_chart
        from datetime import date, time
        cls.chart = build_chart(date(1988, 6, 15), time(7, 30), True, 39.9, 116.4,
                                "Asia/Shanghai", "placidus", "modern", True, [])

    def _resonances(self, card_id):
        from tarot_astro_link import build_link
        return build_link([card_id], [None], self.chart)["cards"][0]["resonances"]

    def test_ace_resonates_through_its_quadrant_and_element(self):
        hits = self._resonances("wands-ace")
        types = {hit["type"] for hit in hits}
        self.assertIn("象限共鸣", types)
        self.assertIn("元素共鸣", types)

    def test_page_resonates_through_its_quadrant(self):
        hits = self._resonances("cups-page")
        self.assertIn("象限共鸣", {hit["type"] for hit in hits})

    def test_disputed_court_reports_both_schools(self):
        """King of Wands spans 天蝎20°–射手20° (school A) or 巨蟹20°–狮子20° (school B).
        Plant one planet in each span; both must be reported, neither preferred."""
        from tarot_astro_link import build_link

        def body(lon, sign):
            return {"lon": lon, "formatted": f"{lon % 30:.0f}°00' {sign}",
                    "sign": sign, "house": 1, "retrograde": False}

        chart = {"planets": {"Mars": body(235.0, "天蝎座"),      # inside school A
                             "Venus": body(120.0, "狮子座")},    # inside school B
                 "element_tally": {}}
        hits = build_link(["wands-king"], [None], chart)["cards"][0]["resonances"]
        schools = {hit["school"] for hit in hits if hit["school"]}
        self.assertEqual(schools, {"学派A", "学派B"})
        self.assertEqual({hit["planet"] for hit in hits if hit["school"]},
                         {"Mars", "Venus"})

    def test_disputed_court_surfaces_the_dispute(self):
        from tarot_astro_link import build_link
        entry = build_link(["wands-king"], [None], self.chart)["cards"][0]
        self.assertIn("dispute_warning", entry)

    def test_quadrant_arcs_are_ninety_degrees_and_sign_aligned(self):
        from _astro_core import norm360
        for suit in ("wands", "cups", "swords", "pentacles"):
            corr = correspondence(f"{suit}-ace")
            start, end = corr["quadrant_lon_start"], corr["quadrant_lon_end"]
            with self.subTest(suit=suit):
                self.assertEqual(start % 30.0, 0.0)
                self.assertAlmostEqual(norm360(end - start), 90.0, places=9)

    def test_swords_quadrant_resonates_across_the_zero_wrap(self):
        """Swords rule 摩羯·水瓶·双鱼 = 270°-360°/0°. A planet at 355° is inside it;
        a naive `start <= lon < end` test would say no."""
        from tarot_astro_link import build_link

        chart = {"planets": {"Mars": {"lon": 355.0, "formatted": "25°00' 双鱼座",
                                      "sign": "双鱼座", "house": 1,
                                      "retrograde": False}},
                 "element_tally": {}}
        hits = build_link(["swords-ace"], [None], chart)["cards"][0]["resonances"]
        self.assertIn("象限共鸣", {hit["type"] for hit in hits})

    def test_disputed_court_school_spans_never_overlap(self):
        """If the two schools' 30° spans overlapped, a planet would be counted twice."""
        from _astro_core import norm360

        def inside(x, start, end):
            return norm360(x - start) < norm360(end - start)

        for suit in ("wands", "cups", "swords", "pentacles"):
            for rank in ("king", "knight"):
                a, b = correspondence(f"{suit}-{rank}")["schools"].values()
                with self.subTest(card=f"{suit}-{rank}"):
                    self.assertFalse(inside(a["lon_start"], b["lon_start"], b["lon_end"]))
                    self.assertFalse(inside(b["lon_start"], a["lon_start"], a["lon_end"]))

    def test_no_card_is_structurally_incapable_of_resonating(self):
        """Every one of the 78 must have at least one resonance *channel*."""
        from tarot_astro_link import build_link
        for card in DECK:
            entry = build_link([card["id"]], [None], self.chart)["cards"][0]
            corr = entry["correspondence"]
            channels = (corr.get("lon_start") is not None
                        or bool(corr.get("schools"))
                        or corr.get("quadrant_lon_start") is not None
                        or corr.get("kind") in ("planet", "element"))
            with self.subTest(card=card["id"]):
                self.assertTrue(channels, f"{card['id']} can never resonate")

    def test_every_card_resolves(self):
        for card in DECK:
            self.assertTrue(correspondence(card["id"]))

    def test_unknown_card_raises(self):
        with self.assertRaises(KeyError):
            correspondence("wands-11")

    def test_elemental_dignity_rules(self):
        self.assertIn("强化", elemental_dignity("火", "火"))
        self.assertIn("友好", elemental_dignity("火", "风"))
        self.assertIn("友好", elemental_dignity("水", "土"))
        self.assertIn("削弱", elemental_dignity("火", "水"))
        self.assertIn("削弱", elemental_dignity("风", "土"))
        self.assertEqual(elemental_dignity(None, "火"), "不适用")




if __name__ == "__main__":
    unittest.main(verbosity=2)
