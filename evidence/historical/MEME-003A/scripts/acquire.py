from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from urllib.request import Request,urlopen
from time import sleep
ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'evidence'
SOL='https://api.mainnet-beta.solana.com'
def rpc(key,method,args,endpoint=SOL):
    file=DEST/f'{key}.json'
    if file.exists():return json.loads(file.read_text())['response']['result']
    body=dict(jsonrpc='2.0',id=key,method=method,params=args)
    for i in range(3):
        try:
            with urlopen(Request(endpoint,data=json.dumps(body).encode(),headers={'Content-Type':'application/json'}),timeout=12) as f:
                r=json.load(f)
            if 'result' not in r or r['result'] is None:raise ValueError(str(r))
            file.write_text(json.dumps(dict(request=body,response=r),separators=(',',':'))+'\n')
            return r['result']
        except (OSError,ValueError) as e:
            if i==2: print(key,str(e),flush=True)
            sleep(1+i)
def tx(key,sig):return rpc(key,'getTransaction',[sig,dict(encoding='jsonParsed',commitment='finalized',maxSupportedTransactionVersion=1)])
def history(key,address,limit=1000,**options):
    return rpc(key,'getSignaturesForAddress',[address,dict(limit=limit,commitment='finalized',**options)])
def run(jobs,workers=5):
    with ThreadPoolExecutor(workers) as p:list(p.map(lambda j:tx(*j),jobs))
