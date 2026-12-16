from collections import OrderedDict, deque
import os
from jobs import feed, change, dock, avatar
import payments
from access import account, digest, Demos, LANDING, entry
from html import escape
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, HTTPServer
import re
import secrets
from urllib.parse import parse_qs
from database import ROOT, connect, seed, sqlite3, time


def screen(db, path, user):
    if not user:
        return entry(db,path) if path in ('/signup','/login','/explore') else LANDING
    if not user['level']:
        return entry(db,'/choose-role')
    if (path=='/ratings' and user['role']!='worker') or (path.partition('?')[0]=='/reviews' and user['role']!='contractor'):
        raise ValueError('This page belongs to the other account type.')
    if path.startswith(('/chat','/worker/','/my-jobs','/settings')) or path in ('/ratings','/add-job','/reviews'):
        return feed(db,user,path)
    return f"<small>Hi, {escape(user['name'].split()[0])} · {user['role'].title()}</small>" + feed(db,user,path)


class SabiServer(HTTPServer):
    def limited(self, key, now, limit):
        queue = self.requests.pop(key,deque())
        while queue and queue[0] <= now-60:
            queue.popleft()
        if len(self.requests)>=4096:
            self.requests.popitem(last=False)
        self.requests[key] = queue
        if len(queue)>=limit:
            return True
        queue.append(now)
        return False

    def server_close(self):
        if hasattr(self,'demos'):
            self.demos.close()
        super().server_close()


class App(BaseHTTPRequestHandler):
    timeout = 12

    def sign_in(self, token, user, data, now):
        db = self.server.db
        sid = secrets.token_urlsafe(32)
        target = '/'
        if self.path=='/demo':
            if user and token not in self.server.demos.sessions:
                raise ValueError('Sign out before opening a demo.')
            back = data.get('back',[''])[0]
            if user and re.fullmatch(r'/my-jobs|/chats|/chat/[0-9]+',back):
                target = back
            self.server.demos.enter(token,digest(sid),data.get('role',[''])[0],now)
            with db:
                db.execute('DELETE FROM sessions WHERE token=?',(token,))
        else:
            with db:
                db.execute('DELETE FROM sessions WHERE token=? OR expires<=?',(token,now))
                if self.path=='/logout':
                    sid = ''
                else:
                    uid = account(db,self.path,data,user)
                    db.execute('INSERT INTO sessions VALUES(NULL,?,?,?)',(uid,digest(sid),now+86400))
            self.server.demos.discard(token)
        secure = '; Secure' if self.server.origin.startswith('https://') else ''
        expiry = '' if sid else '; Max-Age=0'
        self.send_response(303)
        self.send_header('Set-Cookie',f'sid={sid}; HttpOnly; SameSite=Lax; Path=/{secure}{expiry}')
        self.send_header('Location',target)
        self.end_headers()

    def handle_page(self):
        assets = {'/assets/haptics.js':'text/javascript; charset=utf-8',
                  '/assets/novac.png':'image/png','/assets/area-map.svg':'image/svg+xml',
                  '/assets/dm-sans.woff2':'font/woff2','/assets/dm-sans-OFL.txt':'text/plain'}
        if self.command == 'GET' and self.path in assets:
            content = (ROOT / self.path[1:]).read_bytes()
            self.send_response(200)
            self.send_header('Content-Type', assets[self.path])
            self.send_header('Content-Length', str(len(content)))
            self.send_header('Cache-Control', 'public, max-age=86400')
            self.end_headers()
            self.wfile.write(content)
            return
        db = self.server.db
        now = int(time.time())
        cookies = SimpleCookie(self.headers.get('Cookie',''))
        token = digest(cookies['sid'].value if 'sid' in cookies else '')
        demo = self.server.demos.lookup(token,now)
        if demo:
            db,user = demo
        else:
            user = db.execute("""SELECT users.* FROM sessions JOIN users ON users.id=user_id
                WHERE token=? AND expires>? AND password IS NOT NULL AND role IN ('student','contractor','worker')""",
                (token,now)).fetchone()
        status = 200
        data = {}
        route = self.path.partition('?')[0]
        if self.command=='GET' and route in ('/signup','/login','/explore'):
            self.path = route
        try:
            if self.command == 'POST':
                if self.headers.get('Origin') != self.server.origin:
                    return self.send_error(403)
                length = int(self.headers.get('Content-Length','0'))
                if not 0 <= length <= 8192:
                    return self.send_error(413)
                data = parse_qs(self.rfile.read(length).decode(),max_num_fields=60)
                auth = self.path in ('/login','/signup')
                if auth:
                    email = data.get('email',[''])[0].strip().lower()
                    if self.server.limited(('email',digest(email)),now,10):
                        return self.send_error(429)
                key = token if user and not auth else self.client_address[0]
                if self.server.limited((auth,key),now,60 if auth else 120):
                    return self.send_error(429)
                if self.path in ('/login','/signup','/logout','/choose-role','/demo'):
                    return self.sign_in(token,user,data,now)
                if not user or not user['level']:
                    return self.send_error(403)
                if user and re.fullmatch('/pay/[0-9]+',self.path):
                    if user['role']!='contractor':
                        return self.send_error(403)
                    target = payments.payment(db,self.server.provider,user,self.path[5:],data.get('action',[''])[0],
                                              self.server.server_port,origin=self.server.origin)
                    self.send_response(303)
                    self.send_header('Location',target)
                    self.end_headers()
                    return
                if user and (self.path in ('/my-pin','/job-view','/pin','/arrival','/tip','/settings','/start','/location','/pricing','/ratings','/add-job','/complete') or self.path.startswith('/chat/')):
                    with db:
                        target = change(db,self.path,user,data)
                    self.send_response(303)
                    self.send_header('Location',target)
                    self.end_headers()
                    return
                return self.send_error(404)
            if self.path.partition('?')[0]=='/payment-return':
                body = '<h2>Back from Novac</h2><a class=cta href=/my-jobs>Open My jobs to verify payment</a>'
            elif user and re.fullmatch(r'/pay/[0-9]+(?:\?unconfirmed)?',self.path):
                body = payments.checkout(db,user,self.path[5:].partition('?')[0],bool(self.server.provider),'?' in self.path)
            else:
                body = screen(db,self.path,user)
        except (ValueError, sqlite3.IntegrityError) as error:
            status = 400
            message = str(error) if type(error)==ValueError else 'Email, phone or matric number already registered.'
            if not user and self.path in ('/login','/signup'):
                body = entry(db,self.path,data,message)
            else:
                body = f'<h2>{escape(message)}</h2><a href="/">Back to home</a>'
        nav = '<a href=/login>Sign in →</a>'
        if self.path=='/login':
            nav = '<a href=/signup>Get started →</a>'
        if user:
            swap = ''
            if demo:
                other = 'worker' if user['role']=='contractor' else 'contractor'
                swap = f'''<form class=swap method=post action=/demo>
                <input type=hidden name=back value="{escape(route)}">
                <button name=role value={other} aria-label="Switch to {other}">⇄ {other.title()}</button></form>'''
            nav = f'''{swap}<details class=account><summary aria-label="User menu">{avatar(user['id'])}</summary>
            <div><strong>{escape(user['name'])}</strong><a href=/settings>Settings</a>
            <form method=post action=/logout><button>{"Exit demo" if demo else "Sign out"}</button></form></div></details>'''
        css = ''.join((ROOT/name).read_text(encoding='utf8') for name in
                      ('style.css','dashboard.css','workspace.css','glass.css','entry.css'))
        if user and user['theme']!='auto':
            css = css.replace('@media(prefers-color-scheme:dark)','@media all' if user['theme']=='dark' else '@media not all')
        page = f"""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1">
        <link rel="preload" href="/assets/dm-sans.woff2" as="font" type="font/woff2" crossorigin>
        <script defer src="/assets/haptics.js"></script>
        <title>Sabi • OAU</title><style>{css}</style>
        <main class="{'market' if user else 'guest'}"><nav><a href=/>✳ Sabi</a>{nav}</nav>{body}
        <footer>Payments powered by <img src="/assets/novac.png" width="80" height="14" alt="Novac"></footer>
        {dock(self.path,user) if user and user['level'] else ''}</main></html>""".encode()
        self.send_response(status)
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; font-src 'self'; img-src 'self' data:; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(page)

    do_GET = do_POST = handle_page


def server(port=8000, path=ROOT/'sabi.db', origin=None, *, hosted=False):
    if hosted and not origin:
        raise ValueError('Hosted previews require an HTTPS origin.')
    httpd = SabiServer(('0.0.0.0' if hosted else '127.0.0.1',port),App)
    httpd.requests = OrderedDict()
    httpd.demos = Demos()
    httpd.origin = f'http://127.0.0.1:{httpd.server_port}'
    if origin:
        if not re.fullmatch(r'https://[a-zA-Z0-9.-]+(?::[0-9]{1,5})?',origin):
            raise ValueError('Use an HTTPS origin without a trailing slash.')
        httpd.origin = origin
    httpd.provider = payments.configured()
    httpd.db = connect(path)
    seed(httpd.db,samples=False)
    return httpd


if __name__ == '__main__':
    hosted = os.getenv('RENDER') == 'true'
    server(port=int(os.environ.get('PORT','10000')) if hosted else 8000,
           path=os.getenv('SABI_DB') or ROOT/'sabi.db',
           origin=os.getenv('SABI_ORIGIN') or os.getenv('RENDER_EXTERNAL_URL'),
           hosted=hosted).serve_forever()
