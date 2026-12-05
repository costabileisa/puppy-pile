import http.server, os, base64, json
ROOT=os.path.dirname(os.path.abspath(__file__))
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(s,*a,**k): super().__init__(*a,directory=ROOT,**k)
    def do_POST(s):
        n=int(s.headers['Content-Length']); d=json.loads(s.rfile.read(n))
        name=os.path.basename(d['name']); open(os.path.join(ROOT,'tex',name),'wb').write(base64.b64decode(d['data'].split(',',1)[1]))
        s.send_response(200); s.end_headers(); s.wfile.write(b'ok')
http.server.ThreadingHTTPServer(('127.0.0.1',8765),H).serve_forever()
