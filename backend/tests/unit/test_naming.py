"""The naming of documents of a client: a template of fields, the codes of its disciplines and kinds of document, the number in the sequence."""
import unittest

from epc.modules.masterdata import naming

PROJECT = {"task": "2015", "area": "111", "so": "SO657523"}


class TestRender(unittest.TestCase):
    def test_the_example_of_the_client_comes_out_as_asked(self):
        name = naming.render(None, PROJECT, "electrical", "sld", "Conexiones de luminarias", 1)
        self.assertEqual(name, "2015-111-SO657523-E-SLD-001_CONEXIONES_DE_LUMINARIAS")

    def test_the_description_loses_accents_and_symbols(self):
        self.assertEqual(naming.clean("Planta baja: tomacorrientes (segundo nivel)"), "PLANTA_BAJA_TOMACORRIENTES_SEGUNDO_NIVEL")
        self.assertEqual(naming.clean("Ñandú / Cañería"), "NANDU_CANERIA")

    def test_each_client_has_its_own_template_and_codes(self):
        cfg = {"template": "{client}_{project}-{disc}{number}", "disciplines": {"electrical": "EL"}, "number_digits": 2}
        self.assertEqual(naming.render(cfg, {}, "electrical", "memo", "x", 7, "FORD", "P-1"), "FORD_P_1-EL07")

    def test_a_field_left_empty_does_not_leave_separators_behind(self):
        self.assertEqual(naming.render(None, {"task": "2015", "area": "", "so": ""}, "civil", "memo", "", 3), "2015-C-MC-003")

    def test_codes_of_disciplines_and_kinds_can_be_changed_and_the_rest_stay(self):
        cfg = naming.settings({"disciplines": {"electrical": "ELE"}, "types": {"sld": "UNI"}})
        self.assertEqual((cfg["disciplines"]["electrical"], cfg["disciplines"]["civil"], cfg["types"]["sld"], cfg["types"]["memo"]), ("ELE", "C", "UNI", "MC"))


class TestNumbers(unittest.TestCase):
    def test_the_number_follows_the_highest_of_the_same_kind_and_discipline(self):
        codes = ["2015-111-SO657523-E-SLD-001_A", "2015-111-SO657523-E-SLD-002_B", "2015-111-SO657523-E-MC-007_C", "2015-111-SO657523-C-SLD-009_D", "otra-cosa"]
        self.assertEqual(naming.next_number(codes, None, PROJECT, "electrical", "sld"), 3)
        self.assertEqual(naming.next_number(codes, None, PROJECT, "electrical", "memo"), 8)
        self.assertEqual(naming.next_number(codes, None, PROJECT, "civil", "sld"), 10)
        self.assertEqual(naming.next_number(codes, None, PROJECT, "hvac", "sld"), 1)

    def test_a_task_that_is_another_one_does_not_share_the_sequence(self):
        codes = ["2015-111-SO657523-E-SLD-004_A"]
        self.assertEqual(naming.next_number(codes, None, {**PROJECT, "task": "2016"}, "electrical", "sld"), 1)


class TestValidate(unittest.TestCase):
    def test_a_good_template_has_no_errors(self):
        self.assertEqual(naming.validate({"template": "{task}-{disc}-{number}"}), {})
        self.assertEqual(naming.validate(None), {})

    def test_unknown_fields_a_missing_number_and_characters_a_file_cannot_have_are_refused(self):
        self.assertIn("unknown fields", naming.validate({"template": "{task}-{nope}-{number}"})["template"])
        self.assertIn("{number}", naming.validate({"template": "{task}-{disc}"})["template"])
        self.assertIn("{number}", naming.validate({"template": "{number}-{number}"})["template"])
        self.assertIn("file name", naming.validate({"template": "{task}/{number}"})["template"])
        self.assertIn("file name", naming.validate({"template": "{task} {number}"})["template"])

    def test_codes_and_digits_are_bounded(self):
        self.assertIn("disciplines", naming.validate({"template": "{number}", "disciplines": {"electrical": "TOO-LONG-CODE"}}))
        self.assertIn("types", naming.validate({"template": "{number}", "types": {"sld": ""}}))
        self.assertIn("number_digits", naming.validate({"template": "{number}", "number_digits": 9}))

    def test_the_project_fields_the_template_asks_for_are_known(self):
        self.assertEqual(naming.missing(None, {"task": "1", "area": "", "so": "SO1"}), ["area"])
        self.assertEqual(naming.missing({"template": "{disc}-{number}"}, {}), [])


if __name__ == "__main__":
    unittest.main()
