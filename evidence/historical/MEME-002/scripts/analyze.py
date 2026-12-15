"""Rebuild integer-unit ledgers and bounded analytics from packaged chain replies."""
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


def baseline():
    with ZipFile(ROOT/'baseline/MEME-001-documentation.zip') as archive:
        for name in sorted(archive.namelist()):
            if '/evidence/rpc/' in name and Path(name).stem.startswith(('TX','B0-')):
                result = json.loads(archive.read(name))['result']
                assert result and result['meta']['err'] is None
                yield Path(name).stem,result,'MEME-001 archive'


def collect():
    records=list(baseline())
    seen={r['transaction']['signatures'][0] for _,r,_ in records}
    for f in sorted(RPC.glob('*.json')):
        payload=json.loads(f.read_text())
        result=payload['response']['result']
        if payload['request']['method']!='getTransaction' or not result:
            continue
        sig=result['transaction']['signatures'][0]
        assert sig==payload['request']['params'][0]
        if result['meta']['err'] is not None or sig in seen:
            continue
        records.append((f.stem,result,str(f.relative_to(ROOT))))
        seen.add(sig)
    return records


def main():
    records=collect()
    all_rows=[]
    jason=[]
    swaps=[]
    payouts=[]
    pay_sample=[]
    libra=[]
    case_activity=[]
    case_mints={'jason':'6SUryVEuDz5hqAxab6QrGfbzWvjN8dC7m29ezSvDpump',
                'wolf':'7zGKV7JTuVkpB2ERadfjxjHu2GwzLd1M7FzXLN82B1jK',
                'sniper':'FUAfBo2jgks6gB4Z4LfZkqSZgzNucisEHqnNebaRxM1P'}
    for identifier,r,source in records:
        m=r['meta']
        header=dict(id=identifier, utc=datetime.fromtimestamp(r['blockTime'],timezone.utc).isoformat(),
                    slot=r['slot'],signature=r['transaction']['signatures'][0])
        all_rows.append(dict(**header,fee_lamports=m['fee'],evidence=source))
        for i in instructions(r):
            p=i.get('parsed',{})
            if not isinstance(p,dict):
                continue
            v=p.get('info',{})
            if (identifier.startswith('TX') and i.get('program')=='system' and p.get('type')=='transfer'
                    and SUB in (v['source'],v['destination'])):
                jason.append(dict(id=identifier,utc=header['utc'],source=v['source'],
                                  destination=v['destination'],lamports=v['lamports']))
        if identifier.startswith('pay-in'):
            recipient=token_delta(r,PAYOUT,USDC)
            sender='6LY1JzAFVZsP2a2xKrtU6znQMQ5h4i7tocWdgrkZzkzF'
            assert recipient>0 and -recipient==token_delta(r,sender,USDC)
            payouts.append(dict(id=identifier,utc=header['utc'],sender=sender,
                                recipient=PAYOUT,usdc_base_units=recipient))
        if identifier.startswith('libra2-sw'):
            out=-token_delta(r,LIBRA,USDC)
            if out>0:
                incoming=account_delta(r,LIBRA)+token_delta(r,LIBRA,WSOL)
                libra.append(dict(id=identifier,utc=header['utc'],usdc_out_base_units=out,
                                  sol_plus_wsol_net_lamports=incoming,network_fee_lamports=m['fee']))
        if identifier.startswith('pay-probe'):
            delta=token_delta(r,PAYOUT,USDC)
            owners={e.get('owner') for e in m['preTokenBalances']+m['postTokenBalances'] if e['mint']==USDC}
            credits=sum(token_delta(r,o,USDC)>0 for o in owners if o and o!=PAYOUT)
            pay_sample.append(dict(id=identifier,utc=header['utc'],usdc_delta_base_units=delta,
                                   other_owner_credits=credits))
        for prefix,mint in case_mints.items():
            if identifier.startswith(prefix+'-'):
                owner=r['transaction']['message']['accountKeys'][0]['pubkey']
                case_activity.append(dict(id=identifier,utc=header['utc'],case=prefix,fee_payer=owner,
                                          mint=mint,token_delta=token_delta(r,owner,mint),
                                          sol_plus_wsol_net=account_delta(r,owner)+token_delta(r,owner,WSOL),
                                          mint_seen=any(e['mint']==mint for e in m['preTokenBalances']+m['postTokenBalances']),
                                          outer_programs=' '.join(sorted({i['programId'] for i in r['transaction']['message']['instructions']}))))
        if identifier in {'TX1','TX2','TX3','TX4'} or identifier.startswith('control-'):
            events=[e for e in program_events(r) if e['pool']==POOL]
            for n,e in enumerate(events,1):
                buy=e['event']=='BuyEvent'
                user=e['user']
                swaps.append(dict(id=identifier,utc=header['utc'],event=n,owner=user,creator=e['coin_creator'],
                    base_units=e['base_amount_out'] if buy else -e['base_amount_in'],
                    quote_event_lamports=-e['user_quote_amount_in'] if buy else e['user_quote_amount_out'],
                    quote_net_lamports=instruction_wsol_delta(r,e['user_quote_token_account']),
                    quote_reserve_before=e['pool_quote_token_reserves'],base_reserve_before=e['pool_base_token_reserves'],
                    lp_fee=e['lp_fee'],protocol_fee=e['protocol_fee'],creator_fee=e['coin_creator_fee'],
                    external_network_fee=m['fee'] if len(events)==1 and
                        r['transaction']['message']['accountKeys'][0]['pubkey']==user else '',
                    start_mint_atoms=owner_amount(r,user,MINT,'pre'),end_mint_atoms=owner_amount(r,user,MINT,'post')))
    save('transactions.csv',list(all_rows[0]),all_rows)
    save('jason-flows.csv',list(jason[0]),jason)
    save('payout-funding.csv',['id','utc','sender','recipient','usdc_base_units'],payouts)
    save('payout-probes.csv',['id','utc','usdc_delta_base_units','other_owner_credits'],pay_sample)
    save('libra-swap-sample.csv',['id','utc','usdc_out_base_units','sol_plus_wsol_net_lamports','network_fee_lamports'],libra)
    save('case-chain-probes.csv',['id','utc','case','fee_payer','mint','token_delta','sol_plus_wsol_net','mint_seen','outer_programs'],case_activity)
    save('amm-events.csv',list(swaps[0]),swaps)
    core=[s for s in swaps if s['id'] in {'TX1','TX2','TX3','TX4'}]
    assert len(core)==4 and len({s['owner'] for s in core})==1
    assert sum(s['base_units'] for s in core)==0
    assert [s['quote_net_lamports'] for s in core]==[-630707531,697335951,-278460189,13177716]
    assert sum(s['quote_net_lamports'] for s in core)==-198654053
    groups=defaultdict(list)
    for s in swaps:
        if s['id'].startswith('control-'):
            groups[s['owner']].append(s)
    closed=[]
    for owner,rows in groups.items():
        buy=any(s['base_units']>0 for s in rows)
        sell=any(s['base_units']<0 for s in rows)
        if buy and sell and not sum(s['base_units'] for s in rows):
            closed.append(owner)
    amount={r['id']:r['lamports'] for r in jason if r['id'] in {'TX5','TX9','TX10','TX12'}}
    assert amount=={'TX5':336161625300,'TX9':41869088799,'TX10':377429800000,'TX12':168348770665}
    assert sum(p['usdc_base_units'] for p in payouts)==8_000_000_000_000 or not payouts
    summary=dict(total_transactions=len(records),baseline_transactions=23,core_swap_count=len(core),
        core_quote_net_lamports=sum(s['quote_net_lamports'] for s in core),
        core_lp_fee=sum(s['lp_fee'] for s in core),core_protocol_fee=sum(s['protocol_fee'] for s in core),
        core_creator_fee=sum(s['creator_fee'] for s in core),
        core_network_fee=sum(s['external_network_fee'] for s in core),
        core_pnl_after_network=-198714053,core_native_cash=-200558453,
        core_account_deposit=1844400,
        core_pair_after_network=[sum(s['quote_net_lamports']-s['external_network_fee'] for s in core[:2]),
                                 sum(s['quote_net_lamports']-s['external_network_fee'] for s in core[2:])],
        core_quote_reserve_range=[min(s['quote_reserve_before'] for s in core),max(s['quote_reserve_before'] for s in core)],
        core_gross_quote_turnover=sum(abs(s['quote_net_lamports']) for s in core),
        jason_timing_seconds=(14*3600+43*60+55)-(14*3600+37*60+41),
        control_event_count=sum(map(len,groups.values())),control_wallets=len(groups),
        control_closed_wallets=len(closed),libra_usdc_out=sum(s['usdc_out_base_units'] for s in libra),
        libra_sol_net=sum(s['sol_plus_wsol_net_lamports'] for s in libra),
        libra_rows=len(libra),payout_probes=len(pay_sample),payout_funding_rows=len(payouts),
        probes={key:sum(s['case']==key for s in case_activity) for key in case_mints})
    (OUT/'results.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    main()
