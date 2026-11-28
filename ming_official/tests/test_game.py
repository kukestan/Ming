from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ming_official.engine import AIPersona, GameEngine, PERSONA_LABELS
from ming_official.rules import (
    CABINET,
    CAPITAL_CARDS,
    CARDS,
    DEPARTMENTS,
    LOCAL_CARDS,
    PROVINCES,
    Card,
    Rank,
    RANK_SPECS,
    RuleConfig,
    department_neighbors,
    province_map_subtitle,
    province_neighbors,
)


class CardDataTests(unittest.TestCase):
    def test_card_counts_and_difficulty_distribution(self) -> None:
        self.assertEqual(len(CARDS), 94)
        self.assertEqual(len(LOCAL_CARDS), 54)
        self.assertEqual(len(CAPITAL_CARDS), 40)
        self.assertEqual(sum(card.category == "地方一般" for card in CARDS), 24)
        self.assertEqual(sum(card.category == "地方特殊" for card in CARDS), 30)
        self.assertEqual(sum(card.category == "京官一般" for card in CARDS), 24)
        self.assertEqual(sum(card.category == "京官特案" for card in CARDS), 16)
        distribution = {difficulty: sum(card.difficulty == difficulty for card in CARDS) for difficulty in range(3, 7)}
        self.assertEqual(distribution, {3: 11, 4: 23, 5: 34, 6: 26})

    def test_every_province_and_department_has_two_special_cards(self) -> None:
        for province in PROVINCES:
            self.assertEqual(sum(card.location == province for card in LOCAL_CARDS), 2)
        for department in DEPARTMENTS:
            self.assertEqual(sum(card.location == department for card in CAPITAL_CARDS), 2)

    def test_map_labels_follow_current_rank(self) -> None:
        self.assertEqual(province_map_subtitle(Rank.COUNTY, "四川"), "成都县·巴县")
        self.assertEqual(province_map_subtitle(Rank.PREFECT, "四川"), "成都府·重庆府")
        self.assertEqual(province_map_subtitle(Rank.PROVINCIAL, "四川"), "省治")

    def test_map_rings_wrap(self) -> None:
        self.assertEqual(province_neighbors("四川"), ("贵州", "陕西"))
        self.assertEqual(province_neighbors("陕西"), ("四川", "山西"))
        self.assertEqual(department_neighbors("吏部"), ("大理寺", "户部"))


class TurnFlowTests(unittest.TestCase):
    def make_engine(self, config: RuleConfig | None = None) -> GameEngine:
        return GameEngine([("玩家甲", False), ("玩家乙", True)], config, seed=42)

    def begin_decision(self, engine: GameEngine, card: Card | None = None) -> None:
        engine.move_to(engine.neighbors[0])
        engine.collect_salary()
        engine.draw_card()
        if card is not None:
            engine.current_card = card
            engine.phase = "decision"
            engine.die = 6
            engine.current.location = card.location or engine.current.location

    def test_six_step_flow_and_turn_pass(self) -> None:
        engine = self.make_engine()
        self.assertEqual(engine.phase, "move")
        self.assertFalse(engine.move_to("四川"))
        self.assertTrue(engine.move_to(engine.neighbors[0]))
        self.assertEqual(engine.phase, "salary")
        self.assertTrue(engine.collect_salary())
        self.assertEqual(engine.current.money, 10)
        self.assertEqual(engine.phase, "draw")
        self.assertTrue(engine.draw_card())
        self.assertIn(engine.phase, {"decision", "result"})
        if engine.phase == "decision":
            engine.decide("neglect")
        self.assertEqual(engine.phase, "result")
        engine.finish_result()
        self.assertEqual(engine.phase, "end")
        engine.end_turn()
        self.assertEqual(engine.current_player_index, 1)
        self.assertEqual(engine.turn_number, 1)
        self.assertEqual(engine.phase, "move")

    def test_round_increments_after_every_player_acts(self) -> None:
        engine = GameEngine([("甲", False), ("乙", False), ("丙", False), ("丁", False)], seed=7)
        for expected_index, expected_round in ((1, 1), (2, 1), (3, 1), (0, 2)):
            engine.phase = "end"
            self.assertTrue(engine.end_turn())
            self.assertEqual(engine.current_player_index, expected_index)
            self.assertEqual(engine.turn_number, expected_round)

    def test_die_is_rolled_once_before_the_three_choices(self) -> None:
        engine = self.make_engine()
        engine.current.draw_pile = [8]
        engine.move_to(engine.neighbors[0])
        engine.collect_salary()
        with patch.object(engine.rng, "randint", return_value=4) as roll:
            engine.draw_card()
            self.assertEqual(engine.phase, "decision")
            self.assertEqual(engine.die, 4)
            self.assertEqual(roll.call_count, 1)
            engine.decide("corrupt")
            self.assertEqual(roll.call_count, 1)

    def test_corruption_never_drops_below_rank_minimum(self) -> None:
        engine = self.make_engine()
        self.begin_decision(engine, Card(999, "地方一般", None, "测试", 6, 7, 24))
        engine.current.merit = 0
        engine.decide("corrupt")
        self.assertEqual(engine.current.merit, 0)
        self.assertEqual(engine.current.money, 34)

    def test_neglect_costs_salary_and_discards_card(self) -> None:
        engine = self.make_engine()
        self.begin_decision(engine, Card(999, "地方一般", None, "测试", 3, 3, 0))
        engine.decide("neglect")
        self.assertEqual(engine.current.money, 0)
        self.assertEqual(engine.current.merit, 0)
        self.assertIn(999, engine.current.discard_pile)

    def test_natural_success_and_cap_keep_full_reward(self) -> None:
        engine = self.make_engine()
        self.begin_decision(engine, Card(999, "地方一般", None, "测试", 3, 5, 8))
        engine.current.merit = 8
        engine.decide("honest")
        self.assertEqual(engine.current.merit, 10)
        self.assertEqual(engine.current.money, 15)
        self.assertIn("超额 3 点", engine.message)

    def test_supplement_success_charges_exact_missing_points(self) -> None:
        engine = self.make_engine()
        self.begin_decision(engine, Card(999, "地方一般", None, "测试", 6, 7, 24))
        engine.current.money = 30
        engine.die = 2
        engine.decide("honest")
        self.assertEqual(engine.phase, "supplement")
        self.assertEqual(engine.supplement_cost(), 20)
        self.assertTrue(engine.can_supplement())
        engine.resolve_supplement(True)
        self.assertEqual(engine.current.money, 30 - 20 + 7)
        self.assertEqual(engine.current.merit, 7)

    def test_insufficient_supplement_cannot_be_partial(self) -> None:
        engine = self.make_engine()
        self.begin_decision(engine, Card(999, "地方一般", None, "测试", 6, 7, 24))
        engine.current.money = 5
        engine.die = 2
        engine.decide("honest")
        self.assertFalse(engine.can_supplement())
        self.assertFalse(engine.resolve_supplement(True))
        self.assertEqual(engine.phase, "supplement")
        self.assertEqual(engine.current.money, 5)
        self.assertEqual(engine.current.merit, 0)
        self.assertNotIn(999, engine.current.discard_pile)
        self.assertFalse(engine.decide("honest"))

    def test_can_switch_to_corruption_or_neglect_after_supplement(self) -> None:
        for action in ("corrupt", "neglect"):
            with self.subTest(action=action):
                engine = self.make_engine()
                self.begin_decision(engine, Card(999, "地方一般", None, "测试", 6, 7, 24))
                engine.current.money = 5
                engine.die = 2
                engine.decide("honest")
                self.assertTrue(engine.decide(action))
                self.assertEqual(engine.phase, "result")
                self.assertIn(999, engine.current.discard_pile)
                self.assertEqual(engine.current.merit, 0)
                self.assertEqual(engine.current.money, 29 if action == "corrupt" else 0)

    def test_promotion_pays_bribe_and_resets_merit(self) -> None:
        engine = self.make_engine()
        engine.current.merit = 10
        engine.current.money = 60
        engine.phase = "result"
        engine.finish_result()
        self.assertEqual(engine.current.rank, Rank.PREFECT)
        self.assertEqual(engine.current.merit, 10)
        self.assertEqual(engine.current.money, 10)

    def test_promotion_waits_when_bribe_is_short(self) -> None:
        engine = self.make_engine()
        engine.current.merit = 10
        engine.current.money = 49
        engine.phase = "result"
        engine.finish_result()
        self.assertEqual(engine.current.rank, Rank.COUNTY)
        self.assertEqual(engine.current.money, 49)
        self.assertEqual(engine.phase, "end")

    def test_ministry_assignment_uses_player_choice(self) -> None:
        engine = self.make_engine(RuleConfig.competition())
        engine.current.rank = Rank.PROVINCIAL
        engine.current.merit = 70
        engine.current.money = 200
        engine.phase = "result"
        engine.finish_result()
        self.assertEqual(engine.phase, "ministry_choice")
        self.assertEqual(len(engine.current.draw_pile), 40)
        self.assertEqual(engine.current.discard_pile, [])
        self.assertTrue(engine.choose_ministry("工部"))
        self.assertEqual(engine.current.location, "工部")

    def test_cabinet_entry_ends_game(self) -> None:
        engine = self.make_engine()
        engine.current.rank = Rank.MINISTRY
        engine.current.merit = 150
        engine.current.money = 400
        engine.current.location = "吏部"
        engine.phase = "result"
        engine.finish_result()
        self.assertEqual(engine.current.rank, Rank.CABINET)
        self.assertEqual(engine.current.location, CABINET)
        self.assertEqual(engine.current.money, 0)
        self.assertEqual(engine.winner, 0)
        self.assertEqual(engine.phase, "game_over")

    def test_special_location_follows_card(self) -> None:
        engine = self.make_engine(RuleConfig.competition())
        engine.current.draw_pile = [25]
        engine.move_to(engine.neighbors[0])
        engine.collect_salary()
        engine.draw_card()
        self.assertEqual(engine.current.location, "陕西")
        self.assertEqual(engine.phase, "decision")

    def test_ai_keeps_original_supplement_policy(self) -> None:
        from ming_official.engine import ai_supplement

        engine = self.make_engine()
        self.begin_decision(engine, Card(999, "地方一般", None, "测试", 6, 7, 24))
        engine.current.money = 100
        engine.die = 2
        engine.phase = "supplement"
        self.assertTrue(engine.can_supplement())
        with patch.object(engine.rng, "random", return_value=0.99):
            self.assertTrue(ai_supplement(engine))

    def test_ai_still_takes_a_cheap_supplement(self) -> None:
        from ming_official.engine import ai_supplement

        engine = self.make_engine()
        self.begin_decision(engine, Card(999, "地方一般", None, "测试", 6, 7, 24))
        engine.current.money = 20
        engine.die = 5
        engine.phase = "supplement"
        with patch.object(engine.rng, "random", return_value=0.99):
            self.assertTrue(ai_supplement(engine))

    def test_persona_changes_choice_probabilities_not_dice(self) -> None:
        from ming_official.engine import ai_action

        for persona, expected in (
            (AIPersona.GREEDY, "corrupt"),
            (AIPersona.HONEST, "honest"),
        ):
            with self.subTest(persona=persona):
                engine = self.make_engine()
                engine.players[1].persona = persona
                engine.current_player_index = 1
                self.begin_decision(engine, Card(999, "地方一般", None, "测试", 3, 4, 24))
                engine.die = 6
                with patch.object(engine.rng, "random", return_value=0.10):
                    self.assertEqual(ai_action(engine), expected)

        engine = self.make_engine()
        engine.players[1].persona = AIPersona.MEDIOCRE
        engine.current_player_index = 1
        self.begin_decision(engine, Card(999, "地方一般", None, "测试", 3, 4, 0))
        engine.die = 6
        with patch.object(engine.rng, "random", return_value=0.10):
            self.assertEqual(ai_action(engine), "neglect")

    def test_mediocre_can_decline_an_expensive_supplement(self) -> None:
        from ming_official.engine import ai_supplement

        engine = self.make_engine()
        engine.players[1].persona = AIPersona.MEDIOCRE
        engine.current_player_index = 1
        self.begin_decision(engine, Card(999, "地方一般", None, "测试", 6, 7, 0))
        engine.current.money = 100
        engine.die = 2
        engine.phase = "supplement"
        with patch.object(engine.rng, "random", return_value=0.10):
            self.assertFalse(ai_supplement(engine))
        with patch.object(engine.rng, "random", return_value=0.99):
            self.assertTrue(ai_supplement(engine))

    def test_full_ai_game_reaches_a_winner(self) -> None:
        from ming_official.engine import ai_action, ai_ministry, ai_move, ai_supplement

        for persona in AIPersona:
            with self.subTest(persona=persona):
                engine = GameEngine(
                    [("甲", True, persona), ("乙", True, persona)],
                    RuleConfig.competition(),
                    seed=7,
                )
                for _ in range(5000):
                    phase = engine.phase
                    if phase == "game_over":
                        break
                    if phase == "move":
                        engine.move_to(ai_move(engine))
                    elif phase == "salary":
                        engine.collect_salary()
                    elif phase == "draw":
                        engine.draw_card()
                    elif phase == "decision":
                        engine.decide(ai_action(engine))
                    elif phase == "supplement":
                        engine.resolve_supplement(ai_supplement(engine))
                    elif phase == "result":
                        engine.finish_result()
                    elif phase == "ministry_choice":
                        engine.choose_ministry(ai_ministry(engine))
                    elif phase == "end":
                        engine.end_turn()
                self.assertEqual(engine.phase, "game_over")
                self.assertIsNotNone(engine.winner)

    def test_custom_config_round_trip(self) -> None:
        engine = self.make_engine(RuleConfig(dice_sides=12))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "save.json"
            engine.save(path)
            loaded = GameEngine.load(path)
        self.assertEqual(loaded.config.dice_sides, 12)

    def test_legacy_individual_turn_save_migrates_to_rounds(self) -> None:
        engine = GameEngine([("甲", False), ("乙", False), ("丙", False), ("丁", False)], seed=7)
        data = engine.to_dict()
        data["version"] = 1
        data["turn_number"] = 7
        data["current_player_index"] = 2
        loaded = GameEngine.from_dict(data)
        self.assertEqual(loaded.turn_number, 2)
        self.assertEqual(loaded.to_dict()["version"], 2)

    def test_legacy_slice_save_migrates_to_competition(self) -> None:
        engine = self.make_engine()
        data = engine.to_dict()
        data["version"] = 1
        data["config"] = {
            "special_mismatch": "skip",
            "ministry_assignment": "d8",
            "dice_sides": 6,
        }
        data["players"][1].pop("persona")
        loaded = GameEngine.from_dict(data)
        self.assertEqual(loaded.config, RuleConfig.competition())
        self.assertEqual(loaded.players[1].persona, AIPersona.HONEST)
        self.assertEqual(loaded.players, engine.players)
        self.assertEqual(loaded.phase, engine.phase)

    def test_each_ai_can_have_a_distinct_persona(self) -> None:
        engine = GameEngine(
            [
                ("玩家", False),
                ("电脑甲", True, AIPersona.HONEST),
                ("电脑乙", True, AIPersona.GREEDY),
                ("电脑丙", True, AIPersona.MEDIOCRE),
            ],
            seed=7,
        )
        self.assertEqual(
            [player.persona for player in engine.players[1:]],
            [AIPersona.HONEST, AIPersona.GREEDY, AIPersona.MEDIOCRE],
        )

    def test_persona_save_load_round_trip(self) -> None:
        engine = GameEngine([("甲", True, AIPersona.GREEDY), ("乙", True, AIPersona.MEDIOCRE)], seed=7)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "save.json"
            engine.save(path)
            loaded = GameEngine.load(path)
        self.assertEqual(loaded.to_dict(), engine.to_dict())
        self.assertEqual(PERSONA_LABELS[loaded.players[0].persona], "贪官")

    def test_save_load_round_trip(self) -> None:
        engine = self.make_engine()
        self.begin_decision(engine, Card(8, "地方一般", None, "词讼积压", 3, 3, 8))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "save.json"
            engine.save(path)
            loaded = GameEngine.load(path)
        self.assertEqual(loaded.to_dict(), engine.to_dict())


if __name__ == "__main__":
    unittest.main()
