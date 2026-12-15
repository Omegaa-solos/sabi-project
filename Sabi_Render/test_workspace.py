import unittest

from database import connect, seed
from jobs import change, feed


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        self.db = connect(':memory:')
        self.addCleanup(self.db.close)
        seed(self.db)
        self.client, self.worker, self.other = self.db.execute(
            'SELECT * FROM users WHERE id IN (1,2,3) ORDER BY id').fetchall()

    def post(self, user, path, **kwargs):
        with self.db:
            return change(self.db,path,user,{k:[str(v)] for k,v in kwargs.items()})

    def test_personal_view(self):
        back = '/my-jobs?paid'
        self.assertEqual(back,self.post(self.worker,'/job-view',layout='grid',
                        density='compact',ordering='title',back=back))
        for path in ('/',back):
            self.assertIn('job-stack grid compact',feed(self.db,self.worker,path))
            self.assertIn('job-stack list regular',feed(self.db,self.client,path))
        html = feed(self.db,self.worker,'/')
        self.assertLess(html.index('Collect a parcel'),html.index('Print 20 pages'))
        with self.assertRaises(ValueError):
            self.post(self.worker,'/job-view',layout='unknown',density='roomy',ordering='area')

    def test_private_meeting_point(self):
        self.post(self.client,'/add-job',title='Pick up notebooks',category=4,zone=2,
                  hours=6,mode='fixed',price=1200,meeting='North gate',cell=5,
                  description='Two <blue> notebooks',maps='https://maps.app.goo.gl/Test123')
        task = self.db.execute('SELECT max(id) FROM tasks').fetchone()[0]
        public = feed(self.db,self.worker,'/')
        self.assertIn('Two &lt;blue&gt; notebooks',public)
        self.assertNotIn('North gate',public)
        self.assertNotIn('Test123',public)
        self.assertIn('North gate',feed(self.db,self.client,'/my-jobs'))
        with self.assertRaises(ValueError):
            self.post(self.worker,'/pin',task=task,cell=9)
        with self.assertRaises(ValueError):
            self.post(self.client,'/pin',task=task,maps='https://example.com/')
        chat = self.post(self.worker,'/start',task=task)
        other_chat = self.post(self.other,'/start',task=task)
        self.assertNotIn('North gate',feed(self.db,self.worker,chat))
        offer = self.db.execute('SELECT min(id) FROM posts').fetchone()[0]
        self.post(self.worker,chat,action='accept',offer=offer)
        self.assertIn('North gate',feed(self.db,self.worker,chat))
        self.assertNotIn('North gate',feed(self.db,self.other,other_chat))
        self.assertIn('Test123',feed(self.db,self.worker,'/my-jobs'))
        self.post(self.client,'/pin',task=task,meeting='East gate',cell=9)
        self.assertIn('East gate',feed(self.db,self.worker,chat))
        code = self.db.execute('SELECT arrival_code FROM tasks WHERE id=?',(task,)).fetchone()[0]
        self.post(self.worker,'/arrival',task=task,code=code)
        with self.assertRaises(ValueError):
            self.post(self.client,'/pin',task=task,cell=10)

    def test_chat_search_and_privacy(self):
        chat = self.post(self.worker,'/start',task=1)
        self.post(self.worker,chat,action='send',body='Meet <here>')
        self.assertIn('Meet &lt;here&gt;',feed(self.db,self.client,'/chats?q=print'))
        self.assertNotIn('Meet &lt;here&gt;',feed(self.db,self.client,'/chats?q=laundry'))
        self.assertNotIn('Meet &lt;here&gt;',feed(self.db,self.other,'/chats'))
        with self.assertRaises(ValueError):
            feed(self.db,self.other,chat)

    def test_personal_pin_is_private_and_separate(self):
        self.post(self.client,'/pin',task=1,meeting='Job gate',cell=4)
        target = self.post(self.client,'/my-pin',zone=2,filtered=1,show='active',point=0)
        self.assertEqual(target,'/?zone=2&show=active&map=open#area-map')
        user = self.db.execute('SELECT * FROM users WHERE id=1').fetchone()
        html = feed(self.db,user,target.partition('#')[0])
        self.assertIn('My location · Moremi',html)
        self.assertIn('Your pin is saved',html)
        self.assertIn('Your pin at column 1, row 1',html)
        self.assertNotIn('Your pin is saved',feed(self.db,self.worker,'/'))
        self.post(self.client,'/my-pin',zone=2,move='west')
        self.post(self.client,'/my-pin',zone=2,move='south')
        self.assertIn('Your pin at column 1, row 2',feed(self.db,user,'/'))
        for invalid in ({'zone':2,'point':275},{'zone':2,'point':-1},{'zone':999,'point':15}):
            with self.assertRaises(ValueError):
                self.post(self.client,'/my-pin',**invalid)
        self.post(self.worker,'/my-pin',zone=2,move='clear')
        self.assertIn('Your pin is saved',feed(self.db,user,'/'))
        self.post(self.client,'/my-pin',zone=2,move='clear')
        self.assertNotIn('Your pin is saved',feed(self.db,user,'/'))
        self.assertEqual(self.db.execute('SELECT map_cell FROM tasks WHERE id=1').fetchone()[0],4)
