# chainConnect Deck

A preview page showing BitconnectCoin (**BCC**) and BitconnectX (**BCCX**) side by side. It sits next to the hub and does not replace it.

**Live page:** https://thebcc.github.io/chainConnect.network/deck/

## What it shows

* Latest height, block age and health for each chain
* A peer radar with response times (no peer addresses on screen)
* Reachable peers over recent sweeps
* Block creatures, the same ones MeshCartographer hatches
* A time machine over the last 500 blocks and the gaps between them

## Check the chain yourself

Your browser rebuilds each of the 500 published headers, hashes it with Scrypt and checks that it links to the one before. **Tamper with one header** shows what a failure looks like.

This shows that the published copy is intact. It does **not** prove that the network agrees with it: recent blocks are stake blocks, with no proof of work to test. Compare the newest hash with your own node.

## Health

| State | Age of the newest block at the last sweep |
| :--- | :--- |
| `NORMAL` | Within that chain's usual gaps (99% of the last 2,000) |
| `QUIET` | Longer than usual |
| `STALLED` | Longer than any of those gaps |
| `UNKNOWN` | Not enough data to judge |

## How fresh is it?

As fresh as the last sweep. The page is static and cannot talk to the nodes itself.

## For machines

* [status.json](https://thebcc.github.io/chainConnect.network/status.json): height, tip hash, block age and alerts
* [llms.txt](https://thebcc.github.io/chainConnect.network/llms.txt): where the data is and how to check it

`status.json` is signed only if the repository has a `CHAINCONNECT_SIGNING_KEY` secret.

## Files

| File | Purpose |
| :--- | :--- |
| `index.html` | The page |
| `verify.js` | Header hashing and block creatures |
| `../scripts/build_deck.py` | Adds the Deck, `status.json` and `llms.txt` to the site |

No server, no wallet, no outside scripts.
