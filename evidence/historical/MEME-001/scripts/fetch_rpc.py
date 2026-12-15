"""Capture finalized Solana JSON-RPC responses for the listed transaction signatures."""
import csv
import json
import os
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
endpoint = os.environ.get("MEME_SOLANA_RPC", "https://api.mainnet-beta.solana.com")
def capture(rows):
    for row in rows:
        if (ROOT / f'evidence/rpc/{row["id"]}.json').exists():
            continue
        payload = dict(jsonrpc="2.0", id=row["id"], method="getTransaction",
                       params=[row["signature"], dict(encoding="jsonParsed", commitment="finalized",
                                                       maxSupportedTransactionVersion=1)])
        request = Request(endpoint, data=json.dumps(payload).encode(),
                          headers={"Content-Type": "application/json"})
        try:
            with urlopen(request, timeout=12) as response:
                result = json.load(response)
            if not result.get("result"):
                raise ValueError(str(result))
            (ROOT / f'evidence/rpc/{row["id"]}.json').write_text(json.dumps(result, indent=2)+"\n")
            print(row["id"], result["result"]["slot"])
        except (ValueError, OSError) as error:
            print(row["id"], error)


if __name__ == "__main__":
    for filename in ("signatures.csv", "block0-references.csv"):
        with (ROOT / "data" / filename).open() as source:
            capture(csv.DictReader(source))
