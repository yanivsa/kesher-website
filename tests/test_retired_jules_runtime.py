"""Owner retirement regression: no legacy dispatch or external text repair."""
import importlib.util
import os
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from scripts import kesher_content_controller_stabilized as controller


class RetiredJulesTests(unittest.TestCase):
    @patch.dict(os.environ, {"KESHER_JULES_RETIRED": "true", "JULES_API_KEY": "unused"})
    def test_legacy_dispatch_is_suppressed_before_intent(self):
        instance = object.__new__(controller.StabilizedRuntimeV5Controller)
        state = {}
        dispatch = Mock()
        with self.assertRaises(controller._DuplicateDispatchSuppressed):
            instance._guarded_dispatch(state, controller.v5.core.ARTICLE_WORKFLOW, {"slot": "2026-12-19"}, dispatch)
        dispatch.assert_not_called()
        self.assertEqual(state, {})

    @patch.dict(os.environ, {"KESHER_JULES_RETIRED": "true", "JULES_API_KEY": "unused"})
    def test_invalid_candidate_is_not_sent_to_jules(self):
        instance = object.__new__(controller.StabilizedRuntimeV5Controller)
        self.assertFalse(instance._request_article_text_repair({}, ["invalid content"]))

    @patch.dict(os.environ, {"KESHER_JULES_RETIRED": "true", "JULES_API_KEY": "unused"})
    def test_merge_adapter_refuses_jules_repair(self):
        path = Path(__file__).resolve().parents[1] / ".github/scripts/article-pr-controller-v3.py"
        spec = importlib.util.spec_from_file_location("retired_jules_adapter", path)
        adapter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(adapter)
        with patch.object(adapter.urllib.request, "urlopen") as external:
            self.assertFalse(adapter.send_jules_repair_v3("yanivsa/kesher-website", {}, ["invalid"], None, "unused", "unused"))
            external.assert_not_called()

    def test_production_controller_and_merge_do_not_receive_jules_secret(self):
        root = Path(__file__).resolve().parents[1]
        for path in ("kesher-content-controller.yml", "auto-merge-article-prs.yml"):
            content = (root / ".github/workflows" / path).read_text(encoding="utf-8")
            self.assertNotIn("secrets.JULES_API_KEY", content)
            self.assertIn('KESHER_JULES_RETIRED: "true"', content)


if __name__ == "__main__":
    unittest.main()
