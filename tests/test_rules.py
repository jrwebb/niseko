"""Safety-rule tests. Run: python -m unittest discover tests"""
import unittest

from safeglance import rules
from safeglance.rules import BLUE, CLOSED, GREEN, OPEN, ORANGE, RED, UNKNOWN, Signals


def state(text, previous_gates=None, llm=None, weak=False):
    sig = rules.merge(rules.keyword_signals(text, include_weak=weak), llm)
    return rules.decide(sig, previous_gates)[0]


class WorstWins(unittest.TestCase):
    def test_very_high_beats_not_possible(self):
        text = ("Above 800m, the avalanche risk on leeward slopes is VERY HIGH. "
                "The snowpack is still shallow and out-of-bounds skiing is not possible.")
        self.assertEqual(state(text), RED)

    def test_accident_forces_red_even_when_risk_lowering(self):
        text = "Overcast, calm and the avalanche risk is lowering. An avalanche accident occurred at Mikaeri yesterday."
        self.assertEqual(state(text), RED)

    def test_past_season_fatality_is_not_today(self):
        text = "A fatality occurred last season. Gates are open today."
        self.assertNotEqual(state(text, previous_gates=OPEN, llm=Signals(gates=OPEN)), RED)

    def test_not_particularly_high_is_not_red(self):
        self.assertNotEqual(state("Avalanche risk is not particularly high."), RED)

    def test_mountain_wind_over_limit_is_orange(self):
        self.assertEqual(state("Moiwa 800m: W15m/s, light snow.", previous_gates=OPEN,
                               llm=Signals(gates=OPEN)), ORANGE)

    def test_coastal_wind_ignored(self):
        self.assertIsNone(rules.max_mountain_wind("Coastal data: Benkei Cape NW17m/s, Kamui Cape W16m/s."))

    def test_threshold_is_not_a_reading(self):
        self.assertEqual(rules.max_mountain_wind("Moiwa 800m: W4m/s. Wait until the wind drops below 10m/s."), 4)


class NoGreenByDefault(unittest.TestCase):
    def test_silence_carries_closed_forward(self):
        self.assertEqual(state("Calm and clear, no new snow.", previous_gates=CLOSED), BLUE)

    def test_no_history_defaults_closed(self):
        self.assertEqual(state("Calm and clear, no new snow.", previous_gates=None), BLUE)

    def test_green_needs_keywords_and_llm_to_agree(self):
        text = "Calm and clear. The gates are now open."
        self.assertEqual(state(text, llm=Signals(gates=OPEN)), GREEN)
        self.assertEqual(state(text, llm=Signals(gates=UNKNOWN)), BLUE)
        self.assertEqual(state("Calm and clear.", llm=Signals(gates=OPEN)), BLUE)

    def test_cannot_be_opened_is_closed(self):
        self.assertEqual(rules.keyword_signals("All gates cannot be opened due to insufficient snow.").gates, CLOSED)

    def test_llm_caution_cannot_be_overridden_by_keywords(self):
        text = "Calm and clear. The gates are now open."
        self.assertEqual(state(text, llm=Signals(gates=OPEN, orange=["slabs"])), ORANGE)


if __name__ == "__main__":
    unittest.main()
