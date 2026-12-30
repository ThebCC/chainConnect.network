// Scrypt (n=1024, r=1, p=1) header checks and block creatures, run in the visitor's browser.
(function (root) {
  "use strict";
  const K = new Uint32Array([
    0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
    0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
    0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
    0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2]);
  const rotr = (x, n) => (x >>> n) | (x << (32 - n));
  function sha256(data) {
    const len = data.length, total = ((len + 72) >> 6) << 6;
    const m = new Uint8Array(total); m.set(data); m[len] = 0x80;
    const dv = new DataView(m.buffer); dv.setUint32(total - 4, len * 8);
    const h = new Uint32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]);
    const w = new Uint32Array(64);
    for (let o = 0; o < total; o += 64) {
      for (let i = 0; i < 16; i++) w[i] = dv.getUint32(o + i * 4);
      for (let i = 16; i < 64; i++) {
        const x = w[i - 15], y = w[i - 2];
        w[i] = w[i - 16] + (rotr(x, 7) ^ rotr(x, 18) ^ (x >>> 3)) + w[i - 7] + (rotr(y, 17) ^ rotr(y, 19) ^ (y >>> 10));
      }
      let [a, b, c, d, e, f, g, k] = h;
      for (let i = 0; i < 64; i++) {
        const t1 = (k + (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + w[i]) | 0;
        const t2 = ((rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) | 0;
        k = g; g = f; f = e; e = (d + t1) | 0; d = c; c = b; b = a; a = (t1 + t2) | 0;
      }
      [a, b, c, d, e, f, g, k].forEach((v, i) => { h[i] += v; });
    }
    const out = new Uint8Array(32), ov = new DataView(out.buffer);
    h.forEach((v, i) => ov.setUint32(i * 4, v));
    return out;
  }
  const join = (a, b) => { const r = new Uint8Array(a.length + b.length); r.set(a); r.set(b, a.length); return r; };
  function hmac(key, msg) {
    if (key.length > 64) key = sha256(key);
    const i = new Uint8Array(64).fill(0x36), o = new Uint8Array(64).fill(0x5c);
    key.forEach((v, n) => { i[n] ^= v; o[n] ^= v; });
    return sha256(join(o, sha256(join(i, msg))));
  }
  function pbkdf2(pass, salt, length) { // one iteration, as scrypt uses
    const out = new Uint8Array(length);
    for (let n = 1, at = 0; at < length; n++, at += 32) {
      out.set(hmac(pass, join(salt, new Uint8Array([0, 0, 0, n]))).subarray(0, length - at), at);
    }
    return out;
  }
  function salsa8(B) {
    const x = B.slice();
    const q = (a, b, c, n) => { const s = (x[b] + x[c]) | 0; x[a] ^= (s << n) | (s >>> (32 - n)); };
    for (let i = 0; i < 4; i++) {
      q(4,0,12,7); q(8,4,0,9); q(12,8,4,13); q(0,12,8,18); q(9,5,1,7); q(13,9,5,9); q(1,13,9,13); q(5,1,13,18);
      q(14,10,6,7); q(2,14,10,9); q(6,2,14,13); q(10,6,2,18); q(3,15,11,7); q(7,3,15,9); q(11,7,3,13); q(15,11,7,18);
      q(1,0,3,7); q(2,1,0,9); q(3,2,1,13); q(0,3,2,18); q(6,5,4,7); q(7,6,5,9); q(4,7,6,13); q(5,4,7,18);
      q(11,10,9,7); q(8,11,10,9); q(9,8,11,13); q(10,9,8,18); q(12,15,14,7); q(13,12,15,9); q(14,13,12,13); q(15,14,13,18);
    }
    for (let i = 0; i < 16; i++) B[i] = (B[i] + x[i]) | 0;
  }
  const V = new Int32Array(1024 * 32), X = new Int32Array(32), T = new Int32Array(16);
  function blockMix() {
    T.set(X.subarray(16));
    for (let i = 0; i < 16; i++) T[i] ^= X[i];
    salsa8(T); const first = T.slice();
    for (let i = 0; i < 16; i++) T[i] ^= X[16 + i];
    salsa8(T); X.set(first); X.set(T, 16);
  }
  function scrypt(header) {
    const b = pbkdf2(header, header, 128), dv = new DataView(b.buffer);
    for (let i = 0; i < 32; i++) X[i] = dv.getInt32(i * 4, true);
    for (let i = 0; i < 1024; i++) { V.set(X, i * 32); blockMix(); }
    for (let i = 0; i < 1024; i++) {
      const j = (X[16] & 1023) * 32;
      for (let k = 0; k < 32; k++) X[k] ^= V[j + k];
      blockMix();
    }
    for (let i = 0; i < 32; i++) dv.setInt32(i * 4, X[i], true);
    return pbkdf2(header, b, 32);
  }
  const hex = bytes => Array.from(bytes, v => v.toString(16).padStart(2, "0")).join("");
  const unhexReversed = text => Uint8Array.from(text.match(/../g).reverse(), p => parseInt(p, 16));
  function headerBytes(row) {
    const h = new Uint8Array(80), dv = new DataView(h.buffer);
    dv.setInt32(0, row.version, true);
    h.set(unhexReversed(row.prev_hash), 4);
    h.set(unhexReversed(row.merkle_root), 36);
    dv.setUint32(68, Date.parse(row.timestamp_utc) / 1000, true);
    dv.setUint32(72, parseInt(row.bits, 16), true);
    dv.setUint32(76, row.nonce, true);
    return h;
  }
  const blockHash = row => hex(scrypt(headerBytes(row)).reverse());

  // BLAKE2b, only so a block hatches the same creature as in MeshCartographer.
  const IV = ["6a09e667f3bcc908","bb67ae8584caa73b","3c6ef372fe94f82b","a54ff53a5f1d36f1","510e527fade682d1","9b05688c2b3e6c1f","1f83d9abfb41bd6b","5be0cd19137e2179"].map(v => BigInt("0x" + v));
  const SIGMA = [[0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15],[14,10,4,8,9,15,13,6,1,12,0,2,11,7,5,3],[11,8,12,0,5,2,15,13,10,14,3,6,7,1,9,4],[7,9,3,1,13,12,11,14,2,6,5,10,4,0,15,8],[9,0,5,7,2,4,10,15,14,1,11,12,6,8,3,13],[2,12,6,10,0,11,8,3,4,13,7,5,15,14,1,9],[12,5,1,15,14,13,4,10,0,7,6,3,9,2,8,11],[13,11,7,14,12,1,3,9,5,0,15,4,8,6,2,10],[6,15,14,9,11,3,0,8,12,2,13,7,1,4,10,5],[10,2,8,4,7,6,1,5,15,11,9,14,3,12,13,0]];
  const M64 = (1n << 64n) - 1n;
  const ror = (x, n) => ((x >> n) | (x << (64n - n))) & M64;
  function blake2b(data, size) { // single block, inputs up to 128 bytes
    const h = IV.slice(); h[0] ^= 0x01010000n ^ BigInt(size);
    const block = new Uint8Array(128); block.set(data);
    const dv = new DataView(block.buffer), m = [];
    for (let i = 0; i < 16; i++) m.push(dv.getBigUint64(i * 8, true));
    const v = h.concat(IV); v[12] ^= BigInt(data.length); v[14] ^= M64;
    const G = (a, b, c, d, x, y) => {
      v[a] = (v[a] + v[b] + x) & M64; v[d] = ror(v[d] ^ v[a], 32n); v[c] = (v[c] + v[d]) & M64; v[b] = ror(v[b] ^ v[c], 24n);
      v[a] = (v[a] + v[b] + y) & M64; v[d] = ror(v[d] ^ v[a], 16n); v[c] = (v[c] + v[d]) & M64; v[b] = ror(v[b] ^ v[c], 63n);
    };
    for (let r = 0; r < 12; r++) {
      const s = SIGMA[r % 10];
      [[0,4,8,12],[1,5,9,13],[2,6,10,14],[3,7,11,15],[0,5,10,15],[1,6,11,12],[2,7,8,13],[3,4,9,14]]
        .forEach((q, i) => G(q[0], q[1], q[2], q[3], m[s[i * 2]], m[s[i * 2 + 1]]));
    }
    const out = new Uint8Array(64), ov = new DataView(out.buffer);
    for (let i = 0; i < 8; i++) ov.setBigUint64(i * 8, h[i] ^ v[i] ^ v[i + 8], true);
    return out.subarray(0, size);
  }
  function creature(hash) {
    const d = blake2b(new TextEncoder().encode(hash), 8);
    const bits = ((d[0] << 24) | (d[1] << 16) | (d[2] << 8) | d[3]) >>> 0;
    const cells = [];
    for (let row = 0; row < 7; row++) for (let col = 0; col < 4; col++) {
      if ((bits >>> (row * 4 + col)) & 1 || (col === 3 && row >= 2 && row <= 4)) {
        cells.push([col, row]); if (col < 3) cells.push([6 - col, row]);
      }
    }
    return { cells, rarity: d[4] < 4 ? "LEGENDARY" : d[4] < 20 ? "RARE" : "common" };
  }
  const api = { sha256, scrypt, blockHash, headerBytes, blake2b, creature, hex };
  if (typeof module !== "undefined") module.exports = api; else root.CC = api;
})(this);
