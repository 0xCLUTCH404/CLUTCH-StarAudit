import http.client, json, os, re, sys, threading, unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from analysis_engine import analyze, demo
from github_client import GitHub, AuditError, AccessDenied, repository_name
from app import make_server, report_pdf

class EngineTests(unittest.TestCase):
    def test_demo(self):
        r=demo()
        self.assertEqual(r["observed"],r["total_stars"])
        self.assertEqual(r["peak_count"],48)
        self.assertGreater(r["available_points"],0)
        self.assertTrue(0<=r["score"]<=r["available_points"])
        self.assertIn("Synthetic",r["source"])
    def test_empty(self):
        r=analyze("a/b",[],0,"test")
        self.assertIsNone(r["score"]); self.assertEqual(r["available_points"],0)
    def test_missing_and_duplicate(self):
        t="2026-01-01T12:00:00Z"
        rows=[{"id":1,"starred_at":t},{"id":1,"starred_at":t},{"id":2,"starred_at":"bad"},{"id":3,"starred_at":"2026-01-01T12:00:00"}]
        r=analyze("a/b",rows,4,"test")
        self.assertEqual(r["observed"],1); self.assertEqual(r["coverage"],25)
        self.assertIsNone(r["score"])
        self.assertTrue(any("Partial" in x for x in r["warnings"]))
    def test_no_individual_data(self):
        r=analyze("a/b",[{"id":123456789,"login":"private_example","starred_at":"2026-01-01T00:00:00Z"}],1,"test")
        self.assertNotIn("private_example",json.dumps(r))
        self.assertNotIn("123456789",json.dumps(r))
    def test_pdf(self):
        try: import reportlab
        except ImportError: self.skipTest("ReportLab optional")
        self.assertTrue(report_pdf(demo()).startswith(b"%PDF-"))

class GitHubTests(unittest.TestCase):
    def test_repo_validation(self):
        self.assertEqual(repository_name("https://github.com/owner/project.git"),"owner/project")
        for value in ["https://evil.test/a/b","a/..","a/b?x=3","a/b/c","a/b#foo"]:
            with self.assertRaises(AuditError): repository_name(value)
    def test_no_token(self):
        with patch.dict(os.environ,{"STARAUDIT_GITHUB_TOKEN":""}):
            api=GitHub()
            with patch.object(api,"get",return_value={"stargazers_count":17}) as mocked:
                r=api.audit("a/b",100,25)
                self.assertEqual(r["total_stars"],17)
                self.assertIsNone(r["observed"]); self.assertIsNone(r["score"])
                self.assertFalse(r["detail_available"]); self.assertEqual(mocked.call_count,1)
    def test_explicit_token(self):
        self.assertEqual(GitHub("github_pat_example").token,"github_pat_example")
        with self.assertRaises(AuditError): GitHub("bad"+chr(10)+"header")
    def test_restricted_list(self):
        api=GitHub("fake_token")
        with patch.object(api,"get",side_effect=[{"stargazers_count":7},AccessDenied("denied")]) as mocked:
            r=api.audit("a/b",100,25)
            self.assertEqual(r["total_stars"],7);self.assertIsNone(r["observed"])
            self.assertFalse(r["detail_available"]);self.assertEqual(mocked.call_count,2)
    def test_public_zero_stars(self):
        with patch.dict(os.environ,{"STARAUDIT_GITHUB_TOKEN":""}):
            api=GitHub()
            with patch.object(api,"get",return_value={"stargazers_count":0}) as mocked:
                r=api.audit("a/b",100,25)
                self.assertEqual(r["total_stars"],0);self.assertEqual(r["observed"],0)
                self.assertIsNone(r["score"]);self.assertEqual(mocked.call_count,1)
    def test_mock_api(self):
        with patch.dict(os.environ,{"STARAUDIT_GITHUB_TOKEN":"fictional"}):
            api=GitHub()
            with patch.object(api,"get",side_effect=[{"stargazers_count":1},[{"user":{"id":10,"login":"sample"},"starred_at":"2026-01-01T00:00:00Z"}],{"created_at":"2025-01-01T00:00:00Z","public_repos":2}]) as mocked:
                r=api.audit("a/b",100,10)
                self.assertEqual(r["observed"],1);self.assertEqual(r["enriched"],1)
                self.assertEqual(mocked.call_count,3)
    def test_malformed_metadata(self):
        api=GitHub("fake_token")
        for metadata in (None, [], "invalid", 7):
            with self.subTest(metadata=metadata), patch.object(api,"get",return_value=metadata):
                with self.assertRaisesRegex(AuditError,"Unexpected repository response"):
                    api.audit("a/b",100,0)
    def test_invalid_stargazer_ids(self):
        api=GitHub("fake_token")
        timestamp="2026-01-01T00:00:00Z"
        batch=[{"user":{"id":uid,"login":"sample"},"starred_at":timestamp} for uid in ([], {}, True, "1", -1, 10)]
        with patch.object(api,"get",side_effect=[{"stargazers_count":6},batch]):
            result=api.audit("a/b",100,0)
        self.assertEqual(result["observed"],1)
        self.assertTrue(any("Malformed" in warning for warning in result["warnings"]))
    def test_malformed_profile_preserves_stars(self):
        api=GitHub("fake_token")
        batch=[{"user":{"id":10,"login":"sample"},"starred_at":"2026-01-01T00:00:00Z"}]
        with patch.object(api,"get",side_effect=[{"stargazers_count":1},batch,[]]):
            result=api.audit("a/b",100,10)
        self.assertEqual(result["observed"],1)
        self.assertEqual(result["enriched"],0)
        self.assertTrue(any("Unexpected profile response" in warning for warning in result["warnings"]))
    def test_malformed_later_page_preserves_sample(self):
        api=GitHub("fake_token")
        batch=[{"user":{"id":i,"login":"sample"},"starred_at":"2026-01-01T00:00:00Z"} for i in range(1,101)]
        with patch.object(api,"get",side_effect=[{"stargazers_count":101},batch,{}]):
            result=api.audit("a/b",200,0)
        self.assertEqual(result["observed"],100)
        self.assertTrue(any("Unexpected stargazer response" in warning for warning in result["warnings"]))
    def test_api_denial_stops(self):
        with patch.dict(os.environ,{"STARAUDIT_GITHUB_TOKEN":"fictional"}):
            api=GitHub()
            with patch.object(api,"get",side_effect=AuditError("denied")) as mocked:
                with self.assertRaises(AuditError): api.audit("a/b",100,10)
                self.assertEqual(mocked.call_count,1)

class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=make_server()
        cls.base=f"http://127.0.0.1:{cls.server.server_port}"
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
        with urlopen(cls.base) as response:
            html=response.read().decode("utf-8-sig")
        cls.token=re.search(r'name="session" content="([^"]+)"',html).group(1)
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join()
    def test_session_required(self):
        with self.assertRaises(HTTPError) as ctx: urlopen(self.base+"/api/result")
        self.assertEqual(ctx.exception.code,403)
    def test_exports(self):
        req=Request(self.base+"/api/audit",data=b'{"mode":"demo"}',headers={"Content-Type":"application/json","X-StarAudit-Session":self.token,"Origin":self.base})
        with urlopen(req): pass
        for kind in ("json","csv"):
            with urlopen(Request(self.base+"/export/"+kind,headers={"X-StarAudit-Session":self.token})) as r:
                self.assertGreater(len(r.read()),100);self.assertIn("attachment",r.headers["Content-Disposition"])
    def test_live_token_forwarded_not_exported(self):
        with patch("app.GitHub") as factory:
            factory.return_value.audit.return_value=analyze("owner/repo",[],0,"GitHub test")
            data=json.dumps({"mode":"live","repository":"owner/repo","limit":100,"profiles":0,"token":"github_pat_fake"}).encode()
            req=Request(self.base+"/api/audit",data=data,headers={"Content-Type":"application/json","X-StarAudit-Session":self.token,"Origin":self.base})
            with urlopen(req) as r:
                body=r.read()
                self.assertNotIn(b"github_pat_fake",body)
            factory.assert_called_once_with("github_pat_fake")
            factory.return_value.audit.assert_called_once_with("owner/repo",100,0)
    def test_origin_required(self):
        req=Request(self.base+"/api/audit",data=b'{"mode":"demo"}',headers={"Content-Type":"application/json","X-StarAudit-Session":self.token,"Origin":"http://evil.test"})
        with self.assertRaises(HTTPError) as ctx: urlopen(req)
        self.assertEqual(ctx.exception.code,403)
    def test_invalid_framing(self):
        for extra in [("Content-Length", "15"), ("Transfer-Encoding", "chunked"), ("Host", "127.0.0.1")]:
            with self.subTest(extra=extra):
                conn=http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=3)
                try:
                    conn.putrequest("POST","/api/audit")
                    conn.putheader("Origin",self.base)
                    conn.putheader("X-StarAudit-Session",self.token)
                    conn.putheader("Content-Type","application/json")
                    conn.putheader("Content-Length","15")
                    conn.putheader(*extra)
                    conn.endheaders(b'{"mode":"demo"}')
                    response=conn.getresponse()
                    self.assertIn(response.status,(400,403))
                    response.read()
                finally:
                    conn.close()
    def test_wrong_content_type(self):
        req=Request(self.base+"/api/audit",data=b'{"mode":"demo"}',headers={"X-StarAudit-Session":self.token,"Origin":self.base})
        with self.assertRaises(HTTPError) as ctx: urlopen(req)
        self.assertEqual(ctx.exception.code,415)
    def test_cross_origin_get(self):
        req=Request(self.base+"/api/result",headers={"X-StarAudit-Session":self.token,"Origin":"http://example.invalid"})
        with self.assertRaises(HTTPError) as ctx: urlopen(req)
        self.assertEqual(ctx.exception.code,403)
    def test_demo_post(self):
        req=Request(self.base+"/api/audit",data=b'{"mode":"demo"}',headers={"Content-Type":"application/json","X-StarAudit-Session":self.token,"Origin":self.base})
        with urlopen(req) as r: self.assertEqual(json.load(r)["observed"],demo()["observed"])

if __name__=="__main__": unittest.main()
