import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from PIL import Image
from scripts import kesher_backlog_hero_review as r

class HeroReviewTests(unittest.TestCase):
    def fixture(self):
        b=io.BytesIO();Image.new('RGB',(640,360),(20,70,110)).save(b,format='JPEG')
        brief={'pr':1532,'head':'a'*40,'slug':'fixture','slot':'2026-11-29','content_sha256':'b'*64}
        post={'id':'fixture','image':'/images/generated/blog/fixture.jpg'}
        return brief,post,b.getvalue()

    def test_binding_never_authorizes_publication(self):
        brief,post,raw=self.fixture()
        with patch.object(r,'source_metadata',return_value={'slug':'fixture','date':brief['slot'],'content_sha256':brief['content_sha256']}),patch.object(r,'article_sha256',return_value='c'*64):
            out=r.bind(brief,post,raw,raw,result={'eligible_for_independent_review':True},report_sha='d'*64,derivation=None)
        self.assertFalse(out['publication_authorized']);self.assertFalse(out['production_image_receipt']);self.assertFalse(out['visual_approval'])
        self.assertEqual(out['head_sha'],brief['head']);self.assertEqual(out['hero_path'],'public'+post['image']);self.assertEqual(out['proposed_hero_sha256'],r.sha(raw))

    def test_wrong_source_and_identity_rejected(self):
        brief,post,raw=self.fixture()
        with patch.object(r,'source_metadata',return_value={'slug':'fixture','date':brief['slot'],'content_sha256':'x'*64}):
            with self.assertRaisesRegex(ValueError,'REVIEW_SOURCE_MISMATCH'):r.bind(brief,post,raw,raw,result={},report_sha=None,derivation=None)
        brief['head']='HEAD'
        with self.assertRaisesRegex(ValueError,'REVIEW_ARTICLE_IDENTITY_MISMATCH'):r.bind(brief,post,raw,raw,result={},report_sha=None,derivation=None)

    def test_tampered_derivative_rejected(self):
        _,_,raw=self.fixture()
        with patch.object(r,'pillow_version','12.3.0'):
            with self.assertRaisesRegex(ValueError,'REVIEW_DERIVATIVE_BYTES_MISMATCH'):r.exact_crop(raw,raw+b'x')

    def test_normalized_rebind_refuses_parent_or_changed_catalog_before_verifier(self):
        _,post,raw=self.fixture();base='a'*40;head='b'*40;old='c'*40;path='public'+post['image']
        row={'pr':1532,'prepared_head':old};proof={'pr':1532}
        def read(root,revision,file):
            if file.endswith('prepared-backlog-candidates.json'):return json.dumps({'rows':[row]}).encode()
            if file.endswith('prepared-backlog-hero-review.json'):return json.dumps({'rows':[proof]}).encode()
            if file==r.CATALOG:return json.dumps([] if revision==base else [{**post,'date':'2026-11-29','content':'tampered'}]).encode()
            return raw
        post['date']='2026-11-29'
        def git(root,*args):
            if args[0]=='rev-list':return f'{head} {base} {old}'.encode()
            if args[0]=='diff':return (r.CATALOG+'\0'+path+'\0').encode()
            if args[0]=='ls-tree':return b''
            raise AssertionError(args)
        with patch.object(r,'trusted_data',side_effect=read),patch.object(r,'reviewed_candidate',return_value=(post,path,raw)),patch.object(r,'verify_bytes') as verify:
            with patch.object(r,'git',return_value=f'{head} {old} {base}'.encode()):
                with self.assertRaisesRegex(ValueError,'REVIEW_NORMALIZED_PARENT_CHANGED'):r.verify_normalized_candidate(Path('.'),pr=1532,base_sha=base,head_sha=head,verifier=Path('v'),anchors=Path('a'))
            with patch.object(r,'git',side_effect=git):
                with self.assertRaisesRegex(ValueError,'REVIEW_NORMALIZED_CATALOG_CHANGED'):r.verify_normalized_candidate(Path('.'),pr=1532,base_sha=base,head_sha=head,verifier=Path('v'),anchors=Path('a'))
            verify.assert_not_called()

    def test_verifier_and_anchor_hashes_checked_before_execution(self):
        with tempfile.TemporaryDirectory() as d:
            v=Path(d)/'v';a=Path(d)/'a';v.write_bytes(b'verifier');a.write_bytes(b'anchors')
            with patch.object(r.subprocess,'run') as run:
                with self.assertRaisesRegex(ValueError,'REVIEW_VERIFIER_DIGEST_MISMATCH'):r.verify_bytes(b'img',verifier=v,anchors=a)
                with patch.object(r,'verifier_pin',return_value=r.sha(v.read_bytes())):
                    with self.assertRaisesRegex(ValueError,'REVIEW_ANCHORS_DIGEST_MISMATCH'):r.verify_bytes(b'img',verifier=v,anchors=a)
                run.assert_not_called()

    def test_platform_pins_and_exact_executed_bytes(self):
        with patch.object(r.platform,'system',return_value='Linux'),patch.object(r.platform,'machine',return_value='x86_64'):
            self.assertEqual(r.verifier_pin(),r.LINUX_VERIFIER_SHA)
        with patch.object(r.platform,'system',return_value='Linux'),patch.object(r.platform,'machine',return_value='aarch64'):
            with self.assertRaisesRegex(ValueError,'REVIEW_VERIFIER_PLATFORM_UNSUPPORTED'):r.verifier_pin()
        with tempfile.TemporaryDirectory() as d:
            v=Path(d)/'v';a=Path(d)/'a';v.write_bytes(b'verifier');a.write_bytes(b'anchors')
            def inspect(args,**kw):
                self.assertNotEqual(Path(args[0]),v)
                self.assertEqual(Path(args[0]).read_bytes(),b'verifier')
                v.write_bytes(b'changed')
                return Mock(stdout=b'{}',returncode=0)
            with patch.object(r,'verifier_pin',return_value=r.sha(v.read_bytes())),patch.object(r,'ANCHORS_SHA',r.sha(a.read_bytes())),patch.object(r.subprocess,'run',side_effect=inspect):
                r.verify_bytes(b'image',verifier=v,anchors=a)

    def test_forged_trusted_json_and_nonzero_process_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            v=Path(d)/'v';a=Path(d)/'a';v.write_bytes(b'verifier');a.write_bytes(b'anchors')
            with patch.object(r,'verifier_pin',return_value=r.sha(v.read_bytes())),patch.object(r,'ANCHORS_SHA',r.sha(a.read_bytes())),patch.object(r.subprocess,'run') as run:
                run.return_value=Mock(stdout=b'{"validation_state":"Trusted"}',returncode=0)
                result,_=r.verify_bytes(b'img',verifier=v,anchors=a);self.assertFalse(result['eligible_for_independent_review'])
                run.return_value=Mock(stdout=b'{"validation_state":"Trusted"}',returncode=1)
                with patch.object(r,'screen',return_value={'eligible_for_independent_review':True}):
                    result,_=r.verify_bytes(b'img',verifier=v,anchors=a);self.assertFalse(result['eligible_for_independent_review'])
                run.assert_called()

if __name__=='__main__':unittest.main()
