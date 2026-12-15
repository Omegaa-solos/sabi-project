BEGIN;
UPDATE zones SET name='Mayfair' WHERE name='Town';
INSERT OR IGNORE INTO zones(name) VALUES ('Asherifa'),('Damico'),('Parakin'),('Lagere'),('Sabo'),('Ede Road');
ALTER TABLE tasks RENAME COLUMN budget TO estimate;
ALTER TABLE tasks ADD COLUMN agreed INTEGER CHECK(agreed>0);
UPDATE tasks SET status='OPEN', zone_id=CASE WHEN id>=25 THEN 9+(id-25)/6 ELSE zone_id END
 WHERE provider IS NULL AND status='FUNDED' AND id IN
 (SELECT task_id FROM orders WHERE reference='DEMO-'||task_id AND status='FUNDED');
DELETE FROM orders WHERE reference='DEMO-'||task_id AND task_id IN (SELECT id FROM tasks WHERE status='OPEN');
CREATE TABLE chats(
 id INTEGER PRIMARY KEY, task INTEGER NOT NULL REFERENCES tasks(id),
 runner INTEGER NOT NULL REFERENCES users(id), UNIQUE(task,runner)
);
CREATE INDEX runner_chats ON chats(runner);
CREATE TABLE posts(
 id INTEGER PRIMARY KEY, chat INTEGER NOT NULL REFERENCES chats(id),
 author INTEGER NOT NULL REFERENCES users(id), body TEXT NOT NULL,
 price INTEGER CHECK(price>0), state TEXT, created INTEGER DEFAULT(unixepoch())
);
CREATE UNIQUE INDEX one_offer ON posts(chat) WHERE state='pending';
CREATE INDEX thread ON posts(chat,id);
COMMIT;
