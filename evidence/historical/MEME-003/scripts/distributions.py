"""Recompute public tables without treating wallet bins as realized P&L."""
import csv
from decimal import Decimal
from pathlib import Path
from statistics import median
import json

root=Path(__file__).resolve().parents[1]
with (root/'data/vendor-outcome-bins.csv').open() as source:
    bins=list(csv.DictReader(source))
def count(outcome, threshold=0):
    return sum(int(r['wallet_rows']) for r in bins
               if r['outcome']==outcome and int(r['usd_lower'])>=threshold)
def amount(outcome, threshold=0):
    return sum(int(r['absolute_usd']) for r in bins
               if r['outcome']==outcome and int(r['usd_lower'])>=threshold)
def ratio(n,d):
    return str((Decimal(n)*100/Decimal(d)).quantize(Decimal('.01')))
gain=count('gain')
loss=count('loss')
both=gain+loss
assert (gain,loss)==(1074345,1743400)
article=json.loads((root/"data/reward-summary.json").read_text())
pair=article['core_pair_after_network']
numbers=dict(positive_wallet_rows=gain,negative_wallet_rows=loss,total_nonzero_rows=both,
    positive_share_pct=ratio(gain,both),reported_gain_usd=amount('gain'),reported_loss_usd=amount('loss'),
    above_100k_positive_rows=count('gain',100000),
    above_100k_share_nonzero_pct=ratio(count('gain',100000),both),
    at_least_100k_concentration_pct=ratio(amount('gain',100000),amount('gain')),
    million_gain_concentration_pct=ratio(amount('gain',1000000),amount('gain')),
    median_signed_outcome_bin='loss greater than zero and less than 1000 USD',
    verified_wallets=1,verified_round_trips=len(pair),positive_round_trips=sum(n>0 for n in pair),
    median_round_trip_lamports=str((Decimal(pair[0])+Decimal(pair[1]))/2),
    control_threshold_note='0.1 SOL significant-profit threshold for this worked example only',
    verified_significant_round_trips=sum(n>=100_000_000 for n in pair),
    amount_basis='vendor combines realized and mark-to-market losses; first-party two-trade result pertains to one wallet')
(root/'data/distribution-results.json').write_text(json.dumps(numbers,indent=2)+'\n')
print(json.dumps(numbers,indent=2))
