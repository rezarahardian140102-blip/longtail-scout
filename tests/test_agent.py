import unittest

from scout.agent import (TokenSnapshot, assess, briefing, detect_anomalies,
                         momentum_backtest)
from scout.sample_data import SAMPLE


class TestAssess(unittest.TestCase):
    def test_healthy_token_scores_higher_than_risky(self):
        scores = {a.snap.symbol: a for a in map(assess, SAMPLE)}
        self.assertGreater(scores["sol"].score, scores["risky"].score)
        self.assertEqual(scores["risky"].verdict, "AVOID")
        self.assertTrue(any("Mint authority" in r
                            for r in scores["risky"].risks))

    def test_missing_data_is_insufficient_not_invented(self):
        a = assess(TokenSnapshot(coin_id="x", symbol="x", name="X"))
        self.assertEqual(a.verdict, "INSUFFICIENT_DATA")

    def test_briefing_cites_sources_and_banners_sample(self):
        text = briefing([assess(s) for s in SAMPLE],
                        detect_anomalies(SAMPLE), "2026-12-11 20:30",
                        live=False)
        self.assertIn("SAMPLE DATA", text)
        self.assertIn("Powered by CoinGecko API", text)
        self.assertIn("Sources", text)


class TestBacktest(unittest.TestCase):
    def test_uptrend_strategy_beats_flat_and_charges_fees(self):
        prices = [100 * (1.01 ** i) for i in range(60)]
        out = momentum_backtest(prices, lookback=7, fee_bps=25)
        self.assertGreater(out["strategy_return_pct"], 0)
        self.assertGreaterEqual(out["switches"], 1)
        self.assertLessEqual(out["max_drawdown_pct"], 0)

    def test_short_history_errors_cleanly(self):
        self.assertIn("error", momentum_backtest([1, 2, 3]))


class TestAnomalies(unittest.TestCase):
    def test_outlier_and_churn_detected(self):
        snaps = [TokenSnapshot(coin_id=str(i), symbol=f"t{i}", name=f"T{i}",
                               change_24h=1.0, volume_24h=1e6,
                               market_cap=1e8) for i in range(10)]
        snaps.append(TokenSnapshot(coin_id="hot", symbol="hot", name="Hot",
                                   change_24h=90.0, volume_24h=3e8,
                                   market_cap=1e8))
        notes = detect_anomalies(snaps)
        self.assertTrue(any("HOT" in n and "outlier" in n for n in notes))
        self.assertTrue(any("turned over" in n for n in notes))


if __name__ == "__main__":
    unittest.main()
