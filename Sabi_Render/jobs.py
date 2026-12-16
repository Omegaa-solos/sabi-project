import secrets
from dashboard import filters, history, controls, overview
from html import escape
import re
import time
from payments import release
from job_views import arrange, job_info, pin_editor, pin_values, save_view
from personal_map import save_pin
from urllib.parse import parse_qs

PIN = """<svg aria-hidden="true" width="19" height="19" viewBox="0 0 24 24" fill="currentColor"><path fill-rule="evenodd" d="M12 23S3 14 3 10a9 9 0 1 1 18 0c0 4-9 13-9 13ZM12 6a4 4 0 1 0 0 8 4 4 0 1 0 0-8"/></svg>"""


def avatar(uid):
    bg = ('#ffe3a5','#d4caff','#bfe9d9')[uid%3]
    skin = ('#79452f','#a65d39','#673b2e')[uid%3]
    return f"""<svg class=portrait aria-hidden="true" viewBox="0 0 64 64">
    <circle cx="32" cy="32" r="32" fill="{bg}"/>
    <path fill="#164f39" d="M9 54Q32 31 55 54Q32 74 9 54"/>
    <path fill="{skin}" d="M26 38v9q6 7 12 0v-9"/>
    <ellipse cx="32" cy="29" rx="16" ry="19" fill="{skin}"/>
    <path fill="#231d22" d="M16 32Q6 12 23 9Q32 1 43 10Q55 13 48 32L44 21Q30 26 21 19Z"/>
    <circle cx="26" cy="30" r="1.6"/><circle cx="38" cy="30" r="1.6"/>
    <path d="M27 37Q32 42 37 37" stroke="white" stroke-width="2" fill="none"/></svg>"""


def dock(path,user):
    links = [('/', 'Home', 'M3 10 12 3 21 10V21H15V14H9V21H3Z'),
             ('/my-jobs', 'My jobs', 'M3 7H21V20H3ZM8 7V4H16V7M3 12H21M12 11V14'),
             ('/chats', 'Chats', 'M3 21V4H21V17H8ZM8 9H16M8 12H13'),
             ('/ratings', 'Ratings', 'M12 2 15 9 22 9 17 14 18 21 12 18 6 21 7 14 2 9 9 9Z')]
    if user['level']==1:
        links[-1] = ('/reviews','Reviews',links[-1][2])
        links.insert(2,('/add-job','Add job','M12 3V21M3 12H21'))
    current = '/chats' if path.startswith('/chat') else links[-1][0] if path.startswith('/worker/') else path
    if path.startswith('/my-jobs'): current='/my-jobs'
    html = '<div class=dock role=navigation aria-label="Main menu">'
    for url,label,icon in links:
        active = 'aria-current=page' if url==current else ''
        detail = {'/':'M9 21V14H15V21Z','/my-jobs':'M10 11H14V15H10Z','/chats':'M8 9H16M8 12H13'}.get(url)
        if url=='/chats':
            icon=icon.split('M8')[0]
        part = f'<path class=part d="{detail}"/>' if detail else ''
        html += f'<a href="{url}" {active}><svg aria-hidden="true" viewBox="0 0 24 24"><path d="{icon}"/>{part}</svg>{label}</a>'
    return html+'</div>'


def pricing_badge(fixed):
    label = 'Non-negotiable' if fixed else 'Negotiable'
    return f"""<span class=terms><svg aria-hidden="true" viewBox="0 0 24 24">
    <path d="M5 2H14L20 8V22H5ZM14 2V8H20M9 12H16M9 16H14"/></svg>{label}</span>"""


def ratings(db, worker, detail=False, *, summary=''):
    rows = db.execute("""SELECT r.rating,r.body FROM reviews r JOIN orders o ON o.id=r.order_id
        WHERE o.provider=? AND r.recipient=o.provider AND r.user_id=o.client AND o.client<>o.provider
        AND o.status IN ('RELEASED','PAID_OUT') ORDER BY r.id DESC""",(worker,)).fetchall()
    count = len(rows)
    score = f"★ {sum(r[0] for r in rows)/count:.1f} · {count} review{'s' if count!=1 else ''}" if count else 'New worker · No reviews'
    if not detail:
        return f'<a class=score href="/worker/{worker}"><span class=gold>{score}</span> ›</a>'
    person = db.execute("SELECT name FROM users WHERE id=? AND level=2 AND role NOT IN ('admin','archived')",(worker,)).fetchone()
    if not person:
        raise ValueError('Worker unavailable.')
    title = 'My ratings' if summary else 'Worker ratings'
    profile = f"""<div class="job reputation">
    <div class=reviewer>{avatar(int(worker))}<div><small>{title}</small><h2>{escape(person[0])}</h2></div></div>"""
    if not count:
        return profile + '<div class=no-ratings><strong>No reviews yet</strong><br>Contractors can leave a review after a job is paid.</div>' + summary + '</div>'

    scores = [stars for stars,_ in rows]
    average = sum(scores)/count
    bars = ''.join(f'<div role=img aria-label="{n} stars, {scores.count(n)} reviews"><span>{n}</span>'
                   f'<span class=track style="--fill:{scores.count(n)/count:.2%}"></span>{scores.count(n)}</div>'
                   for n in range(5,0,-1))
    profile += f"""<div class=rating-summary>
    <div role=img aria-label="{score}"><strong>{average:.1f}</strong>
    <div class=star-strip style="--fill:{average/5:.2%}">★★★★★</div>
    <small>{count} review{'s' if count!=1 else ''}</small></div>
    <div class=distribution>{bars}</div></div>{summary}
    <h3>Contractor reviews</h3>"""
    for stars,body in rows:
        comment = escape(body.strip()) if body and body.strip() else '<small>Rated without a comment</small>'
        profile += f"""<div class=feedback><span class=star-strip role=img aria-label="{stars} out of 5 stars"
        style="--fill:{stars*20}%">★★★★★</span><div>{comment}</div></div>"""
    return profile + '</div>'


def money(value):
    return f'₦{value//100:,}' if value else 'Negotiable'


def conversation(db, path, uid):
    if not re.fullmatch(r'/chat/[0-9]+', path):
        raise ValueError('Chat unavailable.')
    row = db.execute("""SELECT c.id,c.runner,t.client,t.id task,t.provider,t.status,t.agreed,t.fixed,t.arrived,
        t.title,z.name place, u.name client_name,r.name runner_name
        FROM chats c JOIN tasks t ON t.id=c.task JOIN users u ON u.id=t.client
        JOIN users r ON r.id=c.runner JOIN zones z ON z.id=t.zone_id
        WHERE c.id=? AND ? IN (t.client,c.runner)""",(path.split('/')[-1],uid)).fetchone()
    if not row:
        raise ValueError('Chat unavailable.')
    return row


def change(db, path, user, data):
    uid = user['id']
    if path in ('/add-job','/pricing','/tip','/complete','/ratings','/pin') and user['level']!=1:
        raise ValueError('Only contractors can do that.')
    if path in ('/start','/arrival') and user['level']!=2:
        raise ValueError('Only workers can do that.')
    field = lambda k: data.get(k,[''])[0].strip()
    if path=='/my-pin':
        return save_pin(db,uid,field)
    if path=='/job-view':
        return save_view(db,uid,field)
    if path=='/pin':
        if not db.execute("""UPDATE tasks SET meeting_point=?,map_cell=?,map_url=?
                WHERE id=? AND client=? AND arrived IS NULL AND status IN ('OPEN','AGREED')""",
                (*pin_values(field),field('task'),uid)).rowcount:
            raise ValueError('Only the contractor can set this location before arrival.')
        return '/my-jobs'
    if path=='/settings':
        if field('theme') not in ('auto','light','dark'):
            raise ValueError('Choose a theme.')
        db.execute('UPDATE users SET theme=? WHERE id=?',(field('theme'),uid))
        return '/settings'
    if path=='/arrival':
        if not db.execute("""UPDATE tasks SET arrived=unixepoch(),arrival_code=NULL
           WHERE id=? AND provider=? AND status='AGREED' AND arrived IS NULL AND arrival_code=?""",
           (field('task'),uid,field('code'))).rowcount:
            raise ValueError('Check the arrival code with the contractor.')
        db.execute("""UPDATE posts SET state='closed' WHERE state='pending' AND chat IN
            (SELECT id FROM chats WHERE task=?)""",(field('task'),))
        return '/my-jobs'
    if path=='/tip':
        if not re.fullmatch('[1-9][0-9]{0,5}',field('tip')) or not db.execute(
            "UPDATE tasks SET tip=? WHERE id=? AND client=? AND arrived IS NOT NULL AND status='AGREED' AND tip=0",
            (int(field('tip'))*100,field('task'),uid)).rowcount:
            raise ValueError('Add one tip after arrival and before checkout.')
        return '/pay/'+str(int(field('task')))
    if path == '/add-job':
        if not 4<=len(field('title'))<=120:
            raise ValueError('Enter a task of 4–120 characters.')
        if not db.execute('SELECT 1 FROM zones WHERE id=?',(field('zone'),)).fetchone() or not db.execute(
                'SELECT 1 FROM categories WHERE id=? AND id<=10',(field('category'),)).fetchone():
            raise ValueError('Choose a category and location.')
        fixed = None
        if field('mode')=='fixed' and re.fullmatch('[1-9][0-9]{0,7}',field('price')):
            fixed = int(field('price'))*100
        elif field('mode')!='flex':
            raise ValueError('Enter a positive fixed price in naira.')
        now = int(time.time())
        if field('hours') not in ('2','6','24','48'):
            raise ValueError('Choose a deadline.')
        if len(field('description'))>800:
            raise ValueError('Keep the job description within 800 characters.')
        db.execute("""INSERT INTO tasks(client,category_id,title,pickup,zone_id,deadline,estimate,status,created_at,fixed,
            description,meeting_point,map_cell,map_url) VALUES(?,?,?,?,?,?,?,'OPEN',?,?,?,?,?,?)""",
            (uid,field('category'),field('title'),field('zone'),field('zone'),now+3600*int(field('hours')),
             fixed or 150000,now,fixed,field('description'),*pin_values(field)))
        return '/'
    if path == '/complete':
        return release(db,uid,field('task'))
    if path == '/ratings':
        if field('stars') not in ('1','2','3','4','5') or len(field('review'))>500:
            raise ValueError('Choose 1–5 stars and up to 500 characters.')
        if not db.execute("""INSERT OR IGNORE INTO reviews(order_id,user_id,recipient,rating,body)
            SELECT id,client,provider,?,? FROM orders WHERE id=? AND client=? AND provider<>client
            AND status IN ('RELEASED','PAID_OUT')""",
            (field('stars'),field('review'),field('order'),uid)).rowcount:
            raise ValueError('Only completed, unreviewed jobs can be rated.')
        return '/my-jobs'
    if path == '/location':
        if not db.execute('SELECT 1 FROM zones WHERE id=?',(field('zone'),)).fetchone():
            raise ValueError('Pick an area in Ile-Ife.')
        db.execute('UPDATE users SET zone_id=? WHERE id=?',(field('zone'),uid))
        db.execute('DELETE FROM personal_pins WHERE user_id=? AND zone_id<>?',(uid,field('zone')))
        return '/'
    if path == '/pricing':
        fixed = None
        if field('mode') == 'fixed':
            if not re.fullmatch('[1-9][0-9]{0,7}',field('price')):
                raise ValueError('Enter the fixed amount in whole naira.')
            fixed = int(field('price'))*100
        elif field('mode') != 'flex':
            raise ValueError('Choose a pricing option.')
        if not db.execute("""UPDATE tasks SET fixed=? WHERE id=? AND client=? AND status='OPEN'
                AND NOT EXISTS (SELECT 1 FROM chats WHERE task=tasks.id)""",
                (fixed,field('task'),uid)).rowcount:
            raise ValueError('Only the poster can set pricing before chats begin.')
        return '/'
    if path == '/start':
        task = field('task')
        if user['level'] < 2 or not db.execute(
                """SELECT 1 FROM tasks JOIN users ON users.id=tasks.client
                   WHERE tasks.id=? AND client<>? AND status='OPEN' AND users.role NOT IN ('archived','admin')""",(task,uid)).fetchone():
            raise ValueError('This job is unavailable.')
        created = db.execute('INSERT OR IGNORE INTO chats(task,runner) VALUES(?,?)',(task,uid)).rowcount
        cid = db.execute('SELECT id FROM chats WHERE task=? AND runner=?',(task,uid)).fetchone()[0]
        if created:
            db.execute("""INSERT INTO posts(chat,author,body,price,state)
                SELECT ?,client,'Fixed price',fixed,'pending' FROM tasks WHERE id=? AND fixed IS NOT NULL""",(cid,task))
        return f'/chat/{cid}'
    c = conversation(db,path,uid)
    if c['status'] not in ('OPEN','AGREED','PENDING_PAYMENT','FUNDED') or c['provider'] not in (None,c['runner']):
        raise ValueError('This discussion has closed.')
    cid = c['id']
    action = field('action')
    if (c['arrived'] or c['status'] in ('PENDING_PAYMENT','FUNDED')) and action!='send':
        raise ValueError('The price is locked during checkout.')
    if action == 'send':
        body = field('body')
        if not 1 <= len(body) <= 1000:
            raise ValueError('Write a message of up to 1,000 characters.')
        db.execute('INSERT INTO posts(chat,author,body) VALUES(?,?,?)',(cid,uid,body))
    elif action == 'offer':
        if c['fixed']:
            raise ValueError('This job has a fixed price.')
        if not re.fullmatch('[1-9][0-9]{0,7}',field('price')):
            raise ValueError('Enter a positive whole naira amount.')
        price = int(field('price'))*100
        db.execute("UPDATE posts SET state='replaced' WHERE chat=? AND state='pending'",(cid,))
        db.execute("INSERT INTO posts(chat,author,body,price,state) VALUES(?,?,'Proposed',?,'pending')",(cid,uid,price))
    elif action in ('accept','decline'):
        state = 'accepted' if action=='accept' else 'declined'
        offer = db.execute("""UPDATE posts SET state=? WHERE id=? AND chat=? AND author<>?
            AND state='pending' RETURNING price""",(state,field('offer'),cid,uid)).fetchone()
        if not offer:
            raise ValueError('Only the other person can respond to a current offer.')
        if action=='accept':
            db.execute("UPDATE tasks SET agreed=?,provider=?,arrival_code=?,status='AGREED' WHERE id=?",
                       (offer[0],c['runner'],f'{secrets.randbelow(1000000):06}',c['task']))
            db.execute("""UPDATE posts SET state='closed' WHERE state='pending' AND chat IN
                (SELECT id FROM chats WHERE task=? AND id<>?)""",(c['task'],cid))
    else:
        raise ValueError('Unknown action.')
    return path


def inbox(db,path,uid):
    current = path if path.startswith('/chat/') else ''
    query = parse_qs(path.partition('?')[2]).get('q',[''])[0].strip()[:80]
    rows = db.execute("""SELECT c.id,t.title,u.name,u.id other,p.body,p.price,p.created,p.author
        FROM chats c JOIN tasks t ON t.id=c.task
        JOIN users u ON u.id=CASE WHEN t.client=? THEN c.runner ELSE t.client END
        LEFT JOIN posts p ON p.id=(SELECT max(id) FROM posts WHERE chat=c.id)
        WHERE ? IN (t.client,c.runner) ORDER BY p.id DESC,c.id DESC""",(uid,uid))
    items = []
    for r in rows:
        if query.casefold() not in (r['title']+' '+r['name']).casefold():
            continue
        url = f"/chat/{r['id']}"
        preview = r['body'] or 'Start a conversation'
        if r['price']:
            preview += ' '+money(r['price'])
        if r['author']==uid:
            preview = 'You · '+preview
        stamp = time.strftime('%d %b · %H:%M',time.gmtime(r['created']+3600)) if r['created'] else ''
        items.append(f"""<a class=contact href="{url}" {'aria-current=page' if url==current else ''}>
            {avatar(r['other'])}<span><strong>{escape(r['name'])}</strong><small>{escape(r['title'])}</small>
            <small>{escape(preview)}</small></span><time>{stamp}</time></a>""")
    empty = 'No matching chats.' if query else 'Choose a job to start a chat.'
    contacts = f"""<div class=contacts><h2>Chats</h2>
        <form action=/chats><input type=search name=q aria-label="Search chats" placeholder="Search by name or job" value="{escape(query)}" maxlength=80>
        <button aria-label="Search"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg></button></form>
        <div class=contact-list>{''.join(items) or f'<small>{empty}</small>'}</div></div>"""
    pane = thread(db,current,uid) if current else '<div class=blank-chat><h2>Keep it on Sabi</h2>Choose a chat to see messages and job details.</div>'
    return f'<div class="messenger {"reading" if current else "browsing"}">{contacts}{pane}</div>'


def thread(db,path,uid):
    c = conversation(db,path,uid)
    other = c['runner_name'] if uid==c['client'] else c['client_name']
    active = c['provider'] in (None,c['runner']) and c['status'] in ('OPEN','AGREED','PENDING_PAYMENT','FUNDED')
    person = 'Worker' + ratings(db,c['runner']) if uid==c['client'] else 'Job poster'
    job = db.execute('SELECT * FROM tasks WHERE id=?',(c['task'],)).fetchone()
    body = f"""<div class=conversation><header>
    <div class=identity><a class=back aria-label="Back to chats" href="/chats">←</a>
    {avatar(c['runner'] if uid==c['client'] else c['client'])}<div><strong>{escape(other)}</strong><small>{person}</small></div>
    <a class=refresh href="{path}" aria-label="Refresh messages" title="Refresh messages">↻</a></div>
    <details class=chat-job><summary>{escape(c['title'])} <span>Job details</span></summary>
    <div class=row><span>{PIN}{escape(c['place'])}</span>{pricing_badge(c['fixed'])}</div>
    {job_info(job,uid) if active or c['runner']==job['provider'] else ''}"""
    if active and (c['agreed'] or c['fixed']):
        body += '<h3>'+('Agreed price · ' if c['agreed'] else '')+money(c['agreed'] or c['fixed'])+'</h3>'
    elif not active:
        body += '<h3>Discussion closed</h3>'
    if active and c['agreed']:
        body += controls(job,uid)
    body += '</details></header><div class=messages tabindex="0" aria-label="Messages"><div>'
    day = None
    for post in db.execute('SELECT * FROM posts WHERE chat=? ORDER BY id',(c['id'],)):
        date = time.strftime('%d %b %Y',time.gmtime(post['created']+3600))
        if date != day:
            body += f'<div class=day>{date}</div>'
            day = date
        mine = post['author']==uid
        name = 'You' if mine else escape(other)
        body += f"""<div class="bubble {'mine' if mine else ''}" aria-label="{name}">{escape(post['body'])}"""
        if post['price']:
            body += f" <strong>{money(post['price'])}</strong> · {post['state']}"
            if active and not mine and post['state']=='pending':
                body += f"""<form method=post class=row><input type=hidden name=offer value="{post['id']}">
                <button name=action value=accept>Accept</button><button name=action value=decline>Decline</button></form>"""
        stamp = time.strftime('%H:%M',time.gmtime(post['created']+3600))
        body += f'<time>{stamp}</time></div>'
    if not day:
        body += '<div class=day>Say hello and discuss the job here.</div>'
    body += '</div></div>'
    if active:
        label = 'Change price' if c['agreed'] else 'Suggest price'
        body += f"""<div id=latest><form method=post class=compose>
        <input name=body autocomplete=off required maxlength=1000 aria-label="Message" placeholder="Type a message">
        <button name=action value=send aria-label="Send message"><svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M2 3L23 12 2 21 5 13 16 12 5 11Z"/></svg></button></form>"""
        if c['arrived'] or c['fixed'] or c['status'] in ('PENDING_PAYMENT','FUNDED'):
            return body + '</div></div>'
        body += """
        <details><summary>₦ · """ + label + """</summary><form method=post class=compose><input name=price type=number min=1 max=99999999 required
        aria-label="Amount in naira" placeholder="₦ Amount"><button name=action value=offer>""" + label + """</button></form>
        <small>Both people must agree before the price changes.</small></details></div>"""
    else:
        body += '<div class=day>Chat closed</div>'
    return body + '</div>'


def feed(db,user,path):
    uid = user['id']
    contractor = user['level']==1
    if path=='/settings':
        options = ''.join(f'<option value="{v}" {"selected" if user["theme"]==v else ""}>{n}</option>' for v,n in [('auto','Device default'),('light','Light'),('dark','Dark')])
        return f'<form class="job posting" method=post><h2>Settings</h2><label>Appearance<select name=theme>{options}</select></label><button>Save settings</button></form>'
    if path=='/add-job':
        if not contractor:
            raise ValueError('Only contractors can post jobs.')
        categories = ''.join(f'<option value="{i}">{escape(n)}</option>' for i,n in db.execute('SELECT id,name FROM categories WHERE id<=10'))
        places = ''.join(f'<option value="{i}" {"selected" if i==user["zone_id"] else ""}>{escape(n)}</option>' for i,n in db.execute('SELECT id,name FROM zones'))
        return f"""<h2>Add a job</h2><form class="job posting" method=post>
        <label>What do you need done?<input name=title placeholder="Print 20 pages at SUB" required minlength=4 maxlength=120></label>
        <label>Job description<textarea name=description maxlength=800 rows=3 placeholder="Share the work involved. Use the private pin for meeting details."></textarea></label>
        <label>Category<select name=category>{categories}</select></label>
        <label>Job location<select name=zone>{places}</select></label>
        <details class=meet><summary>{PIN} Pin meeting point</summary>{pin_editor()}</details>
        <label>Due in<select name=hours><option value=2>2 hours</option><option value=6>6 hours</option><option value=24 selected>24 hours</option><option value=48>48 hours</option></select></label>
        <label>Pricing<select name=mode><option value=flex>Negotiable</option><option value=fixed>Non-negotiable</option></select></label>
        <label>Fixed price only (₦)<input type=number min=1 max=99999999 name=price></label>
        <button>Post job →</button></form>"""
    if path=='/ratings' and not contractor:
        return ratings(db,uid,True,summary=overview(db,uid,show_rating=False))
    if re.fullmatch(r'/worker/[0-9]+',path):
        return '<a href="/chats">← Chats</a>'+ratings(db,path.split('/')[-1],True)
    if path.partition('?')[0] in ('/my-jobs','/reviews'):
        return history(db,user,path,ratings,avatar)
    if path.startswith('/chat/') or path.partition('?')[0]=='/chats':
        return inbox(db,path,uid)
    toolbar,zone,mode = filters(db,user,path,PIN)
    body = '<h2><i></i> Jobs around Ife</h2>'
    if contractor:
        pending = db.execute("""SELECT count(*) FROM orders o WHERE client=? AND provider<>client
            AND status IN ('RELEASED','PAID_OUT') AND NOT EXISTS(SELECT 1 FROM reviews WHERE order_id=o.id AND user_id=o.client)""",(uid,)).fetchone()[0]
        review_text = ('1 job awaiting your rating' if pending == 1 else
                       f'{pending} jobs awaiting your rating' if pending else 'All caught up')
        body = f"""<div class="job contractor"><div class=identity>{avatar(uid)}<div><strong>{escape(user['name'])}</strong><br><small>Contractor</small></div></div>
        <a class=cta href=/add-job>＋ Add a job</a>
        <a class=review-link href=/reviews>
        <svg aria-hidden="true" viewBox="0 0 24 24"><path d="M12 2 15 9 22 9.5 16.7 14.5 18.3 22 12 18.2 5.7 22 7.3 14.5 2 9.5 9 9Z"/></svg>
        <span><strong>Rate workers</strong><small>{review_text}</small></span>
        <svg aria-hidden="true" viewBox="0 0 24 24"><path d="M9 5l7 7-7 7" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="2"/></svg></a>
        </div><h2>My active jobs</h2>"""
    body += toolbar
    count = 0
    rows = db.execute("""SELECT t.*,z.name area,u.name poster,k.name category,t.agreed amount FROM tasks t
        JOIN zones z ON z.id=t.zone_id JOIN users u ON u.id=t.client JOIN categories k ON k.id=t.category_id
        WHERE (t.status='OPEN' OR (t.status IN ('AGREED','PENDING_PAYMENT','FUNDED','IN_PROGRESS','DELIVERED','RELEASED','PAID_OUT') AND ? IN (t.client,t.provider)))
        AND u.role NOT IN ('archived','admin') AND (?=0 OR t.client=?)
        ORDER BY CASE WHEN ? THEN t.id END DESC,t.zone_id=? DESC,t.id DESC""",(uid,contractor,uid,contractor,user['zone_id']))
    view,rows = arrange(db,uid,rows,f'/?zone={zone}&show={mode}')
    body += view
    for job in rows:
        done = job['status'] in ('RELEASED','PAID_OUT')
        if zone and job['zone_id']!=zone or done and (job['completed'] or 0)<time.time()-86400:
            continue
        if mode=='done' and not done or mode=='active' and done or mode=='pending' and job['status'] not in ('OPEN','AGREED','PENDING_PAYMENT'):
            continue
        count += 1
        price = job['agreed'] or job['fixed']
        body += f"""<div class=job><div class=identity>{avatar(job['client'])}<div><strong>{escape(job['poster'])}</strong><br><small>{escape(job['category'])}</small></div>{pricing_badge(job['fixed'])}</div>
        <h3>{escape(job['title'])}</h3><div class=row><span>{PIN}{escape(job['area'])}</span>
        <strong>{money(price) if price else ''}</strong></div>"""
        body += job_info(job,uid)
        if job['client']==uid and job['status']=='OPEN' and not db.execute('SELECT 1 FROM chats WHERE task=?',(job['id'],)).fetchone():
            amount = job['fixed']//100 if job['fixed'] else ''
            body += f"""<details><summary>Edit pricing</summary><form method=post action=/pricing>
            <input type=hidden name=task value="{job['id']}">
            <input type=number name=price min=1 max=99999999 value="{amount}" placeholder="Fixed amount (₦)" aria-label="Fixed amount in naira">
            <button name=mode value=fixed>Set non-negotiable price</button>
            <button name=mode value=flex>Make negotiable</button><small>Pricing type locks when a chat starts.</small></form></details>"""
        if done:
            body += '<small class=done-note>✓ Done · Saved in job history</small>'
        elif job['agreed']:
            body += controls(job,uid)
        if job['client']==uid or job['provider']==uid:
            body += '<a href=/chats>View chats →</a>'
        elif user['level']>=2:
            label = 'Chat about job' if job['fixed'] else 'Discuss price'
            body += f"""<form method=post action=/start><button name=task value="{job['id']}">{label} →</button></form>"""
        body += '</div>'
    return body+('' if count else '<div class=job>No matching jobs. Try another area or filter.</div>')+'</div>'
