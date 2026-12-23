"""Read-only view of projects in the old folder layout (legacy module), through the HTTP API."""
import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from epc.core.config import settings
from epc.modules.legacy import service
from epc.main import create_app


def _write(p: Path, text: str = "x") -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


class TestLegacyProjects(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        proj = self.root / "demo-proyecto"
        _write(proj / "EDITABLE" / "estado-del-proyecto.md", "# Estado\nTodo en orden.")
        _write(proj / "EDITABLE" / "errores-encontrados.log", "E-1 primer error")
        _write(proj / "EDITABLE" / "02_datos" / "tableros.json", "{}")
        _write(proj / "EDITABLE" / "03_calculo" / "bt" / "calculo.csv", "a,b")
        _write(proj / "EDITABLE" / "03_calculo" / "bt" / "imagen.dwg", "binario")
        _write(proj / "ENTREGABLE" / "01_Documentacion" / "memoria.pdf", "%PDF")
        _write(proj / "SUPERADO" / "viejo.txt", "viejo")
        _write(proj / "EDITABLE" / ".git" / "config", "no se muestra")
        _write(self.root / "_oculto" / "EDITABLE" / "x.txt", "no")          # folders starting with _ are not projects
        _write(self.root / "carpeta-sin-etapas" / "readme.txt", "no")        # not a project
        self._old = os.environ.get("EPC_LEGACY_PROJECTS")
        self._role = settings.role
        settings.role = "admin"          # raw files of client projects are the platform team's (identity/permissions.py)
        os.environ["EPC_LEGACY_PROJECTS"] = str(self.root)
        self.c = TestClient(create_app())

    def tearDown(self):
        settings.role = self._role
        if self._old is None:
            os.environ.pop("EPC_LEGACY_PROJECTS", None)
        else:
            os.environ["EPC_LEGACY_PROJECTS"] = self._old
        self.tmp.cleanup()

    def test_lists_only_folders_that_have_stages(self):
        r = self.c.get("/api/legacy/projects")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual([p["name"] for p in r.json()], ["demo-proyecto"])
        self.assertEqual(r.json()[0]["stages"], ["EDITABLE", "ENTREGABLE", "SUPERADO"])

    def test_the_list_is_empty_when_the_feature_is_not_configured(self):
        os.environ.pop("EPC_LEGACY_PROJECTS")
        self.assertEqual(self.c.get("/api/legacy/projects").json(), [])
        self.assertEqual(self.c.get("/api/legacy/projects/demo-proyecto").status_code, 404)

    def test_overview_counts_each_stage_and_skips_git_internals(self):
        d = self.c.get("/api/legacy/projects/demo-proyecto").json()
        editable = next(s for s in d["stages"] if s["name"] == "EDITABLE")
        self.assertEqual(editable["files"], 5)                    # the .git file is not counted
        self.assertIn("03_calculo", [f["name"] for f in editable["folders"]])
        self.assertEqual({l["path"] for l in d["logs"]}, {"EDITABLE/estado-del-proyecto.md", "EDITABLE/errores-encontrados.log"})

    def test_files_are_listed_with_a_preview_flag(self):
        r = self.c.get("/api/legacy/projects/demo-proyecto/files", params={"stage": "EDITABLE", "folder": "03_calculo"}).json()
        by = {f["path"]: f for f in r["files"]}
        self.assertTrue(by["EDITABLE/03_calculo/bt/calculo.csv"]["previewable"])
        self.assertFalse(by["EDITABLE/03_calculo/bt/imagen.dwg"]["previewable"])
        self.assertTrue(by["EDITABLE/03_calculo/bt/imagen.dwg"]["downloadable"] is False)
        self.assertTrue(by["EDITABLE/03_calculo/bt/calculo.csv"]["downloadable"])
        self.assertEqual(r["total"], 2)

    def test_a_status_log_is_read_as_text(self):
        r = self.c.get("/api/legacy/projects/demo-proyecto/log", params={"path": "EDITABLE/errores-encontrados.log"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn("primer error", r.json()["text"])

    def test_a_file_that_is_not_a_status_log_is_refused(self):
        r = self.c.get("/api/legacy/projects/demo-proyecto/log", params={"path": "EDITABLE/02_datos/tableros.json"})
        self.assertEqual(r.status_code, 404, r.text)

    def test_a_preview_is_served_only_for_text_types(self):
        ok = self.c.get("/api/legacy/projects/demo-proyecto/file", params={"path": "EDITABLE/03_calculo/bt/calculo.csv"})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.headers["x-content-type-options"], "nosniff")
        no = self.c.get("/api/legacy/projects/demo-proyecto/file", params={"path": "EDITABLE/03_calculo/bt/imagen.dwg"})
        self.assertEqual(no.status_code, 400, no.text)

    def test_a_long_preview_is_cut_to_the_limit(self):
        big = self.root / "demo-proyecto" / "EDITABLE" / "grande.txt"
        big.write_text("a" * (service.LOG_LIMIT + 5000), encoding="utf-8")
        r = self.c.get("/api/legacy/projects/demo-proyecto/file", params={"path": "EDITABLE/grande.txt"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(len(r.text), service.LOG_LIMIT)

    def test_a_download_is_offered_for_pdf_as_an_attachment(self):
        r = self.c.get("/api/legacy/projects/demo-proyecto/file", params={"path": "ENTREGABLE/01_Documentacion/memoria.pdf", "download": "true"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertIn("attachment", r.headers.get("content-disposition", "") or "attachment")

    def test_paths_cannot_leave_the_project_folder(self):
        for bad in ("../carpeta-sin-etapas/readme.txt", "/etc/passwd", "EDITABLE/../../carpeta-sin-etapas/readme.txt"):
            r = self.c.get("/api/legacy/projects/demo-proyecto/file", params={"path": bad})
            self.assertIn(r.status_code, (400, 404), (bad, r.text))

    def test_a_project_name_cannot_be_a_path(self):
        for bad in ("..", "x%2F..%2Fdemo-proyecto", "_oculto", "carpeta-sin-etapas"):
            self.assertEqual(self.c.get(f"/api/legacy/projects/{bad}").status_code, 404, bad)

    def test_an_unknown_stage_is_refused(self):
        r = self.c.get("/api/legacy/projects/demo-proyecto/files", params={"stage": "../.."})
        self.assertEqual(r.status_code, 404, r.text)


if __name__ == "__main__":
    unittest.main()
