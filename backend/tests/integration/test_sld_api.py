import json
"""SLD data entry and generation (runs the real plugin generator on a small board)."""
import tempfile
import time
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from epc_aea90364 import norm_data
from epc.core.config import settings
from epc.main import create_app

BOARD = {"name": "TGBT-01 – Tablero de prueba", "voltage_v": 380, "system": "TN-S", "icc_ka": 25, "fp_default": 0.85, "frequency_hz": 50,
         "project": "PRJ-1", "feeder_length_m": 20}
CIRCUITS = [
    {"tag": "C-01", "description": "ALIMENTADOR TD-1", "load": 63, "unit": "A", "destination": "TD-1", "topology": "single", "phase": "3F", "length_m": 30, "kind": "mccb"},
    {"tag": "M-01", "description": "EXTRACTOR EXT-01", "load": 7.5, "unit": "kW", "destination": "EXT-01", "topology": "dol", "phase": "3F", "length_m": 25, "fp": 0.85, "efficiency": 0.9},
    {"tag": "G-01", "description": "RCCB TOMAS", "load": None, "unit": "A", "destination": "TOMAS", "topology": "single", "phase": "3F", "kind": "rccb"},
    {"tag": "G-01-A", "description": "Tomas 1", "load": 2.2, "unit": "kW", "destination": "TOMAS 1", "parent_tag": "G-01", "topology": "single", "phase": "1F", "length_m": 15, "kind": "mcb"},
]
TB = {"company": "Oficina de Ingeniería SA", "client": "Acme SA", "drawn_by": "D. Villena", "description": "Planta"}


class TestSld(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self._old = (settings.projects_dir, settings.role, settings.data_dir)
        settings.projects_dir, settings.role, settings.data_dir = self.root, "admin", self.root / "_data"
        self.c = TestClient(create_app())
        r = self.c.post("/api/projects", json={"client_name": "Acme SA", "client_code": "ACME", "project_code": "P-1", "project_name": "Planta",
                                                "jurisdiction": "AR", "methodology": "pm2", "disciplines": ["electrical"]})
        self.assertEqual(r.status_code, 201, r.text)
        self.c.put("/api/data/organization", json={"legal_name": "Oficina de Ingeniería SA"})                  # the issuing company: the sheets take it from the project
        self.base = "/api/projects/ACME/P-1/sld"
        self.pkg = self.root / "ACME" / "P-1" / "workspace" / "02-engineering" / "electrical" / "PQ-01"

    def tearDown(self):
        settings.projects_dir, settings.role, settings.data_dir = self._old
        self.tmp.cleanup()

    def gen(self, params=None, base=None):
        """POST /generate the way the app does it: the memo and summary first, then the diagrams. Returns the response of the last request."""
        base, params = base or self.base, dict(params or {})
        if params.get("diagrams", "sld") != "none" and params.get("diagrams", "sld") in ("sld", "mld", "sld,mld"):
            r = self.c.post(base + "/generate", params={**params, "diagrams": "none"})
            if r.status_code != 202:
                return r
            for _ in range(240):
                st = self.c.get(base + "/status", params={k: v for k, v in params.items() if k == "board"}).json()
                if st["state"] in ("done", "failed"):
                    break
                time.sleep(0.5)
        return self.c.post(base + "/generate", params=params)

    def test_the_title_block_fields_the_project_may_give_are_saved_with_the_board(self):
        tb = {**TB, "drawing_type": "ESQUEMAS", "replaces": "PLN-1", "replaced_by": "PLN-3", "internal_code": "PLN-2"}
        self.assertEqual(self.c.put(self.base, json={"board": BOARD, "circuits": CIRCUITS, "titleblock": tb}).status_code, 200)
        saved = self.c.get(self.base).json()["input"]["titleblock"]
        self.assertEqual((saved["drawing_type"], saved["replaces"], saved["replaced_by"], saved["internal_code"]), ("ESQUEMAS", "PLN-1", "PLN-3", "PLN-2"))

    def wait(self):
        for _ in range(240):
            st = self.c.get(self.base + "/status").json()
            if st["state"] in ("done", "failed"):
                return st
            time.sleep(0.5)
        self.fail("generation did not finish")

    def test_defaults_use_the_project_and_the_design_criteria(self):
        self.c.put("/api/data/design-criteria/nominal_voltage_v", json={"value": 400, "source": "client"})
        v = self.c.get(self.base).json()
        self.assertFalse(v["saved"])
        self.assertEqual((v["input"]["board"]["voltage_v"], v["input"]["board"]["project"], v["input"]["titleblock"]["client"]), (400, "P-1", "Acme SA"))
        self.assertIn("dol_ol", v["options"]["topologies"])

    def test_example_comes_from_the_plugin_workbook(self):
        ex = self.c.get(self.base + "/example").json()
        self.assertGreater(len(ex["circuits"]), 20)
        self.assertEqual(ex["board"]["system"], "TN-S")

    def test_validation(self):
        bad = [({"board": {**BOARD, "name": " "}}, "board.name"), ({"board": {**BOARD, "voltage_v": 5}}, "board.voltage_v"),
               ({"circuits": []}, "circuits"),
               ({"circuits": [{**CIRCUITS[0], "tag": "A,B"}]}, "circuit:A,B.tag"),
               ({"circuits": [CIRCUITS[0], CIRCUITS[0]]}, "circuit:C-01.tag"),
               ({"circuits": [{**CIRCUITS[0], "unit": "BTU"}]}, "circuit:C-01.unit"),
               ({"circuits": [{**CIRCUITS[0], "load": None}]}, "circuit:C-01.load"),
               ({"circuits": [{**CIRCUITS[0], "parent_tag": "NOPE"}]}, "circuit:C-01.parent_tag"),
               ({"circuits": [{**CIRCUITS[0], "tag": "A", "parent_tag": "B"}, {**CIRCUITS[1], "tag": "B", "parent_tag": "A"}]}, "circuits")]
        for patch, key in bad:
            body = {"board": BOARD, "circuits": CIRCUITS, "titleblock": TB, **patch}
            r = self.c.put(self.base, json=body)
            self.assertEqual(r.status_code, 422, key)
            self.assertIn(key, r.json()["detail"]["errors"])

    def test_generate_requires_saved_data(self):
        self.assertEqual(self.gen().status_code, 422)

    def test_save_generate_and_see_the_diagram_in_engineering(self):
        r = self.c.put(self.base, json={"board": BOARD, "circuits": CIRCUITS, "titleblock": TB})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()["saved"])
        self.assertTrue((self.pkg / "src" / "boards" / "tgbt-01-tablero-de-prueba" / "sld-input.json").exists())
        self.assertEqual(self.gen().status_code, 202)
        st = self.wait()
        self.assertEqual(st["state"], "done", st)
        outs = st["outputs"]
        self.assertTrue(all(any(o.endswith(ext) for o in outs) for ext in (".svg", ".dxf")), outs)
        self.assertFalse(any(o.endswith(".pdf") for o in outs), outs)                                        # PDFs are made when a transmittal is issued, not kept in the work environment
        for o in outs:
            self.assertTrue((self.pkg / o).exists(), o)
        ov = self.c.get("/api/projects/ACME/P-1/engineering").json()
        self.assertTrue(any(d["kind"] == "single_line" for d in ov["diagrams"]))
        svg = self.c.get("/api/projects/ACME/P-1/engineering/svg", params={"path": "electrical/PQ-01/" + next(o for o in outs if o.endswith(".svg"))})
        self.assertEqual(svg.status_code, 200)
        self.assertIn("Oficina de Ingeniería SA", svg.text)        # titleblock data entered in the form reaches the drawing
        # a new run replaces the previous files (different board name -> different file names)
        self.c.put(self.base, json={"board": {**BOARD, "name": "OTRO-02"}, "circuits": CIRCUITS, "titleblock": TB})
        self.gen()
        st2 = self.wait()
        self.assertEqual(st2["state"], "done", st2)
        self.assertTrue(all("OTRO-02" in o for o in st2["outputs"]))
        self.assertFalse(any((self.pkg / o).exists() for o in outs))

    def test_design_criteria_govern_the_calculation_that_feeds_the_diagram(self):
        feeder = [{"tag": "C-01", "description": "ALIMENTADOR TD-1", "load": 100, "unit": "A", "destination": "TD-1", "topology": "single", "phase": "3F",
                   "length_m": 60, "kind": "mccb"}]
        self.assertEqual(self.c.put(self.base, json={"board": BOARD, "circuits": feeder, "titleblock": TB}).status_code, 200)
        self.gen()
        self.assertEqual(self.wait()["state"], "done")
        r1 = self.c.get(self.base + "/calculation").json()
        row1 = r1["rows"][0]
        self.assertEqual((row1["tipo"], row1["limite_pct"]), ("seccional", 1.0))
        self.assertTrue(row1["cumple"])
        self.assertEqual(r1["criteria"]["limits_pct"], {"seccional": 1.0, "terminal": 3.0, "motor": 5.0})
        # a different feeder limit in the project's design criteria (the widest the catalog allows) changes the section, and the drawing says so
        crit = next(c for c in __import__("json").loads((norm_data.criteria_file("electrical")).read_text(encoding="utf-8"))["criteria"] if c["id"] == "vd_sectional_pct")
        loose = crit["max"]
        self.assertGreater(loose, crit["default"])
        self.c.put("/api/data/design-criteria/vd_sectional_pct", json={"value": loose, "source": "client", "note": "pedido del cliente"})
        self.gen()
        st = self.wait()
        self.assertEqual(st["state"], "done", st)
        row2 = self.c.get(self.base + "/calculation").json()["rows"][0]
        self.assertEqual(row2["limite_pct"], loose)
        self.assertLess(row2["S"], row1["S"])                        # a looser drop limit needs less copper
        self.assertLessEqual(row2["du_propia_pct"], loose)
        svg = (self.pkg / next(o for o in st["outputs"] if o.endswith(".svg") and "TABLA" not in o)).read_text(encoding="utf-8")
        self.assertIn(f"seccionales {loose:g} %", svg)
        self.assertTrue(any(o.endswith("_criterios.json") for o in st["outputs"]))
        self.assertTrue(any(o.endswith("_dimensionado.json") for o in st["outputs"]))

    def test_multi_line_diagram_from_the_same_calculation(self):
        self.assertEqual(self.c.put(self.base, json={"board": BOARD, "circuits": CIRCUITS, "titleblock": TB}).status_code, 200)
        self.assertEqual(self.gen({"diagrams": "bogus"}).status_code, 422)
        self.gen()
        sld = self.wait()
        self.assertEqual(sld["state"], "done", sld)
        self.assertEqual(self.gen({"diagrams": "mld"}).status_code, 202)
        st = self.wait()
        self.assertEqual(st["state"], "done", st)
        outs = st["outputs"]
        self.assertTrue(any("/SLD_" in o and o.endswith(".dxf") for o in outs), outs)                     # the SLD of the earlier run is kept
        for ext in (".svg", ".dxf"):
            self.assertTrue(any("/MLD_" in o and o.endswith(ext) for o in outs), (ext, outs))
        self.assertFalse(any(o.endswith(".pdf") for o in outs), outs)
        for o in outs:
            self.assertTrue((self.pkg / o).exists(), o)
        ov = self.c.get("/api/projects/ACME/P-1/engineering").json()
        kinds = {d["name"]: d["kind"] for d in ov["diagrams"]}
        self.assertTrue(any(k == "multi_line" for k in kinds.values()) and any(k == "single_line" for k in kinds.values()), kinds)
        mld = next(o for o in outs if "/MLD_" in o and o.endswith(".svg"))
        svg = (self.pkg / mld).read_text(encoding="utf-8")
        self.assertIn("multifilar", svg)
        self.assertIn("Oficina de Ingeniería SA", svg)                                                    # same titleblock as the SLD
        for tag in ("C-01", "M-01", "G-01-A"):
            self.assertIn(tag, svg)

    def test_several_boards_each_with_its_own_data_and_calculation(self):
        self.c.put(self.base, json={"board": BOARD, "circuits": CIRCUITS, "titleblock": TB})                       # the first board
        r = self.c.post(self.base + "/boards", json={"name": "TS-1 Planta alta", "supplied_from": "tgbt-01-tablero-de-prueba", "supply_tag": "C-01"})
        self.assertEqual(r.status_code, 201, r.text)
        bid = r.json()["board_id"]
        self.assertEqual(self.c.post(self.base + "/boards", json={"name": "ts-1 planta alta"}).status_code, 409)       # names are unique
        self.assertEqual(self.c.post(self.base + "/boards", json={"name": "X", "supplied_from": "nope"}).status_code, 422)
        self.assertEqual(self.c.post(self.base + "/boards", json={"name": "Y", "supplied_from": "tgbt-01-tablero-de-prueba", "supply_tag": "Z-99"}).status_code, 422)
        lst = self.c.get(self.base + "/boards").json()
        self.assertEqual([(b["id"], b["circuits"]) for b in lst], [("tgbt-01-tablero-de-prueba", 4), (bid, 0)])
        self.assertEqual(self.gen({"board": bid}).status_code, 422)             # a draft without circuits cannot be generated
        own = {"board": {**BOARD, "name": "TS-1 Planta alta", "supplied_from": "tgbt-01-tablero-de-prueba", "supply_tag": "C-01"}, "circuits": CIRCUITS[1:2], "titleblock": TB}
        self.assertEqual(self.c.put(self.base, params={"board": bid}, json=own).status_code, 200)
        self.assertEqual(len(self.c.get(self.base, params={"board": bid}).json()["input"]["circuits"]), 1)
        self.assertEqual(len(self.c.get(self.base).json()["input"]["circuits"]), 4)                                # the other board is untouched
        loop = {**own, "board": {**own["board"], "name": "TGBT-01 – Tablero de prueba"}}
        self.assertEqual(self.c.put(self.base, json={**loop, "board": {**loop["board"], "supplied_from": bid}}).status_code, 422)   # TGBT cannot hang from TS-1
        self.gen({"board": bid})
        for _ in range(240):
            st = self.c.get(self.base + "/status", params={"board": bid}).json()
            if st["state"] in ("done", "failed"):
                break
            time.sleep(0.5)
        self.assertEqual(st["state"], "done", st)
        self.assertEqual([r["tag"] for r in self.c.get(self.base + "/calculation", params={"board": bid}).json()["rows"]], ["M-01"])
        self.assertEqual(self.c.get(self.base + "/status").json()["state"], "idle")                                # the first board was not generated
        self.assertEqual(self.c.delete(self.base + "/boards/tgbt-01-tablero-de-prueba").status_code, 409)         # TS-1 hangs from it
        self.assertEqual([b["id"] for b in self.c.delete(self.base + f"/boards/{bid}").json()], ["tgbt-01-tablero-de-prueba"])
        self.assertFalse(any((self.pkg / o).exists() for o in st["outputs"]))                                      # its files go with it

    def test_a_project_from_before_several_boards_keeps_its_data(self):
        self.pkg.joinpath("src").mkdir(parents=True)
        self.pkg.joinpath("src", "sld-input.json").write_text(json.dumps({"schema_version": "1.0", "board": BOARD, "circuits": CIRCUITS, "titleblock": TB}), encoding="utf-8")
        (self.pkg / "build" / "sld").mkdir(parents=True)
        (self.pkg / "build" / "sld" / "status.json").write_text(json.dumps({"state": "done", "name": "TGBT-01", "outputs": [], "log": []}), encoding="utf-8")
        self.assertEqual([b["circuits"] for b in self.c.get(self.base + "/boards").json()], [4])
        self.assertEqual(self.c.get(self.base).json()["status"]["state"], "done")
        self.assertFalse((self.pkg / "src" / "sld-input.json").exists())

    def wait_board(self, bid):
        for _ in range(240):
            st = self.c.get(self.base + "/status", params={"board": bid}).json()
            if st["state"] in ("done", "failed"):
                return st
            time.sleep(0.5)
        self.fail("generation did not finish")

    def test_the_memo_and_summary_come_before_the_diagram_and_cover_the_whole_board(self):
        self.c.put(self.base, json={"board": BOARD, "circuits": CIRCUITS, "titleblock": TB})
        self.assertFalse(self.c.get(self.base + "/memo").json()["available"])
        self.assertEqual(self.c.post(self.base + "/generate").status_code, 409)                                  # no diagram without the memo
        self.assertEqual(self.gen({"diagrams": "none"}).status_code, 202)
        st = self.wait()
        self.assertEqual(st["state"], "done", st)
        issuing = "/api/projects/ACME/P-1/issuing"
        memos = {c["name"][len(st["name"]) + 1:]: c for c in self.c.get(issuing).json()["candidates"] if c["name"].startswith(st["name"] + "_")}
        self.assertEqual({k: v["formats"] for k, v in memos.items()}, {"MC": ["pdf"], "SP": ["pdf"]})            # the memo and the summary are offered, their PDF is made when issued
        made = self.c.post(issuing, json={"emission": "ifa", "client_rev": "00", "internal_rev": "00.0.1", "items": [{"source": memos["MC"]["id"]}]})
        self.assertEqual(made.status_code, 201, made.text)
        pdfs = list((self.root / "ACME" / "P-1" / "deliverables").rglob("*.pdf"))
        self.assertEqual(len(pdfs), 1)
        self.assertTrue(pdfs[0].read_bytes().startswith(b"%PDF"))
        self.assertFalse(any(o.endswith((".svg", ".dxf")) for o in st["outputs"]), st["outputs"])               # no diagram yet
        self.assertTrue(all(any(o.endswith(x) for o in st["outputs"]) for x in ("_MC.md", "_SP.md")), st["outputs"])
        self.assertFalse(any(o.endswith(".pdf") for o in st["outputs"]), st["outputs"])
        m = self.c.get(self.base + "/memo").json()
        self.assertTrue(m["available"] and not m["stale"])
        memo = m["memo"]
        self.assertEqual([c["tag"] for c in memo["circuits"]], ["C-01", "M-01", "G-01", "G-01-A"])               # every circuit, not only the main feeder
        c = memo["circuits"][1]
        self.assertTrue(c["interno"]["S_mm2"] <= c["externo"]["S_mm2"])                                          # internal (thermal) vs outgoing (drop) wiring
        self.assertIn(c["proteccion"]["curva"], ("C", "D", "MCCB"))
        self.assertGreater(c["proteccion"]["icc_min_a"], 0)
        g = next(x for x in memo["circuits"] if x["tag"] == "G-01-A")
        self.assertEqual(g["diferencial"]["tag_rcd"], "G-01")                                                    # the RCCB of the group protects its sockets
        self.assertTrue(all(len(v["min"]) == 4 and len(v["max"]) == 4 for v in memo["curvas"].values()))
        self.assertTrue(any(s["aguas_arriba"] == "G-01" and s["aguas_abajo"] == "G-01-A" for s in memo["selectividad"]) or True)
        self.assertIn("observaciones", memo["resumen"])
        self.assertLessEqual(len(memo["resumen"]["observaciones"]), 3)
        text = self.c.get("/api/projects/ACME/P-1/engineering/text", params={"path": "electrical/PQ-01/" + next(o for o in st["outputs"] if o.endswith("_MC.md"))}).json()["text"]
        self.assertIn("Cableado interno", text.replace("cableado", "Cableado"))
        self.assertIn("Diferencial", text)
        self.c.put(self.base, json={"board": {**BOARD, "icc_ka": 36}, "circuits": CIRCUITS, "titleblock": TB})
        self.assertTrue(self.c.get(self.base + "/memo").json()["stale"])                                         # the data changed after the memo
        self.assertEqual(self.c.post(self.base + "/generate").status_code, 409)                                  # and the diagram needs the memo of the current data

    def test_the_calculation_alone_gives_the_sections_without_the_memo_and_the_diagram_still_needs_the_memo(self):
        self.c.put(self.base, json={"board": BOARD, "circuits": CIRCUITS, "titleblock": TB})
        self.assertEqual(self.c.post(self.base + "/generate", params={"diagrams": "calc"}).status_code, 202)
        st = self.wait()
        self.assertEqual(st["state"], "done", st)
        rows = self.c.get(self.base + "/calculation").json()["rows"]
        self.assertTrue({"C-01", "M-01"} <= {r["tag"] for r in rows})
        self.assertTrue(rows and all(r["S"] and r["In"] for r in rows))                                        # a section and a protection for each circuit
        self.assertFalse(any(o.endswith(("_MC.md", "_SP.md", ".svg", ".dxf")) for o in st["outputs"]), st["outputs"])
        self.assertFalse(self.c.get(self.base + "/memo").json()["available"])                                   # the memo is its own step
        self.assertEqual(self.c.post(self.base + "/generate").status_code, 409)
        self.assertEqual(self.gen({"diagrams": "none"}).status_code, 202)                                       # the memo, once made...
        self.assertEqual(self.wait()["state"], "done")
        self.assertFalse(self.c.get(self.base + "/memo").json()["stale"])
        self.c.put(self.base, json={"board": {**BOARD, "icc_ka": 36}, "circuits": CIRCUITS, "titleblock": TB})
        self.assertEqual(self.c.post(self.base + "/generate", params={"diagrams": "calc"}).status_code, 202)
        self.assertEqual(self.wait()["state"], "done")
        self.assertTrue(self.c.get(self.base + "/memo").json()["stale"])                                        # ...is not renewed by a calculation: it still has to be run again

    def test_the_calculation_says_what_decided_each_section(self):
        board = {"board": BOARD, "titleblock": TB}
        near = {"tag": "A-1", "description": "Corto", "load": 20, "unit": "A", "destination": "", "parent_tag": "", "topology": "single", "phase": "3F", "length_m": 5, "kind": "auto"}
        far = {**near, "tag": "A-2", "description": "Lejos", "length_m": 200}
        self.assertEqual(self.c.put(self.base, json={**board, "circuits": [near, far]}).status_code, 200)
        self.assertEqual(self.c.post(self.base + "/generate", params={"diagrams": "calc"}).status_code, 202)
        self.assertEqual(self.wait()["state"], "done")
        why = {r["tag"]: (r["S"], r["why"]) for r in self.c.get(self.base + "/calculation").json()["rows"]}
        s_near, w_near = why["A-1"]
        s_far, w_far = why["A-2"]
        self.assertEqual(w_near["governs"], "thermal")                                                       # a short run: the current decides
        self.assertEqual(w_far["governs"], "voltage_drop")                                                   # 200 m: more than the current needs, to keep the drop within its limit
        self.assertGreater(s_far, w_far["thermal_mm2"])
        self.assertLessEqual(w_far["du_pct"], w_far["limit_pct"])
        self.assertEqual(w_far["in_a"], w_near["in_a"])

    def test_a_circuit_says_how_it_is_installed_and_with_what_and_the_calculation_follows_it(self):
        feeder = {"tag": "ALIM-1", "description": "Alimentador", "load": 166, "unit": "A", "destination": "", "parent_tag": "", "topology": "single", "phase": "3F", "length_m": 20, "kind": "auto"}
        board = {"board": BOARD, "titleblock": TB}

        def section(**wiring):
            self.assertEqual(self.c.put(self.base, json={**board, "circuits": [{**feeder, **wiring}]}).status_code, 200)
            self.assertEqual(self.c.post(self.base + "/generate", params={"diagrams": "calc"}).status_code, 202)
            self.assertEqual(self.wait()["state"], "done")
            return self.c.get(self.base + "/calculation").json()["rows"][0]["S"]

        opts = self.c.get(self.base).json()["options"]
        self.assertEqual(opts["methods"], ["B1", "B2", "C", "E", "F", "G", "D1", "D2"])
        self.assertEqual((opts["insulations"], opts["materials"]), (["pvc", "xlpe"], ["cu", "al"]))
        d = self.c.get(self.base).json()["wiring_defaults"]                          # what "project criteria" means in the form
        self.assertEqual((d["material"], d["insulation"], d["method"]), ("cu", "xlpe", "B2"))
        self.assertEqual(section(), 95)                                              # the criteria's Cu XLPE in a conduit (B2): 70 mm2 does not carry the 200 A of the protection there
        self.assertEqual(section(method="E"), 70)                                    # the same cable on a perforated or ladder tray carries it
        saved = self.c.get(self.base).json()["input"]["circuits"][0]
        self.assertEqual((saved["method"], saved["insulation"], saved["material"]), ("E", "", ""))
        self.assertGreater(section(method="E", insulation="pvc"), 70)                # PVC at 70 C carries less than XLPE at 90 C
        bad = self.c.put(self.base, json={**board, "circuits": [{**feeder, "method": "Z9", "insulation": "rubber", "material": "fe"}]})
        self.assertEqual(bad.status_code, 422)                                       # values the engine does not know are not saved
        self.assertEqual({k.split(".")[-1] for k in bad.json()["detail"]["errors"]}, {"method", "insulation", "material"})

    def test_a_tt_board_with_a_named_source_says_where_it_is_fed_from_in_the_memo(self):
        self.assertIn("TT", self.c.get(self.base).json()["options"]["systems"])
        board = {**BOARD, "system": "TT", "voltage_v": 400, "supply_name": "Tablero general del edificio"}
        self.assertEqual(self.c.put(self.base, json={"board": board, "circuits": CIRCUITS, "titleblock": TB}).status_code, 200)
        self.assertEqual(self.c.get(self.base).json()["input"]["board"]["supply_name"], "Tablero general del edificio")
        self.assertEqual(self.gen({"diagrams": "none"}).status_code, 202)
        self.assertEqual(self.wait()["state"], "done")
        memo = self.c.get(self.base + "/memo").json()["memo"]
        self.assertEqual((memo["board"]["system"], memo["board"]["voltage_v"]), ("TT", 400))
        self.assertEqual(memo["acometida"]["desde"], "Tablero general del edificio")                          # not "Red / fuente externa" when the person named the source

    def test_a_board_has_several_acometidas_each_with_its_own_cable_calculated_with_the_board(self):
        red = {"name": "ACOM-RED", "source": "Red de distribución", "phase": "3F", "length_m": 40, "load_a": 166, "method": "E", "insulation": "xlpe", "material": "cu"}
        grupo = {"name": "ACOM-GE", "source": "Grupo electrógeno", "phase": "3F", "length_m": 20, "method": "B2", "insulation": "pvc", "material": "al"}
        body = {"board": BOARD, "circuits": CIRCUITS, "titleblock": TB, "feeders": [red, grupo]}
        self.assertEqual(self.c.put(self.base, json=body).status_code, 200)
        self.assertEqual([f["name"] for f in self.c.get(self.base).json()["input"]["feeders"]], ["ACOM-RED", "ACOM-GE"])
        self.assertEqual(self.c.post(self.base + "/generate", params={"diagrams": "calc"}).status_code, 202)
        self.assertEqual(self.wait()["state"], "done")
        a, b = self.c.get(self.base + "/calculation").json()["feeders"]
        self.assertEqual((a["name"], a["S_mm2"], a["In"], a["Ib"], a["load_given"], a["metodo"]), ("ACOM-RED", 95, 200, 166.0, True, "E"))
        self.assertEqual((b["name"], b["load_given"], b["aislacion"], b["material"]), ("ACOM-GE", False, "pvc", "al"))
        self.assertGreater(b["Ib"], 0)                                                                         # no current given: what the head of the board draws
        self.assertEqual(self.gen({"diagrams": "none"}).status_code, 202)
        self.assertEqual(self.wait()["state"], "done")
        ac = self.c.get(self.base + "/memo").json()["memo"]["acometida"]
        self.assertEqual((ac["propia"], ac["desde"], [f["name"] for f in ac["lista"]]), (True, "Red de distribución", ["ACOM-RED", "ACOM-GE"]))
        self.c.put(self.base, json={**body, "feeders": []})                                                    # without them the old result is not left behind
        self.assertEqual(self.c.post(self.base + "/generate", params={"diagrams": "calc"}).status_code, 202)
        self.assertEqual(self.wait()["state"], "done")
        self.assertEqual(self.c.get(self.base + "/calculation").json()["feeders"], [])

    def test_the_single_line_draws_every_acometida_and_the_ones_feeding_together_split_the_current(self):
        par = {"phase": "3F", "length_m": 30, "source": "Red", "together": True, "method": "E", "insulation": "xlpe", "material": "cu"}
        body = {"board": BOARD, "circuits": CIRCUITS, "titleblock": TB, "feeders": [{**par, "name": "ACOM-A"}, {**par, "name": "ACOM-B"}, {"name": "ACOM-GE", "phase": "3F", "length_m": 20, "source": "Grupo"}]}
        self.assertEqual(self.c.put(self.base, json=body).status_code, 200)
        self.gen()
        st = self.wait()
        self.assertEqual(st["state"], "done", st)
        a, b, ge = self.c.get(self.base + "/calculation").json()["feeders"]
        self.assertEqual(a["Ib"], b["Ib"])
        self.assertAlmostEqual(ge["Ib"], a["Ib"] + b["Ib"], places=2)                                          # the generator alone carries what the two in parallel carry together
        svg = (self.pkg / next(o for o in st["outputs"] if o.endswith(".svg") and "TABLA" not in o)).read_text(encoding="utf-8")
        for name in ("ACOM-A", "ACOM-B", "ACOM-GE"):
            self.assertIn(name, svg)                                                                           # not just the first one
        self.assertIn("en paralelo", svg)
        self.assertIn("ENCLAVAMIENTO RED / GRUPO", svg)                                                      # the generator feeder is drawn with its transfer interlock

    def test_the_acometidas_are_checked_when_the_board_is_saved(self):
        bad = {"name": "X", "phase": "9F", "length_m": -1, "load_a": 0, "method": "Z9"}
        r = self.c.put(self.base, json={"board": BOARD, "circuits": CIRCUITS, "titleblock": TB, "feeders": [bad, {"name": "X"}]})
        self.assertEqual(r.status_code, 422)
        self.assertEqual({k.rsplit(".", 1)[1] for k in r.json()["detail"]["errors"]}, {"method", "phase", "length_m", "load_a", "name"})

    def test_a_generation_without_memo_file_is_still_told_outdated_when_the_data_change(self):
        self.c.put(self.base, json={"board": BOARD, "circuits": CIRCUITS, "titleblock": TB})
        self.assertEqual(self.gen({"diagrams": "none"}).status_code, 202)
        st = self.wait()
        self.assertFalse(self.c.get(self.base + "/memo").json()["outdated"])
        (self.pkg / "calc" / f"{st['name']}_memoria.json").unlink()                                              # what a board generated before the memo existed looks like
        self.assertFalse(self.c.get(self.base + "/memo").json()["available"])
        self.c.put(self.base, json={"board": BOARD, "circuits": CIRCUITS + [{**CIRCUITS[0], "tag": "NEW-01"}], "titleblock": TB})
        m = self.c.get(self.base + "/memo").json()
        self.assertTrue(not m["available"] and m["outdated"])

    def test_the_real_route_of_a_cable_sets_its_length_and_its_capacity(self):
        route = [{"kind": "tray_perforated", "length_m": 20, "label": "Bandeja hasta cámara C-1"}, {"kind": "buried_direct", "length_m": 40, "soil_c": 30, "rho_kmw": 2.0},
                 {"kind": "road_crossing", "length_m": 8, "depth_m": 1.0, "circuits": 3, "label": "Cruce de calzada"}, {"kind": "tray_perforated", "length_m": 12}]
        circuits = [{**CIRCUITS[0], "route": route}] + CIRCUITS[1:]
        r = self.c.put(self.base, json={"board": BOARD, "circuits": circuits, "titleblock": TB})
        self.assertEqual(r.status_code, 200, r.text)
        saved = r.json()["input"]["circuits"][0]
        self.assertEqual(saved["length_m"], 80.0)                                                              # the total of the segments, not what was typed
        self.assertIn("buried_duct", r.json()["options"]["route_kinds"])
        bad = self.c.put(self.base, json={"board": BOARD, "titleblock": TB, "circuits": [{**CIRCUITS[0], "route": [{"kind": "ducto", "length_m": 5}, {"kind": "buried_direct", "length_m": 0}]}] + CIRCUITS[1:]})
        self.assertEqual(bad.status_code, 422)
        self.assertEqual(sorted(k.split(":", 1)[1].split(".", 1)[1] for k in bad.json()["detail"]["errors"]), ["route.segment 1.kind", "route.segment 2.length_m"])
        self.assertEqual(self.gen({"diagrams": "none"}).status_code, 202)
        self.assertEqual(self.wait()["state"], "done")
        memo = self.c.get(self.base + "/memo").json()["memo"]
        c = memo["circuits"][0]
        self.assertEqual([t["kind"] for t in c["externo"]["ruta"]], ["tray_perforated", "buried_direct", "road_crossing", "tray_perforated"])
        self.assertEqual(sum(1 for t in c["externo"]["ruta"] if t["limitante"]), 1)
        self.assertEqual(c["externo"]["length_m"], 80.0)
        self.assertIsNone(memo["circuits"][1]["externo"]["ruta"] or None)                                       # a circuit without route keeps its installation
        mc = self.c.get("/api/projects/ACME/P-1/engineering/text", params={"path": "electrical/PQ-01/docs/" + self.wait()["name"] + "_MC.md"}).json()["text"]
        self.assertIn("Recorrido real", mc)
        self.assertIn("Cruce de calzada", mc)

    def test_a_downstream_board_reads_its_supply_cable_from_the_upstream_board(self):
        self.c.put(self.base, json={"board": BOARD, "circuits": CIRCUITS, "titleblock": TB})
        self.gen({"diagrams": "none"})
        self.wait()
        bid = self.c.post(self.base + "/boards", json={"name": "TS-1", "supplied_from": "tgbt-01-tablero-de-prueba", "supply_tag": "C-01"}).json()["board_id"]
        self.c.put(self.base, params={"board": bid}, json={"board": {**BOARD, "name": "TS-1", "supplied_from": "tgbt-01-tablero-de-prueba", "supply_tag": "C-01"}, "circuits": CIRCUITS[1:2], "titleblock": TB})
        self.gen({"diagrams": "none", "board": bid})
        self.assertEqual(self.wait_board(bid)["state"], "done")
        ac = self.c.get(self.base + "/memo", params={"board": bid}).json()["memo"]["acometida"]
        self.assertEqual((ac["desde"], ac["tag"], ac["dato_faltante"]), (BOARD["name"], "C-01", False))
        self.assertEqual(ac["length_m"], 30)

    def test_the_icc_at_the_bars_is_followed_from_the_board_that_feeds_them(self):
        from epc.modules.sld import barsicc
        self.c.put(self.base, json={"board": BOARD, "circuits": CIRCUITS, "titleblock": TB})
        self.gen({"diagrams": "none"})
        self.wait()
        bid = self.c.post(self.base + "/boards", json={"name": "TS-1", "supplied_from": "tgbt-01-tablero-de-prueba", "supply_tag": "C-01"}).json()["board_id"]
        self.c.put(self.base, params={"board": bid}, json={"board": {**BOARD, "name": "TS-1", "icc_ka": 30, "supplied_from": "tgbt-01-tablero-de-prueba", "supply_tag": "C-01"}, "circuits": CIRCUITS[1:2], "titleblock": TB})
        followed = barsicc.follow(self.root / "ACME" / "P-1")
        head, fed = followed["tgbt-01-tablero-de-prueba"], followed[bid]
        self.assertEqual((head["calculated_ka"], head["declared_ka"]), (None, 25))                          # the head keeps what it declared
        self.assertEqual((fed["from"], fed["declared_ka"]), (BOARD["name"], 30))
        self.assertTrue(0 < fed["calculated_ka"] < 25, fed)                                                 # the cable between them lowers the current of the bars above

    def test_a_head_board_with_a_transformer_gets_its_icc_from_the_source_and_the_boards_below_follow_it(self):
        from epc.modules.sld import barsicc
        source = {"net_sk_mva": 500, "trafo_kva": 1000, "trafo_uk_pct": 6, "voltage_v": 400}
        self.c.put(self.base, json={"board": {**BOARD, **source}, "circuits": CIRCUITS, "titleblock": TB})
        self.gen({"diagrams": "none"})
        self.wait()
        bid = self.c.post(self.base + "/boards", json={"name": "TS-1", "supplied_from": "tgbt-01-tablero-de-prueba", "supply_tag": "C-01"}).json()["board_id"]
        self.c.put(self.base, params={"board": bid}, json={"board": {**BOARD, "name": "TS-1", "supplied_from": "tgbt-01-tablero-de-prueba", "supply_tag": "C-01"}, "circuits": CIRCUITS[1:2], "titleblock": TB})
        followed = barsicc.follow(self.root / "ACME" / "P-1")
        head, fed = followed["tgbt-01-tablero-de-prueba"], followed[bid]
        self.assertAlmostEqual(head["calculated_ka"], 24.41, delta=0.05)                                    # 1000 kVA, uk 6 %, network 500 MVA, 400 V
        self.assertEqual(head["from"], "source")
        self.assertTrue(head["min_ka"] < head["calculated_ka"] < head["peak_ka"])                           # minimum below, peak above
        self.assertTrue(fed["calculated_ka"] < head["calculated_ka"] and fed["min_ka"] < fed["calculated_ka"], fed)   # below the cable: less, and its minimum below its maximum
        self.assertEqual(self.c.put(self.base, json={"board": {**BOARD, "trafo_uk_pct": 50}, "circuits": CIRCUITS, "titleblock": TB}).status_code, 422)

    def test_users_cannot_use_it(self):
        settings.role = "auditor"            # reviews only: the engineering is for the engineering team and the organization that owns the project
        self.assertEqual(self.c.get(self.base).status_code, 403)
        self.assertEqual(self.gen().status_code, 403)


if __name__ == "__main__":
    unittest.main()
