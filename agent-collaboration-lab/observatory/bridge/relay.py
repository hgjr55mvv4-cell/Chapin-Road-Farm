"""Short-lived loopback transport. The stream is synthetic, labels are untrusted."""
import argparse
import hmac
import json
import re
import secrets
import time
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from ledger import Ledger, packet, parse, require, MAX_BYTES, put


def listener(db_path, secret):
    require(len(secret)>=32,'missing session key')

    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass

        def setup(self):
            super().setup()
            self.connection.settimeout(4)

        def send_bytes(self,code,data=b''):
            self.send_response(code)
            self.send_header('Cache-Control','no-store')
            self.send_header('Content-Type','application/octet-stream')
            self.send_header('Content-Length',str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def handle_request(self,write):
            if (self.path!='/packet' or self.headers.get('Origin') or
                    self.headers.get('Host')!='127.0.0.1:'+str(self.server.server_port) or
                    not hmac.compare_digest(self.headers.get('Authorization','').encode(),
                                            ('Bearer '+secret).encode())):
                return self.send_bytes(403)
            try:
                with closing(Ledger(db_path)) as db:
                    if write:
                        token=self.headers.get('If-Match','')
                        if not re.fullmatch('"[0-9a-f]{64}"',token):
                            return self.send_bytes(428)
                        sizes=self.headers.get_all('Content-Length') or []
                        if len(sizes)!=1 or self.headers.get('Transfer-Encoding'):
                            return self.send_bytes(400)
                        size=int(sizes[0])
                        if not 0<size<=MAX_BYTES:
                            return self.send_bytes(413)
                        raw=self.rfile.read(size)
                        require(len(raw)==size,'incomplete payload')
                        db.merge(raw,expected=token[1:-1])
                    raw=packet(db.snapshot())
            except ValueError as e:
                return self.send_bytes(412 if str(e)=='stale view' else 422)
            except Exception:
                return self.send_bytes(503)
            return self.send_bytes(200,raw)

        def do_GET(self):
            self.handle_request(False)

        def do_POST(self):
            self.handle_request(True)

    return ThreadingHTTPServer(('127.0.0.1',0), Handler)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('database')
    p.add_argument('session_file',type=Path)
    p.add_argument('--seconds',type=int,default=60,choices=range(1,301),metavar='1..300')
    a=p.parse_args()
    secret=secrets.token_hex(32)
    with listener(a.database,secret) as srv:
        config=json.dumps(dict(port=srv.server_port,secret=secret)).encode()
        put(a.session_file,config)
        try:
            limit=time.monotonic()+a.seconds
            srv.timeout=.25
            while time.monotonic()<limit:
                srv.handle_request()
        finally:
            if a.session_file.read_bytes()==config:
                a.session_file.unlink()
