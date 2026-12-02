import copy
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts import kesher_article_only_sandbox as s


class ArticleOnlySandboxTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]
        # Deterministic fixture: hosted CI need not fetch an unmerged review ref.
        import hashlib
        cls.briefs = []
        for index, pr in enumerate(sorted(s.SCOPE)):
            body = f'fixture source {pr}'
            cls.briefs.append({'pr':pr,'head':f'{index+1:040x}','slug':f'fixture-{pr}', 'slot':'2026-11-29','source_body':body,'content_sha256':hashlib.sha256(body.encode()).hexdigest()})

    def test_exact_eleven_can_share_original_dates(self):
        identities = s.validate_scope(self.briefs)
        self.assertEqual(len(identities), 11)
        self.assertLess(len({i.slot for i in identities}),11)
        self.assertEqual(len({i.key for i in identities}),11)

    def test_scope_never_admits_twelfth_article(self):
        with self.assertRaisesRegex(ValueError,'SCOPE_CHANGED'):
            s.validate_scope(self.briefs+[self.briefs[0]])

    def test_changed_source_bytes_rejected(self):
        changed = copy.deepcopy(self.briefs)
        changed[0]['source_body'] += 'x'
        with self.assertRaisesRegex(ValueError,'SOURCE_BRIEF_CHANGED'):
            s.validate_scope(changed)

    def test_duplicate_slug_rejected_even_on_different_dates(self):
        changed = copy.deepcopy(self.briefs)
        changed[0]['slug'] = changed[1]['slug']
        with self.assertRaisesRegex(ValueError,'DUPLICATE_SOURCE'):
            s.validate_scope(changed)

    def test_existing_catalog_identity_prevents_staging(self):
        with patch.object(s,'trusted_data') as read:
            with self.assertRaisesRegex(ValueError,'SOURCE_ALREADY_IN_CATALOG'):
                s.plan(self.root,self.briefs,[],{self.briefs[0]['slug']})
            read.assert_not_called()

    def test_sequential_same_date_preserves_every_prior_record(self):
        base=[{'id':'newer','date':'2026-11-30','content':'x'},{'id':'same','date':'2026-11-29','content':'y'},{'id':'older','date':'2026-11-28','content':'z'}]
        post={'id':'new','date':'2026-11-29','content':'preserved'}
        out=s.append_reviewed_post(base,post,{x['id'] for x in base})
        self.assertEqual(out,base[:2]+[post]+base[2:])
        for existing in ({'new'},set()):
            with self.assertRaisesRegex(ValueError,'SOURCE_ALREADY_IN_CATALOG'):
                s.append_reviewed_post(out if not existing else base,post,existing)

    def test_sequential_scope_and_evidence_mismatch_fail_before_git(self):
        row={'pr':1552,'review_only':True,'publication_authorized':False}
        with patch.object(s,'trusted_data') as read:
            with self.assertRaisesRegex(ValueError,'SCOPE_CHANGED'):s.reviewed_candidate(self.root,row,{})
            read.assert_not_called()
        row={'pr':1532,'review_only':True,'publication_authorized':False,'slot':'2026-11-29','slug':'fixture','source_sha256':'a'*64,'prepared_head':'b'*40}
        evidence={'pr':1532,'head_sha':'c'*40}
        with patch.object(s,'trusted_data') as read:
            with self.assertRaisesRegex(ValueError,'REVIEW_EVIDENCE_CHANGED'):s.reviewed_candidate(self.root,row,evidence)
            read.assert_not_called()

    def test_strict_json_rejects_ambiguous_keys_and_nonfinite_values(self):
        for raw in ('{"a":1,"a":2}', '{"a":NaN}', '{"a":1e400}'):
            with self.assertRaises(ValueError): s.load_json(raw)

    def test_untrusted_executable_or_symlink_not_read_as_candidate(self):
        for mode in ('100755','120000'):
            with patch.object(s,'git',return_value=f'{mode} blob 123\t{ s.CATALOG}\n'.encode()) as command:
                with self.assertRaisesRegex(ValueError,'NONREGULAR_CANDIDATE_FILE'):
                    s.trusted_data(self.root,'a'*40,s.CATALOG)
                command.assert_called_once()

if __name__ == '__main__': unittest.main()
