import os,tempfile,unittest,sys
from pathlib import Path
os.environ['DOCS_SECRET']='test-only'
os.environ['DOCS_STATE']=tempfile.mkdtemp()
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'admin'))
import manage
class TestAdmin(unittest.TestCase):
 def test_paths(self):
  self.assertEqual(manage.pathcheck('source/API/New.rst'),'source/API/New.rst')
  for p in ['source/../conf.py','/etc/passwd','source/_templates/x.rst','source/x.html']:
   with self.assertRaises(ValueError): manage.pathcheck(p)
 def test_auth(self):
  self.assertEqual(manage.app.test_client().get('/api/status').status_code,401)
 def test_rst(self):
  with self.assertRaises(ValueError): manage.safe_rst(b'.. raw:: html')
if __name__=='__main__': unittest.main()
