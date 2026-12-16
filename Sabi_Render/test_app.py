from app import server
from threading import Thread
from urllib.request import build_opener, HTTPCookieProcessor
from urllib.parse import urlencode
from urllib.error import HTTPError
import unittest


class Flow(unittest.TestCase):
    def test_accounts(self):
        http = server(0, ':memory:')
        class MockProvider:
            status = 'failed'
            def create(self,order,user,callback):
                return dict(transactionReference=order['reference'],amount=2300,
                            paymentRedirectUrl='https://checkout.novacpayment.com/pay/test')
            def verify(self,ref):
                return dict(transactionReference=ref,amount=2300,currency='NGN',domain='test',status=self.status)
        http.provider = MockProvider()
        base = f'http://127.0.0.1:{http.server_port}'
        browser = build_opener(HTTPCookieProcessor())
        browser.addheaders = [('Origin', base)]
        def run():
            def visit(path, **data):
                payload = urlencode(data).encode() if data else None
                return browser.open(base+path, payload, timeout=5).read().decode()
            try:
                landing = visit('/')
                self.assertIn('Get started', landing)
                self.assertIn('src="/assets/novac.png"', landing)
                self.assertIn('href="/assets/dm-sans.woff2"', landing)
                self.assertIn('defer src="/assets/haptics.js"',landing)
                with browser.open(base+'/assets/haptics.js',timeout=5) as script:
                    self.assertEqual(script.headers.get_content_type(),'text/javascript')
                    self.assertIn(b'navigator.vibrate',script.read())
                with browser.open(base+'/',timeout=5) as home:
                    self.assertIn("script-src 'self'",home.headers['Content-Security-Policy'])
                    self.assertIn("font-src 'self'",home.headers['Content-Security-Policy'])
                with browser.open(base+'/assets/dm-sans.woff2',timeout=5) as font:
                    self.assertEqual(font.headers.get_content_type(),'font/woff2')
                    self.assertEqual(font.read(4),b'wOF2')
                with browser.open(base+'/assets/novac.png',timeout=5) as logo:
                    self.assertEqual(logo.headers.get_content_type(),'image/png')
                    self.assertEqual(logo.read(8),b'\x89PNG\r\n\x1a\n')
                login = dict(email='test@example.org',password='sample passphrase')
                signup = dict(**login,name='Temi',role='contractor',matric='CSC/001',zone=1,skill='Printing')
                self.assertIn('Add a job',visit('/signup',**signup))
                with self.assertRaises(HTTPError):
                    visit('/signup',**signup)
                with self.assertRaises(HTTPError):
                    visit('/verify',phone='08012345678',otp='246810')
                self.assertIn('Get started',visit('/logout',out=1))
                self.assertIn('Hi, Temi',visit('/login',**login))
                visit('/logout',out=1)
                with self.assertRaises(HTTPError):
                    visit('/demo',id=41)
                self.assertIn('Tomi',visit('/demo',role='contractor'))
                visit('/demo',role='worker')
                self.assertIn('Asherifa',visit('/location',zone=9))
                self.assertIn('Negotiable',visit('/start',task=1))
                visit('/chat/3',action='send',body='How many pages?')
                visit('/chat/3',action='offer',price=1500)
                with self.assertRaises(HTTPError):
                    visit('/chat/3',action='accept',offer=8)
                with self.assertRaises(HTTPError):
                    visit('/demo',role='admin')
                visit('/demo',role='contractor')
                self.assertIn('How many pages?',visit('/chat/3'))
                self.assertIn('Agreed price · ₦1,500',visit('/chat/3',action='accept',offer=8))
                self.assertIn('Agreed price · ₦1,500',visit('/chat/3',action='offer',price=2000))
                visit('/demo',role='worker')
                self.assertIn('Agreed price · ₦2,000',visit('/chat/3',action='accept',offer=9))
                self.assertIn('₦2,000',visit('/'))
                self.assertIn('My location · Asherifa',visit('/'))
                with self.assertRaises(HTTPError):
                    visit('/pricing',task=7,mode='flex')
                visit('/demo',role='contractor')
                visit('/pricing',task=7,mode='flex')
                fixed = visit('/pricing',task=7,mode='fixed',price=3100)
                self.assertIn('₦3,100',fixed)
                self.assertIn('Non-negotiable',fixed)
                visit('/demo',role='worker')
                self.assertNotIn('Suggest price',visit('/start',task=7))
                with self.assertRaises(HTTPError):
                    visit('/chat/4',action='offer',price=500)
                self.assertIn('Agreed price · ₦3,100',visit('/chat/4',action='accept',offer=10))
                self.assertIn('★ 5.0',visit('/ratings'))
                self.assertIn('role=navigation',visit('/my-jobs'))
                with self.assertRaises(HTTPError):
                    visit('/ratings',order=4,stars=4)
                visit('/demo',role='contractor')
                self.assertIn('/worker/2',visit('/chat/3'))
                self.assertIn('Delivered the notes',visit('/worker/2'))
                import re
                order = re.search(r'name=order value="(\d+)"',visit('/my-jobs')).group(1)
                visit('/ratings',order=order,stars=4,review='Helpful')
                self.assertIn('★ 4.5',visit('/worker/2'))
                with self.assertRaises(HTTPError) as duplicate:
                    visit('/ratings',order=order,stars=4)
                self.assertEqual(duplicate.exception.code,400)
                contractor = visit('/')
                self.assertIn('Add a job',contractor)
                self.assertIn('All caught up',contractor)
                self.assertNotIn('⌄</summary>',contractor)
                self.assertIn('Post job',visit('/add-job'))
                title = 'Collect textbooks at the library'
                page = visit('/add-job',title=title,zone=2,category=1,hours=6,mode='fixed',price=2300)
                self.assertIn(title,page)
                self.assertNotIn('Jobs around Ife',page)
                worker = visit('/demo',role='worker')
                self.assertIn('Jobs around Ife',worker)
                task = re.search(title+r'.*?name=task value="(\d+)"',worker,re.S).group(1)
                chat = visit('/start',task=task)
                offer = re.search(r'name=offer value="(\d+)"',chat).group(1)
                visit('/chat/5',action='accept',offer=offer)
                with self.assertRaises(HTTPError):
                    visit('/complete',task=task)
                visit('/demo',role='contractor')
                with self.assertRaises(HTTPError):
                    visit('/complete',task=task)
                pay = '/pay/'+task
                with self.assertRaises(HTTPError):
                    visit(pay,action='start')
                code = re.search(r'<strong>(\d{6})</strong>',visit('/chat/5')).group(1)
                visit('/demo',role='worker')
                self.assertNotIn(code,visit('/chat/5'))
                visit('/arrival',task=task,code=code)
                with self.assertRaises(HTTPError):
                    visit('/chat/5',action='offer',price=3500)
                visit('/demo',role='contractor')
                self.assertIn('Open Novac checkout',visit(pay,action='start'))
                self.assertIn('Payment not confirmed',visit(pay,action='verify'))
                http.provider.status = 'successful'
                self.assertIn('Funds held',visit(pay,action='verify'))
                page = visit('/complete',task=task)
                self.assertIn('1 job awaiting your rating',visit('/'))
                order = re.search(r'name=order value="(\d+)"',page).group(1)
                visit('/demo',role='worker')
                self.assertIn(title,visit('/my-jobs?paid'))
                self.assertNotIn(title,visit('/my-jobs?unpaid'))
                self.assertIn('Achievements',visit('/my-jobs?overview'))
                self.assertIn(title,visit('/?show=done'))
                self.assertIn('Appearance',visit('/settings',theme='dark'))
                self.assertNotIn('Rate worker',visit('/my-jobs'))
                with self.assertRaises(HTTPError) as self_rating:
                    visit('/ratings',order=order,stars=5)
                self.assertEqual(self_rating.exception.code,400)
                visit('/demo',role='contractor')
                visit('/ratings',order=order,stars=3)
                self.assertNotIn(title,visit('/reviews'))
            except Exception as exc:
                errors.append(exc)
            finally:
                http.shutdown()
        errors = []
        worker = Thread(target=run)
        worker.start()
        http.serve_forever(0.05)
        worker.join()
        http.server_close()
        http.db.close()
        if errors:
            raise errors[0]
