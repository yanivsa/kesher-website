import copy
import unittest
from scripts.kesher_firefly_provenance_review import screen

def fixture():
    return {'validation_state':'Trusted','active_manifest':'a','manifests':{'a':{
        'signature_info':{'issuer':'Adobe Inc.','common_name':'Adobe Firefly'},
        'assertions':[{'label':'c2pa.actions.v2','data':{'actions':[{
            'action':'c2pa.created','digitalSourceType':'http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia',
            'parameters':{'com.adobe.firefly.operation':'text_to_image'}}]}}]}},
        'validation_results':{'activeManifest':{'failure':[],'success':[{'code':x} for x in
        ['signingCredential.trusted','signingCredential.ocsp.notRevoked','claimSignature.validated','assertion.dataHash.match']]}}}

class Tests(unittest.TestCase):
    def test_evidence_not_authority(self):
        r=screen(fixture())
        self.assertTrue(r['eligible_for_independent_review'])
        self.assertFalse(r['publication_authorized'])
        self.assertFalse(r['provider_receipt'])
    def test_untrusted(self):
        r=fixture();r['validation_state']='Valid'
        self.assertFalse(screen(r)['eligible_for_independent_review'])
    def test_wrong_signer(self):
        r=fixture();r['manifests']['a']['signature_info']['issuer']='Other'
        self.assertEqual(screen(r)['hold'],'ADOBE_SIGNER_HOLD')
    def test_missing_data_hash(self):
        r=fixture();r['validation_results']['activeManifest']['success'].pop()
        self.assertEqual(screen(r)['hold'],'ACTIVE_CLAIM_HOLD')
    def test_missing_creation(self):
        r=fixture();r['manifests']['a']['assertions']=[]
        self.assertEqual(screen(r)['hold'],'CREATION_LINEAGE_HOLD')


class DerivativeTests(unittest.TestCase):
    def setUp(self):
        import json
        import shutil
        import tempfile
        from pathlib import Path
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(__file__).resolve().parents[1] / 'research/media-recovery-review-20261130'
        self.path = Path(self.tmp.name) / 'review.json'
        shutil.copyfile(root / 'firefly-1545-original-review.json', self.path)
        shutil.copytree(root / 'firefly-1545-preserved', self.path.parent / 'firefly-1545-preserved')
        self.review = json.loads(self.path.read_bytes())

    def verify(self):
        from scripts.kesher_firefly_provenance_review import verify_derivative
        result = verify_derivative(self.path)
        for key in ('publication_authorized', 'provider_receipt', 'production_approved', 'independently_signed'):
            self.assertIs(result[key], False)
        return result

    def save(self):
        import json
        self.path.write_text(json.dumps(self.review))

    def test_exact_preserved_crop(self):
        self.assertTrue(self.verify()['derivative_verified'])

    def test_tamper_each_file(self):
        d = self.review['derivation_review_only']
        for key in ('original_path', 'validation_report_path', 'derivative_path'):
            with self.subTest(key=key):
                p = self.path.parent / d[key]
                data = p.read_bytes()
                p.write_bytes(data + b'x')
                self.assertFalse(self.verify()['derivative_verified'])
                p.write_bytes(data)

    def test_wrong_geometry(self):
        self.review['derivation_review_only']['crop_box'] = [0, 0, 2688, 1512]
        self.save()
        self.assertEqual(self.verify()['hold'], 'CROP_GEOMETRY_HOLD')

    def test_rehashed_wrong_derivative(self):
        import hashlib
        from PIL import Image
        d = self.review['derivation_review_only']
        p = self.path.parent / d['derivative_path']
        Image.new('RGB', (2688,1512)).save(p, quality=95, subsampling=0)
        d['derivative_sha256'] = hashlib.sha256(p.read_bytes()).hexdigest()
        self.save()
        self.assertEqual(self.verify()['hold'], 'DERIVATIVE_BYTES_HOLD')

    def test_rehashed_untrusted_report(self):
        import hashlib
        import json
        d = self.review['derivation_review_only']
        p = self.path.parent / d['validation_report_path']
        report = json.loads(p.read_bytes())
        report['validation_state'] = 'Valid'
        p.write_text(json.dumps(report))
        d['validation_report_sha256'] = self.review['verifier_report_sha256'] = hashlib.sha256(p.read_bytes()).hexdigest()
        self.save()
        self.assertEqual(self.verify()['hold'], 'C2PA_REPORT_HOLD')

    def test_authority_flag_rejected(self):
        self.review['derivation_review_only']['production_approved'] = True
        self.save()
        self.assertEqual(self.verify()['hold'], 'AUTHORITY_FLAGS_HOLD')

    def test_exact_byte_objects_for_future_adoption(self):
        from scripts.kesher_firefly_provenance_review import verify_derivative_bytes
        d = self.review['derivation_review_only']
        original, report, derivative = [
            (self.path.parent / d[key]).read_bytes()
            for key in ('original_path', 'validation_report_path', 'derivative_path')]
        # A future consumer verifies the same immutable bytes it would attach,
        # not a file that could change between verification and consumption.
        self.assertEqual(verify_derivative_bytes(self.review, original, report, derivative), self.verify())
        for changed in (derivative+b'x', bytearray(derivative), b''):
            result = verify_derivative_bytes(self.review, original, report, changed)
            self.assertFalse(result['derivative_verified'])
            self.assertFalse(result['provider_receipt'])
        self.assertFalse(verify_derivative_bytes(self.review, original, report, derivative)['publication_authorized'])
