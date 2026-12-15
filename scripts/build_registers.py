from pathlib import Path
import csv
ROOT=Path(__file__).resolve().parents[1]

def read(path,delimiter=','):
    with path.open(newline='') as f:
        return list(csv.DictReader(f,delimiter=delimiter))
def write(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]));w.writeheader();w.writerows(rows)
current=read(ROOT/'data/final-claims.tsv','\t')
final=[dict(key=x['id'],status=x['status'],claim=x['claim'],anchors=x['source_keys']+' | '+x['replay_or_record'],scope=x['limits'],edition='MEME-004 PUBLIC') for x in current]
write(ROOT/'CLAIM_REGISTER.csv',final+read(ROOT/'data/historical-claims.csv'))
write(ROOT/'CASE_REGISTER.csv',read(ROOT/'data/final-cases.tsv','\t')+read(ROOT/'data/historical-cases.csv'))
