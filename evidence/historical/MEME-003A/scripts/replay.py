"""Reproduce finalized WOLF amounts and export a signature-level timeline."""
import csv
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
E = ROOT / 'evidence'
S = '6MsuHdA2vb4GQWShKQvStFNKQMrR3pjM3axWWhVqT3Jm'
M = '7zGKV7JTuVkpB2ERadfjxjHu2GwzLd1M7FzXLN82B1jK'
W = 'So11111111111111111111111111111111111111112'
V = '8hDjZqshimvG8EG666tnUCPW6KXzuJxo6Ty8jHTveEgh'
R = 'FQZekNayuQeimB7R3X51Rxxuj3pXkjSWtUGzx5cpFU5Y'
USDC = '0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48'
TRANSFER = '0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'

def load(name):
    return json.loads((E/name).read_text())

def result(name):
    return load(name)['response']['result']

def utc(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat()

def values(tx, address, token=None):
    keys = [x['pubkey'] for x in tx['transaction']['message']['accountKeys']]
    if address not in keys:
        return None
    index = keys.index(address)
    meta = tx['meta']
    if token is None:
        return meta['preBalances'][index], meta['postBalances'][index]
    return tuple(next((int(x['uiTokenAmount']['amount']) for x in meta[key]
                       if x['accountIndex'] == index and x['mint'] == token), 0)
                 for key in ('preTokenBalances','postTokenBalances'))

def change(values):
    return None if values is None else values[1]-values[0]

def parsed(tx):
    return [x['parsed'] for x in tx['transaction']['message']['instructions'] if 'parsed' in x]

def linked_buys():
    receipts = {r['transactionHash']:r for r in result('eth-block-receipts-4.json')}
    matches = []
    for f in sorted(E.glob('wolf-sibling-*.json')):
        d = load(f.name)
        receiver = d['receiverDst']['stringValue']
        if receiver == S:
            continue
        eth_hash = d['createdSrcEventMetadata']['transactionHash']['stringValue']
        order_id = d['orderId']['stringValue']
        source = receipts[eth_hash]
        assert source['status']=='0x1' and int(source['blockNumber'],16)==21999408
        assert source['from']==d['makerSrc']['stringValue']=='0xaa6937c3b72971cfb5faacd7ff1071428181a507'
        event = next(x for x in source['logs'] if x['address']==source['to'] and x['topics'][0]=='0xfc8703fd57380f9dd234a89dce51333782d49c5902f307b02f03e014d18fe471')
        assert event['data'][66:130]==order_id[2:]
        fill = result(f"wolf-fill-{eth_hash[-8:]}.json")
        fill_sig = fill['transaction']['signatures'][0]
        assert fill_sig==d['fulfilledDstEventMetadata']['transactionHash']['stringValue']
        assert not fill['meta']['err']
        assert any(f'Order Id: {order_id}' in x for x in fill['meta']['logMessages'])
        amount = d['takeOfferWithMetadata']['amount']['bigIntegerValue']
        assert values(fill,receiver)==(0,amount)
        buy = next(t for n in range(12,16)
                   if (t:=result(f'wolf-creator-{n:02}.json'))['transaction']['message']['accountKeys'][0]['pubkey']==receiver)
        buy_sig = buy['transaction']['signatures'][0]
        signatures = [x for x in result(f'wolf-buyer-history-{receiver[:6]}.json') if not x['err'] and fill['slot']<=x['slot']<=buy['slot']]
        assert {x['signature'] for x in signatures}=={fill_sig,buy_sig}
        assert all(any(x['pubkey']==a and x['signer'] for x in buy['transaction']['message']['accountKeys']) for a in [S,receiver])
        assert values(buy,receiver)==(amount,65211440)
        moves = [x for x in parsed(buy) if x['type'] in ('freezeAccount','thawAccount')]
        assert [x['type'] for x in moves]==['thawAccount','freezeAccount']
        assert all(x['info']['account']==R for x in moves)
        quote = change(values(buy,V,W))
        tokens = -change(values(buy,R,M))
        buyer_id = next(i for i in range(12,16) if result(f'wolf-creator-{i:02}.json')['transaction']['signatures'][0]==buy_sig)
        token_position = next(x for x in buy['meta']['postTokenBalances'] if x['mint']==M and x.get('owner')==receiver)
        token_account = buy['transaction']['message']['accountKeys'][token_position['accountIndex']]['pubkey']
        account_history = load(f'wolf-buyer-ata-{buyer_id}.json')
        assert account_history['request']['params'][0]==token_account
        assert [x['signature'] for x in account_history['response']['result']]==[buy_sig]
        buyer_tokens = sum(int(x['uiTokenAmount']['amount']) for x in buy['meta']['postTokenBalances'] if x['mint']==M and x.get('owner')==receiver)
        assert buyer_tokens==tokens>0 and quote>0
        state = load('wolf-buyer-ata-state.json')
        pos = state['request']['params'][0].index(token_account)
        snapshot = state['response']['result']
        account = snapshot['value'][pos]['data']['parsed']['info']
        assert snapshot['context']['slot'] > buy['slot']
        assert account['mint']==M and account['owner']==receiver and int(account['tokenAmount']['amount'])==buyer_tokens
        matches.append((utc(buy['blockTime']),receiver,order_id,eth_hash,utc(fill['blockTime']),fill_sig,buy_sig,amount,quote,tokens,buy['meta']['fee'],65211440,token_account))
    assert len(matches)==4 and sum(x[8] for x in matches)==54_440_000
    with (ROOT/'data/linked-buyers.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['buy_utc','buyer','order','ethereum_source','solana_fill_utc','solana_fill','solana_buy','bridge_lamports','quote_lamports','wolf_atomic','network_fee_lamports','buyer_post_lamports','buyer_wolf_token_account'])
        w.writerows(sorted(matches))
    print('Shared-source buyers:',len(matches),'sum WSOL credits in lamports:',sum(x[8] for x in matches))

def main():
    order = load('wolf-order.json')
    alt = load('wolf-order-alt.json')
    order_id = order['orderId']['stringValue']
    r = result('wolf-eth-receipt.json')
    b = result('wolf-eth-block.json')
    eth = result('wolf-eth-tx.json')
    assert int(b['number'],16) < int(result('eth-finalized.json')['number'],16)
    assert r['status']=='0x1' and r['blockHash']==b['hash']==eth['blockHash']
    assert eth['hash']==r['transactionHash']==order['createdSrcEventMetadata']['transactionHash']['stringValue']
    assert eth['hash'] in b['transactions']
    assert r['from']==eth['from']==order['makerSrc']['stringValue']
    created = next(x for x in r['logs'] if x['address']==eth['to'] and x['topics'][0]=='0xfc8703fd57380f9dd234a89dce51333782d49c5902f307b02f03e014d18fe471')
    assert created['data'][66:130] == order_id[2:] == alt['orderId'][2:]
    log = next(x for x in r['logs'] if x['address']==USDC and x['topics'][0]==TRANSFER)
    assert '0x'+log['topics'][1][-40:]==eth['from'] and '0x'+log['topics'][2][-40:]==eth['to']
    gross = int(log['data'],16)
    give = order['giveOfferWithMetadata']['amount']['bigIntegerValue']
    affiliate = order['affiliateFee']['amount']['bigIntegerValue']
    protocol = order['percentFee']['bigIntegerValue']
    assert gross==give+affiliate+protocol==3542924399
    prior = result('eth-fund-log-0.json')[0]
    prior_block = result('eth-fund-block-4.json')
    assert not prior['removed'] and prior['blockHash']==prior_block['hash']
    assert prior['transactionHash'] in prior_block['transactions']
    assert '0x'+prior['topics'][2][-40:]==eth['from']
    assert '0x'+prior['topics'][1][-40:]==order['unlockBeneficiarySrc']['stringValue']
    assert int(prior['data'],16)==15_000_000_000
    assert int(b['timestamp'],16)-int(prior['blockTimestamp'],16)==36
    first = result('wolf-creator-00.json')
    assert first['transaction']['signatures'][0]==order['fulfilledDstEventMetadata']['transactionHash']['stringValue']
    assert any(f'Order Id: {order_id}' in x for x in first['meta']['logMessages'])
    assert first['blockTime'] - int(b['timestamp'],16)==6
    assert values(first,S)==(0,25_000_000_000)
    initial = [result(f'wolf-creator-{i:02}.json') for i in range(11)]
    pairs = [values(tx,S) for tx in initial]
    assert all(u[1]==v[0] for u,v in zip(pairs,pairs[1:]))
    idx = {x['signature']:x for x in result('wolf-creator-index-0.json')}
    start, stop = (tx['slot'] for tx in (initial[0],initial[-1]))
    window = {x['signature'] for x in idx.values() if start<=x['slot']<=stop and not x['err']}
    assert window=={tx['transaction']['signatures'][0] for tx in initial}
    pool = initial[-1]
    assert values(pool,V,W)==(0,20_000_000_000)
    assert values(pool,R,M)==(0,10**18)
    alternative = sum(max(0,change(p)) for p in pairs[1:-1])
    assert alternative==2
    w_rows = []
    n = 0
    for f in sorted(E.glob('wolf-*.json')):
        if not (f.stem.startswith('wolf-owner-') or f.stem.removeprefix('wolf-creator-').isdigit()):
            continue
        tx = result(f.name)
        assert not tx['meta']['err']
        keys = tx['transaction']['message']['accountKeys']
        signer = next(x['signer'] for x in keys if x['pubkey']==S)
        d_wsol = change(values(tx,V,W))
        d_wolf = change(values(tx,R,M))
        instructions = [x['type'] for x in parsed(tx)]
        gate = 'thawAccount' in instructions and 'freezeAccount' in instructions
        if gate and d_wsol and d_wsol>0 and d_wolf and d_wolf<0 and signer:
            n += 1
        sig = tx['transaction']['signatures'][0]
        w_rows.append((utc(tx['blockTime']),tx['slot'],'Solana',sig,f.name,change(values(tx,S)),d_wsol,d_wolf,signer,gate,keys[0]['pubkey'],tx['meta']['fee'],'https://solscan.io/tx/'+sig))
    eth_row = (utc(int(b['timestamp'],16)),int(r['blockNumber'],16),'Ethereum',eth['hash'],'wolf-eth-receipt.json','','','','','','',int(r['gasUsed'],16)*int(r['effectiveGasPrice'],16),'https://etherscan.io/tx/'+eth['hash'])
    prior_row = (utc(int(prior['blockTimestamp'],16)),int(prior['blockNumber'],16),'Ethereum',prior['transactionHash'],'eth-fund-log-0.json','','','','','','','','https://etherscan.io/tx/'+prior['transactionHash'])
    with (ROOT/'data/transactions.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['utc','height','chain','transaction','evidence','creator_delta_lamports','pool_wsol_delta_atomic','pool_wolf_delta_atomic','creator_signer','thaw_and_freeze','fee_payer','fee_native_atomic','explorer'])
        w.writerows([prior_row,eth_row]+sorted(w_rows))
    linked_buys()
    print('Ethereum USDC total / offer / affiliate / protocol:',gross,give,affiliate,protocol)
    print('Ethereum tx value and gas fee in wei:',int(eth['value'],16),eth_row[-2])
    print('Pool seed funds from bridge, lamport bounds:',20_000_000_000-alternative,20_000_000_000)
    print('Observed signed thaw/freeze buys:',n,'in',len(w_rows),'Solana receipts')
    print('Arena dominant buyer share of alleged buys (%):',Decimal(486)/492*100)

if __name__ == '__main__':
    main()
