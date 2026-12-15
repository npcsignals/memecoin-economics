"""Shared integer-unit and Anchor helpers for scoped ledger replays."""
import csv
import json
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from statistics import median
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data'
RPC = ROOT / 'evidence/rpc'
MINT = '8Z8QQStwHsmwaR1eLAXx82999SVoHKFnAvcvvzsqpump'
POOL = '6nxnbkkDzqGeFu3jycXmQWh8WAcCcHggehiTo1cfFAh5'
AMM = 'pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA'
USDC = 'EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v'
WSOL = 'So11111111111111111111111111111111111111112'
PAYOUT = 'BNrYNyQZhdGRs8Rvi98WGTjhxab2wFTdGtVjW72RGyh4'
LIBRA = '61yKS9bjxWdqNgAHt439DfoNfwK3uKPAJGWAsFkC5M4C'
SUB = '3bzbmH78ceeg8fn4MKpB5jjv51SZVPCQ59f7ZWbE1uUs'
ABC = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'
IDL = json.loads((ROOT / 'evidence/pump-amm-idl.json').read_text())


def base58_decode(text):
    number = 0
    for char in text:
        number = number * 58 + ABC.index(char)
    zeroes = len(text) - len(text.lstrip('1'))
    return bytes(zeroes) + number.to_bytes((number.bit_length()+7)//8, 'big')


def base58_encode(data):
    number = int.from_bytes(data,'big')
    pieces = []
    while number:
        number, remainder = divmod(number, 58)
        pieces.append(ABC[remainder])
    zeroes = len(data) - len(data.lstrip(b'\0'))
    return '1' * zeroes + ''.join(reversed(pieces))


def instructions(r):
    message = r['transaction']['message']
    yield from message['instructions']
    for group in r['meta'].get('innerInstructions') or []:
        yield from group['instructions']


def program_events(r):
    accepted = {bytes(e['discriminator']):e['name'] for e in IDL['events']
                if e['name'] in {'BuyEvent','SellEvent'}}
    fields = {t['name']:t['type']['fields'] for t in IDL['types'] if t['name'] in accepted.values()}
    for i in instructions(r):
        if i.get('programId') != AMM or 'data' not in i:
            continue
        body = base58_decode(i['data'])
        if body[:8].hex() != 'e445a52e51cb9a1d' or body[8:16] not in accepted:
            continue
        name = accepted[body[8:16]]
        pos = 16
        decoded = {'event':name}
        for field in fields[name]:
            width = {'i64':8,'u64':8,'pubkey':32}[field['type']]
            raw = body[pos:pos+width]
            if len(raw) != width:
                raise ValueError('Truncated Anchor event')
            decoded[field['name']] = (base58_encode(raw) if width==32 else
                                      int.from_bytes(raw,'little',signed=field['type']=='i64'))
            pos += width
            if field['name']=='coin_creator_fee':
                break
        yield decoded


def owner_amount(r, owner, mint, side):
    return sum(int(e['uiTokenAmount']['amount']) for e in r['meta'][side+'TokenBalances']
               if e.get('owner') == owner and e['mint'] == mint)


def token_delta(r, owner, mint):
    return owner_amount(r,owner,mint,'post') - owner_amount(r,owner,mint,'pre')


def instruction_wsol_delta(r, account):
    balance=0
    for instruction in instructions(r):
        parsed=instruction.get('parsed')
        if not isinstance(parsed,dict) or parsed.get('type')!='transferChecked':
            continue
        entry=parsed['info']
        if entry['mint']!=WSOL:
            continue
        amount=int(entry['tokenAmount']['amount'])
        balance+=amount*((entry['destination']==account)-(entry['source']==account))
    return balance


def account_delta(r, owner):
    keys = r['transaction']['message']['accountKeys']
    for i,k in enumerate(keys):
        if k['pubkey']==owner:
            return r['meta']['postBalances'][i] - r['meta']['preBalances'][i]
    return 0


def save(name, fields, rows):
    with (OUT / name).open('w',newline='') as target:
        writer = csv.DictWriter(target, fieldnames=fields, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
