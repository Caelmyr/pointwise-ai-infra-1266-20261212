"""The wall's local controller transport."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from .canvas.contracts import Absent,Mismatch
from .workbench import COMMANDS,invoke


def error_status(error):
    if isinstance(error,Absent):
        return 404
    if isinstance(error,Mismatch):
        return 409
    return 400


def dispatch(store, method, path, body=None):
    if method=='GET' and path=='/healthz':
        return {'ok':True,'service':'muraldrive'}
    if method=='GET' and path=='/routes':
        return {'GET':['/healthz','/routes'],'POST':[f'/v1/{item}' for item in COMMANDS]}
    if method!='POST' or not path.startswith('/v1/'):
        raise Absent('unknown controller route')
    if isinstance(body,dict) and 'files' in body:
        raise ValueError('send microbatch blocks over HTTP')
    return invoke(store,path[4:],body)


class Receiver(BaseHTTPRequestHandler):
    def reply(self, status, response):
        wire = json.dumps(response,ensure_ascii=False,sort_keys=True).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Content-Length',str(len(wire)))
        self.end_headers()
        self.wfile.write(wire)

    def run(self, body=None):
        result = dispatch(self.server.store,self.command,self.path,body)
        self.reply(200,result)

    def do_GET(self):
        try:
            self.run()
        except ValueError as error:
            self.reply(error_status(error),{'error':str(error)})

    def do_POST(self):
        try:
            size = int(self.headers.get('Content-Length','0'))
            if not 0 <= size <= 4*1024*1024:
                raise ValueError('request length is outside camera payload limits')
            data = json.loads(self.rfile.read(size)) if size else {}
            self.run(data)
        except (ValueError,UnicodeError) as error:
            self.reply(error_status(error),{'error':str(error)})


def serve(store, host, port):
    with ThreadingHTTPServer((host,port),Receiver) as listener:
        listener.store=store
        listener.serve_forever()
