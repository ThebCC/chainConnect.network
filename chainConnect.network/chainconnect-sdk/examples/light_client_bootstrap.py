from chainconnect_sdk import ChainConnectClient


def main() -> None:
    client = ChainConnectClient(connect_timeout=5.0, io_timeout=4.0)
    for chain in ("BCC", "BCCX"):
        report = client.probe_chain(chain)
        manifest = client.build_manifest(chain, report)
        print(chain, "-> primary:", manifest["primary_relay"], "verified:", manifest["verified_endpoints"])


if __name__ == "__main__":
    main()
