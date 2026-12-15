"""Per-student job display settings and the meeting point shared on a job."""
import re
from html import escape

LAYOUTS = {'list':'List', 'grid':'Grid'}
DENSITIES = {'compact':'Compact', 'regular':'Regular', 'roomy':'Spacious'}
ORDERS = {'default':'Recommended', 'recent':'Newest first', 'title':'Name A–Z',
          'area':'Location', 'deadline':'Deadline', 'amount':'Highest price'}


def save_view(db, uid, field):
    layout, density, order = field('layout'), field('density'), field('ordering')
    if layout not in LAYOUTS or density not in DENSITIES or order not in ORDERS:
        raise ValueError('Choose a layout, spacing and sort order.')
    db.execute('INSERT OR REPLACE INTO job_views VALUES(?,?,?,?)',(uid,layout,density,order))
    target = field('back')
    if re.fullmatch(r'/my-jobs(?:\?(?:active|inactive|history|all|paid|unpaid))?|/(?:\?zone=\d+&show=(?:all|active|pending|done))?',target):
        return target
    return '/'


def arrange(db,uid,rows,back):
    layout,density,order = db.execute(
        'SELECT layout,density,ordering FROM job_views WHERE user_id=?',(uid,)
    ).fetchone() or ('list','regular','default')
    keys = {
        'recent': lambda j: (-j['created_at'],-j['id']),
        'title': lambda j: j['title'].casefold(),
        'area': lambda j: j['area'].casefold(),
        'deadline': lambda j: j['deadline'],
        'amount': lambda j: -(j['agreed'] or j['fixed'] or j['amount'] or 0)
    }
    if order in keys:
        rows = sorted(rows,key=keys[order])

    def choices(name,values,current):
        return ''.join(f'<label><input type=radio name="{name}" value="{k}" '
                       f'{"checked" if k==current else ""}><span>{v}</span></label>'
                       for k,v in values.items())

    sort = ''.join(f'<option value="{k}" {"selected" if k==order else ""}>{v}</option>'
                   for k,v in ORDERS.items())
    html = f"""<details class=views><summary>
    <svg width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 20 20">
    <path d="M1 4h3m3 0h12M1 10h3m3 0h12M1 16h3m3 0h12"/></svg>
    View · {LAYOUTS[layout]} · {DENSITIES[density]}</summary>
    <form method=post action=/job-view>
    <input type=hidden name=back value="{escape(back)}">
    <fieldset><legend>Layout</legend>{choices('layout',LAYOUTS,layout)}</fieldset>
    <fieldset><legend>Spacing</legend>{choices('density',DENSITIES,density)}</fieldset>
    <label>Sort by<select name=ordering>{sort}</select></label><button>Save view</button>
    </form></details><div class="job-stack {layout} {density}">"""
    return html,rows


def pin_values(field):
    point,cell,url = field('meeting'),field('cell'),field('maps')
    if len(point)>100 or (cell and cell not in {str(n) for n in range(1,16)}):
        raise ValueError('Select a map point and use up to 100 characters for the landmark.')
    if url and (len(url)>500 or not re.fullmatch(
            r'https://(?:maps\.app\.goo\.gl/[\w-]+|(?:www\.)?google\.com/maps(?:/|\?)[^\s]+|maps\.google\.com/[?][^\s]+)(?:\?[^\s]*)?',url)):
        raise ValueError('Use the Google Maps share link for your meeting point.')
    return point,int(cell) if cell else None,url


def pin_editor(job=None):
    point,cell,url = (job['meeting_point'],job['map_cell'],job['map_url']) if job else ('',None,'')
    dots = ''.join(f'<label><input type=radio name=cell value="{n}" aria-label="Map point {n}" '
                   f'{"checked" if n==cell else ""}><span>{n}</span></label>' for n in range(1,16))
    return f"""<div class=pin-editor>
    <label>Meeting point<input name=meeting maxlength=100 value="{escape(point)}" placeholder="e.g. Beside the hostel gate"></label>
    <small>Pick a spot on the demo map. Only you and the assigned worker can see the pin.</small>
    <div class=pin-map role=group aria-label="Demo meeting point">{dots}</div>
    <label class=clear-pin><input type=radio name=cell value="" {'checked' if not cell else ''}> No demo pin</label>
    <label>Google Maps link · optional<input name=maps type=url maxlength=500 placeholder="Paste a shared location link" value="{escape(url)}"></label>
    </div>"""


def job_info(job,uid):
    owner = uid == job['client']
    info = escape(job['description'])
    if info:
        info = f'<div class=description>{info}</div>'
    if not owner and uid != job['provider']:
        return info
    point,cell,url = job['meeting_point'],job['map_cell'],job['map_url']
    if point or cell or url:
        info += f'<details class=meet><summary>⌖ {escape(point) or "Meeting point"}</summary>'
        if cell:
            info += f"""<div class=pin-map><span class=marker style="grid-column:{(cell-1)%5+1};grid-row:{(cell-1)//5+1}">{cell}</span></div>
                <small>Demo map · Point {cell}</small>"""
        if url:
            info += f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer">Open Google Maps ↗</a>'
        info += '</details>'
    if owner and not job['arrived'] and job['status'] in ('OPEN','AGREED'):
        label = 'Edit meeting point' if point or cell or url else 'Pin meeting point'
        info += f"""<details class=meet><summary>⌖ {label}</summary><form method=post action=/pin>
        <input type=hidden name=task value="{job['id']}">{pin_editor(job)}<button>Save location</button></form></details>"""
    return info
