"""Personal accounts and short-lived, independent Sabi walkthroughs."""
from collections import OrderedDict
from hashlib import pbkdf2_hmac, sha256
from html import escape
import re
import secrets

from database import SKILLS, connect, seed

LEVELS = {'contractor': 1, 'worker': 2}


def digest(value):
    return sha256(value.encode()).hexdigest()


def password_hash(password, salt):
    return pbkdf2_hmac('sha256', password.encode(), salt.encode(), 600000).hex()


def account(db, path, data, user):
    get = lambda key: data.get(key, [''])[0].strip()
    email = get('email').lower()
    password = data.get('password',[''])[0]
    if path == '/login':
        row = db.execute("""SELECT id,password FROM users WHERE email=? AND password IS NOT NULL
                            AND role IN ('student','contractor','worker')""",(email,)).fetchone()
        salt, saved = row['password'].split('.') if row else ('missing', '0'*64)
        if secrets.compare_digest(saved,password_hash(password,salt)) and row:
            return row['id']
        raise ValueError('Check your email and password.')
    role = get('role')
    if role not in LEVELS:
        raise ValueError('Choose Contractor or Worker.')
    if path == '/choose-role' and user and user['role']=='student' and not user['level']:
        db.execute('UPDATE users SET role=?,level=? WHERE id=?',(role,LEVELS[role],user['id']))
        return user['id']
    if path == '/signup':
        matric = get('matric').upper()
        if len(email)>254 or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email) or not 10 <= len(password) <= 128:
            raise ValueError('Use a valid email and a password of 10–128 characters.')
        if not re.fullmatch('[A-Z0-9/-]{5,24}',matric) or not 2 <= len(get('name')) <= 50:
            raise ValueError('Check your name and matric number.')
        skills = [s for s in SKILLS if role=='worker' and s in data.get('skill',[])]
        if not db.execute('SELECT id FROM zones WHERE id=?',(get('zone'),)).fetchone():
            raise ValueError('Choose your area in Ile-Ife.')
        salt = secrets.token_hex(16)
        uid = db.execute("""INSERT INTO users(name,email,matric,password,role,level,zone_id)
                           VALUES(?,?,?,?,?,?,?)""",(get('name'),email,matric,salt+'.'+password_hash(password,salt),
                                                     role,LEVELS[role],get('zone'))).lastrowid
        db.execute("INSERT INTO profiles VALUES(NULL,?,'',?)",(uid,', '.join(skills)))
        db.execute('INSERT INTO wallets VALUES(NULL,?,?)',(uid,f'student-{uid}'))
        return uid
    raise ValueError('Sign in and try again.')


def sample_workspace():
    db = connect(':memory:')
    seed(db)
    with db:
        db.execute("UPDATE users SET role='contractor' WHERE id=1")
        db.execute("UPDATE users SET role='worker' WHERE id=2")
        for task, lines in [
            (62, [(1,'The laundry is ready for pickup at Awolowo Hall.'),
                  (2,'Got it. I’ll meet you by the porter’s desk.'),
                  (1,'Everything arrived safely. Thank you!')]),
            (13, [(1,'Could you pick up jollof rice and chicken from New Buka?'),
                  (2,'Yes, I’m heading there now. Can I deliver it in 20 minutes?'),
                  (1,'That works. How much for delivery?')])]:
            chat = db.execute('INSERT INTO chats(task,runner) VALUES(?,2)', (task,)).lastrowid
            for index,(author,body) in enumerate(lines):
                db.execute('INSERT INTO posts(chat,author,body,created) VALUES(?,?,?,unixepoch()-?)',
                           (chat,author,body,(3600 if task==62 else 300)-index*60))
    return db


class Demos:
    """One SQLite workspace per browser, discarded on exit, idle expiry or eviction."""
    def __init__(self):
        self.sessions = OrderedDict()

    def discard(self, token):
        session = self.sessions.pop(token,None)
        if session:
            session[0].close()

    def lookup(self, token, now):
        while self.sessions and next(iter(self.sessions.values()))[2] <= now:
            self.discard(next(iter(self.sessions)))
        if token in self.sessions:
            db, uid, _ = self.sessions.pop(token)
            self.sessions[token] = db,uid,now+3600
            return db,db.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone()

    def enter(self, old, token, role, now):
        if role not in LEVELS:
            raise ValueError('Choose a demo role.')
        if old in self.sessions:
            db = self.sessions.pop(old)[0]
        else:
            if len(self.sessions)>=64:
                self.discard(next(iter(self.sessions)))
            db = sample_workspace()
        self.sessions[token] = db,LEVELS[role],now+3600

    def close(self):
        for token in list(self.sessions):
            self.discard(token)


DEMO_LINK = '<a class=explore href=/explore>Explore Sabi <span>→</span></a>'
LANDING = f"""<article><small>✳ &nbsp; OAU • ILE-IFE</small>
<h1 class="tagline"><span>Sabi it.</span> <span>Get it done.</span> <em>Get paid.</em></h1>
From print runs to paid gigs, find your people on campus.<a class=cta href=/signup>Get started ↗</a></article>
<div class=try>{DEMO_LINK}<small>No account needed</small></div>
<div class=try><a class=explore href="https://drive.google.com/drive/folders/1dQ41j8ITLmzcu2PY4idZlpBlqccpUxEe" target="_blank" rel="noopener noreferrer">Watch demo video <span aria-hidden="true">↗</span></a></div>"""


def roles(worker=False):
    return f"""<fieldset class=roles><legend>How will you use Sabi?</legend>
    <label><input type=radio name=role value=contractor {'checked' if not worker else ''} required>
    <strong>Contractor</strong><small>I need work done</small></label>
    <label><input type=radio name=role value=worker {'checked' if worker else ''}>
    <strong>Worker</strong><small>I want to earn</small></label></fieldset>"""


def entry(db, path, data=None, error=''):
    data = data or {}
    value = lambda key: escape(data.get(key,[''])[0])
    warning = f'<div role=alert>{escape(error)}</div>' if error else ''
    if path == '/explore':
        return f"""<h1>Explore Sabi</h1><form class="entry demos" method=post action=/demo>
        <div>Try both sides of a job. Switch roles anytime in your private demo.</div>
        <button name=role value=contractor>Contractor <span>→</span><small>Post jobs, agree on a price and rate workers</small></button>
        <button name=role value=worker>Worker <span>→</span><small>Find jobs, chat and track your earnings</small></button>
        <div class=switch>Demo data clears when you exit or after an hour of inactivity.</div></form>"""
    if path == '/choose-role':
        return f"""<h1>Choose your role</h1><form class=entry method=post action=/choose-role>
        {warning}{roles()}<small>This choice sets your account type.</small><button>Continue →</button></form>"""
    signup = path == '/signup'
    before = after = ''
    if signup:
        zones = ''.join(f'<option value={i} {"selected" if str(i)==value("zone") else ""}>{escape(z)}</option>'
                        for i,z in db.execute('SELECT * FROM zones'))
        skills = ''.join(f'<label><input type=checkbox name=skill value="{s}" {"checked" if s in data.get("skill",[]) else ""}>{s}</label>' for s in SKILLS)
        before = f"""{roles(value('role')=='worker')}
        <label>Full name<input name=name autocomplete=name value="{value('name')}" minlength=2 maxlength=50 required></label>
        <label>OAU matric number<input name=matric value="{value('matric')}" minlength=5 maxlength=24 required></label>"""
        after = f"""<label>My location<select name=zone required><option value="">Choose an area in Ile-Ife</option>{zones}</select></label>
        <details class=skills><summary>My skills (optional)</summary><section>{skills}</section></details>"""
    switch = ('Already on Sabi? <a href=/login>Sign in</a>' if signup else
              'New to Sabi? <a href=/signup>Create an account</a>')
    return f"""<h1>{'Join Sabi' if signup else 'Welcome back'}</h1><form class=entry method=post action={path}>
    {warning}{before}<label>Email<input type=email name=email autocomplete=username maxlength=254 value="{value('email')}" required></label>
    <label>Password{' · 10+ characters' if signup else ''}<input name=password type=password
    autocomplete="{'new-password' if signup else 'current-password'}" {'minlength=10' if signup else ''} maxlength=128 required></label>
    {after}<button>{'Create account' if signup else 'Sign in'} →</button>
    <div class=switch>{switch}</div></form><div class=try>{DEMO_LINK}</div>"""
