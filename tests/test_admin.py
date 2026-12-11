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
 def test_unified_site_routes(self):
  rules={rule.rule for rule in manage.app.url_map.iter_rules()}
  self.assertIn('/admin/',rules)
  self.assertIn('/admin/vendor/<path:p>',rules)
  self.assertIn('/api/status',rules)
  self.assertIn('/preview/<token>/<path:p>',rules)
  self.assertIn('/versions/<name>/<path:p>',rules)
  self.assertIn('/',rules)
 def test_admin_ui_shell(self):
  response=manage.app.test_client().get('/admin/')
  self.assertEqual(response.status_code,200)
  page=response.get_data(as_text=True)
  for marker in ['login-card','login-form','workspace','sidebar','editor-panel','id="name"','id="pw"','id="editor"','id="monaco"']:
   self.assertIn(marker,page)
 def test_rst(self):
  with self.assertRaises(ValueError): manage.safe_rst(b'.. raw:: html')
if __name__=='__main__': unittest.main()
