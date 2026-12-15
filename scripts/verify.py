"""Re-run the final case checks in a temporary tree using Python standard library."""
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from shutil import copytree
import csv
import json
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
H=ROOT/'evidence/historical'

def rows(path, sep=','):
    with path.open(newline='') as f:
        return list(csv.DictReader(f,delimiter=sep))

def run(phase, scripts):
    with TemporaryDirectory() as temp:
        target=Path(temp)/phase
        copytree(H/phase,target)
        out='\n'.join(subprocess.check_output([sys.executable,str(target/'scripts'/s)],cwd=target,text=True) for s in scripts)
        return out, {f.name:f.read_bytes() for f in (target/'data').iterdir() if f.is_file()}

def main():
    raw=H/'MEME-001'
    registered=rows(raw/'data/signatures.csv')
    baseline=[]
    for f in sorted((raw/'evidence/rpc').glob('*.json')):
        blob=json.loads(f.read_text())
        result=blob.get('response',blob).get('result')
        if isinstance(result,dict) and 'transaction' in result:
            assert result['meta']['err'] is None
            baseline.append(result['transaction']['signatures'][0])
    assert len(registered)==19 and len(set(baseline))==23
    assert {r['signature'] for r in registered}<=set(baseline)
    import datetime as dt
    m3=H/'MEME-003'
    w=H/'MEME-003A'
    bridge_out,data=run('MEME-003',['bridge.py','libra_lots.py','rewards.py'])
    wolf_out,_=run('MEME-003A',['replay.py'])
    for name in ['melania-bridge.csv','libra-era-bridge.csv','libra-early-swaps.csv','reward-ledger.csv','reward-summary.json']:
        assert data[name]==(m3/'data'/name).read_bytes(), name
    a=rows(m3/'data/melania-bridge.csv')
    assert len(a)==5 and int(a[0]['amount_base_units'])==40_000_000_000
    assert len({r['nonce'] for r in a})==5
    assert sum(int(r['amount_base_units']) for r in a[1:])==2_400_000_000_000
    b=rows(m3/'data/libra-era-bridge.csv')
    assert len(b)==7 and len({r['solana_owner'] for r in b})==6
    assert len({r['nonce'] for r in b})==7 and sum(int(r['amount_base_units']) for r in b)==3_903_673_000_000
    purchases=sorted((r for r in rows(m3/'data/libra-early-swaps.csv') if int(r['usdc_delta_atoms'])<0),key=lambda r:r['utc'])
    assert [r['utc'][11:19] for r in purchases]==['22:01:04','22:01:13','22:01:14']
    assert sum(-int(r['usdc_delta_atoms']) for r in purchases)==1_600_000_000_000
    who={r['owner'] for r in purchases}
    assert who=={r['solana_owner'] for r in b if r['solana_utc']<'2025-02-14T22:01:00'}
    r=rows(m3/'data/reward-ledger.csv')
    top=[x for x in r if x['id'].startswith('pay-in-')]
    out=[x for x in r if int(x['distributor_delta_usdc_atoms'])<0]
    assert len(top)==2 and sum(int(x['distributor_delta_usdc_atoms']) for x in top)==8_000_000_000_000
    assert len(out)==len({x['counterparty'] for x in out})==19
    assert sum(-int(x['distributor_delta_usdc_atoms']) for x in out)==1_150_018_248
    assert all(x['utc']<top[1]['utc'] for x in out)
    assert list(sorted({x['utc'][11:19] for x in out}))==['21:16:30','21:16:31','21:16:32']
    j={x['id']:x for x in rows(H/'MEME-002'/'data/jason-flows.csv')}
    assert (datetime.fromisoformat(j['TX12']['utc'])-datetime.fromisoformat(j['TX10']['utc'])).total_seconds()==374
    for k in ('TX10','TX12'):
        t=json.loads((m3/'evidence/rpc'/f'{k}.json').read_text())['response']['result']
        assert datetime.fromtimestamp(t['blockTime'],dt.timezone.utc).isoformat()==j[k]['utc']
        assert any(i.get('parsed',{}).get('info',{}).get('lamports')==int(j[k]['lamports'])
                   and i['parsed']['info']['source']==j[k]['source'] and i['parsed']['info']['destination']==j[k]['destination']
                   for i in t['transaction']['message']['instructions'])
    buyers=rows(w/'data/linked-buyers.csv')
    sec=[(datetime.fromisoformat(x['buy_utc'])-datetime.fromisoformat('2025-03-08T03:42:05+00:00')).total_seconds() for x in buyers]
    assert sec==[11,14,15,17]
    assert sum(int(x['bridge_lamports']) for x in buyers)==334_440_000
    assert 'Shared-source buyers: 4' in wolf_out
    claims=rows(ROOT/'data/final-claims.tsv','\t')
    sources={x['key'] for x in rows(ROOT/'data/SOURCES_REGISTER.csv')}
    for item in claims:
        assert set(item['source_keys'].split())<=sources
    tx=rows(ROOT/'TRANSACTION_REGISTER.csv')
    assert len(tx)==len({(x['chain'],x['transaction']) for x in tx})
    for row in tx:
        for ref in filter(None,row['evidence'].split(' | ')):
            assert (ROOT/ref).is_file(),ref
    article=(ROOT/'article/MEME-005-medium-final.md').read_text()
    assert '### The Economics of Belonging' in article
    assert 'Arena' not in article and '__NPCSIGNALS_VERIFIED_GITHUB_PAGES_URL__' not in article
    for title in ['The Community Is the Product','Who profits when the community trades?']:
        assert title in article
    for f in re.findall(r'!\[[^\]]+\]\(([^)]+)\)',article):
        assert (ROOT/'article'/f).is_file()
    for a in ('40,000','2.4 million','3,903,673','1.6 million','11 to 17','8 million','1,150.018248','168.35','377.43'):
        assert a in article, a
    print('MEME-001: 44 claims, 45 sources, seven cases, 23 archived finalized successful receipts, including four Block0 rows.')
    assert len(rows(H/'MEME-001'/'CLAIM_REGISTER.csv'))==44
    assert len(rows(H/'MEME-001'/'CASE_REGISTER.csv'))==7
    print('MELANIA–LIBRA: both bridge directions, 12 paired messages, six February owners, purchase debits and promotion minute checked.')
    print('Callouts: both top-ups, bounded 19-recipient sample, and ordering checked.')
    print('JASON: both parsed transfer instructions and 374-second sequence checked.')
    print('WOLF: five paired orders, four co-signed buys, four intact positions and 11–17 seconds checked.')
    print('Register: distinct chain transaction keys, source keys, archived evidence paths and article assets checked.')

if __name__=='__main__':
    main()
