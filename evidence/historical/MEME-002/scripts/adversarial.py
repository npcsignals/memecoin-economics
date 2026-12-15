"""Recheck the central totals with a second implementation independent of analyze.py."""
import csv
import hashlib
import json
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

root=Path(__file__).resolve().parents[1]
data=root/'data'
with ZipFile(root/'baseline/MEME-001-documentation.zip') as source:
    base='memecoin-economics/'
    tx={name:json.loads(source.read(base+f'evidence/rpc/{name}.json'))['result']
        for name in ('TX1','TX2','TX3','TX4','TX5','TX9','TX10','TX12')}
    mappings={'MEME-001-article.md':'article/MEME-001-article.md',
              'MEME-001-quality-review.md':'qa/MEME-001-quality-review.md',
              'MEME-001-executive-summary.md':'MEME-001-executive-summary.md'}
    for standalone,embedded in mappings.items():
        assert (root/'baseline'/standalone).read_bytes()==source.read(base+embedded)
    for line in source.read(base+'qa/EVIDENCE-SHA256.txt').decode().splitlines():
        digest,filename=line.split('  ')
        assert hashlib.sha256(source.read(base+filename)).hexdigest()==digest

for line in (root/'baseline/SHA256SUMS').read_text().splitlines():
    checksum,name=line.split('  ')
    assert hashlib.sha256((root/'baseline'/name).read_bytes()).hexdigest()==checksum

wallet='GAfgoagZMmKf4Kny77L4K983oH3LUQcgSR1cLWpFuKkg'
wsol_ata='BzJ4qd4anzjrRFmgCR5m2K5RfxYxtjvHnwcVfa8Dih89'
core=[tx[f'TX{i}'] for i in range(1,5)]
native=0
wrapped=0
rent=0
fee=0
for r in core:
    assert r['transaction']['message']['accountKeys'][0]['pubkey']==wallet
    meta=r['meta']
    native+=meta['postBalances'][0]-meta['preBalances'][0]
    fee+=meta['fee']
    for group in meta['innerInstructions']:
        for item in group['instructions']:
            parsed=item.get('parsed')
            if not isinstance(parsed,dict):
                continue
            info=parsed['info']
            if parsed['type']=='transferChecked' and info['mint']=='So11111111111111111111111111111111111111112':
                if info['destination']==wsol_ata:
                    wrapped+=int(info['tokenAmount']['amount'])
                if info['source']==wsol_ata:
                    wrapped-=int(info['tokenAmount']['amount'])
            if parsed['type']=='createAccount' and info.get('owner')=='pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA':
                if info.get('source')==wallet:
                    rent+=info['lamports']
assert (native,wrapped,fee,rent)==(-200558453,-198654053,60000,1844400)
assert native==wrapped-fee-rent

def amount(rec):
    return next(i['parsed']['info']['lamports'] for i in rec['transaction']['message']['instructions']
                if i.get('program')=='system' and i.get('parsed',{}).get('type')=='transfer')

a,b,c,d=(tx[i] for i in ('TX5','TX9','TX10','TX12'))
assert a['blockTime']<b['blockTime']<c['blockTime']<d['blockTime']
assert amount(a)+amount(b)==378030714099 and amount(a)+amount(d)==504510395965
assert d['blockTime']-c['blockTime']==374

with (data/'vendor-outcome-bins.csv').open() as file:
    rows=list(csv.DictReader(file))
actual=Decimal(sum(int(r['absolute_usd']) for r in rows if r['outcome']=='loss'))
assert actual-Decimal('5747731550')==1
with (data/'payout-funding.csv').open() as file:
    total=sum(int(row['usdc_base_units']) for row in csv.DictReader(file))
assert total==8_000_000_000_000
with (data/'transactions.csv').open() as file:
    registered=list(csv.DictReader(file))
assert len(registered)==len({r['signature'] for r in registered})
for r in registered:
    datetime.fromisoformat(r['utc'])
print('PASS: baseline checksums; unique signatures; JASON ordering; wallet cash/WSOL/rent; funding; vendor rounding discrepancy')
