import unittest
from threading import Thread
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPCookieProcessor

from app import server
from access import account, Demos
from database import connect, seed


class AccessTest(unittest.TestCase):
    def check_site(self, scenario):
        site = server(0, ':memory:')
        errors = []

        def browser():
            client = build_opener(HTTPCookieProcessor())
            client.addheaders = [('Origin', site.origin)]

            def visit(path, **data):
                with client.open(site.origin + path, urlencode(data).encode() if data else None,
                                 timeout=5) as response:
                    return response.read().decode()

            return visit

        def run():
            try:
                scenario(browser(),browser())
            except Exception as exc:
                errors.append(exc)
            finally:
                site.shutdown()

        worker = Thread(target=run)
        worker.start()
        site.serve_forever(.02)
        worker.join()
        site.server_close()
        site.db.close()
        if errors:
            raise errors[0]

    def test_demo_isolation_and_exit(self):
        def scenario(a,b):
            home = a('/')
            self.assertNotIn('TEST MODE',home)
            self.assertIn('Explore Sabi',home)
            self.assertNotIn('Admin',a('/explore'))
            for invalid in (dict(role='admin'),dict(id=41),dict(role='student')):
                with self.assertRaises(HTTPError):
                    a('/demo',**invalid)
            a('/demo',role='worker')
            a('/chat/2',action='send',body='Only in my demo')
            switched = a('/demo',role='contractor',back='/chat/2')
            self.assertIn('Only in my demo',switched)
            self.assertIn('Switch to worker',switched)
            b('/demo',role='contractor')
            self.assertNotIn('Only in my demo',b('/chat/2'))
            a('/logout',out=1)
            a('/demo',role='worker')
            self.assertNotIn('Only in my demo',a('/chat/2'))
        self.check_site(scenario)

    def test_personal_roles_and_sign_in(self):
        def scenario(client,worker):
            credentials = dict(email='worker@example.org',password='a long passphrase')
            registration = dict(**credentials,name='Kemi',matric='CMP/101',zone=2)
            with self.assertRaises(HTTPError):
                worker('/signup',role='admin',**registration)
            home = worker('/signup',role='worker',**registration)
            self.assertIn('Jobs around Ife',home)
            self.assertNotIn('Tomi Adeyemi',home)
            self.assertNotIn('Switch to contractor',home)
            job = dict(title='Bring a blue folder',zone=2,category=1,hours=2,mode='flex')
            for path,fields in [('/add-job',job),('/add-job',{}),('/choose-role',dict(role='contractor')),
                                ('/demo',dict(role='contractor')),('/reviews',{})]:
                with self.assertRaises(HTTPError):
                    worker(path,**fields)
            client('/signup',role='contractor',email='client@example.org',password='another password',
                   name='Tola',matric='CMP/102',zone=2)
            client('/add-job',**job)
            with self.assertRaises(HTTPError):
                client('/start',task=1)
            self.assertIn(job['title'],worker('/'))
            worker('/start',task=1)
            worker('/chat/1',action='send',body='I can collect it')
            self.assertIn('I can collect it',client('/chats'))
            worker('/logout',out=1)
            with self.assertRaises(HTTPError):
                worker('/login',email=credentials['email'],password='wrong password')
            self.assertIn('Hi, Kemi · Worker',worker('/login',role='contractor',**credentials))
            self.assertIn('I can collect it',worker('/chats'))
        self.check_site(scenario)

    def test_old_accounts_and_demo_expiry(self):
        db = connect(':memory:')
        self.addCleanup(db.close)
        seed(db)
        db.execute("INSERT INTO sessions VALUES(NULL,41,'old',9999999999)")
        db.execute("UPDATE users SET level=0,password='test' WHERE id=3")
        seed(db,samples=False)
        self.assertFalse(db.execute('SELECT * FROM sessions').fetchall())
        user = db.execute('SELECT * FROM users WHERE id=3').fetchone()
        self.assertEqual(account(db,'/choose-role',{'role':['worker']},user),3)
        user = db.execute('SELECT * FROM users WHERE id=3').fetchone()
        self.assertEqual(user['level'],2)
        with self.assertRaises(ValueError):
            account(db,'/choose-role',{'role':['contractor']},user)
        demos = Demos()
        demos.enter('','visit','worker',0)
        self.assertIsNone(demos.lookup('visit',3601))
        self.assertFalse(demos.sessions)

