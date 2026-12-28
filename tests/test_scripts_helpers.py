#!/usr/bin/env python3
"""Stdlib unit tests for scripts/header_continuity.py and scripts/alert_transition.py."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.alert_transition import build_transition_key, evaluate_alert_transitions, tip_bucket
from scripts.header_continuity import check_chain_headers


class HeaderContinuityTests(unittest.TestCase):
    def test_linked_headers_within_skew(self) -> None:
        headers = [
            {"height": 100, "hash": "h100", "timestamp": 1700000000},
            {"height": 101, "prev_hash": "h100", "hash": "h101", "timestamp": 1700000060},
            {"height": 102, "prev_hash": "h101", "hash": "h102", "timestamp": 1700000120},
        ]
        report = check_chain_headers(headers, max_skew_seconds=7200)
        self.assertFalse(report["fork_suspected"])
        self.assertFalse(report["clock_drift_alert"])
        self.assertEqual(report["link_break_count"], 0)
        self.assertEqual(report["skew_flag_count"], 0)

    def test_broken_prev_hash_flags_fork(self) -> None:
        headers = [
            {"height": 100, "hash": "h100", "timestamp": 1700000000},
            {"height": 101, "prev_hash": "wrong", "hash": "h101", "timestamp": 1700000060},
        ]
        report = check_chain_headers(headers)
        self.assertTrue(report["fork_suspected"])
        self.assertEqual(report["link_break_count"], 1)

    def test_clock_skew_separate_from_fork(self) -> None:
        headers = [
            {"height": 100, "hash": "h100", "timestamp": 1700000000},
            {"height": 101, "prev_hash": "h100", "hash": "h101", "timestamp": 1700020000},
        ]
        report = check_chain_headers(headers, max_skew_seconds=7200)
        self.assertFalse(report["fork_suspected"])
        self.assertTrue(report["clock_drift_alert"])
        self.assertEqual(report["skew_flag_count"], 1)


class AlertTransitionTests(unittest.TestCase):
    def test_tip_bucket_and_key(self) -> None:
        self.assertEqual(tip_bucket(656015, bucket_size=10), "656010")
        self.assertEqual(tip_bucket(-1, bucket_size=10), "unknown")
        self.assertEqual(
            build_transition_key("bccx", "stalled_tip_notice", 656015, bucket_size=10),
            ("BCCX", "STALLED_TIP_NOTICE", "656010"),
        )

    def test_dedup_entry_and_recovery(self) -> None:
        prev = {
            "BCC": {"key": ["BCC", "ONLINE", "2429320"], "status": "ONLINE", "tip": 2429324},
            "BCCX": {"key": ["BCCX", "STALLED_TIP_NOTICE", "656010"], "status": "STALLED_TIP_NOTICE", "tip": 656015},
        }
        # Same stall bucket -> zero alerts
        alerts_same, _ = evaluate_alert_transitions(
            prev,
            {
                "BCC": {"status": "ONLINE", "consensus_tip": 2429329},
                "BCCX": {"status": "STALLED_TIP_NOTICE", "consensus_tip": 656015},
            },
        )
        self.assertEqual(alerts_same, [])

        # BCCX recovers while BCC stays in the same bucket -> one RECOVERED alert
        alerts_rec, next_state = evaluate_alert_transitions(
            prev,
            {
                "BCC": {"status": "ONLINE", "consensus_tip": 2429329},
                "BCCX": {"status": "ONLINE", "consensus_tip": 656025},
            },
        )

        self.assertEqual(len(alerts_rec), 1)
        self.assertEqual(alerts_rec[0]["chain"], "BCCX")
        self.assertEqual(alerts_rec[0]["event"], "RECOVERED")
        self.assertEqual(next_state["BCCX"]["status"], "ONLINE")


if __name__ == "__main__":
    unittest.main()
