"""Local Mark 60 integration tests with isolated settings and no external accounts."""
import json
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch


class DesktopIntegration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_mcp_reconnect_and_audit(self):
        from core import mcp_host, policy_engine
        server = self.root / "echo.py"
        server.write_text("""
import sys,json
for line in sys.stdin:
    request = json.loads(line)
    if "id" not in request:
        continue
    result = {"initialize": {"serverInfo": {"name": "test"}},
              "tools/list": {"tools": [{"name": "get_status"}]},
              "tools/call": {"content": [{"type": "text", "text": "ready"}]}}[request["method"]]
    print(json.dumps({"jsonrpc": "2.0", "id": request["id"], "result": result}), flush=True)
""")
        host = mcp_host.MCPHost(self.root / "servers.json")
        self.addCleanup(host.shutdown_all)
        host.add_server("echo", {"command": sys.executable, "args": [str(server)]})
        first = host.connect("echo", timeout=4)
        self.assertEqual(first["tools"], host.connect("echo", timeout=4)["tools"])
        policy = policy_engine.PolicyEngine(self.root / "ledger.db")
        with patch.object(policy_engine, "get", return_value=policy):
            self.assertEqual(host.call_tool("echo", "get_status", {}), (True, "ready"))
            self.assertFalse(host.call_tool("echo", "delete_item", {})[0])
            self.assertEqual(len(policy.recent_audit()), 2)
        host.update_server("echo", enabled=False)
        with self.assertRaises(RuntimeError):
            host.connect("echo", timeout=4)

    def test_web_builder(self):
        from plugins import live_web_builder as web
        with patch.object(web, "_OUT_DIR", self.root), patch.object(web, "_SERVER", None), patch.object(web, "_SERVER_PORT", 0), patch.object(web, "_STATE", dict(web._STATE)):
            port = web._ensure_server()
            try:
                base = f"http://127.0.0.1:{port}"
                with urllib.request.urlopen(base, timeout=3) as r:
                    self.assertIn(b"iframe", r.read())
                request = urllib.request.Request(base + "/api/build", data=b'{"mode":"demo","prompt":"local test"}', headers={"Origin":base,"Content-Type":"application/json"})
                with urllib.request.urlopen(request,timeout=3) as r:
                    self.assertTrue(json.load(r)["ok"])
                for _ in range(40):
                    with urllib.request.urlopen(base + "/api/state", timeout=3) as r:
                        data = json.load(r)
                    if data["status"] == "ready":
                        break
                    time.sleep(.05)
                self.assertEqual(data["status"], "ready")
                self.assertEqual(Path(data["saved_path"]).read_text(encoding="utf8"),data["html"])
            finally:
                web._SERVER.shutdown()
                web._SERVER.server_close()

    def test_paper_portfolio(self):
        from core.tasks.gateway import PaperPortfolio
        p = PaperPortfolio(self.root / "portfolio.db", starting_cash=1000)
        self.assertIn("BUY", p.buy("TEST", qty=3, price_override=30).upper())
        self.assertIn("SELL", p.sell("TEST", qty=1, price_override=35).upper())
        self.assertIn("TEST", p.history())
        self.assertIn("TEST", p.summary(fetch_live=False))
        self.assertIn("failed", p.sell("TEST", qty=4, price_override=35))

    def test_agent_routing(self):
        from core.tasks.engine import TaskEngine
        eng = TaskEngine(self.root/"tasks",self.root/"reports",[Path("agents")],autostart=False)
        self.addCleanup(eng.shutdown)
        eng.router()._enable_semantic = False
        task = eng.start("Design a mobile app interface with typography and accessible UI design")
        self.assertIsNotNone(eng.get(task["id"]))
        self.assertTrue(eng.search_agents("stock market analyst"))
        self.assertEqual(task["routing"]["requested"], "auto")

    def test_study(self):
        from plugins import study_protocol as study
        with patch.object(study, "LOG_FILE", self.root/"log.json"), patch.object(study, "_set_call_focus"), patch.object(study, "get_active_window_title", return_value="Physics textbook.pdf"), patch("cv2.VideoCapture") as camera:
            camera.return_value.isOpened.return_value = False
            try:
                self.assertIn("active", study.run({"action":"start", "mode":"pomodoro"}))
                self.assertIn("camera_unavailable",study.run({"action":"check_now"}))
                self.assertIn("Checks=1", study.run({"action":"report"}))
            finally:
                study.run({"action":"stop"})
                study._THREAD.join(2)
            self.assertFalse(study._THREAD.is_alive())
            self.assertEqual(json.loads(study.LOG_FILE.read_text())[0]["mode"],"pomodoro")

    def test_pw_tracker(self):
        from core import repw_tracker as pw
        from plugins import pw_control
        with patch.object(pw, "STATE_FILE", self.root/"study.json"):
            pw.record_study_tick(seconds_elapsed=90, speed_saved_seconds=15)
            self.assertEqual(pw.load_repw_state()["total_study_seconds"], 90)
            self.assertTrue(pw.get_repw_analytics())
        with patch.object(pw_control, "cdp_eval_js", return_value={"ok": True, "msg": "paused"}) as call:
            self.assertEqual(pw_control.run({"action":"pause"}), "paused")
            self.assertIn("pause()",call.call_args.args[0])
