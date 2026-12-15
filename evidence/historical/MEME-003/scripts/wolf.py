"""Verify the local WOLF funding and issuance sequence from finalized receipts."""
from rewards import record
from analyze import ROOT,instructions,save
from datetime import datetime,timezone

MINT='7zGKV7JTuVkpB2ERadfjxjHu2GwzLd1M7FzXLN82B1jK'
CREATOR='6MsuHdA2vb4GQWShKQvStFNKQMrR3pjM3axWWhVqT3Jm'
SOURCE='2snHHreXbpJ7UwZxPe37gnUNf7Wx7wv6UKDSR2JckKuS'

def main():
    rows=[]
    previous=0
    for number,operation in ((0,'transfer'),(1,'initializeMint2'),(3,'mintTo')):
        name=f'wolf-creator-{number:02}'
        r=record(ROOT/f'evidence/{name}.json')
        assert previous<r['blockTime']
        previous=r['blockTime']
        matched=[]
        for instruction in instructions(r):
            p=instruction.get('parsed')
            if not isinstance(p,dict) or p.get('type')!=operation:
                continue
            details=p['info']
            if number==0:
                ok=(details.get('destination')==CREATOR and details.get('source')==SOURCE
                    and details.get('lamports')==25_000_000_000)
            else:
                ok=(details.get('mint')==MINT and any(k['signer'] and k['pubkey']==CREATOR
                     for k in r['transaction']['message']['accountKeys']))
            if ok:matched.append(details)
        assert len(matched)==1
        rows.append(dict(id=name,utc=datetime.fromtimestamp(previous,timezone.utc).isoformat(),
                         signature=r['transaction']['signatures'][0],source=SOURCE if number==0 else CREATOR,
                         mint_signer=CREATOR,event='25 SOL funding' if number==0 else operation))
    save('wolf-funding.csv',list(rows[0]),rows)

if __name__=='__main__':
    main()
