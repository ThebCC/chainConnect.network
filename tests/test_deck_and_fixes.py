import hashlib, importlib.util, json, os, struct, subprocess, sys, tempfile, textwrap, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


status = load("render_status", "network-status/render_status.py")
seeder = load("seeder", "dns-seeder/seeder.py")
packer = load("pack_bootstrap", "bootstrap-archives/pack_bootstrap.py")
bp = load("blockpress2", "blockpress/blockpress.py")
deck = load("build_deck", "scripts/build_deck.py")


class Tests(unittest.TestCase):
    def test_stall_is_judged_by_block_age(self):
        timing = {"last_block_age_seconds": 3600, "stalled_after_seconds": 7200}
        alerts = lambda t: status.evaluate_alerts(3, 1, 100, 100, {"100": 3}, t)
        self.assertEqual(alerts(timing), [])
        timing["last_block_age_seconds"] = 8000
        self.assertTrue(alerts(timing)[0].startswith("STALLED_TIP_NOTICE"))
        self.assertEqual(alerts({}), [])

    def test_seeder_reads_peers_json_per_chain(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "peers.json"
            p.write_text(json.dumps({"chains": {
                "BCC": {"public_opt_in_peers": ["8.8.8.8:9239", "[2001:4860:4860::8888]:9239", "192.168.1.2:9239"]},
                "BCCX": {"public_opt_in_peers": ["1.1.1.1:33089"]}}}), encoding="utf-8")
            self.assertEqual(seeder._load_clearnet_ips(p, "bcc"), (["8.8.8.8"], ["2001:4860:4860::8888"]))
            self.assertEqual(seeder._load_clearnet_ips(p, "bccx"), (["1.1.1.1"], []))

    @unittest.skipIf(os.name == "nt", "uses a POSIX lock holder")
    def test_wallet_lock_is_detected_without_writing(self):
        with tempfile.TemporaryDirectory() as d:
            lock = Path(d) / ".lock"
            lock.write_bytes(b"")
            before = lock.stat().st_mtime_ns
            self.assertFalse(packer._is_wallet_locked(Path(d)))
            holder = subprocess.Popen([sys.executable, "-c", textwrap.dedent(f"""
                import fcntl, sys
                f = open({str(lock)!r}, "r+b"); fcntl.lockf(f, fcntl.LOCK_EX)
                print("held", flush=True); sys.stdin.read()""")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            try:
                holder.stdout.readline()
                self.assertTrue(packer._is_wallet_locked(Path(d)))
            finally:
                holder.communicate()
            self.assertEqual((lock.stat().st_mtime_ns, lock.read_bytes()), (before, b""))

    def test_orphans_are_marked(self):
        blocks = [{"hash": h, "prev_hash": p} for h, p in (("a", "0"), ("b", "a"), ("x", "a"), ("c", "b"))]
        bp.mark_orphans(blocks)
        self.assertEqual([b["hash"] for b in blocks if b["orphan"]], ["x"])

    def test_status_json_has_no_addresses(self):
        health = json.loads((ROOT / "network-status/health.json").read_text(encoding="utf-8"))
        out = deck.build_status(health, {"chains": {}})
        self.assertEqual(set(out["chains"]), {"BCC", "BCCX"})
        self.assertNotIn("endpoint", json.dumps(out))


if __name__ == "__main__":
    unittest.main()
