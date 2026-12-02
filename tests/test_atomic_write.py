import json,os,tempfile,threading,time,unittest
from pathlib import Path
from unittest import mock
from companion import core
from companion.core import atomic_json

class AtomicWrite(unittest.TestCase):
    """En Windows no se puede sustituir un archivo mientras otro proceso lo lee.
    El latido del receptor (runtime.json) lo lee el vigilante cada dos segundos."""
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'runtime.json'
    def tearDown(self):self.tmp.cleanup()
    def test_a_file_briefly_in_use_is_retried(self):
        real=os.replace;calls=[]
        def busy(source,target):
            calls.append(1)
            if len(calls)<4:raise PermissionError(13,'en uso')
            return real(source,target)
        with mock.patch.object(core.os,'replace',busy),mock.patch.object(core.time,'sleep'):
            atomic_json(self.path,{'n':1})
        self.assertEqual(len(calls),4);self.assertEqual(json.loads(self.path.read_text()),{'n':1})
    def test_a_file_that_stays_locked_still_fails(self):
        atomic_json(self.path,{'n':1})
        with mock.patch.object(core.os,'replace',side_effect=PermissionError(13,'bloqueado')) as replace,mock.patch.object(core.time,'sleep'):
            with self.assertRaises(PermissionError):atomic_json(self.path,{'n':2})
        self.assertEqual(replace.call_count,40);self.assertEqual(json.loads(self.path.read_text()),{'n':1})
    def test_other_errors_are_not_retried(self):
        with mock.patch.object(core.os,'replace',side_effect=OSError(28,'disco lleno')) as replace:
            with self.assertRaises(OSError):atomic_json(self.path,{'n':1})
        self.assertEqual(replace.call_count,1)
    def test_writes_survive_a_reader_that_never_stops(self):
        atomic_json(self.path,{'n':0});stop=threading.Event()
        def reader():
            while not stop.is_set():
                try:self.path.read_text()
                except OSError:pass
        thread=threading.Thread(target=reader);thread.start()
        try:
            until=time.monotonic()+2;written=0
            while time.monotonic()<until:
                atomic_json(self.path,{'n':written});written+=1
        finally:
            stop.set();thread.join()
        self.assertGreater(written,20);self.assertEqual(json.loads(self.path.read_text()),{'n':written-1})

if __name__=='__main__':unittest.main()
