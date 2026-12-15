"""Reconcile immediate USDC counterparties without inferring program eligibility."""
import csv,json
from datetime import datetime,timezone
from collections import Counter
from decimal import Decimal
from analyze import ROOT,RPC,PAYOUT,USDC,save,token_delta,program_events,instruction_wsol_delta

def record(path):
    item=json.loads(path.read_text())
    r=item['response']['result']
    assert r['meta']['err'] is None
    assert r['transaction']['signatures'][0]==item['request']['params'][0]
    return r

def main():
    paths=sorted((ROOT/'evidence').glob('reward-probe-*.json'))+sorted(RPC.glob('pay-in-*.json'))
    rows=[]
    seen=set()
    for path in paths:
        r=record(path)
        sig=r['transaction']['signatures'][0]
        assert sig not in seen
        seen.add(sig)
        accounts={i['owner'] for side in ('pre','post') for i in r['meta'][side+'TokenBalances']
                  if i['mint']==USDC and 'owner' in i}
        q={owner:token_delta(r,owner,USDC) for owner in accounts}
        d=q.pop(PAYOUT)
        nonzero=[(owner,delta) for owner,delta in q.items() if delta]
        assert len(nonzero)==1 and nonzero[0][1]==-d
        rows.append(dict(id=path.stem,utc=datetime.fromtimestamp(r['blockTime'],timezone.utc).isoformat(),
                         signature=sig,slot=r['slot'],counterparty=nonzero[0][0],
                         distributor_delta_usdc_atoms=d,network_fee_lamports=r['meta']['fee']))
    save('reward-ledger.csv',list(rows[0]),rows)
    probes=rows[:-2]
    incoming=[x for x in probes if x['distributor_delta_usdc_atoms']>0]
    outgoing=[x for x in probes if x['distributor_delta_usdc_atoms']<0]
    values=sorted(-x['distributor_delta_usdc_atoms'] for x in outgoing)
    topup=sum(x['distributor_delta_usdc_atoms'] for x in rows[-2:])
    assert topup==8_000_000_000_000 and len(outgoing)==19 and len(incoming)==4
    assert len({x['counterparty'] for x in outgoing})==19 and len({x['counterparty'] for x in incoming})==1
    j=[record(RPC/f'TX{n}.json') for n in (10,12)]
    assert j[1]['blockTime']-j[0]['blockTime']==374
    trades=[record(RPC/f'TX{n}.json') for n in (1,2,3,4)]
    events=[next(program_events(r)) for r in trades]
    net=[instruction_wsol_delta(r,e['user_quote_token_account'])-r['meta']['fee'] for r,e in zip(trades,events)]
    exact=sum(net)
    assert exact==-198714053 and sum(e['coin_creator_fee'] for e in events)==15279866
    out=dict(sample_size=len(probes),incoming_count=len(incoming),outgoing_count=len(outgoing),
             incoming_usdc=str(Decimal(sum(x['distributor_delta_usdc_atoms'] for x in incoming))/10**6),
             outgoing_usdc=str(Decimal(sum(values))/10**6),
             minimum_usdc=str(Decimal(values[0])/10**6),maximum_usdc=str(Decimal(values[-1])/10**6),
             outflow_median_usdc=str(Decimal(values[len(values)//2])/10**6),
             two_topup_usdc=str(Decimal(topup)/10**6),jason_lag_seconds=374,trade_net_lamports=exact,core_pair_after_network=[sum(net[:2]),sum(net[2:])])
    (ROOT/'data/reward-summary.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,indent=2))

if __name__=='__main__':
    main()
