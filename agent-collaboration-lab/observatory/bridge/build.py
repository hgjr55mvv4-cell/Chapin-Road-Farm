"""Assemble a single offline HTML file with the same codec as the worker."""
from pathlib import Path
from ledger import demo,packet,put
import json
root=Path(__file__).resolve().parent
def build():
    src=(root/'console.html').read_text()
    code=(root/'exchange.mjs').read_text().replace('export ','')
    return src.replace('/* EXCHANGE */',code).replace('events=SEED','events='+json.dumps(demo()))
if __name__=='__main__':
    (root/'Observatory.html').write_text(build())
    put(root/'starter.obs',packet(demo()))
