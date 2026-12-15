import sqlite3
import time
from pathlib import Path

ROOT = Path(__file__).parent
ZONES = ['Awolowo', 'Moremi', 'Fajuyi', 'Mozambique', 'Angola', 'ETF', 'Alumni', 'Town']
SKILLS = ['Printing', 'Laundry', 'Food pickup', 'Errands', 'Moving', 'Tutoring', 'Design', 'Photography', 'Programming', 'Hairdressing']
ITEMS = ['Textbooks', 'Calculators', 'Electronics', 'Clothes', 'Hostel equipment']


def connect(path=ROOT / 'sabi.db'):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    return db


def seed(db, samples=True):
    seed_initial(db, samples)
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='chats'").fetchone():
        db.executescript((ROOT / 'migrations/002_chat.sql').read_text())
    if 'fixed' not in {r[1] for r in db.execute('PRAGMA table_info(tasks)')}:
        db.executescript((ROOT / 'migrations/003_pricing.sql').read_text())
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='one_rating_per_client_order'").fetchone():
        db.executescript((ROOT / 'migrations/004_runner_history.sql').read_text())
    if 'checkout' not in {r[1] for r in db.execute('PRAGMA table_info(orders)')}:
        db.executescript((ROOT / 'migrations/005_checkout.sql').read_text())
    if 'arrived' not in {r[1] for r in db.execute('PRAGMA table_info(tasks)')}:
        db.executescript((ROOT / 'migrations/006_arrival.sql').read_text())
    if 'map_cell' not in {r[1] for r in db.execute('PRAGMA table_info(tasks)')}:
        db.executescript((ROOT / 'migrations/007_views.sql').read_text())
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='personal_pins'").fetchone():
        db.executescript((ROOT / 'migrations/008_personal_pins.sql').read_text())
    if not samples:
        # Keep historical demo rows and their ledger intact but retire their access.
        with db:
            db.execute("DELETE FROM sessions WHERE user_id IN (SELECT id FROM users WHERE password IS NULL OR role='admin')")
            db.execute("UPDATE users SET role='archived' WHERE password IS NULL AND role='student'")
            db.execute("""UPDATE users SET role=CASE level WHEN 1 THEN 'contractor' WHEN 2 THEN 'worker' END
                          WHERE password IS NOT NULL AND role='student' AND level IN (1,2)""")


def seed_initial(db, samples):
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='users'").fetchone():
        return
    db.executescript('BEGIN;\n' + (ROOT / 'migrations/001_initial.sql').read_text())
    run = db.execute
    now = int(time.time())
    for zone in ZONES:
        run('INSERT INTO zones(name) VALUES(?)', (zone,))
    for category in SKILLS + ITEMS:
        run('INSERT INTO categories(name) VALUES(?)', (category,))
    if not samples:
        db.commit()
        return
    names = 'Tomi Tunde Zainab Femi Ada Dara Bola Chidi Ayo Kemi'.split()
    for i in range(41):
        name = names[i % 10] + ' ' + ['Adeyemi','Okoro','Bello','Adeleke','Lawal'][i // 10]
        run('INSERT INTO users VALUES(?,?,?,?,NULL,NULL,?,?,?)',
            (i+1, name, f"demo{i+1}@example.org", f"DEMO/{i+1:03}",
             'admin' if i == 40 else 'student', 1 if i == 0 else 2, i%8+1))
        run('INSERT INTO profiles VALUES(NULL,?,?,?)', (i+1,'OAU • Ile-Ife', SKILLS[i%10]))
        run('INSERT INTO wallets VALUES(NULL,?,?)', (i+1,f'student-{i+1}'))
    run("INSERT INTO badges VALUES(1,'Verified Web Dev','GDG OAU'),(2,'Campus Champ','Sabi')")
    run('INSERT INTO user_badges VALUES(NULL,2,2),(NULL,9,1)')
    titles = ['Print 20 pages at SUB','Pick up a bag of laundry','Bring rice from New Buka','Collect a parcel at Main Gate','Move two boxes from the hostel']
    for i in range(60):
        status = ['FUNDED','IN_PROGRESS','DELIVERED','RELEASED','PENDING_PAYMENT','RELEASED'][i%6] if i < 57 else 'DISPUTED'
        provider = None if status in ('FUNDED','PENDING_PAYMENT') else 2+i%19
        client = 1 if i%3 == 0 else 21+i%20
        amount = (1500 + i%7*250)*100
        run('INSERT INTO tasks VALUES(?,?,?,?,?,?,?,?,?,?,?)',
            (i+1,client,provider,i%5+1,titles[i%5],i%8+1,(i+1)%8+1,now+3600*(1+i),amount,status,now-i*600))
        run("INSERT INTO orders VALUES(?,?,?,?,NULL,NULL,?,?,?,'NGN')",
            (i+1,client,provider,i+1,amount,status,f'DEMO-{i+1}'))
        if status == 'RELEASED':
            run("INSERT INTO reviews VALUES(NULL,?,?,?,5,'On time and very helpful!')",(i+1,client,provider))
        if status == 'DISPUTED':
            run("INSERT INTO disputes VALUES(NULL,?,?,?,'OPEN')",(i+1,client,['Missing parcel','Wrong order','Damaged item'][i-57]))
    for i in range(25):
        run('INSERT INTO services VALUES(NULL,?,?,?,?)',(i+2,i%5+6,SKILLS[i%5+5]+' • '+ZONES[i%8],200000+i*25000))
    for i in range(30):
        run("INSERT INTO listings VALUES(NULL,?,?,?,?,?,'Good',NULL)",
            (i+2,i%5+11,['Engineering Maths','Casio fx-991','USB desk fan','Denim jacket','Reading lamp'][i%5],300000+i*50000,i%8+1))
    db.commit()


if __name__ == '__main__':
    seed(connect(), samples=False)
