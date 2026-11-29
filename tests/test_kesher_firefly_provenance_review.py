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
