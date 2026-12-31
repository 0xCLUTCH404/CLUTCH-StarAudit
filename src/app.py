import argparse, csv, io, json, secrets, threading, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from analysis_engine import demo
from github_client import GitHub, AuditError

MAX_CONNECTIONS = 12
REQUEST_TIMEOUT = 10
MAX_BODY = 4096

class LocalServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, handler):
        self.slots = threading.BoundedSemaphore(MAX_CONNECTIONS)
        super().__init__(address, handler)

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(REQUEST_TIMEOUT)
        return connection, address

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()


WEB=Path(__file__).parent/"web"
def report_pdf(result):
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from xml.sax.saxutils import escape
    buf=io.BytesIO()
    styles=getSampleStyleSheet()
    def p(value,style="BodyText"):
        return Paragraph(escape(str(value)),styles[style])
    story=[p("CLUTCH-StarAudit | Aggregate report","Title"),p(result["repository"],"Heading2"),
           p(result["source"]),p(result["generated_at"]),
           Spacer(1,10),p(f"Observed: {result['observed'] if result['observed'] is not None else 'N/A'} / {result['total_stars']} | Enriched: {result['enriched'] if result['enriched'] is not None else 'N/A'}"),
           p(f"Observed signal points: {result['score']} / 100 | Available weight: {result['available_points']} / 100"),
           Spacer(1,12),p("Indicator breakdown","Heading2")]
    data=[[p("Indicator"),p("Observation"),p("Points")]]
    for s in result["signals"]:
        data.append([p(s["label"]),p(s["description"]),p(f"{s['points'] if s['points'] is not None else 'N/A'} / {s['maximum']}")])
    table=Table(data,colWidths=[140,280,60],repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#E2E8F0")),("VALIGN",(0,0),(-1,-1),"TOP"),("GRID",(0,0),(-1,-1),.3,colors.lightgrey),("BOTTOMPADDING",(0,0),(-1,-1),8)]))
    story.extend([table,Spacer(1,12),p("Limitations","Heading2")])
    story.extend(p(w) for w in result["warnings"])
    SimpleDocTemplate(buf,title="CLUTCH-StarAudit report").build(story)
    return buf.getvalue()

def make_server(port=0):
    nonce=secrets.token_urlsafe(32)
    state={"result":None}
    lock=threading.Lock()
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def send_data(self,body,ctype,status=200,filename=None):
            self.send_response(status)
            self.send_header("Content-Type",ctype)
            self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            if filename: self.send_header("Content-Disposition",f'attachment; filename="{filename}"')
            self.end_headers(); self.wfile.write(body)
        def json_data(self,data,status=200):
            self.send_data(json.dumps(data,ensure_ascii=False).encode(),"application/json; charset=utf-8",status)
        def allowed_host(self):
            return self.headers.get_all("Host") == [f"127.0.0.1:{self.server.server_port}"]
        def valid_session(self):
            values = self.headers.get_all("X-StarAudit-Session", [])
            return len(values) == 1 and values[0].isascii() and secrets.compare_digest(values[0], nonce)
        def valid_origin(self, required=False):
            values = self.headers.get_all("Origin", [])
            return (not values and not required) or values == [f"http://127.0.0.1:{self.server.server_port}"]
        def do_GET(self):
            if not self.allowed_host() or not self.valid_origin(): return self.json_data({"error":"Invalid host or origin"},403)
            files={"/":("index.html","text/html; charset=utf-8"),"/style.css":("style.css","text/css"),"/app.js":("app.js","application/javascript")}
            if self.path in files:
                name,ctype=files[self.path]
                content=(WEB/name).read_bytes()
                if name=="index.html": content=content.replace(b"__NONCE__",nonce.encode())
                return self.send_data(content,ctype)
            if not self.valid_session(): return self.json_data({"error":"Invalid session"},403)
            result=state["result"]
            if self.path=="/api/result": return self.json_data(result)
            if result is None: return self.json_data({"error":"Run an audit or open the demo before exporting."},409)
            if self.path=="/export/json": return self.send_data(json.dumps(result,indent=2,ensure_ascii=False).encode(),"application/json",filename="staraudit.json")
            if self.path=="/export/csv":
                out=io.StringIO(); w=csv.writer(out); w.writerow(["date_utc","observed_stars"]); w.writerows(result["daily"].items())
                return self.send_data(out.getvalue().encode("utf-8-sig"),"text/csv",filename="staraudit-timeline.csv")
            if self.path=="/export/pdf":
                try: data=report_pdf(result)
                except ImportError: return self.json_data({"error":"PDF exporter unavailable. Install requirements.txt with this Python, or use Print."},503)
                return self.send_data(data,"application/pdf",filename="staraudit.pdf")
            return self.json_data({"error":"Not found"},404)
        def do_POST(self):
            if not self.allowed_host() or not self.valid_origin(required=True) or not self.valid_session():
                return self.json_data({"error":"Invalid session or origin"},403)
            if self.path!="/api/audit": return self.json_data({"error":"Not found"},404)
            try:
                if self.headers.get_all("Transfer-Encoding") or len(self.headers.get_all("Content-Length", [])) != 1:
                    raise ValueError()
                if self.headers.get_content_type() != "application/json":
                    return self.json_data({"error":"Expected application/json."},415)
                length=int(self.headers["Content-Length"])
                if not 0 < length <= MAX_BODY: raise ValueError()
                raw=self.rfile.read(length)
                if len(raw) != length: raise ValueError()
                data=json.loads(raw)
                if not isinstance(data,dict): raise ValueError()
                if not lock.acquire(False): return self.json_data({"error":"An audit is already running."},409)
                try:
                    if data.get("mode")=="demo": result=demo()
                    elif data.get("mode")=="live" and isinstance(data.get("repository"),str):
                        result=GitHub(data.get("token")).audit(data["repository"],data.get("limit"),data.get("profiles"))
                    else: raise ValueError()
                    state["result"]=result
                finally: lock.release()
                return self.json_data(result)
            except AuditError as exc: return self.json_data({"error":str(exc)},400)
            except (ValueError,TypeError,RecursionError): return self.json_data({"error":"Invalid request."},400)
            except TimeoutError: return self.json_data({"error":"Request timed out."},408)
    return LocalServer(("127.0.0.1",port),Handler)

def main():
    parser=argparse.ArgumentParser(description="CLUTCH-StarAudit")
    parser.add_argument("--port",type=int,default=0)
    parser.add_argument("--no-browser",action="store_true")
    args=parser.parse_args()
    with make_server(args.port) as server:
        url=f"http://127.0.0.1:{server.server_port}/"
        print(f"CLUTCH-StarAudit ready: {url}\nClose this window or press Ctrl+C to stop.")
        if not args.no_browser: webbrowser.open(url)
        try: server.serve_forever()
        except KeyboardInterrupt: pass
if __name__=="__main__": main()
