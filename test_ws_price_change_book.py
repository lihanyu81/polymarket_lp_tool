"""Regression: PolymarketWsHub.market_apply_price_change keeps L2 bids and asks synchronized."""

from __future__ import annotations

import time
import unittest

from passive_liquidity.polymarket_ws_state import PolymarketWsHub
from passive_liquidity.simple_price_policy import decide_simple_price


class TestWsPriceChangeBookSync(unittest.TestCase):
    def test_price_change_updates_l2_levels_and_prevents_false_cancel(self) -> None:
        now_ms = str(int(time.time() * 1000))
        hub = PolymarketWsHub(stale_sec=25.0)
        hub.market_mark_subscription_ok(True)
        hub.market_set_connected(True)

        hub.market_apply_book(
            {
                "event_type": "book",
                "asset_id": "tok1",
                "timestamp": now_ms,
                "bids": [
                    {"price": "0.47", "size": "100"},
                    {"price": "0.48", "size": "100"},
                    {"price": "0.49", "size": "100"},
                    {"price": "0.50", "size": "100"},
                ],
                "asks": [
                    {"price": "0.52", "size": "100"},
                    {"price": "0.53", "size": "100"},
                    {"price": "0.54", "size": "100"},
                ],
            }
        )

        hub.market_apply_price_change(
            {
                "event_type": "price_change",
                "timestamp": now_ms,
                "price_changes": [
                    {"asset_id": "tok1", "side": "SELL", "price": "0.52", "size": "0", "best_bid": "0.50", "best_ask": "0.53"},
                    {"asset_id": "tok1", "side": "SELL", "price": "0.53", "size": "0", "best_bid": "0.50", "best_ask": "0.54"},
                    {"asset_id": "tok1", "side": "SELL", "price": "0.54", "size": "0", "best_bid": "0.50", "best_ask": "0.57"},
                    {"asset_id": "tok1", "side": "SELL", "price": "0.57", "size": "100", "best_bid": "0.50", "best_ask": "0.57"},
                    {"asset_id": "tok1", "side": "SELL", "price": "0.58", "size": "100", "best_bid": "0.50", "best_ask": "0.57"},
                    {"asset_id": "tok1", "side": "SELL", "price": "0.59", "size": "100", "best_bid": "0.50", "best_ask": "0.57"},
                    {"asset_id": "tok1", "side": "BUY", "price": "0.53", "size": "100", "best_bid": "0.53", "best_ask": "0.57"},
                    {"asset_id": "tok1", "side": "BUY", "price": "0.54", "size": "100", "best_bid": "0.54", "best_ask": "0.57"},
                    {"asset_id": "tok1", "side": "BUY", "price": "0.55", "size": "100", "best_bid": "0.55", "best_ask": "0.57"},
                ],
            }
        )

        wob = hub.orderbook_from_ws("tok1")
        self.assertIsNotNone(wob)
        assert wob is not None
        self.assertAlmostEqual(wob.mid or 0.0, 0.56, places=6)

        decision, meta = decide_simple_price(
            side="BUY",
            price=0.49,
            mid=float(wob.mid),
            tick=0.01,
            delta=0.03,
            bids=wob.bids,
            asks=wob.asks,
            best_bid=wob.best_bid,
            best_ask=wob.best_ask,
        )
        self.assertEqual(decision.action, "replace")
        self.assertAlmostEqual(float(decision.new_price or 0.0), 0.54, places=6)
        self.assertEqual(meta["candidate_prices"], [0.53, 0.54, 0.55])

    def test_price_change_zero_size_removes_ghost_level_across_format_variants(self) -> None:
        now_ms = str(int(time.time() * 1000))
        hub = PolymarketWsHub(stale_sec=25.0)
        hub.market_mark_subscription_ok(True)
        hub.market_set_connected(True)
        hub.market_apply_book(
            {
                "event_type": "book",
                "asset_id": "tok2",
                "timestamp": now_ms,
                "bids": [
                    {"price": "0.48", "size": "100"},
                    {"price": "0.49", "size": "100"},
                    {"price": "0.50", "size": "100"},
                ],
                "asks": [{"price": "0.52", "size": "100"}],
            }
        )
        hub.market_apply_price_change(
            {
                "event_type": "price_change",
                "timestamp": now_ms,
                "price_changes": [
                    {"asset_id": "tok2", "side": "BUY", "price": "0.5", "size": "0", "best_bid": "0.49", "best_ask": "0.52"},
                ],
            }
        )
        wob = hub.orderbook_from_ws("tok2")
        assert wob is not None
        self.assertEqual(sorted(float(b["price"]) for b in wob.bids), [0.48, 0.49])
        self.assertAlmostEqual(float(wob.best_bid or 0.0), 0.49, places=6)

    def test_disconnect_invalidates_snapshot_until_next_full_book(self) -> None:
        now_ms = str(int(time.time() * 1000))
        hub = PolymarketWsHub(stale_sec=25.0)
        hub.market_mark_subscription_ok(True)
        hub.market_set_connected(True)
        hub.market_apply_book(
            {
                "event_type": "book",
                "asset_id": "tok3",
                "timestamp": now_ms,
                "bids": [{"price": "0.50", "size": "100"}],
                "asks": [{"price": "0.52", "size": "100"}],
            }
        )
        hub.market_set_connected(False)
        hub.market_set_connected(True)
        hub.market_apply_price_change(
            {
                "event_type": "price_change",
                "timestamp": now_ms,
                "price_changes": [
                    {"asset_id": "tok3", "side": "BUY", "price": "0.51", "size": "50", "best_bid": "0.51", "best_ask": "0.52"},
                ],
            }
        )
        wob = hub.orderbook_from_ws("tok3")
        assert wob is not None
        self.assertEqual(wob.bids, [])
        self.assertEqual(wob.asks, [])


if __name__ == "__main__":
    unittest.main()
