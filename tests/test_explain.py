import json,shutil,tempfile,unittest
from pathlib import Path
from captrace.explain import decision,DEMO

class GroundedDecision(unittest.TestCase):
    def test_decision_not_generic(self):
        d=decision('RETURN-1')
        self.assertEqual(d['computed_from_input']['delta_minor'],-249)
        self.assertEqual(d['identical_transport_replays'],1)
        self.assertEqual([s['rule'] for s in d['sources']],['refund-carry','origin-bucket','event-order'])
        self.assertTrue(all(s['receipt'].startswith('qr_') for s in d['sources']))
        self.assertEqual([s['rule'] for s in decision('DEC-B')['sources']],['grant-guard'])
    def test_wrong_rule_evidence_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'proof'
            shutil.copytree(DEMO/'proof',p)
            # Ordinary data-boundary check on our own lookup table, not an attack on any verifier.
            j=json.loads((p/'refund-carry.verify.json').read_text());j['receiptId']='wrong-synthetic-id'
            (p/'refund-carry.verify.json').write_text(json.dumps(j))
            with self.assertRaisesRegex(ValueError,'does not match'):decision('RETURN-1',proof=p)
    def test_missing_event(self):
        with self.assertRaisesRegex(ValueError,'No such event'):decision('ZZZ')

    def test_nearby_valid_receipt_for_wrong_rule_is_not_cited(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'proof'
            shutil.copytree(DEMO/'proof',p)
            # Ordinary accidental mix-up between two existing generated files.
            shutil.copyfile(p/'origin-bucket.receipt.json',p/'refund-carry.receipt.json')
            with self.assertRaisesRegex(ValueError,'does not match'):decision('RETURN-1',proof=p)
    def test_rule_text_and_label(self):
        d=decision('RETURN-1')
        self.assertTrue(all(len(a['source_sha256'])==64 for a in d['sources']))
        self.assertIn('not a new official replay',d['evidence_mode'])
    def test_wrong_pack_copy_does_not_inherit_old_explanation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'proof'
            shutil.copytree(DEMO/'proof',p)
            # The path exists but an unrelated fixture was accidentally copied there.
            shutil.copyfile(DEMO/'events.json',p/'skills.v5')
            with self.assertRaisesRegex(ValueError,'byte pin'):decision('RETURN-1',proof=p)
