import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scr'))
from jsonio import save_json


class AtomicJsonTests(unittest.TestCase):
    def test_windows_sharing_violation_retries_the_same_complete_checkpoint(self):
        with TemporaryDirectory() as temp:
            state=Path(temp)/'state.json'
            save_json(state,{'status':'old'})
            replace=Path.replace
            attempts=[]
            def temporarily_locked(source,target):
                attempts.append(source)
                self.assertEqual(json.loads(source.read_text(encoding='utf8')),{'status':'done'})
                self.assertEqual(json.loads(state.read_text(encoding='utf8')),{'status':'old'})
                if len(attempts)<3:
                    error=PermissionError('sharing violation'); error.winerror=5
                    raise error
                return replace(source,target)
            with patch.object(Path,'replace',temporarily_locked),patch('jsonio.time.sleep'):
                save_json(state,{'status':'done'})
            self.assertEqual(len(attempts),3)
            self.assertEqual(json.loads(state.read_text(encoding='utf8')),{'status':'done'})
            self.assertFalse(state.with_suffix('.working.json').exists())

    def test_persistent_denial_preserves_both_checkpoints(self):
        with TemporaryDirectory() as temp:
            state=Path(temp)/'state.json'; save_json(state,{'status':'old'})
            error=PermissionError('access denied'); error.winerror=5
            with patch.object(Path,'replace',side_effect=error),patch('jsonio.time.sleep'):
                with self.assertRaises(PermissionError): save_json(state,{'status':'new'})
            self.assertEqual(json.loads(state.read_text(encoding='utf8')),{'status':'old'})
            self.assertEqual(json.loads(state.with_suffix('.working.json').read_text(encoding='utf8')),{'status':'new'})

    @unittest.skipUnless(os.name=='nt','Requer compartilhamento de arquivos do Windows')
    def test_open_windows_reader_does_not_abort_worker(self):
        with TemporaryDirectory() as temp:
            state=Path(temp)/'state.json'; save_json(state,{'status':'old'})
            errors=[]
            def writer():
                try: save_json(state,{'status':'new'})
                except Exception as exc: errors.append(exc)
            with state.open('rb') as reader:
                thread=threading.Thread(target=writer)
                thread.start()
                # The old checkpoint remains readable while the writer retries.
                self.assertEqual(json.load(reader),{'status':'old'})
                thread.join(.15)
            thread.join(6)
            self.assertFalse(thread.is_alive())
            self.assertFalse(errors)
            self.assertEqual(json.loads(state.read_text(encoding='utf8')),{'status':'new'})
