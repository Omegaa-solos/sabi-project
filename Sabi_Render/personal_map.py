"""The private area pin is independent of meeting points on tasks."""
from html import escape


COLUMNS, ROWS = 25, 11
CENTER = COLUMNS * ROWS // 2
DIRECTIONS = {'west': (-1, 0), 'north': (0, -1), 'south': (0, 1), 'east': (1, 0)}

# Each transparent cell submits its own position, independent of screen size.
# Keyboard and screen reader users can use the labelled directional controls.
CELLS = ''.join(f'<button tabindex="-1" name="point" value="{n}"></button>'
                for n in range(COLUMNS * ROWS))


def get_point(db, uid, zone):
    row = db.execute('SELECT point FROM personal_pins WHERE user_id=? AND zone_id=?',
                     (uid, zone)).fetchone()
    return row[0] if row else None


def save_pin(db, uid, field):
    zone = db.execute('SELECT id FROM zones WHERE id=?', (field('zone'),)).fetchone()
    if not zone:
        raise ValueError('Choose a valid area first.')
    zone = zone[0]
    action = field('move')
    if action == 'clear':
        db.execute('DELETE FROM personal_pins WHERE user_id=? AND zone_id=?', (uid, zone))
    else:
        if action in DIRECTIONS:
            point = get_point(db, uid, zone)
            y, x = divmod(CENTER if point is None else point, COLUMNS)
            dx, dy = DIRECTIONS[action]
            x = max(0, min(COLUMNS-1, x+dx))
            y = max(0, min(ROWS-1, y+dy))
            point = y*COLUMNS+x
        elif action == 'center':
            point = CENTER
        elif not action and field('point').isascii() and field('point').isdigit() and len(field('point')) <= 3:
            point = int(field('point'))
        else:
            raise ValueError('Tap the map to place your pin.')
        if not 0 <= point < COLUMNS*ROWS:
            raise ValueError('Pick a point inside the map.')
        db.execute('UPDATE users SET zone_id=? WHERE id=?', (zone, uid))
        db.execute('INSERT OR REPLACE INTO personal_pins(user_id,zone_id,point) VALUES (?,?,?)',
                   (uid, zone, point))
    selected = zone if field('filtered') == '1' else 0
    mode = field('show')
    if mode not in ('all', 'active', 'pending', 'done'):
        mode = 'all'
    return f'/?zone={selected}&show={mode}&map=open#area-map'


def explore(db, user, zone, name, selected, mode, opened):
    point = get_point(db, user['id'], zone)
    label = escape(name)
    if point is None:
        status = 'Private demo map'
        marker = ''
        button = 'Pin location'
        clear = ''
    else:
        y, x = divmod(point, COLUMNS)
        status = 'Your pin is saved'
        marker = f"""<span class=you style="left:{100*(x+.5)/COLUMNS:.3f}%;top:{100*(y+.5)/ROWS:.3f}%"
            role=img aria-label="Your pin at column {x+1}, row {y+1}"></span>"""
        button = 'Move pin'
        clear = '<button name=move value=clear>Remove pin</button>'
    instruction = ('Placing a pin here changes your saved area.' if zone != user['zone_id']
                   else 'Your pin is private to this account.')
    arrows = ''.join(f'<button name=move value={direction} aria-label="Move pin {direction}">{glyph}</button>'
                     for direction,glyph in zip(DIRECTIONS,'←↑↓→'))
    return f"""<details class=area-map id=area-map {'open' if opened else ''}>
    <summary><span class=map-preview aria-hidden=true>{marker}</span>
    <span class=map-title><strong>Explore {label}</strong><small>{status}</small></span>
    <span class=pin-action><span>{button}</span><span>Close map</span></span></summary>
    <form action=/my-pin method=post>
    <input type=hidden name=zone value="{zone}"><input type=hidden name=filtered value="{int(bool(selected))}">
    <input type=hidden name=show value="{escape(mode)}">
    <small>Tap anywhere to save your spot. {instruction}</small>
    <div class=map-board>
      <span class=map-name>{label}</span><span class=map-gate>Gate</span>
      <div class=map-targets aria-hidden=true>{CELLS}</div>{marker}
    </div>
    <div class=map-actions>
      <div role=group aria-label="Adjust pin">{arrows}</div>
      <button name=move value=center>Centre</button>{clear}
    </div>
    <small>Illustrative map · No GPS tracking</small>
    </form></details>"""
