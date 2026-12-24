"""Exercise the portable cache without changing the user library."""
import base64
import json
from pathlib import Path
import tempfile
import threading
import sys
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from win_library import database, folder_stats, Index, scan


class LibraryTest(unittest.TestCase):
    def test_selective_repair(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            db=database(root)
            try:
                db.execute("insert into folders(path) values(?)",(tmp,))
                file=root/'example.mp3'
                file.write_bytes(b'fixture')
                calls=[]
                meta=dict(energy=.6,bpm=125,key='2d',est=False,release='',wave=base64.b64encode(bytes([1])*960).decode())
                raw=np.ones(5056,dtype='<f4').tobytes()

                class Worker:
                    def analyze(self,path,needs=None):
                        calls.append(needs)
                        if needs==['energy']:
                            return {'energy':.6},bytes(len(raw)),None
                        if needs==['groove']:
                            return {},raw,None
                        return meta,raw,None

                def run():
                    return scan(db,Worker,threading.Event(),lambda *args:None)

                self.assertEqual(run(),(1,0,[]))
                self.assertEqual(run(),(0,1,[]))
                broken=meta.copy()
                del broken['energy']
                db.execute('update files set metadata=?',(json.dumps(broken),))
                self.assertEqual(folder_stats(db)[0]['count'],0)
                self.assertEqual(Index(db,root).items,[])
                self.assertEqual(run(),(1,0,[]))
                self.assertEqual(db.execute('select vectors from files').fetchone()[0],raw)
                bad=np.frombuffer(raw,'<f4').copy()
                bad[1800]=np.nan
                db.execute('update files set vectors=?',(bad.tobytes(),))
                self.assertEqual(run(),(1,0,[]))
                self.assertEqual(run(),(0,1,[]))
                self.assertEqual(calls,[None,['energy'],['groove']])
                self.assertEqual(len(Index(db,root).items),1)
                self.assertEqual(file.read_bytes(),b'fixture')
                file.write_bytes(b'changed fixture')
                self.assertEqual(run(),(1,0,[]))
                self.assertIsNone(calls[-1])
                self.assertEqual(folder_stats(db)[0]['count'],1)
            finally:
                db.close()


if __name__=='__main__':
    unittest.main()
