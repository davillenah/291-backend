"""The assistant of a project. Claude Code is a small stand-in that prints the same lines: the suite needs neither the program nor an account."""
import json
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient
from openpyxl import Workbook

from epc.core.config import settings
from epc.core.errors import Invalid
from epc.main import create_app
from epc.modules.assistant import files, service, tools

CLAUDE = '''
import json, sys, time
from pathlib import Path
said = sys.stdin.read()
def line(**x): print(json.dumps(dict(x, session_id="s-1")), flush=True)
print("not json")
line(type="assistant", message={"content": [{"type": "tool_use", "name": "mcp__proyecto__missing_values", "input": {"discipline": "hvac"}}]})
if "wait" in said:
    while not (Path(__file__).parent / "go").exists(): time.sleep(0.05)
if "crash" in said:
    print("no account"); sys.exit(3)
line(type="assistant", message={"content": [{"type": "text", "text": "Oído: " + said}]})
line(type="result", is_error="limit" in said, result="limit reached")
'''


class AssistantTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.project = self.tmp / "ACME" / "P-1"
        (self.project / ".harness").mkdir(parents=True)
        (self.tmp / "claude.py").write_text(CLAUDE, encoding="utf-8")
        self.harness = mock.Mock()
        self.command = service._command
        for what in (mock.patch.object(service.projects, "get_project_dir", lambda c, p: self.project), mock.patch.object(service.projects, "read_meta", lambda d: {}), mock.patch.object(service.projects, "project_id", lambda d: "ACME/P-1"),
                     mock.patch.object(service.harness, "require", lambda d: None), mock.patch.object(tools, "harness", self.harness), mock.patch.object(settings, "data_dir", self.tmp / "data"),
                     mock.patch.object(service, "_program", lambda: "claude"), mock.patch.object(service, "_command", lambda a, u: [sys.executable, "-X", "utf8", str(self.tmp / "claude.py")])):
            what.start()
            self.addCleanup(what.stop)
        self.api = TestClient(create_app())
        self.url = "/api/projects/ACME/P-1/assistant"
        self.addCleanup(self.quiet)

    def quiet(self):
        (self.tmp / "go").write_text("")
        end = time.monotonic() + 20
        while service._live and time.monotonic() < end:
            time.sleep(0.02)
        return self.api.get(self.url).json()

    def ask(self, text):
        return self.api.post(self.url, json={"text": text})

    def door(self, method, key=None, **params):
        key = key or next(iter(service._turns))
        return self.api.post("/api/assistant/actions", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, headers={"Authorization": f"Bearer {key}"})

    def call(self, name, **arguments):
        done = self.door("tools/call", name=name, arguments=arguments).json()["result"]
        return done["isError"], done["content"][0]["text"]

    def test_a_message_is_answered_and_kept(self):
        self.assertEqual(self.ask("hola").status_code, 202)
        seen = self.quiet()
        self.assertFalse(seen["busy"])
        self.assertEqual([m["text"] for m in seen["messages"]], ["hola", "Oído: hola"])
        self.assertEqual(seen["messages"][1]["actions"], [{"name": "missing_values", "discipline": "hvac", "module": ""}])
        self.assertEqual(service._kept(self.project)["session"], "s-1")
        self.assertEqual(self.api.delete(self.url).json()["messages"], [])
        self.assertEqual(service._kept(self.project)["session"], "")

    def test_what_goes_wrong_is_said(self):
        self.ask("crash")
        self.assertEqual(self.quiet()["messages"][-1]["error"], "no account")
        self.ask("limit")
        self.assertEqual(self.quiet()["messages"][-1]["error"], "limit reached")
        with mock.patch.object(service.subprocess, "Popen", side_effect=OSError("cannot start")):
            self.ask("hola")
            self.assertEqual(self.quiet()["messages"][-1]["error"], "cannot start")
        self.assertEqual(self.ask("  ").status_code, 422)
        with mock.patch.object(service, "_program", lambda: None):
            self.assertEqual(self.ask("hola").status_code, 409)

    def test_one_answer_at_a_time_and_it_can_be_stopped(self):
        self.ask("wait")
        self.assertEqual(self.ask("otra").status_code, 409)
        self.assertEqual(self.api.delete(self.url).status_code, 409)
        while not service._live[str(self.project)].process:
            time.sleep(0.02)
        self.api.post(self.url + "/stop")
        last = self.quiet()["messages"][-1]
        self.assertTrue(last["stopped"])
        self.assertEqual(last["error"], "")

    def test_the_program_gets_no_tools_but_the_actions(self):
        command = self.command(service.Answer(self.project, "s-1", "key"), "http://127.0.0.1:1/x")
        self.assertEqual(command[command.index("--tools") + 1], "")
        self.assertEqual(command[command.index("--allowedTools") + 1], "mcp__proyecto")
        for flag in ("--restricted", "--strict-mcp-config", "--disable-slash-commands"):
            self.assertIn(flag, command)
        self.assertEqual(command[-2:], ["--resume", "s-1"])
        with mock.patch.dict(service.os.environ, {"CLAUDE_CODE_X": "1", "CLAUDECODE": "1", "CLAUDE_CONFIG_DIR": "c"}):
            seen = service._environment()
            self.assertNotIn("CLAUDE_CODE_X", seen)
            self.assertNotIn("CLAUDECODE", seen)
            self.assertEqual(seen["CLAUDE_CONFIG_DIR"], "c")

    def test_the_door_opens_only_while_it_answers(self):
        self.assertEqual(self.door("tools/list", key="nobody").status_code, 404)
        self.ask("wait")
        self.assertEqual(self.door("initialize", protocolVersion="x").json()["result"]["protocolVersion"], "x")
        self.assertEqual({t["name"] for t in self.door("tools/list").json()["result"]["tools"]}, set(tools.TOOLS))
        self.assertEqual(self.door("ping").json()["result"], {})
        self.assertIn("error", self.door("other").json())
        key = next(iter(service._turns))
        self.assertEqual(self.api.post("/api/assistant/actions", json={"method": "notifications/initialized"}, headers={"Authorization": f"Bearer {key}"}).status_code, 202)
        self.quiet()
        self.assertEqual(self.door("tools/list", key=key).status_code, 404)

    def test_it_does_only_what_the_person_allowed(self):
        self.assertEqual(self.api.put(self.url + "/options", json={"options": {"other": True}}).status_code, 422)
        self.api.put(self.url + "/options", json={"options": {"write": False, "run": False}})
        self.ask("wait")
        for name in ("write_values", "calculate_everything"):
            self.assertTrue(self.call(name)[0])
        self.assertEqual(self.harness.method_calls, [])
        self.assertTrue(self.call("shell")[0])

    def test_values_are_written_where_they_are_empty_and_say_where_they_came_from(self):
        self.ask("wait")
        self.harness.module_inputs.return_value = {"version": "v1", "data": {"boards": [{"name": None}], "site": None}}
        self.harness.save_module_inputs.return_value = {"missing": []}
        failed, text = self.call("write_values", discipline="hvac", module="m", source="lo dijo la persona", changes=[{"path": "boards[0].name", "value": "TG"}, {"path": "boards[1].name", "value": "TS"}, {"path": "site.city", "value": "X"}])
        self.assertFalse(failed, text)
        self.assertEqual(self.harness.save_module_inputs.call_args.args[-2:], ("v1", {"boards": [{"name": "TG"}, {"name": "TS"}], "site": {"city": "X"}}))
        self.assertIn("lo dijo la persona", self.harness.note.call_args.args[-1])
        for bad in ({"source": " ", "changes": []}, {"source": "x", "changes": [{"path": "boards[9].name", "value": 1}]}, {"source": "x", "changes": [{"path": "boards.name", "value": 1}]}, {"source": "x", "changes": [{"path": "", "value": 1}]}):
            self.assertTrue(self.call("write_values", discipline="hvac", module="m", **bad)[0], bad)
        self.assertTrue(self.call("write_values", discipline="hvac")[0])
        self.assertEqual(self.harness.save_module_inputs.call_count, 1)

    def test_the_other_actions_go_to_the_harness(self):
        self.ask("wait")
        self.harness.overview.return_value = {"disciplines": [], "available": ["drawing"], "in_view": [{"name": "01", "files": [{"path": "01/a.txt"}]}]}
        self.harness.progress.side_effect = [{"state": "never-run"}, {"state": "running"}, {"state": "done"}]
        for name in ("status", "missing", "module_inputs", "module_result", "results", "start", "connect"):
            getattr(self.harness, name).return_value = {"from": name}
        self.assertIn("drawing", self.call("project_state")[1])
        with mock.patch.object(tools.time, "sleep"):
            self.assertIn("done", self.call("calculate_everything")[1])
        self.harness.start_pipeline.assert_called_with(self.project, offline=True)
        self.assertIn("missing", self.call("missing_values", discipline="hvac")[1])
        self.assertIn("module_inputs", self.call("read_inputs", discipline="hvac", module="m")[1])
        self.assertIn("module_result", self.call("read_results", discipline="hvac", module="m")[1])
        self.assertIn("results", self.call("read_results", discipline="hvac")[1])
        self.assertIn("start", self.call("start_discipline", discipline="hvac")[1])
        self.assertIn("connect", self.call("connect_disciplines", source="hvac", target="low-voltage", profile="electrical")[1])
        self.assertIn("true", self.call("record_gap", title="a\nb", detail="x")[1])
        (self.project / "a.txt").write_text("x" * (tools.MOST_TEXT + 1), encoding="utf-8")
        self.harness.file_in_view.return_value = self.project / "a.txt"
        self.assertIn("cut", self.call("read_file", path="01/a.txt")[1])

    def test_the_text_of_the_files(self):
        book = Workbook()
        book.active.append(["Tablero", 12])
        book.save(self.tmp / "a.xlsx")
        with zipfile.ZipFile(self.tmp / "a.docx", "w") as box:
            box.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p><w:t>Hola</w:t></w:p></w:document>')
        self.assertIn("Tablero\t12", files.text_of(self.tmp / "a.xlsx"))
        self.assertEqual(files.text_of(self.tmp / "a.docx"), "Hola")
        from pypdf import PdfWriter
        pdf = PdfWriter()
        pdf.add_blank_page(100, 100)
        pdf.write(self.tmp / "a.pdf")
        self.assertEqual(files.text_of(self.tmp / "a.pdf").strip(), "")
        for name in ("bad.pdf", "a.dwg"):
            (self.tmp / name).write_bytes(b"no")
            with self.assertRaises(Invalid):
                files.text_of(self.tmp / name)
        with mock.patch.object(files, "MOST_BYTES", 1), self.assertRaises(Invalid):
            files.text_of(self.tmp / "a.xlsx")


if __name__ == "__main__":
    unittest.main()
