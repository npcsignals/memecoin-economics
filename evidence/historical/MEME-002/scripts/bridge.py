"""Reconcile CCTP V1 instructions with destination calldata and source event logs."""
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
from pathlib import Path
import json

from analyze import ROOT,RPC,base58_decode,base58_encode,instructions,save,token_delta,USDC

TRADER='P5tb4T6SBVQaM3BAoGfpVudLtTdecqjsh4KV9ESAhKg'
AVAX='0xceaefb5bec983fd10e324d7e6f5457507ba006e2'
MEL='FUAfBo2jgks6gB4Z4LfZkqSZgzNucisEHqnNebaRxM1P'
MSG_TOPIC='0x8c5261668696ce22758910d05bab8f186d6eb247ceac2af2e82c7dc17669b036'
TRANSFER_TOPIC='0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'
MESSENGER='CCTPmbSD7gX1bxKPAmg77w8oFzNFpaQiQUWD43TKaecd'
AVAX_TRANSMITTER='0x8186359af5f57fbb40c6b14a588d2a59c0c29880'
AVAX_USDC='0xb97ef9ef8734c71904d8002f8b6bc66dd9c48a6e'


def result(key):
    return json.loads((RPC/f'{key}.json').read_text())['response']['result']


def abi_first_bytes(data):
    offset=int.from_bytes(data[:32],'big')
    size=int.from_bytes(data[offset:offset+32],'big')
    return data[offset+32:offset+32+size]


def message_parts(message):
    assert len(message)==248 and int.from_bytes(message[:4],'big')==0
    return dict(source_domain=int.from_bytes(message[4:8],'big'),destination_domain=int.from_bytes(message[8:12],'big'),
                nonce=int.from_bytes(message[12:20],'big'),receiver=message[152:184],
                amount=int.from_bytes(message[184:216],'big'),sender=message[216:248])


def extract_avax_send(receipt):
    log=next(l for l in receipt['logs'] if l['topics'][0]==MSG_TOPIC and l['address']==AVAX_TRANSMITTER)
    return abi_first_bytes(bytes.fromhex(log['data'][2:]))


def check_mint(receipt, recipient, amount):
    matches=[l for l in receipt['logs'] if l['address']==AVAX_USDC and
             l['topics'][0]==TRANSFER_TOPIC and int(l['topics'][1],16)==0 and
             l['topics'][2][-40:]==recipient[2:] and int(l['data'],16)==amount]
    assert receipt['status']=='0x1' and len(matches)==1


def date(t):
    return datetime.fromtimestamp(t,timezone.utc).isoformat()


def reconstruct():
    history=json.loads((ROOT/'evidence/avax-explorer-transfer-history.json').read_text())['result']
    rows=[]
    inbound=result('mel-ata-012')
    message=extract_avax_send(result('avax-receipt-025'))
    ins=next(i for i in inbound['transaction']['message']['instructions'] if i.get('programId')==MESSENGER)
    data=base58_decode(ins['data'])
    length=int.from_bytes(data[8:12],'little')
    assert data[12:12+length]==message
    fields=message_parts(message)
    assert fields['source_domain']==1 and fields['destination_domain']==5
    assert fields['sender'][-20:].hex()==AVAX[2:] and fields['amount']==40_000_000_000
    assert base58_encode(fields['receiver'])=='D6QBq56wWxANFt72ubTThdeiDsu96E3y3M2zZ2GpoyjV'
    assert token_delta(inbound,TRADER,USDC)==fields['amount']
    rows.append(dict(direction='Avalanche to Solana',source_utc=date(int(history[25]['timeStamp'])),
                     destination_utc=date(inbound['blockTime']),solana_id='mel-ata-012',
                     solana_signature=inbound['transaction']['signatures'][0],
                     evm_hash=history[25]['hash'],amount_base_units=fields['amount'],
                     nonce=fields['nonce'],method='source MessageSent identical to destination message calldata'))
    last_end=0
    for suffix,i in [('006',26),('005',28),('004',29),('003',32)]:
        key=f'mel-ata-{suffix}'
        r=result(key)
        burn=next(i for i in r['transaction']['message']['instructions'] if i.get('programId','').startswith('CCTPi'))
        wire=base58_decode(burn['data'])
        assert wire[:8]==bytes.fromhex('d73c3d2e723780b0') and len(wire)==52
        sol_message=next(base58_decode(i['data']) for i in instructions(r) if i.get('programId')==MESSENGER)
        body_size=int.from_bytes(sol_message[44:48],'little')
        assert body_size==132 and len(sol_message)==48+body_size
        evm=result(f'avax-tx-{i:03}')
        assert evm['to']==AVAX_TRANSMITTER and evm['input'][:10]=='0x57ecfd28'
        raw=abi_first_bytes(bytes.fromhex(evm['input'][10:]))
        fields=message_parts(raw)
        amount=int.from_bytes(wire[8:16],'little')
        assert fields['source_domain']==5 and fields['destination_domain']==int.from_bytes(wire[16:20],'little')==1
        assert fields['receiver']==wire[20:52] and fields['receiver'][-20:].hex()==AVAX[2:]
        assert fields['amount']==amount and base58_encode(fields['sender'])==TRADER
        assert sol_message[48:]==raw[116:] and token_delta(r,TRADER,USDC)==-amount
        receipt=result(f'avax-receipt-{i:03}')
        assert receipt['transactionHash']==evm['hash']==history[i]['hash']
        check_mint(receipt,AVAX,amount)
        when=int(history[i]['timeStamp'])
        assert last_end<r['blockTime']<when
        last_end=when
        rows.append(dict(direction='Solana to Avalanche',source_utc=date(r['blockTime']),destination_utc=date(when),
                         solana_id=key,solana_signature=r['transaction']['signatures'][0],
                         evm_hash=evm['hash'],amount_base_units=amount,nonce=fields['nonce'],
                         method='equal burn body and valid mint; unique disjoint chronology, nonce read on destination'))
    assert sum(r['amount_base_units'] for r in rows if r['direction']=='Solana to Avalanche')==2_400_000_000_000
    save('melania-bridge.csv',list(rows[0]),rows)
    february=[]
    for idx in (96,98,100,104,105,106,108):
        evm=result(f"avax-receipt-{idx:03}")
        item=history[idx]
        assert evm['status']=='0x1' and evm['transactionHash']==item['hash']
        message=extract_avax_send(evm)
        fields=message_parts(message)
        assert fields['source_domain']==1 and fields['destination_domain']==5
        assert fields['sender'][-20:].hex()==AVAX[2:] and fields['amount']==int(item['value'])
        key=f"libra-action-{idx:03}-sol-00"
        r=result(key)
        sol_message=next(base58_decode(ins['data']) for ins in instructions(r)
                         if ins.get('programId')==MESSENGER and ins.get('data'))
        assert sol_message[12:12+int.from_bytes(sol_message[8:12],'little')]==message
        wallet_keys=r['transaction']['message']['accountKeys']
        token_account=base58_encode(fields['receiver'])
        owner=next(b['owner'] for b in r['meta']['postTokenBalances']
                   if wallet_keys[b['accountIndex']]['pubkey']==token_account and b['mint']==USDC)
        assert token_delta(r,owner,USDC)==fields['amount']
        february.append(dict(id=key,solana_signature=r['transaction']['signatures'][0],
                             solana_utc=date(r['blockTime']),evm_hash=item['hash'],
                             evm_utc=date(int(item['timeStamp'])),nonce=fields['nonce'],
                             solana_token_account=token_account,solana_owner=owner,
                             amount_base_units=fields['amount']))
    assert sum(row['amount_base_units'] for row in february)==3_903_673_000_000
    assert len({row['solana_owner'] for row in february})==6
    assert sum(row['amount_base_units'] for row in february if row['solana_utc']<'2025-02-14T22:01:00')==1_600_000_000_000
    save('libra-era-bridge.csv',list(february[0]),february)
    evm_rows=[]
    for path in sorted(RPC.glob('avax-receipt-*.json')):
        index=int(path.stem.rsplit('-',1)[-1])
        receipt=result(path.stem)
        item=history[index]
        assert item['hash']==receipt['transactionHash']
        fee=int(receipt['gasUsed'],16)*int(receipt['effectiveGasPrice'],16)
        evm_rows.append(dict(id=path.stem, utc=date(int(item['timeStamp'])),hash=receipt['transactionHash'],
                             status=int(receipt['status'],16),block=int(receipt['blockNumber'],16),
                             gas_payer=receipt['from'],gas_fee_wei=fee,
                             evidence=str(path.relative_to(ROOT))))
    save('avalanche-transactions.csv',list(evm_rows[0]),evm_rows)
    acquisition=result('sniper-09')
    units=token_delta(acquisition,TRADER,MEL)
    price=-token_delta(acquisition,TRADER,USDC)
    sells=[result(f'sniper-{n:02}') for n in [8,4,3,2]]
    sold=sum(-token_delta(s,TRADER,MEL) for s in sells)
    proceeds=sum(token_delta(s,TRADER,USDC) for s in sells)
    basis=Decimal(price)*Decimal(sold)/Decimal(units)
    pnl=dict(bought_token_atoms=units,cost_usdc_base_units=price,sold_token_atoms=sold,
             proceeds_usdc_base_units=proceeds,residual_token_atoms=units-sold,
             allocated_basis_usdc=str((basis/Decimal(10**6)).quantize(Decimal('.01'))),
             realized_usdc_before_separate_costs=str(((proceeds-basis)/Decimal(10**6)).quantize(Decimal('.01'))))
    assert (units,price,sold,proceeds)==(753642430255,40000000000,651000000000,2455237388799)
    (ROOT/'data/melania-lot.json').write_text(json.dumps(pnl,indent=2)+'\n')
    print(json.dumps(pnl,indent=2))
    print('Verified reverse message bytes and four distinct destination receipts, 2.4m USDC.')


if __name__=='__main__':
    reconstruct()
