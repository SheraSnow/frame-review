import json,shutil,subprocess as sp,sys,tempfile,unittest,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class ReviewTest(unittest.TestCase):
 def runcli(self,*args,ok=True):
  r=sp.run([sys.executable,str(ROOT/'scripts/review.py'),'-p',str(self.folder),*map(str,args)],capture_output=True,text=True)
  self.assertEqual(r.returncode,0 if ok else 2,(r.stdout,r.stderr))
  return r.stdout
 def data(self):
  return json.loads((self.folder/'.review/current.json').read_text())
 def setUp(self):
  tmp=tempfile.TemporaryDirectory()
  self.addCleanup(tmp.cleanup)
  self.root=Path(tmp.name)
  self.folder=self.root/'项目一'
  self.orig=self.root/'S01-start.png'
  self.orig.write_bytes(b'fixture 1')
  self.runcli('init','</script><script>alert(1)</script>')
  self.runcli('add',self.orig)
 def report(self,note='Retake',state='changes',project=None,filename=None):
  d=self.data()
  v=d['shots']['S01']['versions'][-1]
  rows=[dict(id='S01',version=v['n'],sha=v['sha'],key=uuid.uuid4().hex,text=note,state=state,marks=[],
             parents=[x['key'] for x in v['events']])]
  q=dict(project=project or d['project'],schema=1,items=rows,batch=uuid.uuid4().hex)
  f=self.root/(filename or (q['batch']+'.md'))
  f.write_text('# R\n\n~~~frame-review\n'+json.dumps(q)+'\n~~~\n')
  return f
 def test_repeat_conflicts_approval(self):
  self.runcli('import',self.report(project=uuid.uuid4().hex),ok=False)
  self.assertEqual(len(self.data()['imports']),0)
  old=self.report()
  a=self.report('OK','approved')
  self.runcli('import',a)
  self.runcli('import',a)
  self.runcli('import',old,ok=False)
  self.assertEqual(json.loads(self.runcli('status'))['approved'],1)
  self.orig.write_bytes(b'changed')
  args=['update','S01',self.orig,'--base','1','--note','lighting']
  self.runcli(*args,ok=False)
  self.runcli(*args,'--reopen')
  self.assertEqual(json.loads(self.runcli('status'))['reviewer'],1)
  self.runcli(*args,'--reopen',ok=False)
  self.runcli('update','S01',self.orig,'--base','2','--note','same file',ok=False)
  self.assertEqual(self.data()['round'],2)
 def test_multi_round_migration(self):
  self.runcli('init','overwrite',ok=False)
  self.runcli('add',self.orig,ok=False)
  self.assertNotIn('</script><script>alert(1)',(self.folder/'review.html').read_text())
  self.runcli('import',self.report('A'*900))
  self.assertTrue(json.loads(self.runcli('tasks'))['items'][0]['more'])
  self.assertEqual(len(json.loads(self.runcli('tasks','--id','S01'))['items'][0]['feedback']),900)
  late=self.report()
  for idx in [1,2,3]:
   self.orig.write_bytes(('another %d'%idx).encode())
   self.runcli('update','S01',self.orig,'--base',idx,'--note','retry')
   self.assertEqual(json.loads(self.runcli('tasks'))['total'],0)
   self.runcli('import',self.report('next'))
  self.runcli('import',late,ok=False)
  self.assertEqual(self.data()['round'],4)
  self.assertEqual(json.loads(self.runcli('tasks'))['items'][0]['base'],4)
  before=self.folder
  self.folder=self.root/'elsewhere'
  before.rename(self.folder)
  self.assertNotIn(str(before),(self.folder/'review.html').read_text())
  self.runcli('check')
  v=self.data()['shots']['S01']['versions'][0]
  self.assertEqual((self.folder/v['path']).read_bytes(),b'fixture 1')
  (self.folder/v['path']).write_bytes(b'tampered')
  self.runcli('check',ok=False)
 def test_inbox(self):
  file=self.report('first')
  shutil.copy(file,self.folder/'Review-A.md')
  self.assertEqual(json.loads(self.runcli('status'))['inboxCount'],1)
  self.runcli('import')
  self.assertEqual(json.loads(self.runcli('status'))['inboxCount'],0)
  shutil.copy(self.report('revised'),self.folder/'reviews'/'second.md')
  self.runcli('import')
  self.assertEqual(json.loads(self.runcli('tasks'))['items'][0]['feedback'],'revised')
  self.runcli('check')
 def test_conflict(self):
  first=self.report('left');other=self.report('right')
  self.runcli('import',first)
  self.runcli('import',other,ok=False)
  self.assertEqual(json.loads(self.runcli('tasks'))['total'],0)
  self.assertEqual(json.loads(self.runcli('status'))['conflicts'],['S01'])
  self.runcli('import',self.report('reviewed again'))
  self.assertEqual(json.loads(self.runcli('tasks'))['total'],1)
  self.assertNotIn('conflicts',json.loads(self.runcli('status')))
 def test_long(self):
  pool=self.root/'large';pool.mkdir()
  for i in range(2,121):(pool/f'S{i:02}.jpg').write_bytes(str(i).encode())
  self.runcli('add',pool)
  self.assertEqual(json.loads(self.runcli('status'))['total'],120)
  self.assertLess(len(self.runcli('status')),300)
  self.runcli('check')
if __name__=='__main__':unittest.main(verbosity=2)
