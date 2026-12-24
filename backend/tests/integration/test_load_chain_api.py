"""The load list is an input of the project (electrical); the analysis puts the loads in groups and gives their topology; the circuits come out numbered C01, C01-01...; from them the circuit list, the boards and
everything else are generated in chain."""
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from epc.core.config import settings
from epc.main import create_app
from epc.modules.sld import chain

LOADS = [{"description": "Extractor", "load": "11", "unit": "kW", "system": "power", "length": "30"}, {"description": "Iluminación pasillo", "load": "1.5", "unit": "kW", "system": "lighting", "length": "35"},
         {"description": "Sensor de nivel", "load": "0,1", "unit": "kW", "system": "instrumentation", "length": "12"}, {"description": "Tomas oficina 01", "load": "2,5", "unit": "kW", "system": "receptacles", "length": "15"},
         {"description": "Tomas oficina 02", "load": "2.2", "unit": "kW", "system": "receptacles", "length": "18"}]


class TestLoadChain(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self._old = (settings.projects_dir, settings.role, settings.data_dir)
        settings.projects_dir, settings.role, settings.data_dir = self.root, "admin", self.root / "_data"
        self.c = TestClient(create_app())
        self.c.post("/api/projects", json={"client_name": "Acme SA", "client_code": "ACME", "project_code": "P-1", "project_name": "Planta",
                                           "jurisdiction": "AR", "methodology": "pm2", "disciplines": ["electrical"]})
        self.base = "/api/app/projects/ACME/P-1"
        self.loads = self.base + "/inputs/loads"
        self.eng = "/api/projects/ACME/P-1/engineering"
        self.d = self.root / "ACME" / "P-1"
        self.c.post(self.base + "/requirements", json={"statement": "Unifilar", "type": "documental", "discipline": "electrical", "documents": ["sld", "selectivity_study", "cable_list", "lighting_cables", "load_schedule", "short_circuit_study", "earthing_study", "reactive_study", "backup_study", "electrical_report", "power_study", "hvac_power_study", "lightning_study"]})
        self.rows = {x["doc"]: x for x in self.c.get(self.base + "/deliverables").json()}

    def tearDown(self):
        from epc.modules.sld import auto
        self.assertTrue(self.wait_for(lambda: not auto.busy(self.d)))                 # what is made in the background ends before its folder is removed
        settings.projects_dir, settings.role, settings.data_dir = self._old
        self.tmp.cleanup()

    def put_loads(self, rows=LOADS):
        return self.c.put(self.loads, json={"rows": rows})

    def rows_of(self, **groups):
        """The analysis rows: every load with the group given by tag ({tag: group}) and its first topology."""
        return [{"tag": r["tag"], "group": groups.get(r["tag"], ""), "topology": r["topology"]} for r in self.c.get(self.eng + "/analysis").json()["rows"]]

    def test_the_load_list_is_not_a_deliverable_and_the_circuit_list_comes_after_the_analysis(self):
        self.assertNotIn("load_list", self.rows)
        self.assertEqual(self.rows["load_analysis"]["blocked_by"], [])
        self.assertEqual([x["name"] for x in self.rows["board_list"]["blocked_by"]], ["Análisis de cargas y demanda"])
        self.assertEqual([x["name"] for x in self.rows["circuit_list"]["blocked_by"]], ["Listado de tableros"])          # the boards first: each circuit names its board
        self.assertEqual([x["name"] for x in self.rows["calc_memo"]["blocked_by"]], ["Listado de circuitos"])

    def test_the_loads_have_a_unique_tag_that_is_never_given_again(self):
        r = self.put_loads()
        self.assertEqual(r.status_code, 200, r.text)
        rows = r.json()["rows"]
        self.assertEqual([x["tag"] for x in rows], ["M-01", "L-01", "S-01", "G-01", "G-02"])
        self.assertEqual(rows[0]["length"], "30")
        text = (self.d / "workspace" / "01-input" / "loads.csv").read_text(encoding="utf-8")
        self.assertEqual(text.splitlines()[:2], ["tag;description;load;unit;system;length;board", "M-01;Extractor;11;kW;power;30;TGBT"])
        self.put_loads([x for x in rows if x["tag"] != "G-02"])                                      # G-02 is given up...
        again = self.put_loads([*self.c.get(self.loads).json()["rows"], {"description": "Tomas 03", "load": "1", "unit": "kW", "system": "receptacles", "length": "5"}])
        self.assertEqual(again.json()["rows"][-1]["tag"], "G-02")                                    # ...the next one goes on from the highest left (G-01): G-02 is not new after a delete
        dup = self.put_loads([{**rows[0]}, {**rows[1], "tag": "m-01"}])
        self.assertEqual(dup.status_code, 422)                                                       # a tag is never repeated, whatever the case

    def test_what_is_wrong_in_the_loads_is_said(self):
        r = self.put_loads([{"description": "", "load": "x", "unit": "N", "system": "other", "length": "-3"}])
        self.assertEqual(r.status_code, 422)
        for key in ("row:1.description", "row:1.load", "row:1.unit", "row:1.system", "row:1.length"):
            self.assertIn(key, r.text)

    def test_the_topology_of_a_load_depends_on_its_kind(self):
        self.put_loads()
        by = {x["tag"]: x for x in self.c.get(self.eng + "/analysis").json()["rows"]}
        self.assertEqual((by["M-01"]["topology"], "STAR_DELTA" in by["M-01"]["options"]), ("DOL", True))
        self.assertEqual((by["S-01"]["topology"], by["S-01"]["options"]), ("NA", ["NA"]))                # a sensor has none
        self.assertEqual(by["L-01"]["options"], ["SINGLE", "DOL_RCD"])
        bad = self.c.put(self.eng + "/analysis", json={"rows": [{"tag": "S-01", "group": "", "topology": "VFD"}]})
        self.assertEqual(bad.status_code, 422)
        self.assertEqual(self.c.put(self.eng + "/analysis", json={"rows": [{"tag": "Z-9", "group": "", "topology": "DOL"}]}).status_code, 422)

    def test_the_circuits_are_numbered_c01_and_those_of_a_group_hang_from_its_feeder(self):
        self.put_loads()
        r = self.c.put(self.eng + "/analysis", json={"rows": self.rows_of(**{"G-01": "Oficinas", "G-02": "Oficinas"})})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual([x["circuit"] for x in r.json()["rows"]], ["C01", "C02", "C03", "C04-01", "C04-02"])
        self.assertEqual(r.json()["groups"], ["Oficinas"])
        made = chain.engineering.circuits(self.d)
        self.assertEqual([(c["circuit"], c["parent"], c["load"], c["description"]) for c in made][3:], [("C04", "", None, "Oficinas"), ("C04-01", "C04", "2.5", "Tomas oficina 01"), ("C04-02", "C04", "2.2", "Tomas oficina 02")])

    def test_the_chain_makes_the_circuit_list_the_board_and_generates_everything(self):
        self.put_loads()
        self.c.put(self.eng + "/analysis", json={"rows": self.rows_of(**{"G-01": "Oficinas", "G-02": "Oficinas"}), "ready": True})
        res = chain.run(self.d, wait=True)
        self.assertTrue(res["started"])
        board = self.c.get(f"/api/projects/ACME/P-1/sld?board={res['boards'][0]}").json()
        circuits = {c["tag"]: c for c in board["input"]["circuits"]}
        self.assertEqual(sorted(circuits), ["C01", "C02", "C03", "C04", "C04-01", "C04-02"])
        self.assertEqual((circuits["C01"]["topology"], circuits["C03"]["topology"], circuits["C01"]["length_m"], circuits["C04-01"]["parent_tag"], circuits["C04"]["load"]), ("dol", "single", 30, "C04", None))
        self.assertEqual(board["status"]["state"], "done", board["status"])
        self.assertTrue(self.c.get(f"/api/projects/ACME/P-1/sld/memo?board={res['boards'][0]}").json()["available"])
        listed = {x["doc"]: x for x in self.c.get(self.base + "/deliverables").json()}
        self.assertEqual(listed["circuit_list"]["status"], "in_review")                              # the circuit list is made and ready
        text = (self.d / "workspace" / "02-engineering" / "electrical" / "documents" / "docs" / (listed["circuit_list"]["code"] + ".csv")).read_text(encoding="utf-8")
        self.assertEqual(text.splitlines()[:2], ["circuit;board;parent;description;load;unit;group;topology;length_m", "C01;TGBT;;Extractor;11;kW;;DOL;30.0"])          # a circuit names its board...
        boards = (self.d / "workspace" / "02-engineering" / "electrical" / "documents" / "docs" / (listed["board_list"]["code"] + ".csv")).read_text(encoding="utf-8").splitlines()
        self.assertEqual(listed["board_list"]["status"], "in_review")
        self.assertEqual(boards[0], "board;status;voltage_v;system;icc_ka;supplied_from;circuits;circuit_tags")
        self.assertTrue(boards[1].startswith("TGBT;new;") and boards[1].endswith(";6;C01 C02 C03 C04 C04-01 C04-02"), boards[1])          # ...and the board names its circuits
        self.assertEqual(chain.run(self.d, wait=True)["boards"], res["boards"])                      # a second time keeps the same board

    def test_the_short_circuit_study_is_made_from_the_memos_of_the_boards(self):
        self.put_loads()
        self.c.put(self.eng + "/analysis", json={"rows": self.rows_of(), "ready": True})
        chain.run(self.d, wait=True)
        row = {x["doc"]: x for x in self.c.get(self.base + "/deliverables").json()}["short_circuit_study"]
        self.assertEqual(row["status"], "in_review")                                                  # made and ready to issue
        src = self.c.get(f"{self.eng}/documents/{row['id']}/source").json()
        self.assertTrue(src["generated"] and src["kind"] == "markdown")
        self.assertIn("# Estudio de cortocircuito", src["text"])
        self.assertIn("TGBT", src["text"])                                                            # the board is in the summary...
        self.assertIn("| C01 |", src["text"])                                                          # ...and each circuit in the detail of its board
        self.assertEqual(self.c.put(f"{self.eng}/documents/{row['id']}/source", json={"text": "x"}).status_code, 409)

    def test_the_selectivity_study_is_made_from_the_memos_of_the_boards(self):
        self.put_loads()
        self.c.put(self.eng + "/analysis", json={"rows": self.rows_of(**{"G-01": "Oficinas", "G-02": "Oficinas"}), "ready": True})
        chain.run(self.d, wait=True)
        row = {x["doc"]: x for x in self.c.get(self.base + "/deliverables").json()}["selectivity_study"]
        self.assertEqual(row["status"], "in_review")
        src = self.c.get(f"{self.eng}/documents/{row['id']}/source").json()
        self.assertTrue(src["generated"] and src["kind"] == "markdown")
        self.assertIn("# Estudio de selectividad de protecciones", src["text"])
        self.assertIn("| TGBT |", src["text"])                                                         # the board is in the summary

    def test_the_earthing_study_is_made_from_the_memos_of_the_boards(self):
        self.put_loads()
        self.c.put(self.eng + "/analysis", json={"rows": self.rows_of(**{"G-01": "Oficinas", "G-02": "Oficinas"}), "ready": True})
        chain.run(self.d, wait=True)
        row = {x["doc"]: x for x in self.c.get(self.base + "/deliverables").json()}["earthing_study"]
        self.assertEqual(row["status"], "in_review")
        src = self.c.get(f"{self.eng}/documents/{row['id']}/source").json()
        self.assertTrue(src["generated"] and src["kind"] == "markdown")
        self.assertIn("# Estudio de puesta a tierra", src["text"])
        self.assertIn("| TGBT |", src["text"])                                                         # the board and the PE of its circuits
        self.assertIn("| C01 |", src["text"])

    def test_the_reactive_compensation_study_is_made_from_the_loads_of_the_boards(self):
        self.put_loads()
        self.c.put(self.eng + "/analysis", json={"rows": self.rows_of(**{"G-01": "Oficinas", "G-02": "Oficinas"}), "ready": True})
        chain.run(self.d, wait=True)
        row = {x["doc"]: x for x in self.c.get(self.base + "/deliverables").json()}["reactive_study"]
        self.assertEqual(row["status"], "in_review")
        src = self.c.get(f"{self.eng}/documents/{row['id']}/source").json()
        self.assertTrue(src["generated"] and src["kind"] == "markdown")
        self.assertIn("# Estudio de compensación de energía reactiva", src["text"])
        self.assertIn("| TGBT |", src["text"])

    def test_the_generator_and_ups_study_is_made_from_the_essential_circuits(self):
        self.put_loads()
        self.c.put(self.eng + "/analysis", json={"rows": self.rows_of(**{"G-01": "Oficinas", "G-02": "Oficinas"}), "ready": True})
        chain.run(self.d, wait=True)
        row = {x["doc"]: x for x in self.c.get(self.base + "/deliverables").json()}["backup_study"]
        src = self.c.get(f"{self.eng}/documents/{row['id']}/source").json()
        self.assertEqual(row["status"], "in_review")
        self.assertIn("# Estudio de grupo electrógeno y UPS", src["text"])
        self.assertIn("Sin circuitos esenciales", src["text"])                                         # nothing is marked essential yet

    def test_the_technical_report_summarises_the_boards(self):
        self.put_loads()
        self.c.put(self.eng + "/analysis", json={"rows": self.rows_of(**{"G-01": "Oficinas", "G-02": "Oficinas"}), "ready": True})
        chain.run(self.d, wait=True)
        row = {x["doc"]: x for x in self.c.get(self.base + "/deliverables").json()}["electrical_report"]
        src = self.c.get(f"{self.eng}/documents/{row['id']}/source").json()
        self.assertEqual(row["status"], "in_review")
        self.assertIn("# Informe técnico eléctrico", src["text"])
        self.assertIn("| TGBT |", src["text"])

    def test_the_motor_and_hvac_studies_are_made_from_the_calculation(self):
        self.put_loads()
        self.c.put(self.eng + "/analysis", json={"rows": self.rows_of(**{"G-01": "Oficinas", "G-02": "Oficinas"}), "ready": True})
        chain.run(self.d, wait=True)
        rows = {x["doc"]: x for x in self.c.get(self.base + "/deliverables").json()}
        read = lambda doc: self.c.get(f"{self.eng}/documents/{rows[doc]['id']}/source").json()["text"]
        self.assertEqual(rows["power_study"]["status"], "in_review")
        self.assertIn("# Estudio de fuerza motriz", read("power_study"))
        self.assertIn("# Análisis de climatización", read("hvac_power_study"))

    def test_the_cable_lists_have_a_row_per_cable_and_each_system_its_own(self):
        self.put_loads()
        self.c.put(self.eng + "/analysis", json={"rows": self.rows_of(**{"G-01": "Oficinas", "G-02": "Oficinas"}), "ready": True})
        chain.run(self.d, wait=True)
        rows = {x["doc"]: x for x in self.c.get(self.base + "/deliverables").json()}
        read = lambda doc: self.c.get(f"{self.eng}/documents/{rows[doc]['id']}/source").json()
        self.assertEqual(rows["cable_list"]["status"], "in_review")
        lines = read("cable_list")["text"].splitlines()
        self.assertEqual(lines[0], "cable;board;from;to;system;cable_type;section_mm2;conductor;insulation;method;length_m;in_a;ib_a;du_pct;complies")
        by = {l.split(";")[0]: l.split(";") for l in lines[1:]}
        self.assertEqual(sorted(by), ["C01", "C02", "C03", "C04", "C04-01", "C04-02"])          # one row per circuit of the board
        self.assertEqual((by["C01"][1], by["C01"][4], by["C01"][10]), ("TGBT", "power", "30"))          # its board, the kind of load and the length it uses
        self.assertEqual((by["C04-01"][2], by["C04-01"][4]), ("C04", "receptacles"))                     # a circuit of a group hangs from its feeder
        self.assertTrue(by["C01"][5].startswith("3x"), by["C01"])                                        # the cable the way the diagram writes it
        light = read("lighting_cables")["text"].splitlines()
        self.assertEqual([l.split(";")[0] for l in light[1:]], ["C02"])                                   # the list of a system has only its loads
        self.assertTrue(read("cable_list")["generated"])

    def test_the_load_schedule_has_a_row_per_circuit_and_a_total_per_board(self):
        self.put_loads()
        self.c.put(self.eng + "/analysis", json={"rows": self.rows_of(**{"G-01": "Oficinas", "G-02": "Oficinas"}), "ready": True})
        chain.run(self.d, wait=True)
        row = {x["doc"]: x for x in self.c.get(self.base + "/deliverables").json()}["load_schedule"]
        self.assertEqual(row["status"], "in_review")
        lines = self.c.get(f"{self.eng}/documents/{row['id']}/source").json()["text"].splitlines()
        self.assertEqual(lines[0], "board;circuit;parent;description;load;unit;phases;voltage_v;ib_a;in_a;kva;r_kva;s_kva;t_kva")
        by = {l.split(";")[1]: l.split(";") for l in lines[1:]}
        self.assertEqual((by["C01"][3], by["C01"][4], by["C01"][5], by["C01"][6]), ("Extractor", "11", "kW", "3F"))
        self.assertGreater(float(by["C01"][10]), 10)                                                    # 11 kW is more than 10 kVA of design current at 400 V... never less
        leaves = sum(float(v[10]) for k, v in by.items() if k not in ("TOTAL", "DEMAND", "C04"))                  # C04 is the feeder of a group: its loads are added, not it
        self.assertAlmostEqual(float(by["TOTAL"][10]), leaves, delta=0.05 * len(by))
        self.assertAlmostEqual(float(by["DEMAND"][10]), float(by["TOTAL"][10]), delta=0.01)                 # simultaneity 1 unless the board says otherwise
        self.assertAlmostEqual(sum(float(by["TOTAL"][k]) for k in (11, 12, 13)), float(by["TOTAL"][10]), delta=0.05)          # the phases add up to the total

    def test_issuing_offers_to_make_what_is_missing_before_a_transmittal(self):
        self.put_loads()
        self.c.put(self.eng + "/analysis", json={"rows": self.rows_of(), "ready": True})
        chain.prepare(self.d)                                                                            # the boards and their circuits exist, nothing is calculated yet
        issuing = "/api/projects/ACME/P-1/issuing"
        doc = lambda key: {x["doc"]: x for x in self.c.get(self.base + "/deliverables").json()}[key]
        self.assertEqual(doc("selectivity_study")["status"], "planned")
        waiting = {x["id"] for x in self.c.get(issuing).json()["to_generate"]}
        self.assertTrue({doc("selectivity_study")["id"], doc("cable_list")["id"], doc("load_schedule")["id"]} <= waiting)
        made = self.c.post(issuing + "/generate")
        self.assertEqual(made.status_code, 200, made.text)
        self.assertTrue({"selectivity_study", "short_circuit_study", "cable_list", "load_schedule"} <= set(made.json()["documents"]), made.json())
        self.assertEqual(made.json()["to_generate"], [])                                                 # nothing is left to make
        self.assertEqual(doc("selectivity_study")["status"], "in_review")

    def test_the_circuit_list_is_made_by_the_platform(self):
        self.put_loads()
        url = f"{self.eng}/documents/{self.rows['circuit_list']['id']}/source"
        self.assertTrue(self.c.get(url).json()["generated"])
        self.assertEqual(self.c.put(url, json={"text": "x"}).status_code, 409)

    def wait_for(self, condition, seconds=90):
        import time
        end = time.time() + seconds
        while time.time() < end:
            if condition():
                return True
            time.sleep(0.5)
        return False

    def test_the_memos_make_themselves_when_the_conditions_are_met_and_again_when_something_changes(self):
        from epc.modules.sld import auto
        url = "/api/projects/ACME/P-1/sld"
        self.assertFalse(auto.conditions(self.d))                                                       # nothing is ready yet: nothing is made
        self.assertEqual(self.c.post(url + "/auto").json(), {"conditions": False, "pending": [], "started": False})
        self.put_loads()
        self.c.put(self.eng + "/analysis", json={"rows": self.rows_of(), "ready": True})
        res = chain.run(self.d, wait=True)
        bid = res["boards"][0]
        memo = lambda: self.c.get(f"{url}/memo?board={bid}").json()
        self.assertTrue(auto.conditions(self.d))
        self.assertEqual(auto.pending(self.d), [])                                                      # the chain left everything made
        board = self.c.get(f"{url}?board={bid}").json()["input"]
        board["circuits"][0]["length_m"] = 55                                                           # something changes: the memo falls behind...
        self.assertEqual(self.c.put(f"{url}?board={bid}", json=board).status_code, 200)
        self.assertTrue(self.wait_for(lambda: memo()["available"] and not memo()["stale"]), memo())      # ...and it is made again with nobody asking
        self.assertEqual(auto.pending(self.d), [])

    def test_the_boards_are_declared_with_the_loads_new_or_existing_and_each_one_numbers_its_circuits(self):
        rows = [{**LOADS[0], "board": "TGBT"}, {**LOADS[1], "board": "TDS-01"}, {**LOADS[3], "board": "TDS-01"}]
        r = self.c.put(self.loads, json={"rows": rows, "boards": [{"name": "TGBT", "status": "new"}, {"name": "TDS-01", "status": "existing"}]})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["boards"], [{"name": "TGBT", "status": "new"}, {"name": "TDS-01", "status": "existing"}])
        self.assertEqual([x["board"] for x in r.json()["rows"]], ["TGBT", "TDS-01", "TDS-01"])
        self.c.put(self.eng + "/analysis", json={"rows": self.rows_of(), "ready": True})
        self.assertEqual([(c["board"], c["circuit"]) for c in __import__("epc.modules.engineering.public", fromlist=["circuits"]).circuits(self.d)], [("TGBT", "C01"), ("TDS-01", "C01"), ("TDS-01", "C02")])
        res = chain.run(self.d, wait=True)
        self.assertEqual(len(res["boards"]), 2)
        docs = self.d / "workspace" / "02-engineering" / "electrical" / "documents" / "docs"
        listed = {x["doc"]: x for x in self.c.get(self.base + "/deliverables").json()}
        boards = (docs / (listed["board_list"]["code"] + ".csv")).read_text(encoding="utf-8").splitlines()
        self.assertEqual(sorted(x.split(";")[:2] for x in boards[1:]), [["TDS-01", "existing"], ["TGBT", "new"]])
        circuits = (docs / (listed["circuit_list"]["code"] + ".csv")).read_text(encoding="utf-8").splitlines()
        self.assertEqual([x.split(";")[:2] for x in circuits[1:]], [["C01", "TGBT"], ["C01", "TDS-01"], ["C02", "TDS-01"]])

    def test_a_declared_board_with_no_loads_yet_is_made_and_listed(self):
        self.c.put(self.loads, json={"rows": [{**LOADS[0], "board": "TGBT"}], "boards": [{"name": "TGBT", "status": "new"}, {"name": "TG-NUEVO", "status": "new"}]})
        self.assertEqual(self.c.post("/api/projects/ACME/P-1/sld/boards/sync").status_code, 200)
        self.assertEqual(sorted(b["name"] for b in self.c.get("/api/projects/ACME/P-1/sld/boards").json()), ["TG-NUEVO", "TGBT"])

    def test_the_boards_of_the_list_are_checked(self):
        bad = self.c.put(self.loads, json={"rows": [{**LOADS[0], "board": "Otro"}], "boards": [{"name": "TGBT", "status": "new"}, {"name": "tgbt", "status": "old"}]})
        self.assertEqual(bad.status_code, 422)
        self.assertEqual(self.c.put(self.loads, json={"rows": [{**LOADS[0], "board": "Otro"}], "boards": [{"name": "TGBT", "status": "new"}]}).status_code, 422)          # a load on a board nobody declared

    def test_the_diagram_can_be_moved_by_hand_and_it_is_drawn_where_it_was_left(self):
        from epc.modules.sld import jobs
        self.put_loads()
        self.c.put(self.eng + "/analysis", json={"rows": self.rows_of(), "ready": True})
        bid = chain.run(self.d, wait=True)["boards"][0]
        url = f"/api/projects/ACME/P-1/sld/layout?board={bid}"
        first = self.c.get(url).json()
        self.assertEqual((first["all"], first["circuits"]), ([0, 0], {}))
        self.assertIn("C01", first["movable"])
        self.assertNotIn("C04-01", first["movable"])                                                  # only what hangs from the bar moves sideways
        bad = self.c.put(url, json={"all": [0, 0], "circuits": {"C04-01": [10, 0]}})
        self.assertEqual(bad.status_code, 422)
        self.assertEqual(self.c.put(url, json={"all": [0, 0], "circuits": {"C01": [9999, 0]}}).status_code, 422)
        saved = self.c.put(url, json={"all": [0, 12], "circuits": {"C01": [40, 0], "C02": [0, 0]}}).json()
        self.assertEqual((saved["all"], saved["circuits"]), ([0.0, 12.0], {"C01": [40.0, 0]}))          # what is zero is not kept
        self.assertEqual(self.c.get(f"/api/projects/ACME/P-1/sld/memo?board={bid}").json()["stale"], False)    # moving the drawing does not change what is calculated
        board = self.c.get(f"/api/projects/ACME/P-1/sld?board={bid}").json()["input"]
        self.assertEqual(self.c.put(f"/api/projects/ACME/P-1/sld?board={bid}", json=board).status_code, 200)   # saving the data keeps the positions
        self.assertEqual(self.c.get(url).json()["circuits"], {"C01": [40.0, 0]})
        self.assertEqual(jobs.generate(self.d, wait=True, diagrams="sld", bid=bid)["state"], "done")
        svgs = list((self.d / "workspace" / "02-engineering" / "electrical").rglob("SLD_*.svg"))
        text = " ".join(p.read_text(encoding="utf-8") for p in svgs if "_TABLA" not in p.name)
        self.assertIn('data-circuit="C01" transform="translate(40.00,0)"', text)
        self.assertIn('data-block="all" transform="translate(0.00,12.00)"', text)

    def drawn(self):
        """The text of the single-line SVG of the board (not the table sheet), as it was last published."""
        svgs = list((self.d / "workspace" / "02-engineering" / "electrical").rglob("SLD_*.svg"))
        return " ".join(p.read_text(encoding="utf-8") for p in svgs if "_TABLA" not in p.name)

    def test_a_standardized_circuit_is_added_from_the_drawing_and_everything_is_calculated_again(self):
        import re
        from epc.modules.sld import jobs
        self.put_loads()
        self.c.put(self.eng + "/analysis", json={"rows": self.rows_of(), "ready": True})
        bid = chain.run(self.d, wait=True)["boards"][0]
        sld = "/api/projects/ACME/P-1/sld"
        typicals = {t["id"]: t for t in self.c.get(sld + "/typicals").json()}
        self.assertEqual((typicals["group-differential"]["count"], typicals["group-differential"]["group"]), (10, True))
        bad = self.c.post(f"{sld}/typicals?board={bid}", json={"id": "group-differential", "count": 99})
        self.assertEqual(bad.status_code, 422)
        added = self.c.post(f"{sld}/typicals?board={bid}", json={"id": "group-differential", "count": 3, "load": 1.5, "length_m": 20}).json()["added"]
        self.assertEqual(added, ["C06", "C06-01", "C06-02", "C06-03"])                              # on from the highest number the board has
        board = {c["tag"]: c for c in self.c.get(f"{sld}?board={bid}").json()["input"]["circuits"]}
        self.assertEqual((board["C06-02"]["parent_tag"], board["C06-02"]["kind"], board["C06-02"]["load"], board["C06-02"]["length_m"], board["C06"]["load"]), ("C06", "auto", 1.5, 20, None))
        rows = {x["tag"]: x for x in self.c.get(self.eng + "/analysis").json()["rows"]}
        self.assertEqual((rows["E-01"]["origin"], rows["E-01"]["group"], rows["E-01"]["circuit"], rows["M-01"]["origin"]), ("engineering", "Grupo con diferencial 1", "C06-01", "list"))          # it is in the analysis, marked as the engineering's
        self.assertEqual(len(self.c.get(self.loads).json()["rows"]), 5)                                    # and the client's load list was not touched
        listed = {x["doc"]: x for x in self.c.get(self.base + "/deliverables").json()}
        csv = (self.d / "workspace" / "02-engineering" / "electrical" / "documents" / "docs" / (listed["circuit_list"]["code"] + ".csv")).read_text(encoding="utf-8")
        self.assertIn("C06-03;TGBT;C06;", csv)                                                                # the circuit list has them
        self.assertEqual(jobs.generate(self.d, wait=True, diagrams="sld", bid=bid, refresh=True)["state"], "done")          # the calculation, the memo and the diagram, from what is there now
        text = self.drawn()
        for tag in added:
            self.assertIn(f'data-tag="{tag}"', text)
        self.assertEqual(self.c.get(f"{sld}/memo?board={bid}").json()["stale"], False)
        calc = self.c.get(f"{sld}/calculation?board={bid}").json()["rows"]
        self.assertTrue({"C06", "C06-01", "C06-03"} <= {r["tag"] for r in calc})
        self.assertTrue(next(r for r in calc if r["tag"] == "C06")["disp"].startswith("RCCB"))      # the group is behind a differential

    def test_a_symbol_of_a_chain_is_changed_by_clicking_it_and_the_calculation_is_made_again(self):
        import re
        from epc.modules.sld import jobs
        self.put_loads()
        self.c.put(self.eng + "/analysis", json={"rows": self.rows_of(), "ready": True})
        bid = chain.run(self.d, wait=True)["boards"][0]
        sld = "/api/projects/ACME/P-1/sld"
        self.assertIn("lv_mccb_lsig_drawout", {s["id"] for s in self.c.get(sld + "/symbols").json()})
        self.assertNotIn("lv_busbar_node", {s["id"] for s in self.c.get(sld + "/symbols").json()})          # what the diagram draws by itself is not a device to choose
        first = re.search(r'data-sid="([a-z0-9_]+)" data-tag="C01" data-idx="0"', self.drawn())
        self.assertIsNotNone(first)
        had = first.group(1)
        self.assertEqual(self.c.put(f"{sld}/symbol?board={bid}", json={"circuit": "C01", "index": 0, "had": had, "symbol": "lv_nope"}).status_code, 422)
        self.assertEqual(self.c.put(f"{sld}/symbol?board={bid}", json={"circuit": "C99", "index": 0, "had": had, "symbol": "lv_mccb_lsig_drawout"}).status_code, 422)
        done = self.c.put(f"{sld}/symbol?board={bid}", json={"circuit": "C01", "index": 0, "had": had, "symbol": "lv_mccb_lsig_drawout"}).json()
        self.assertEqual(done["symbols"], {f"0:{had}": "lv_mccb_lsig_drawout"})
        self.assertEqual(jobs.generate(self.d, wait=True, diagrams="sld", bid=bid, refresh=True)["state"], "done")
        self.assertIn('data-sid="lv_mccb_lsig_drawout" data-tag="C01" data-idx="0"', self.drawn())
        disp = next(r for r in self.c.get(f"{sld}/calculation?board={bid}").json()["rows"] if r["tag"] == "C01")["disp"]
        self.assertIn("MCCB LSIG DRAWOUT", disp)                                                    # the designation follows the symbol
        again = self.c.put(f"{sld}/symbol?board={bid}", json={"circuit": "C01", "index": 0, "had": "lv_mccb_lsig_drawout", "symbol": "lv_mccb_lsig_motorized"}).json()          # a second change, from the one the drawing shows now
        self.assertEqual(again["symbols"], {f"0:{had}": "lv_mccb_lsig_motorized"})                      # it is still kept against the standard symbol
        self.c.put(f"{sld}/symbol?board={bid}", json={"circuit": "C01", "index": 0, "had": "lv_mccb_lsig_motorized", "symbol": ""})        # the standard one back
        self.assertEqual(jobs.generate(self.d, wait=True, diagrams="sld", bid=bid, refresh=True)["state"], "done")
        self.assertIn(f'data-sid="{had}" data-tag="C01" data-idx="0"', self.drawn())

    def test_every_change_from_the_drawing_can_be_undone_and_is_confirmed_with_a_message_like_a_commit(self):
        import re
        import subprocess
        self.put_loads()
        self.c.put(self.eng + "/analysis", json={"rows": self.rows_of(), "ready": True})
        bid = chain.run(self.d, wait=True)["boards"][0]
        sld = "/api/projects/ACME/P-1/sld"
        self.assertEqual(self.c.get(f"{sld}/history?board={bid}").json(), {"pending": [], "done": [], "git": False})
        self.assertEqual(self.c.post(f"{sld}/history/undo?board={bid}").status_code, 404)              # nothing to undo yet
        self.c.post(f"{sld}/typicals?board={bid}", json={"id": "single-mcb"})
        self.c.put(f"{sld}/layout?board={bid}", json={"all": [0, 5], "circuits": {"C01": [20, 0]}})
        self.c.put(f"{sld}/symbol?board={bid}", json={"circuit": "C01", "index": 0, "had": "lv_mccb_basic", "symbol": "lv_mccb_lsig_drawout"})
        pending = self.c.get(f"{sld}/history?board={bid}").json()["pending"]
        self.assertEqual([e["kind"] for e in pending], ["typical", "layout", "symbol"])
        board = lambda: self.c.get(f"{sld}?board={bid}").json()["input"]
        self.assertEqual(next(c for c in board()["circuits"] if c["tag"] == "C01")["symbols"], {"0:lv_mccb_basic": "lv_mccb_lsig_drawout"})
        done = self.c.post(f"{sld}/history/undo?board={bid}").json()                                  # the last one: the symbol
        self.assertEqual((done["undone"]["kind"], done["left"]), ("symbol", 2))
        self.assertEqual(next(c for c in board()["circuits"] if c["tag"] == "C01")["symbols"], {})
        self.assertEqual(self.c.get(f"{sld}/layout?board={bid}").json()["circuits"], {"C01": [20.0, 0]})   # what came before is still there
        self.assertEqual(self.c.post(f"{sld}/history/undo?board={bid}").json()["undone"]["kind"], "layout")
        self.assertEqual(self.c.get(f"{sld}/layout?board={bid}").json()["circuits"], {})
        self.assertEqual(self.c.post(f"{sld}/history/confirm?board={bid}", json={"message": "x"}).status_code, 422)          # a message is needed
        ok = self.c.post(f"{sld}/history/confirm?board={bid}", json={"message": "Circuito de reserva pedido por el cliente"}).json()
        self.assertEqual((ok["confirmed"], ok["commit"]), (1, ""))                                    # no git in the project: no commit
        state = self.c.get(f"{sld}/history?board={bid}").json()
        self.assertEqual((state["pending"], [e["message"] for e in state["done"]]), ([], ["Circuito de reserva pedido por el cliente"]))
        self.assertEqual(self.c.post(f"{sld}/history/undo?board={bid}").status_code, 404)              # what was confirmed is not undone from here

        def git(*a):
            return subprocess.run(["git", "-C", str(self.d), *a], capture_output=True, text=True)
        git("init", "-q"); git("config", "user.email", "t@t.t"); git("config", "user.name", "T")
        self.assertTrue(self.c.get(f"{sld}/history?board={bid}").json()["git"])
        self.c.put(f"{sld}/layout?board={bid}", json={"all": [0, 8], "circuits": {}})
        made = self.c.post(f"{sld}/history/confirm?board={bid}", json={"message": "Subo el conjunto para dejar lugar al rotulo"}).json()
        self.assertTrue(re.fullmatch(r"[0-9a-f]{4,}", made["commit"]), made)
        self.assertIn("Subo el conjunto para dejar lugar al rotulo", git("log", "-1", "--format=%B").stdout)

    def test_the_cable_of_a_circuit_is_changed_from_the_drawing_and_everything_is_calculated_again(self):
        from epc.modules.sld import jobs
        self.put_loads()
        self.c.put(self.eng + "/analysis", json={"rows": self.rows_of(), "ready": True})
        bid = chain.run(self.d, wait=True)["boards"][0]
        sld = "/api/projects/ACME/P-1/sld"
        self.assertEqual(self.c.put(f"{sld}/circuit?board={bid}", json={"circuit": "C01"}).status_code, 422)                     # nothing to change
        self.assertEqual(self.c.put(f"{sld}/circuit?board={bid}", json={"circuit": "C99", "method": "B2"}).status_code, 422)
        self.assertEqual(self.c.put(f"{sld}/circuit?board={bid}", json={"circuit": "C01", "method": "ZZ"}).status_code, 422)     # a method the tables do not have
        done = self.c.put(f"{sld}/circuit?board={bid}", json={"circuit": "C01", "method": "B2", "insulation": "pvc", "material": "cu", "length_m": 45}).json()
        self.assertEqual(done["changed"], {"method": "B2", "insulation": "pvc", "material": "cu", "length_m": 45.0})
        c01 = next(c for c in self.c.get(f"{sld}?board={bid}").json()["input"]["circuits"] if c["tag"] == "C01")
        self.assertEqual((c01["method"], c01["length_m"], c01["length_source"]), ("B2", 45, "data"))
        self.assertEqual(jobs.generate(self.d, wait=True, diagrams="sld", bid=bid, refresh=True)["state"], "done")
        row = next(r for r in self.c.get(f"{sld}/calculation?board={bid}").json()["rows"] if r["tag"] == "C01")
        self.assertEqual((row["metodo"], row["aislacion"], row["material"]), ("B2", "pvc", "cu"))                                # the calculation used them
        self.assertTrue(row["cable"].startswith("3x"))
        self.assertEqual(self.c.get(f"{sld}/history?board={bid}").json()["pending"][-1]["kind"], "circuit")                     # and it can be undone

    def test_a_typical_circuit_added_from_the_drawing_can_be_undone_with_its_loads_and_lists(self):
        self.put_loads()
        self.c.put(self.eng + "/analysis", json={"rows": self.rows_of(), "ready": True})
        bid = chain.run(self.d, wait=True)["boards"][0]
        sld = "/api/projects/ACME/P-1/sld"
        listed = {x["doc"]: x for x in self.c.get(self.base + "/deliverables").json()}
        circuit_csv = self.d / "workspace" / "02-engineering" / "electrical" / "documents" / "docs" / (listed["circuit_list"]["code"] + ".csv")
        self.c.post(f"{sld}/typicals?board={bid}", json={"id": "group-differential", "count": 2})
        self.assertIn("C06-02", circuit_csv.read_text(encoding="utf-8"))
        self.assertEqual(len(self.c.get(self.eng + "/analysis").json()["rows"]), 7)
        self.c.post(f"{sld}/history/undo?board={bid}")
        self.assertEqual(len(self.c.get(self.eng + "/analysis").json()["rows"]), 5)                      # the loads of the engineering are given back...
        self.assertNotIn("C06", circuit_csv.read_text(encoding="utf-8"))                                  # ...and so are the lists
        self.assertNotIn("C06", {c["tag"] for c in self.c.get(f"{sld}?board={bid}").json()["input"]["circuits"]})

    def test_the_chain_stops_without_loads(self):
        self.assertEqual(self.c.post("/api/projects/ACME/P-1/sld/chain").status_code, 422)
