import json

from django.test import SimpleTestCase
from mangotools.exceptions import MangoToolsError

from src.common.tools.obtain_assertion import ObtainAssertion
from src.common.tools.obtain_test_data import ObtainTestData


class ObtainTestDataReplacementTests(SimpleTestCase):

    def test_replace_allows_cached_none_and_empty_string_values(self):
        test_data = ObtainTestData()
        test_data.set_cache("empty_value", "")
        test_data.set_cache("null_value", None)

        self.assertEqual(test_data.replace("${{empty_value}}"), "")
        self.assertEqual(test_data.replace("${{null_value}}"), "")

    def test_replace_still_rejects_missing_cache_key(self):
        test_data = ObtainTestData()

        with self.assertRaises(MangoToolsError):
            test_data.replace("${{missing_value}}")

    def test_replace_supports_cache_placeholders_in_dict_keys(self):
        test_data = ObtainTestData()
        test_data.set_cache("query_key", "user_id_type")

        self.assertEqual(
            test_data.replace({"${{query_key}}": "user_id"}),
            {"user_id_type": "user_id"},
        )

    def test_replace_preserves_list_when_placeholder_is_entire_value(self):
        test_data = ObtainTestData()
        test_data.set_cache("user_ids", ["demo-user-01"])

        self.assertEqual(test_data.replace("${{user_ids}}"), ["demo-user-01"])

    def test_replace_keeps_json_placeholder_values_as_json_types(self):
        test_data = ObtainTestData()
        test_data.set_cache("order_id", 1000000000000000001)
        test_data.set_cache("user_ids", ["demo-user-01"])

        replaced = test_data.replace('{"order_id": "${{order_id}}", "user_ids": "${{user_ids}}"}')

        self.assertEqual(json.loads(replaced), {
            "order_id": 1000000000000000001,
            "user_ids": ["demo-user-01"],
        })

    def test_set_sql_cache_maps_multiple_keys_by_column_name(self):
        test_data = ObtainTestData()

        test_data.set_sql_cache("id,name", {"name": "mango", "id": 21})

        self.assertEqual(test_data.get_cache("id"), 21)
        self.assertEqual(test_data.get_cache("name"), "mango")

    def test_set_sql_cache_falls_back_to_column_order_when_key_not_in_row(self):
        test_data = ObtainTestData()

        test_data.set_sql_cache("id,name", {"id": 21, "neme": "mango"})

        self.assertEqual(test_data.get_cache("id"), 21)
        self.assertEqual(test_data.get_cache("name"), "mango")

    def test_set_sql_cache_keeps_single_key_first_column_behavior(self):
        test_data = ObtainTestData()

        test_data.set_sql_cache("user", {"id": 21, "name": "mango"})

        self.assertEqual(test_data.get_cache("user"), 21)


class ObtainAssertionTests(SimpleTestCase):

    def test_equal_assertion_accepts_same_numeric_values_with_different_runtime_types(self):
        result = ObtainAssertion().ass("p_is_equal_to", actual=110000, expect=110000)

        self.assertEqual(result, "实际=110000, 预期=110000")

    def test_equal_assertion_accepts_same_boolean_values_with_different_runtime_types(self):
        result = ObtainAssertion().ass("p_is_equal_to", actual=False, expect=False)

        self.assertEqual(result, "实际=False, 预期=False")
