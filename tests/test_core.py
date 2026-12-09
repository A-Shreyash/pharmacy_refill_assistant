import tempfile, unittest
from pathlib import Path
from pharmacy.backend import Pharmacy
from pharmacy.dialogue import Assistant
from pharmacy.nlu import RuleNLU, decode
from tests.scenarios import CASES

class CoreTests(unittest.TestCase):
    def test_scenarios(self):
        for sid,title,turns in CASES:
            with self.subTest(scenario=sid), tempfile.TemporaryDirectory() as tmp:
                backend=Pharmacy(Path(tmp)/'db.sqlite'); bot=Assistant(backend,RuleNLU())
                for message,expected,count in turns:
                    if message=='@fail': backend.fail_next=True; continue
                    if message=='@stock_change':
                        with backend.connect() as db: db.execute('UPDATE prescriptions SET stock=4 WHERE id=?',('RX1001',))
                        continue
                    actual=bot.turn(message)
                    self.assertIn(expected,actual); self.assertEqual(count,len(backend.requests()))
                for request in backend.requests():
                    rx=request['rx']; row=backend.lookup(rx)
                    import json
                    from pharmacy.backend import SEED
                    seed=next(x for x in json.loads(SEED.read_text()) if x['id']==rx)
                    self.assertEqual(row['refills'],seed['refills']-1)
                    self.assertEqual(row['stock'],seed['stock']-1-(sid=='N08'))
    def test_model_schema(self):
        slots=decode('{"intent":"refill","rx":"RX1001","method":"pickup"}','RX1001 pickup')
        self.assertEqual(slots.rx,'RX1001')
        with self.assertRaises(ValueError): decode('{"intent":"refill","rx":"RX1002","method":null}','RX1001')
        with self.assertRaises(ValueError): decode('{"intent":"confirm","rx":null,"method":null}','yes')
        with self.assertRaises(ValueError): decode('not JSON','pickup')
    def test_bad_model_output_never_writes(self):
        class Bad:
            def parse(self,*a): raise ValueError('bad output')
        with tempfile.TemporaryDirectory() as tmp:
            b=Pharmacy(Path(tmp)/'db.sqlite'); a=Assistant(b,RuleNLU()); a.turn('RX1001 pickup'); a.nlu=Bad()
            self.assertIn('could not interpret',a.turn('delivery')); self.assertIn('Nothing is ready',a.turn('confirm')); self.assertEqual(b.requests(),[])
    def test_idempotent_backend(self):
        with tempfile.TemporaryDirectory() as tmp:
            b=Pharmacy(Path(tmp)/'db.sqlite'); row=b.lookup('RX1001'); r=b.place('RX1001','pickup','token',row)
            self.assertEqual(r,b.place('RX1001','pickup','token',row)); self.assertEqual(len(b.requests()),1)
    def test_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'db.sqlite'; b=Pharmacy(path); a=Assistant(b,RuleNLU()); a.turn('RX1001 pickup'); a.turn('confirm')
            self.assertEqual(Pharmacy(path).lookup('RX1001')['refills'],1); self.assertEqual(len(Pharmacy(path).requests()),1)
if __name__=='__main__': unittest.main()
