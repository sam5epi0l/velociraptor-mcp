import json
import unittest

from pydantic import ValidationError

from velociraptor_mcp.server import (
    QueryInput,
    ResponseFormat,
    _format_response,
    _json_env,
    _limit_query,
)


class ServerHelperTests(unittest.TestCase):
    def test_json_env_is_compact_json(self) -> None:
        encoded = _json_env({"Artifact": {"Param": "value"}})
        self.assertEqual(json.loads(encoded), {"Artifact": {"Param": "value"}})
        self.assertNotIn(" ", encoded)

    def test_query_env_rejects_bad_keys(self) -> None:
        with self.assertRaises(ValidationError):
            QueryInput(query="SELECT * FROM info()", env={"bad-key": "value"})

    def test_limit_query_appends_vql_limit(self) -> None:
        self.assertEqual(_limit_query("SELECT * FROM clients()", 5), "SELECT * FROM clients()\nLIMIT 5")

    def test_json_response_contains_count(self) -> None:
        result = _format_response("Rows", [{"client_id": "C.123"}], ResponseFormat.JSON)
        parsed = json.loads(result)
        self.assertEqual(parsed["count"], 1)
        self.assertEqual(parsed["rows"][0]["client_id"], "C.123")


if __name__ == "__main__":
    unittest.main()
