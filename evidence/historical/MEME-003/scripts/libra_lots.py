"""Rebuild economically linked but separately controlled LIBRA trading samples."""
import json
from decimal import Decimal

from analyze import RPC,ROOT,owner_amount,save,token_delta,USDC
from bridge import date,result

MINT='Bo9jh3wsmcC2AjakLWzNmKJ3SgtZmXEcSaW7L2FAvUsU'
WALLETS=[
 ('lib-fs','FS52oWvGn7gmo4fve1n8DPTfa84C5GH6fDhFoyZqRrcy','lib-fs-anchor-00',500_000_000_000),
 ('lib-cm','CMLkomKRxisYj8NbDX9F67rjTzB4aXy5mmCLU15cDbv5','lib-cm-anchor-00',500_000_000_000),
 ('lib-5o','5ow7xpWkzgHEDsY9nG1ntZaJoLiSk8aJKW86E9wMGuVv','lib-5o-trade-05',600_000_000_000),
]
selection={
    'lib-fs': ['lib-fs-anchor-04','lib-fs-anchor-06','lib-fs-anchor-07','lib-fs-anchor-08','lib-fs-anchor-15'],
    'lib-cm': ['lib-cm-anchor-03','lib-cm-trade-10','lib-cm-trade-11'],
    'lib-5o': ['lib-5o-trade-08','lib-5o-trade-09','lib-5o-trade-10'],
}
def main():
    fills=[]
    lots=[]
    for prefix,wallet,buy_id,cost in WALLETS:
        buy=result(buy_id)
        units=token_delta(buy,wallet,MINT)
        assert units>0 and token_delta(buy,wallet,USDC)==-cost and owner_amount(buy,wallet,MINT,'pre')==0
        candidates=[(buy_id,buy)]+[(key,result(key)) for key in selection[prefix]]
        sold=0
        gross=0
        for key,rec in candidates:
            t=token_delta(rec,wallet,MINT)
            u=token_delta(rec,wallet,USDC)
            assert (t>0 and u<0) or (t<0 and u>0)
            if t<0:
                sold-=t
                gross+=u
            fills.append(dict(id=key, owner=wallet, utc=date(rec['blockTime']),
                              signature=rec['transaction']['signatures'][0],
                              token_delta_atoms=t,usdc_delta_atoms=u))
        assert 0<sold<=units
        allocated=Decimal(sold)*Decimal(cost)/Decimal(units)
        lots.append(dict(owner=wallet,buy_id=buy_id,entry_time=date(buy['blockTime']),units_acquired=units,
                         initial_usdc_debit=cost,sampled_units_sold=sold,sampled_usdc_proceeds=gross,
                         allocated_usdc_basis=str((allocated/Decimal(10**6)).quantize(Decimal('.01'))),
                         sampled_proceeds_less_allocated_basis_usdc=str(((Decimal(gross)-allocated)/Decimal(10**6)).quantize(Decimal('.01')))))
    assert len({r['signature'] for r in fills})==len(fills)
    save('libra-early-swaps.csv',list(fills[0]),fills)
    save('libra-lot-sensitivity.csv',list(lots[0]),lots)
    summary=dict(entry_usdc=sum(r['initial_usdc_debit'] for r in lots)/10**6,
                 sampled_sale_usdc=str(Decimal(sum(r['sampled_usdc_proceeds'] for r in lots))/10**6),
                 sampled_pnl_usdc=str(sum(Decimal(r['sampled_proceeds_less_allocated_basis_usdc']) for r in lots)),
                 qualification='Conditional allocation using verified original lot unit cost; excludes missing rows, non-USDC costs and other inventory.')
    (ROOT/'data/libra-lot-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))

if __name__=='__main__':
    main()
