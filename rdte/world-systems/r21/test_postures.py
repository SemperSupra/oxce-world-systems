import unittest
from postures import (ASSUMED_WIDENINGS, BASELINE_THRESHOLDS, BIO_CORE_THRESHOLDS,
                      human_tests, terraform_screen)
from conditional import baseline
from oracle import evaluate

PLANET = {"planet": "Fictional-A b"}


def scenario(idx, flux, gravity, **over):
    x = baseline(PLANET, idx, flux, gravity)
    x.update(over)
    return x


class Tests(unittest.TestCase):
    def test_widenings_are_assumed_and_traced(self):
        # Every ASSUMED magnitude stays visible as data, with its trace.
        self.assertEqual(len(ASSUMED_WIDENINGS), 3)
        for w in ASSUMED_WIDENINGS:
            self.assertIn("ASSUMED", w["magnitude_status"])
            self.assertTrue(w["traced_breakthrough"])
            self.assertTrue(w["profiles_json_states"])
            self.assertIn("baseline", w)
            self.assertIn("bio_adapted", w)

    def test_bio_thresholds_derive_from_widenings(self):
        by_id = {w["id"]: w for w in ASSUMED_WIDENINGS}
        self.assertEqual(BIO_CORE_THRESHOLDS["rad_max"],
                         by_id["open_air_radiation_cap"]["bio_adapted"])
        self.assertEqual(BIO_CORE_THRESHOLDS["g_max"],
                         by_id["open_air_gravity_band"]["bio_adapted"][1])
        self.assertEqual(BIO_CORE_THRESHOLDS["outpost_water_min"],
                         by_id["outpost_water_floor"]["bio_adapted"])

    def test_baseline_thresholds_reproduce_oracle(self):
        cases = [
            scenario(0, 1.0, 1.0),
            scenario(1, 0.43, 1.87, greenhouse_k=75),
            scenario(2, 1.38, 1.14, radiation=0.85, weather_delta_k=30),
            scenario(3, 0.3, 1.25, pressure_atm=0, oxygen_fraction=0.03, toxicity=0.5),
            scenario(4, 0.85, 1.21, water_access=0.05, resources=0.2, industrial_power=0.2),
        ]
        for x in cases:
            out = evaluate(x)
            oa, op = human_tests(x, BASELINE_THRESHOLDS)
            self.assertEqual(oa, out["baseline_human_open_air"], x["id"])
            self.assertEqual(op, out["contained_outpost_envelope"], x["id"])

    def test_gravity_widening_flips_single_band_failure(self):
        # LHS 1140 b-case-097 shape: passes every baseline open-air band
        # except gravity 1.87 g; the ASSUMED band (<= 2.0 g) admits it.
        x = scenario(97, 0.43, 1.87, greenhouse_k=75, radiation=0.2, weather_delta_k=5)
        self.assertFalse(human_tests(x, BASELINE_THRESHOLDS)[0])
        self.assertTrue(human_tests(x, BIO_CORE_THRESHOLDS)[0])

    def test_radiation_widening_gap(self):
        # Draw-grid property: radiation draws are coarse ({0.2, 0.85} in R21);
        # a scenario at 0.85 stays excluded under the widened 0.6 cap.
        x = scenario(5, 1.0, 1.0, radiation=0.85)
        self.assertFalse(human_tests(x, BIO_CORE_THRESHOLDS)[0])

    def test_terraform_screen_classes(self):
        open_air = scenario(0, 1.0, 1.0)
        cls, blocks, _ = terraform_screen(open_air, True)
        self.assertEqual(cls, "already_open_air")
        heavy = scenario(1, 0.43, 1.87, greenhouse_k=75)
        cls, blocks, _ = terraform_screen(heavy, False)
        self.assertEqual(cls, "out_of_reach")
        self.assertTrue(any("gravity" in b for b in blocks))
        cold = scenario(2, 0.3, 1.25)  # baseline env, mean ~222K: levers only
        cls, blocks, need = terraform_screen(cold, False)
        self.assertEqual(cls, "climate_tuning")
        self.assertIn("greenhouse_k", need)
        airless = scenario(3, 0.85, 1.21, pressure_atm=0, oxygen_fraction=0.03)
        cls, blocks, need = terraform_screen(airless, False)
        self.assertEqual(cls, "speculative_engineering")
        self.assertIn("pressure_atm", need)


if __name__ == "__main__":
    unittest.main()
