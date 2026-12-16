from html import escape
from urllib.parse import parse_qs
from job_views import arrange, job_info
from personal_map import explore
import time

PAID = ('RELEASED','PAID_OUT')
CLOSED = PAID + ('CANCELLED','EXPIRED','REFUNDED')


def cash(k):
    return f'₦{k//100:,}' + (f'.{k%100:02}' if k%100 else '')


def tabs(base,labels,current):
    return '<div class=tabs>'+''.join(
        f'<a href="{base}{key}" '+('aria-current="page"' if current==key else '')+f'>{label}</a>'
        for key,label in labels.items())+'</div>'


def controls(job,uid):
    i = job['id']
    if job['status']=='AGREED' and not job['arrived']:
        if job['client']==uid:
            return f"""<details class=ticket><summary>Show arrival code</summary>
            <strong>{job['arrival_code']}</strong><br>Share only when you meet the worker. This locks the price.</details>"""
        return f"""<form class=arrival action=/arrival method=post><input type=hidden name=task value="{i}">
        <input aria-label="Arrival code" placeholder="6-digit arrival code" inputmode=numeric pattern="[0-9]{{6}}" name=code required>
        <button>Verify arrival</button></form>"""
    html = '✓ Arrived · Price locked' if job['arrived'] else ''
    if job['tip']:
        html += ' · Tip '+cash(job['tip'])
    if job['client']==uid and job['agreed'] and job['status'] in ('AGREED','PENDING_PAYMENT','FUNDED'):
        if job['status']=='AGREED' and not job['tip']:
            html += f"""<details><summary>＋ Add a tip</summary><form action=/tip method=post>
            <input type=hidden name=task value="{i}"><input type=number name=tip min=1 max=999999 required placeholder="Tip in naira" aria-label="Tip in naira">
            <small>One-time addition. The worker gets the full tip.</small><button>Add to checkout</button></form></details>"""
        html += f'<a class=cta href="/pay/{i}">Novac payment →</a>'
    return html


def net(j):
    base = j['agreed'] or j['amount'] or j['fixed'] or 0
    return base-base*8//100-base//100+j['tip']


def overview(db,uid,*,show_rating=True):
    # Use the worker on the order, just as ratings do. Older demo orders have no ledger.
    rows = db.execute("""SELECT o.status, o.amount, o.amount-t.tip AS agreed, t.tip,
        (SELECT SUM(l.amount) FROM escrow_transactions e JOIN ledger_entries l ON l.transaction_id=e.id
         WHERE e.order_id=o.id AND e.kind='release' AND l.credit=?) AS credited
        FROM orders o JOIN tasks t ON t.id=o.task_id
        WHERE o.provider=? AND o.client<>o.provider AND o.flagged=0
        AND o.status IN ('FUNDED','RELEASED','PAID_OUT')""",(f'worker-{uid}',uid)).fetchall()
    finished = [j for j in rows if j['status'] in PAID]
    earned = sum(j['credited'] if j['credited'] is not None else net(j) for j in finished)
    pending = sum(net(j) for j in rows if j['status']=='FUNDED')
    scores = [r[0] for r in db.execute("""SELECT rating FROM reviews r JOIN orders o ON o.id=r.order_id
        WHERE o.provider=? AND r.recipient=o.provider AND r.user_id=o.client AND o.client<>o.provider
        AND o.status IN ('RELEASED','PAID_OUT')""",(uid,))]
    avg = sum(scores)/len(scores) if scores else 0
    total = len(finished)
    tips = sum(j['tip'] for j in finished)
    balance = f"""<div class=balance><div><small>Net earnings · Sabi balance</small>
    <strong>{cash(earned)}</strong></div><div>{cash(pending)} held · {total} completed
    <small>Includes {cash(tips)} in tips</small></div></div>"""
    if show_rating:
        balance = f"""<div class="job reputation overview">{balance}
        <a class=score href=/ratings><span class=gold>★ {f'{avg:.1f}' if scores else 'New'}</span>
        {len(scores)} review{'s' if len(scores)!=1 else ''} · {scores.count(5)} five-star →</a>"""
    badges = [
        ('First gig',total,1,'M3 7H21V20H3ZM8 7V4H16V7M9 13L11 15L15 11'),
        ('Campus regular',total,5,'M2 9L12 4L22 9L12 14ZM6 11V17Q12 21 18 17V11M22 9V16'),
        ('Five-star service',scores.count(5),3,'M12 2L15 9L22 9L17 14L18 21L12 18L6 21L7 14L2 9L9 9Z')]
    html = balance + '<h3>Achievements</h3><div class=badges>'
    for name,n,target,icon in badges:
        progress = min(n,target)
        html += f"""<div class=milestone role=img aria-label="{name} · {progress}/{target}">
        <svg viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="29"/>
        <circle cx="32" cy="32" r="29" pathLength="100" stroke-dasharray="{100*progress/target:g} 100"
        transform="rotate(-90 32 32)"/><path d="{icon}" transform="translate(16 16) scale(1.333)"/></svg>
        <strong>{name}</strong><small>{'Earned' if n>=target else f'{n} of {target}'}</small></div>"""
    return html + '</div>' + ('</div>' if show_rating else '')


def history(db,user,path,ratings,avatar):
    uid = user['id']
    worker = user['level']==2
    reviews = path=='/reviews'
    mode = path.partition('?')[2] or 'all'
    html = '<h2>Rate your workers</h2>' if reviews else '<h2>My jobs</h2>'
    if not reviews:
        filters = {'all':'All','active':'Active','inactive':'Inactive','history':'History'}
        if worker:
            filters = {'overview':'Overview',**filters,'paid':'Paid','unpaid':'Unpaid'}
        html += tabs('/my-jobs?',filters,mode)
        if mode=='overview' and worker:
            return html+overview(db,uid)
    rows = db.execute("""SELECT t.*,o.id oid,o.amount,r.id reviewed,u.name worker,p.name poster,z.name area
        FROM tasks t JOIN users p ON p.id=t.client JOIN zones z ON z.id=t.zone_id
        LEFT JOIN users u ON u.id=t.provider LEFT JOIN orders o ON o.task_id=t.id
        LEFT JOIN reviews r ON r.order_id=o.id AND r.user_id=t.client
        WHERE ? IN (t.client,t.provider) ORDER BY t.id DESC""",(uid,)).fetchall()
    if worker and not reviews:
        rows = [j for j in rows if j['provider']==uid]
    if not reviews:
        if worker:
            html += '<small>Paid means released to your Sabi balance. Amounts are after fees.</small>'
        view,rows = arrange(db,uid,rows,path)
        html += view
    cards = ''
    for j in rows:
        status = j['status']
        paid = status in PAID
        closed = status in CLOSED
        client = j['client']==uid
        eligible = client and j['provider'] not in (None,uid) and j['oid'] and not j['reviewed'] and paid
        if reviews and not eligible:
            continue
        if not reviews and not {'active':not closed,'inactive':closed,'history':paid,'paid':paid,'unpaid':not paid and not closed}.get(mode,True):
            continue
        other = j['worker'] if client else j['poster']
        amount = (j['agreed'] or j['fixed'] or j['amount'] or 0)+j['tip'] if client else net(j)
        label = status.replace('_',' ').title()
        if reviews:
            cards += f"""<div class=review-request><div class=reviewer>{avatar(j['provider'])}
            <div><strong>{escape(other)}</strong>{ratings(db,j['provider'])}</div></div>
            <h3>{escape(j['title'])}</h3><div class=row><small>{escape(j['area'])}</small>
            <small>{label} · {cash(amount)}</small></div>"""
        else:
            cards += f"""<div class=job><div class=row><small>{label}</small><strong>{cash(amount) if amount else 'Negotiable'}</strong></div>
            <h3>{escape(j['title'])}</h3><div class=row><span>{escape(other or 'Awaiting worker')}</span><small>{escape(j['area'])}</small></div>"""
            cards += job_info(j,uid)
            if not closed:
                cards += controls(j,uid)
            if client and j['provider']:
                cards += ratings(db,j['provider'])
        if eligible:
            stars = ''.join(f'<label><input type=radio name=stars value={n} required aria-label="{n} stars">★</label>' for n in range(1,6))
            cards += f"""<form method=post action=/ratings><input type=hidden name=order value="{j['oid']}">
            <div class=pick-score>How would you rate this worker?</div>
            <div class=stars role=radiogroup aria-label="Rate worker">{stars}</div><input name=review maxlength=500 aria-label="Review" placeholder="How did it go? (optional)"><button>Submit rating</button></form>"""
        cards += '</div>'
    if reviews and not cards:
        return html+'<div class="job no-ratings"><strong>All caught up</strong><br>Workers you can rate will appear here after payment.</div>'
    if reviews:
        return html+'<div class="job review-queue">'+cards+'</div>'
    return html+(cards or '<div class=job>No jobs in this view yet.</div>')+'</div>'


def filters(db,user,path,pin):
    args = parse_qs(path.partition('?')[2])
    areas = dict(db.execute('SELECT id,name FROM zones ORDER BY id'))
    selected = next((i for i in areas if str(i)==args.get('zone',[''])[0]),0)
    mode = args.get('show',['all'])[0]
    name = escape(areas[user['zone_id']])
    options = ''.join(f'<option value="{i}" {"selected" if i==selected else ""}>{escape(n)}</option>' for i,n in areas.items())
    residences = ''.join(f'<option value="{i}" {"selected" if i==user["zone_id"] else ""}>{escape(n)}</option>' for i,n in areas.items())
    html = f"""<details class=where><summary>{pin}My location · {name} <span aria-hidden="true"></span></summary>
    <form class=location action=/location method=post><select name=zone aria-label="My location">{residences}</select><button>Set area</button></form></details>
    <form class="location browse" action=/><select name=zone aria-label="Filter jobs by location"><option value=0>All locations</option>{options}</select>
    <input type=hidden name=show value="{escape(mode)}"><button>Filter</button></form>"""
    html += tabs(f'/?zone={selected}&amp;show=',{'all':'All','active':'Active','pending':'Pending','done':'Done'},mode)
    zone = selected or user['zone_id']
    html += explore(db,user,zone,areas[zone],selected,mode,args.get('map')==['open'])
    return html, selected, mode
