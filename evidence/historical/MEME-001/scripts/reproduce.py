"""Verify saved finalized responses and derive chain tables in integer base units."""
import argparse
import csv
import io
import json
from decimal import Decimal
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TRADER = "GAfgoagZMmKf4Kny77L4K983oH3LUQcgSR1cLWpFuKkg"
MINT = "8Z8QQStwHsmwaR1eLAXx82999SVoHKFnAvcvvzsqpump"
RECIPIENT = "3bzbmH78ceeg8fn4MKpB5jjv51SZVPCQ59f7ZWbE1uUs"
SOURCE = "DQ5JWbJyWdJeyBxZuuyu36sUBud6L6wo3aN1QC1bRmsR"


def amount(entries):
    return sum(int(entry["uiTokenAmount"]["amount"]) for entry in entries
               if entry["owner"] == TRADER and entry["mint"] == MINT)


def serialize(rows):
    buffer = io.StringIO(newline="")
    csv.writer(buffer, lineterminator="\n").writerows(rows)
    return buffer.getvalue()


def derive():
    swaps = [["id", "utc", "slot", "native_delta_lamports", "fee_lamports", "token_delta_base_units"]]
    funding = [["id", "utc", "slot", "source", "destination", "transfer_lamports", "network_fee_lamports"]]
    with (ROOT / "data/signatures.csv").open() as evidence:
        for item in csv.DictReader(evidence):
            identifier, signature = item["id"], item["signature"]
            record = json.loads((ROOT / f"evidence/rpc/{identifier}.json").read_text())["result"]
            metadata, transaction = record["meta"], record["transaction"]
            assert transaction["signatures"][0] == signature and metadata["err"] is None, identifier
            message = transaction["message"]
            utc = datetime.fromtimestamp(record["blockTime"], timezone.utc).isoformat()
            if int(identifier[2:]) <= 4:
                assert message["accountKeys"][0]["pubkey"] == TRADER
                assert message["accountKeys"][0]["signer"]
                delta = metadata["postBalances"][0] - metadata["preBalances"][0]
                tokens = amount(metadata["postTokenBalances"]) - amount(metadata["preTokenBalances"])
                swaps.append([identifier, utc, record["slot"], delta, metadata["fee"], tokens])
                continue
            for instruction in message["instructions"]:
                parsed = instruction.get("parsed", {})
                if instruction.get("program") != "system" or parsed.get("type") != "transfer":
                    continue
                details = parsed["info"]
                if RECIPIENT in (details["source"], details["destination"]):
                    funding.append([identifier, utc, record["slot"], details["source"],
                                    details["destination"], details["lamports"], metadata["fee"]])
    assert swaps[1][5] == -swaps[2][5] and swaps[3][5] == -swaps[4][5]
    assert sum(row[3] for row in swaps[1:]) == -200558453
    assert sum(row[4] for row in swaps[1:]) == 60000
    assert any(row[0] == "TX5" and row[5] == 336161625300 for row in funding)
    assert any(row[0] == "TX8" and row[3] == SOURCE and row[5] == 99064439440 for row in funding)
    assert any(row[0] == "TX7" and row[5] == 99064434439 for row in funding)
    subtotal = sum(row[5] for row in funding if row[0] in {"TX5", "TX12"})
    assert subtotal == 504510395965
    assert any(row[0] == "TX10" and row[5] == 377429800000 for row in funding)
    return {"matched-trades.csv": serialize(swaps), "funding-transfers.csv": serialize(funding)}


def verify_block0():
    boost = ROOT / "evidence/rpc/B0-1.json"
    receipt = json.loads(boost.read_text())["result"]
    idl = json.loads((ROOT / "evidence/block0-idl-excerpt.json").read_text())
    with (ROOT / "data/block0-references.csv").open() as refs:
        references = list(csv.DictReader(refs))
    for row in references:
        path = ROOT / f'evidence/rpc/{row["id"]}.json'
        if path.exists():
            result = json.loads(path.read_text())["result"]
            assert result["transaction"]["signatures"][0] == row["signature"]
            assert result["meta"]["err"] is None
    assert "Program log: Instruction: SetBlock0TaxBps" in receipt["meta"]["logMessages"]
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    pump_program = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
    instruction = next(i for group in receipt["meta"]["innerInstructions"]
                       for i in group["instructions"] if i["programId"] == pump_program)
    number = 0
    for digit in instruction["data"]:
        number = number * 58 + alphabet.index(digit)
    data = number.to_bytes(16, "big")
    assert data[:8] == bytes(idl["discriminator"])
    assert idl["args"] == [{"name": "block0_tax_bps", "type": "u64"}]
    assert int.from_bytes(data[8:], "little") == 100
    print("Block0 activation: 100 basis points")


def check_reported_ratios():
    assert round(Decimal(5517) / 289484 * 100, 2) == Decimal("1.91")
    assert round(Decimal(4338) / 655770 * 100, 4) == Decimal("0.6615")
    print("Published count ratios checked")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    verify_block0()
    check_reported_ratios()
    for name, contents in derive().items():
        path = ROOT / "data" / name
        if args.check:
            assert path.read_text() == contents, name
        else:
            path.write_text(contents)
        print(name, "verified" if args.check else "generated")


if __name__ == "__main__":
    main()
