"""Build the Pages edition and the standalone preview without external assets."""
import base64
import csv
from html import escape
from pathlib import Path
import re
from zipfile import ZipFile, ZIP_DEFLATED

ROOT=Path(__file__).resolve().parents[1]
DOCS=ROOT/'docs'
H=ROOT/'evidence/historical'

def rows(p, sep=','):
    with p.open(newline='') as f:
        return list(csv.DictReader(f,delimiter=sep))

def uri(path, kind):
    return f'data:{kind};base64,'+base64.b64encode(path.read_bytes()).decode()

def link(url, title):
    return f'<a href="{escape(url,quote=True)}">{escape(title)}</a>'

def sol(hash):
    return link('https://solscan.io/tx/'+hash,hash[:12]+'…')

def evm(hash, chain):
    prefix='https://etherscan.io/tx/' if chain=='Ethereum' else 'https://snowtrace.io/tx/'
    return link(prefix+hash,hash[:14]+'…')

def tr(cells):
    return '<tr>'+''.join(f'<td>{x}</td>' for x in cells)+'</tr>'

def table(headers, body):
    return '<div class="overflow" tabindex="0"><table><thead><tr>'+''.join(
        f'<th scope="col">{x}</th>' for x in headers)+'</tr></thead><tbody>'+''.join(body)+'</tbody></table></div>'

def expand(id, title, body, opened=False):
    return f'<details id="{id}" {"open" if opened else ""}><summary>{title}</summary><div class="detail">{body}</div></details>'

def render_article():
    text=(ROOT/'article/MEME-005-medium-final.md').read_text()
    text=text[text.index('A joke lands'):].replace('../docs/index.html#','#')
    article=[]
    blocks=text.strip().split('\n\n')
    for part in blocks:
        match=re.fullmatch(r'!\[([^]]+)\]\(\.\./visualizations/([^)]*)\)',part)
        if match:
            alt,name=match.groups()
            article.append(f'<figure><img src="{uri(ROOT/"visualizations"/name,"image/png")}" alt="{escape(alt)}" width="1440" height="790" loading="lazy">')
        elif part.startswith('*') and not part.startswith('**') and article[-1].startswith('<figure>'):
            article.append(f'<figcaption>{escape(part.strip("*"))}</figcaption></figure>')
        elif part.startswith('### '):
            article.append('<h3>'+escape(part[4:])+'</h3>')
        elif part.startswith('## '):
            article.append('<h2>'+escape(part[3:])+'</h2>')
        else:
            paragraph=escape(part)
            paragraph=re.sub(r'\[([^]]+)\]\((https?://[^ )]+|#[a-z-]+)\)',
                    lambda m:f'<a href="{m[2]}">{m[1]}</a>',paragraph)
            paragraph=re.sub(r'\*\*([^*]+)\*\*',r'<strong>\1</strong>',paragraph)
            paragraph=re.sub(r'\*([^*]+)\*',r'<em>\1</em>',paragraph)
            article.append(f'<p>{paragraph}</p>')
    return ''.join(article)

def evidence():
    data=H/'MEME-003/data'
    january=rows(data/'melania-bridge.csv')
    feb=rows(data/'libra-era-bridge.csv')
    ml=[]
    for r in january+feb:
        val=int(r['amount_base_units'])/1_000_000
        ml.append(tr([r.get('direction','Avalanche to Solana'),r.get('destination_utc',r.get('solana_utc'))[:19].replace('T',' '),
            f'{val:,.0f}',evm(r['evm_hash'],'Avalanche'),sol(r['solana_signature'])]))
    buys=[r for r in rows(data/'libra-early-swaps.csv') if int(r['usdc_delta_atoms'])<0]
    ml_detail=table(['Direction','Receipt UTC','USDC','Avalanche','Solana'],ml)+table(['Buy UTC','USDC spent','Solana'],
        [tr([r['utc'][11:19],f'{-int(r["usdc_delta_atoms"])/1_000_000:,.0f}',sol(r['signature'])]) for r in sorted(buys,key=lambda r:r['utc'])])
    wolf=[tr([r['buyer'][:6],r['buy_utc'][11:19],evm(r['ethereum_source'],'Ethereum'),sol(r['solana_fill']),sol(r['solana_buy'])]) for r in rows(H/'MEME-003A/data/linked-buyers.csv')]
    reward=[]
    for r in sorted(rows(data/'reward-ledger.csv'), key=lambda r:r['utc']):
        amount=int(r['distributor_delta_usdc_atoms'])
        if amount<0 or r['id'].startswith('pay-in-'):
            reward.append(tr([r['utc'][:19].replace('T',' '),'Inflow' if amount>0 else 'Outflow',f'{abs(amount)/1_000_000:,.6f}',sol(r['signature'])]))
    tx=rows(ROOT/'TRANSACTION_REGISTER.csv')
    j=[r for r in tx if re.search(r'MEME-003/TX(?:10|12)(?:$| \|)', r['references'])]
    assert len(j)==2
    sections=[
        expand('melania-libra','MELANIA–LIBRA · paired bridges and exact buys',ml_detail+'<p class="muted">These are gross flows. The reported public promotion resolves to the minute of the three buys.</p>',True),
        expand('wolf','WOLF · four independently matched early purchases',
               '<p>'+evm('0x9e6455cd64cf77e33e7751f1c1a037381ec779e56dbaefb2cef83da8eed8bff2','Ethereum')+
               ' funded the issuer via '+sol('3oQkVVpuUxzZVknVPJVKfByZw8xyhsv2PRz8o4H7ptTM44tjY2PpdyKipJw6wFEhWhTEZiwucE5uUvz2aEjHNvQS')+' on Solana.</p>'+
               table(['Buyer prefix','Buy UTC','Source order','Fill','Buy'],wolf)+'<p class="muted">The four original positions were intact in the later finalized account snapshot.</p>'),
        expand('rewards','Callout Rewards · selected transfers',table(['UTC','Direction','USDC','Solana'],reward)+'<p class="muted">All sampled outflows precede the second funding transfer. The account’s program attribution is sourced separately.</p>'),
        expand('jason','JASON · why order matters',table(['Timestamp (UTC)','Observed role','Receipt'],
            [tr([r['utc'][:19].replace('T',' '),label,sol(r['transaction'])]) for r,label in zip(sorted(j,key=lambda r:r['utc']),['Earlier onward payment','Later credit'])])+
            '<p>The credit arrived 374 seconds after the payment.</p>'),
        expand('arena','Arena · null result','<p>Bitquery described a specific trading sequence. The investigation did not identify a unique mint, pool and transaction sequence that would permit an independent reconstruction. The accompanying case report records rejected and unresolved candidates.</p>')]
    return ''.join(sections)

def claim_table():
    src={x['key']:x for x in rows(ROOT/'data/SOURCES_REGISTER.csv')}
    result=[]
    for r in rows(ROOT/'data/final-claims.tsv','\t'):
        refs=' · '.join(link(src[k]['url'],k.split('/')[1]) for k in r['source_keys'].split())
        case={'F06':'melania-libra','F07':'melania-libra','F08':'wolf','F09':'wolf','F10':'rewards','F12':'jason','F13':'arena'}.get(r['id'])
        if case:
            refs+=' · '+link('#'+case,'Case receipts')
        cell=tr([r['id'],f'<span class="badge {r["status"].lower()}">{r["status"]}</span>',
                escape(r['claim'])+'<br><small>'+escape(r['limits'])+'</small>',refs])
        result.append(cell.replace('<tr>','<tr data-status="'+r['status']+'">'))
    return table(['ID','Status','Finding and scope','Sources'],result)

def download_pack(path):
    names=['SOURCES.md','METHODOLOGY.md','LIMITATIONS.md','CLAIM_REGISTER.csv','CASE_REGISTER.csv','TRANSACTION_REGISTER.csv','FINDINGS.md',
           'data/SOURCES_REGISTER.csv','data/final-claims.tsv','visualizations/README.md']
    files=[ROOT/name for name in names]+sorted((ROOT/'cases').glob('*.md'))
    files+=[H/'MEME-003/data'/name for name in ['melania-bridge.csv','libra-era-bridge.csv','libra-early-swaps.csv','libra-lot-sensitivity.csv','reward-ledger.csv']]
    files+=[H/'MEME-003A/data/linked-buyers.csv',H/'MEME-002/data/jason-flows.csv', H/'MEME-003A/evidence/arena-public-page-audit.md',
            H/'MEME-003A/evidence/wolf-buyer-ata-state.json']
    for name in ['melania-bridge.csv','libra-era-bridge.csv','libra-early-swaps.csv','reward-ledger.csv','reward-summary.json']:
        path0=H/'MEME-003/data'/name
        if path0 not in files: files.append(path0)
    m3=H/'MEME-003'
    r=m3/'evidence/rpc'
    anchor_names=['TX10','TX12','pay-in-1','pay-in-2','lib-fs-anchor-00','lib-cm-anchor-00','lib-5o-trade-05']
    anchor_names += [x['solana_id'] for x in rows(m3/'data/melania-bridge.csv')]
    anchor_names += [x['id'] for x in rows(m3/'data/libra-era-bridge.csv')]
    anchor_names += [f'avax-receipt-{i:03}' for i in (25,26,28,29,32,96,98,100,104,105,106,108)]
    anchor_names += [f'avax-tx-{i:03}' for i in (26,28,29,32)]
    files += [r/(name+'.json') for name in anchor_names]
    files += sorted((m3/'evidence').glob('reward-probe-*.json'))
    wolf=H/'MEME-003A/evidence'
    for pat in ('wolf-order.json','wolf-sibling-*.json','wolf-fill-*.json','wolf-eth-receipt.json','eth-block-receipts-4.json','wolf-creator-0[013].json','wolf-creator-1[02345].json'):
        files += sorted(wolf.glob(pat))
    with ZipFile(path,'w',ZIP_DEFLATED) as z:
        z.writestr('README.md', '# Evidence reader\n\nStart with [findings](FINDINGS.md), the [claim register](CLAIM_REGISTER.csv) or the [source notes](SOURCES.md). This download contains case documentation, key chain records and register extracts. The complete repository package supplies frozen RPC snapshots, scripts and article graphics.\n')
        for f in files:
            z.write(f,f.relative_to(ROOT))

CSS='''
:root{color-scheme:dark;--bg:#101512;--surface:#1b261d;--ink:#f5f7ed;--muted:#c4d1c2;--accent:#c7ff73;--line:#41533f;--amber:#ffd08c}
*{box-sizing:border-box}body{background:var(--bg);color:var(--ink);font:400 1.05rem/1.65 system-ui,sans-serif;margin:0}a{color:var(--accent);text-underline-offset:.18em}a:focus-visible,summary:focus-visible,select:focus-visible,.overflow:focus-visible{outline:2px solid var(--amber);outline-offset:.2em}header,main,footer{width:min(93%,1120px);margin:auto}nav{display:flex;flex-wrap:wrap;gap:1.2rem;align-items:center;padding:1rem 0;border-bottom:1px solid var(--line)}nav a{font-size:.92rem}nav strong{color:var(--accent);letter-spacing:.13em;font-size:.9rem;margin-right:auto}.hero{padding:clamp(1.8rem,7vw,5rem) 0 2.6rem}.overline{font:700 .85rem ui-monospace,monospace;letter-spacing:.1em;color:var(--accent)}h1{font-size:clamp(3rem,9vw,7.6rem);line-height:.94;letter-spacing:-.075em;margin:.2em 0;max-width:12ch}h2{font-size:clamp(1.4rem,4vw,2.45rem);line-height:1.16;margin:1.35em 0 .55em}.sub{font-size:clamp(1.25rem,4vw,2.1rem);margin:.65em 0}.hero img{margin-top:1.5rem}img{display:block;width:100%;height:auto;border-radius:.75rem}img,figure{max-width:100%}article{max-width:760px;margin:auto}article p{margin:1.12em 0}figure{margin:1.7rem 0}figcaption,small,.muted{color:var(--muted)}figcaption{font-size:.9rem;margin-top:.5rem}.boundary{border-block:1px solid var(--line);padding:1.25rem 0;margin:3rem 0}.downloads{display:flex;flex-wrap:wrap;gap:.75rem}.downloads a{background:var(--surface);padding:.65rem .9rem;border-radius:.4rem}details{border:1px solid var(--line);border-radius:.65rem;margin:1rem 0;background:var(--surface)}summary{padding:1rem;cursor:pointer;font-weight:700}.detail{padding:0 1rem 1rem}.overflow{overflow:auto;margin:.8rem 0}table{width:100%;border-collapse:collapse;text-align:left;font-size:.9rem}th,td{padding:.65rem;border-bottom:1px solid var(--line);vertical-align:top;min-width:4em}th{color:var(--accent)}td:last-child{min-width:6rem}select{font:inherit;color:var(--ink);background:var(--surface);padding:.45rem;border:1px solid var(--line);border-radius:.3rem}label{margin-right:.55rem}.badge{font:700 .73rem ui-monospace,monospace;color:var(--accent)}.unresolved,.contradicted{color:var(--amber)}footer{border-top:1px solid var(--line);margin-top:3rem;padding:1.5rem 0;color:var(--muted)}:target{scroll-margin-top:1rem} @media(max-width:600px){th,td{padding:.4rem;font-size:.82rem} #claims th:nth-child(3){min-width:12rem}}
'''

def page(standalone=False):
    pack=DOCS/'downloads/evidence-reader.zip'
    file_ref=uri(pack,'application/zip') if standalone else 'downloads/evidence-reader.zip'
    csv_ref=uri(DOCS/'downloads/transactions.csv','text/csv') if standalone else 'downloads/transactions.csv'
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>The Community Is the Product | NPCsignals</title><meta name="description" content="Who profits when the community trades? A source and transaction review."><style>{CSS}</style></head><body>
<header><nav aria-label="Main"><strong>NPCSIGNALS</strong><a href="#article">Article</a><a href="#evidence">Case evidence</a><a href="#claims">Claims</a><a href="#downloads">Downloads</a></nav>
<div class="hero"><div class="overline">MEME-005 · 15 DECEMBER 2026</div><h1>The Community Is the Product</h1><p class="sub">Who profits when the community trades?</p><p>NPCsignals · Document, not judge.</p>
<img src="{uri(ROOT/'visualizations/01-hero.png','image/png')}" alt="Editorial illustration of a crowd gathered around a green trading screen" width="1440" height="810"></div></header>
<main><article id="article">{render_article()}</article>
<section id="evidence" class="boundary"><h2>Case evidence</h2><p>Explore matched receipts and the limits of each finding. Transferred capital and verified cash flows describe a ledger. Profit and ownership require additional evidence.</p>{evidence()}</section>
<section id="claims" aria-labelledby="claims-title"><h2 id="claims-title">Claims and sources</h2><label for="status">Evidence status</label><select id="status"><option value="">All classifications</option><option>CONFIRMED</option><option>SUPPORTED</option><option>UNRESOLVED</option><option>CONTRADICTED</option></select> <span id="visible" aria-live="polite"></span>{claim_table()}</section>
<section id="downloads" class="boundary"><h2>Downloads</h2><div class="downloads"><a href="{file_ref}" download="memecoin-economics-evidence-reader.zip">Case notes and data (ZIP)</a><a href="{csv_ref}" download="memecoin-economics-transactions.csv">Transaction register (CSV)</a></div><p class="muted">The reader ZIP contains the source and claim registers, case notes and focused calculation inputs. The repository package contains the frozen RPC snapshots and replay scripts.</p></section>
</main><footer>NPCsignals · Document, not judge.</footer>
<script>const filter=document.querySelector('#status');const lines=[...document.querySelectorAll('#claims tbody tr')];function refresh(){{for(const row of lines)row.hidden=!!filter.value&&row.dataset.status!==filter.value;document.querySelector('#visible').textContent=lines.filter(x=>!x.hidden).length+' findings';}}filter.addEventListener('change',refresh);function unfold(){{const id=location.hash.slice(1);const target=document.getElementById(id);if(target?.tagName==='DETAILS')target.open=true;}}addEventListener('hashchange',unfold);unfold();refresh();</script></body></html>'''

if __name__=='__main__':
    import sys
    (DOCS/'downloads').mkdir(exist_ok=True,parents=True)
    download_pack(DOCS/'downloads/evidence-reader.zip')
    dest=DOCS/'downloads/transactions.csv'
    dest.write_bytes((ROOT/'TRANSACTION_REGISTER.csv').read_bytes())
    (DOCS/'.nojekyll').touch()
    (DOCS/'index.html').write_text(page())
    if len(sys.argv)>1:
        Path(sys.argv[1]).write_text(page(True))
