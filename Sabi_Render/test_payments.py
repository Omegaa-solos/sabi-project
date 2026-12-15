import unittest
from database import connect, seed
from payments import payment, release


class PaymentTest(unittest.TestCase):
    def setUp(self):
        self.db = connect(':memory:')
        self.addCleanup(self.db.close)
        seed(self.db)
        self.db.execute("UPDATE tasks SET agreed=100000,provider=2,status='AGREED',arrived=unixepoch() WHERE id=1")
        self.user = {'id':1}
        self.result = dict(domain='test',amount=1000,currency='NGN',status='successful')
        payment(self.db,self,self.user,1,'start',8000)

    def create(self,order,user,callback):
        self.assertFalse(self.db.in_transaction)
        return dict(transactionReference=order['reference'],amount=1000,
                    paymentRedirectUrl='https://checkout.novacpayment.com/pay/test')

    def verify(self,ref):
        return {'transactionReference':ref,**self.result}

    def test_mismatch(self):
        self.result['amount']=999
        payment(self.db,self,self.user,1,'verify',8000)
        self.assertEqual(self.db.execute('SELECT flagged FROM orders WHERE task_id=1').fetchone()[0],1)
        self.assertRaises(ValueError,release,self.db,1,1)
        self.assertEqual(self.db.execute('SELECT count(*) FROM ledger_entries').fetchone()[0],0)

    def test_release_once(self):
        payment(self.db,self,self.user,1,'verify',8000)
        self.assertRaises(ValueError,payment,self.db,self,self.user,1,'verify',8000)
        self.assertRaises(ValueError,release,self.db,2,1)
        release(self.db,1,1)
        self.assertRaises(ValueError,release,self.db,1,1)
        self.assertEqual(dict(self.db.execute('SELECT credit,amount FROM ledger_entries')),
                         {'held':100000,'fees':8000,'insurance':1000,'worker-2':91000})


class ArrivalTest(unittest.TestCase):
    def test_tip_lock_and_history(self):
        from jobs import change, feed
        db = connect(':memory:')
        self.addCleanup(db.close)
        seed(db)
        client, worker = db.execute('SELECT * FROM users WHERE id IN (1,2) ORDER BY id').fetchall()
        db.execute("UPDATE tasks SET agreed=100000,provider=2,status='AGREED',arrival_code='123456',title='Demo tip job' WHERE id=1")
        data = {'task':['1'],'code':['123456'],'tip':['100']}
        self.assertRaises(ValueError,change,db,'/arrival',client,data)
        self.assertRaises(ValueError,change,db,'/tip',client,data)
        change(db,'/arrival',worker,data)
        change(db,'/tip',client,data)
        self.assertRaises(ValueError,change,db,'/tip',client,data)
        class Provider:
            def create(self,o,user,callback):
                return dict(transactionReference=o['reference'],amount=1100,
                            paymentRedirectUrl='https://checkout.novacpayment.com/pay/test')
            def verify(self,ref):
                return dict(transactionReference=ref,amount=1100,currency='NGN',domain='test',status='successful')
        for action in ('start','verify'):
            payment(db,Provider(),client,1,action,8000)
        release(db,1,1)
        self.assertEqual(db.execute("SELECT amount FROM ledger_entries WHERE credit='worker-2'").fetchone()[0],101000)
        self.assertIn('Demo tip job',feed(db,worker,'/?show=done'))
        db.execute('UPDATE tasks SET completed=unixepoch()-86401 WHERE id=1')
        self.assertNotIn('Demo tip job',feed(db,worker,'/?show=done'))
        self.assertIn('Demo tip job',feed(db,worker,'/my-jobs?history'))
