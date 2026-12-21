import json
import unittest
from pathlib import Path

from check import CUSTOMER, PROSPECT, ROOT, Graph


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.docs = {p.relative_to(ROOT): json.loads(p.read_text())
                     for p in ROOT.rglob("*.jsonld")}

    def test_both_snapshots_and_order(self):
        graph = Graph(self.docs)
        reverse = Graph(dict(reversed(list(self.docs.items()))))
        self.assertEqual(graph.conflicts, [])
        self.assertEqual(reverse.conflicts, [])
        self.assertEqual(graph.nodes, reverse.nodes)
        before = graph.snapshots[PROSPECT]
        after = graph.snapshots[CUSTOMER]
        self.assertEqual(before["@id"], after["@id"])
        self.assertEqual((before["sf:type"], before["sf:rating"]), ("Prospect", "Hot"))
        self.assertEqual((after["sf:type"], after["sf:rating"]), ("Customer - Direct", "Warm"))
        self.assertEqual(graph.get(before)["saas:lifecycleStage"], "Expansion")

    def test_unexpected_change_is_reported(self):
        self.docs[CUSTOMER]["@graph"][0]["name"] = "Unexpected rename"
        self.assertTrue(any(" name differs" in s for s in Graph(self.docs).conflicts))

    def test_extension_cannot_rewrite_a_lifecycle_field(self):
        account = self.docs[PROSPECT]["@graph"][0]
        self.docs[Path("other.jsonld")] = {"@id": account["@id"], "sf:rating": "Cold"}
        self.assertTrue(any("sf:rating" in s for s in Graph(self.docs).conflicts))

    def test_wrong_stage_or_identity_is_reported(self):
        account = self.docs[CUSTOMER]["@graph"][0]
        account["@id"] += "-other"
        self.assertTrue(any("same account ID" in s for s in Graph(self.docs).conflicts))
        account["saas:lifecycleStage"] = "Evaluation"
        self.assertTrue(any("Expansion" in s for s in Graph(self.docs).conflicts))
