"""Test-only Novac hosted collections. Never take card data in Sabi."""
import json
import os
import secrets
from decimal import Decimal
from html import escape
from http.client import HTTPSConnection, HTTPException
from urllib.parse import urlsplit


class Novac:
    def __init__(self):
        self.public = os.getenv('NEXT_PUBLIC_NOVAC_PUBLIC_KEY_TEST','').strip()
        self.secret = os.getenv('NOVAC_SECRET_KEY_TEST','').strip()
        if (os.getenv('NOVAC_ENV','test') != 'test' or
                os.getenv('NOVAC_BASE_URL','https://api.novacpayment.com').rstrip('/') != 'https://api.novacpayment.com' or
                os.getenv('ESCROW_MODE','ledger_hold') != 'ledger_hold' or
                os.getenv('PAYMENT_PROVIDER','novac') != 'novac'):
            raise RuntimeError('Local Sabi supports only Novac test checkout with ledger_hold.')
        if not (self.public.startswith('nc_testpk_') and self.secret.startswith('nc_testsk_')):
            raise RuntimeError('Configure both Novac TEST keys before enabling payments.')

    def request(self, path, key, payload=None):
        conn = HTTPSConnection('api.novacpayment.com',timeout=10)
        try:
            conn.request('POST' if payload else 'GET',path,json.dumps(payload) if payload else None,
                         {'Authorization':'Bearer '+key,'Content-Type':'application/json'})
            res = conn.getresponse()
            if 200 <= res.status < 300:
                result = json.loads(res.read(262144),parse_float=Decimal)
                if isinstance(result,dict) and result.get('status') is True and isinstance(result.get('data'),dict):
                    return result['data']
        except (OSError,HTTPException,ValueError,RecursionError):
            pass
        finally:
            conn.close()
        raise ValueError('Novac could not confirm the request. Check payment status in My jobs.')

    def create(self,order,user,callback):
        first,_,last = user['name'].partition(' ')
        return self.request('/api/v1/initiate',self.public,{
            'transactionReference':order['reference'],'amount':order['amount']//100,
            'currency':'NGN','redirectUrl':callback,
            'checkoutCustomerData':{'email':user['email'],'firstName':first,'lastName':last}})

    def verify(self,ref):
        return self.request('/api/v1/checkout/'+ref+'/verify',self.secret)


def configured():
    if any(os.getenv(k) for k in ('PAYMENT_PROVIDER','NOVAC_ENV','NOVAC_SECRET_KEY_TEST',
                                   'NEXT_PUBLIC_NOVAC_PUBLIC_KEY_TEST','NOVAC_SECRET_KEY_LIVE')):
        return Novac()
    return None


def record(db,order,kind,debit,credit,amount):
    if not amount:
        return
    tx = db.execute('INSERT INTO escrow_transactions(order_id,kind,amount,reference) VALUES(?,?,?,?)',
                    (order['id'],kind,amount,order['reference']+'-'+kind)).lastrowid
    db.execute('INSERT INTO ledger_entries VALUES(NULL,?,?,?,?,unixepoch())',(tx,debit,credit,amount))


def release(db,uid,task):
    order = db.execute("""SELECT * FROM orders WHERE client=? AND task_id=? AND status='FUNDED'
        AND reference LIKE 'SABI%'""",(uid,task)).fetchone()
    if not order or not db.execute("UPDATE tasks SET status='RELEASED' WHERE id=? AND status='FUNDED'",(task,)).rowcount:
        raise ValueError('Only the contractor can release a verified payment.')
    total = order['amount']
    base = total - db.execute('SELECT tip FROM tasks WHERE id=?',(task,)).fetchone()[0]
    fee, pool = base*8//100,base//100
    record(db,order,'fee','held','fees',fee)
    record(db,order,'insurance','held','insurance',pool)
    record(db,order,'release','held',f"worker-{order['provider']}",total-fee-pool)
    db.execute("UPDATE orders SET status='RELEASED' WHERE id=?",(order['id'],))
    return '/reviews'


def payment(db,provider,user,task,action,port,*,origin=None):
    if not provider:
        raise ValueError('Novac test keys are missing. Checkout is disabled.')
    uid = user['id']
    with db:
        row = db.execute("""SELECT * FROM tasks WHERE id=? AND client=? AND provider<>client
            AND status IN ('AGREED','PENDING_PAYMENT') AND agreed>0""",(task,uid)).fetchone()
        if not row or row['agreed']%100 or (row['status']=='AGREED' and not row['arrived']):
            raise ValueError('No payable job found.')
        if row['status']=='AGREED' and action=='start':
            ref = 'SABI'+secrets.token_hex(14)
            db.execute("""INSERT INTO orders(client,provider,task_id,amount,status,reference,currency)
                VALUES(?,?,?,?,'PENDING_PAYMENT',?,'NGN')""",(uid,row['provider'],task,row['agreed']+row['tip'],ref))
            db.execute("UPDATE tasks SET status='PENDING_PAYMENT' WHERE id=?",(task,))
        order = db.execute("""SELECT * FROM orders WHERE task_id=? AND client=? AND status='PENDING_PAYMENT'
            AND reference LIKE 'SABI%'""",(task,uid)).fetchone()
    if not order or order['flagged']:
        raise ValueError('Payment requires review.')
    ref = order['reference']
    if action=='start':
        if not order['checkout']:
            callback = (origin or f'http://127.0.0.1:{port}') + '/payment-return'
            data = provider.create(order,user,callback)
            url = data.get('paymentRedirectUrl')
            if (data.get('transactionReference')!=ref or data.get('amount')!=order['amount']//100
                    or not isinstance(url,str) or not url.startswith('https://checkout.novacpayment.com/')
                    or urlsplit(url).netloc!='checkout.novacpayment.com'):
                raise ValueError('Invalid checkout response. Check payment status.')
            with db:
                db.execute('UPDATE orders SET checkout=? WHERE id=?',(url,order['id']))
    elif action=='verify':
        data = provider.verify(ref)
        if data.get('status')=='successful':
            valid = (data.get('transactionReference')==ref and data.get('currency')=='NGN'
                     and data.get('domain')=='test' and type(data.get('amount')) in (int,Decimal)
                     and data['amount']==Decimal(order['amount'])/100)
            with db:
                if not valid:
                    db.execute('UPDATE orders SET flagged=1 WHERE id=?',(order['id'],))
                elif db.execute("UPDATE orders SET status='FUNDED' WHERE id=? AND status='PENDING_PAYMENT'",(order['id'],)).rowcount:
                    db.execute("UPDATE tasks SET status='FUNDED' WHERE id=?",(task,))
                    record(db,order,'collection','novac','held',order['amount'])
        else:
            return f'/pay/{task}?unconfirmed'
    return f'/pay/{task}'


def checkout(db,user,task,enabled,unconfirmed):
    row = db.execute("""SELECT t.title,t.status,t.agreed,t.arrived,t.tip,o.checkout,o.flagged FROM tasks t
        LEFT JOIN orders o ON o.task_id=t.id AND o.reference LIKE 'SABI%'
        WHERE t.id=? AND t.client=? AND t.agreed>0""",(task,user['id'])).fetchone()
    if not row:
        raise ValueError('Payment unavailable.')
    if row['status']=='AGREED' and not row['arrived']:
        return '<h2>Verify arrival first</h2><a href="/my-jobs">Get your code in My jobs →</a>'
    amount = row['agreed']//100
    tip = row['tip']//100
    html = f"""<div class=job><small>Novac · Sandbox</small><h2>{escape(row['title'])}</h2>
        <h2>₦{amount+tip:,}</h2>Job ₦{amount:,} · Tip ₦{tip:,}<br>Platform fee · 8%<br>Insurance · 1%<br>Worker receives ₦{(amount*91+tip*100)/100:,.2f}
        <h3>{row['status'].replace('_',' ').title()}</h3>"""
    if row['flagged']:
        html += 'Verification mismatch. Payment blocked for review.'
    elif row['status']=='FUNDED':
        html = '<div class=success><span>✓</span><h2>Payment successful</h2></div>'+html
        html += f"""Funds held. Only confirm after the work is done.
        <form method=post action=/complete><button name=task value="{task}">Confirm completion & release</button></form>"""
    elif row['status'] in ('AGREED','PENDING_PAYMENT'):
        if not enabled:
            html += '<div>Test checkout is unavailable on this preview.</div>'
        else:
            if unconfirmed:
                html += 'Payment not confirmed. Check Novac before retrying.'
            if row['checkout']:
                html += f"""<a class=cta rel=noreferrer href="{escape(row['checkout'])}">Open Novac checkout ↗</a>"""
            else:
                html += f'<form method=post action=/pay/{task}><button name=action value=start>Start Novac checkout</button></form>'
            if row['status']=='PENDING_PAYMENT':
                html += f'<form method=post action=/pay/{task}><button name=action value=verify>Verify payment</button></form>'
    return html+'</div>'
