import hashlib, importlib.util, json, socket, struct, sys, tempfile, threading, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fh = load("fetch_headers", "block-explorer/fetch_headers.py")
guard = load("guard_peer_snapshots", "scripts/guard_peer_snapshots.py")
CFG = fh.CHAINS["BCC"]
GENESIS = CFG["genesis"]


def make_chain(n, parent=GENESIS, salt=0):
    out = []
    for i in range(n):
        raw = struct.pack("<i32s32sIII", 6, bytes.fromhex(parent)[::-1],
                          hashlib.sha256(b"%d-%d" % (salt, i)).digest(), 1500000000 + i * 60, 0x1E0FFFFF, i)
        out.append(raw)
        parent = fh.block_hash(raw)
    return out


def headers_payload(batch):
    return fh.encode_varint(len(batch)) + b"".join(r + b"\x00\x00" for r in batch)


class Peer:
    """Answers like the real nodes: blocks after the first locator hash it knows."""

    def __init__(self, chain):
        self.chain = chain
        self.index = {fh.block_hash(r): i + 1 for i, r in enumerate(chain)}
        self.requests = 0
        self.sock = socket.create_server(("127.0.0.1", 0))
        self.port = self.sock.getsockname()[1]
        threading.Thread(target=self.serve, daemon=True).start()

    def serve(self):
        try:
            while True:
                conn = self.sock.accept()[0]
                with conn:
                    try:
                        self.talk(conn)
                    except (OSError, EOFError):
                        pass
        except OSError:
            pass

    def talk(self, c):
        send = lambda cmd, body=b"": c.sendall(fh.make_msg(CFG["magic"], cmd, body))
        while True:
            cmd, body = fh.recv_msg(c, CFG["magic"])
            if cmd == "version":
                ua = fh.encode_varstr("/fake:1/")
                send("version", bytes(80) + ua + struct.pack("<i", len(self.chain)))
                send("verack")
            elif cmd == "getheaders":
                self.requests += 1
                n, off = fh.read_varint(body, 4)
                locs = [body[off + 32 * i: off + 32 * i + 32][::-1].hex() for i in range(n)]
                start = next((self.index[h] for h in locs if h in self.index), 0)
                send("headers", headers_payload(self.chain[start:start + 2000]))


class ExplorerHeaderTests(unittest.TestCase):
    def fetch(self, peer, rows, **kw):
        old = CFG["port"]
        CFG["port"] = peer.port
        try:
            return fh.fetch_for_chain("BCC", ["127.0.0.1"], rows, timeout=5, **kw)
        finally:
            CFG["port"] = old

    def assert_linked(self, rows, chain):
        for r in rows:
            self.assertEqual(r["hash"], fh.block_hash(chain[r["height"] - 1]))
        for a, b in zip(rows, rows[1:]):
            self.assertEqual(b["prev_hash"], a["hash"])

    def test_both_trailing_bytes_are_skipped(self):
        chain = make_chain(3)
        self.assertEqual(fh.parse_headers_payload(headers_payload(chain)), chain)

    def test_walks_to_tip_then_only_fetches_new_blocks(self):
        chain = make_chain(4500)
        peer = Peer(chain[:4400])
        rows, source, state = self.fetch(peer, [])
        self.assertEqual((len(rows), rows[-1]["height"], state["synced"], state["peer_height"]), (2000, 4400, True, 4400))
        self.assert_linked(rows, chain)
        peer2 = Peer(chain)
        rows, _, state = self.fetch(peer2, rows)
        self.assertEqual((rows[-1]["height"], peer2.requests, state["synced"]), (4500, 1, True))
        self.assert_linked(rows, chain)

    def test_time_limit_saves_progress_and_resumes(self):
        chain = make_chain(4500)
        rows, _, state = self.fetch(Peer(chain), [], max_seconds=0)
        self.assertEqual((rows[-1]["height"], state["synced"]), (2000, False))
        rows, _, state = self.fetch(Peer(chain), rows)
        self.assertEqual((rows[-1]["height"], state["synced"]), (4500, True))
        self.assert_linked(rows, chain)

    def test_ctrl_c_keeps_progress(self):
        chain = make_chain(4500)
        real, calls = fh.HeaderWalk.add, []

        def add(walk, batch):
            if calls:
                raise KeyboardInterrupt
            calls.append(1)
            real(walk, batch)

        fh.HeaderWalk.add = add
        try:
            rows, _, state = self.fetch(Peer(chain), [])
        finally:
            fh.HeaderWalk.add = real
        self.assertEqual((rows[-1]["height"], state["interrupted"], state["synced"]), (2000, True, False))
        self.assert_linked(rows, chain)

    def test_reorg_replaces_the_orphaned_blocks(self):
        chain = make_chain(300)
        rows, _, _ = self.fetch(Peer(chain), [])
        fork = chain[:295] + make_chain(8, parent=fh.block_hash(chain[294]), salt=1)
        rows, _, _ = self.fetch(Peer(fork), rows)
        self.assertEqual(rows[-1]["height"], 303)
        self.assert_linked(rows, fork)

    def test_bad_saved_index_is_discarded(self):
        rows, _, _ = self.fetch(Peer(make_chain(20)), [])
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "h.jsonl"
            p.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
            self.assertEqual(len(fh.load_existing_index(p)), 20)
            rows[7]["hash"] = "00" * 32
            p.write_text("\n".join(map(json.dumps, rows)), encoding="utf-8")
            self.assertEqual(fh.load_existing_index(p), [])

    def test_unlinked_headers_are_not_published(self):
        chain = make_chain(10)
        chain[5] = make_chain(1, parent="11" * 32)[0]
        rows, source, state = self.fetch(Peer(chain), [])
        self.assertEqual((rows, source, state["synced"]), ([], None, False))


class GuardTests(unittest.TestCase):
    def test_guard_is_per_chain(self):
        peers = {"chains": {"BCC": {"reachable_count": 3}, "BCCX": {"reachable_count": 0}}}
        self.assertEqual(guard.files_to_restore(peers), ["p2p-seed/peers-bccx.dat", "p2p-seed/nodes.txt"])
        peers["chains"]["BCCX"]["reachable_count"] = 1
        self.assertEqual(guard.files_to_restore(peers), [])


if __name__ == "__main__":
    unittest.main()
