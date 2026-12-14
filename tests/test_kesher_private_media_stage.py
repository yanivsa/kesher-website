import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from scripts import kesher_private_media_stage as p

ID='7771fd16-ea83-4e81-9432-466d390a6f4b'

class PrivateMediaStageTests(unittest.TestCase):
    def test_lost_ack_never_retries(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); state={'operations':{}}; call=Mock(side_effect=TimeoutError())
            with self.assertRaises(TimeoutError): p.once(root,state,'video:x',{'kind':'short'},call,lambda a:a['id'])
            self.assertEqual(state['operations']['video:x']['status'],'intent')
            import json
            durable=json.loads((root/'journal.json').read_text())
            with self.assertRaisesRegex(RuntimeError,'UNCERTAIN_NO_RETRY'):
                p.once(root,durable,'video:x',{'kind':'short'},call,lambda a:a['id'])
            call.assert_called_once()

    def test_known_ack_reuses_exact_task_and_rejects_changed_request(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); state={'operations':{}}; call=Mock(return_value={'task_id':ID})
            request={'kind':'short','sha':'a'*64}
            for i in range(2): self.assertEqual(p.once(root,state,'v',request,call,lambda a:a['task_id']),ID)
            with self.assertRaisesRegex(RuntimeError,'INTENT_CHANGED'):
                p.once(root,state,'v',{**request,'kind':'overview'},call,lambda a:a['task_id'])
            call.assert_called_once()

    def test_duplicate_provider_ids_are_rejected(self):
        with self.assertRaisesRegex(RuntimeError,'DUPLICATE_ID'):
            p.rows({'artifacts':[{'id':ID},{'id':ID}]},'artifacts')

    def test_existing_named_notebook_not_adopted(self):
        with tempfile.TemporaryDirectory() as d, patch.object(p,'run',return_value={'notebooks':[{'id':ID,'title':p.TITLE,'is_owner':True}]}) as call:
            with self.assertRaisesRegex(RuntimeError,'ALREADY_EXISTS_NO_ADOPTION'):
                p.notebook(Path(d),{'operations':{}},allow_create=True)
            call.assert_called_once_with(['list'])

    def test_unbound_artifacts_fail_before_generation(self):
        with patch.object(p,'run',side_effect=[{'sources':[]},{'artifacts':[{'id':ID}]}]):
            with self.assertRaisesRegex(RuntimeError,'VIDEO_INVENTORY_UNBOUND'):
                p.inventory({'operations':{}},'private')

    def test_recover_cannot_create_a_notebook(self):
        with patch.object(p,'run') as call:
            with self.assertRaisesRegex(RuntimeError,'RECOVERY_NO_NOTEBOOK'):
                p.notebook(Path('/unused'),{'operations':{}})
            call.assert_not_called()

    def test_recover_observes_known_task_despite_unrelated_uncertainty(self):
        h='a'*64; n='private'; brief={'pr':1545,'content_sha256':h}
        state={'operations':{'video:'+h+':overview':{'status':'acknowledged','id':ID,'request':{'notebook':n,'source_sha256':h,'kind':'overview'}},'video:'+h+':short':{'status':'intent'}}}
        with patch.object(p,'run',return_value={'artifacts':[{'id':ID,'status':'in_progress'}]}) as call:
            p.recover(Path('/unused'),state,n,{1545:brief})
            call.assert_called_once_with(['artifact','list','--type','video','--notebook',n])

    def test_production_notebook_is_forbidden(self):
        with patch.object(p,'current_candidate'), patch.object(p,'inventory') as read:
            with self.assertRaisesRegex(RuntimeError,'PRODUCTION_RESOURCE_FORBIDDEN'):
                p.prepare(Path('/unused'),{'operations':{}},{},next(iter(p.PRODUCTION)))
            read.assert_not_called()

if __name__=='__main__': unittest.main()
