BEGIN;
ALTER TABLE users ADD COLUMN theme TEXT DEFAULT 'auto';
ALTER TABLE tasks ADD COLUMN arrival_code TEXT;
ALTER TABLE tasks ADD COLUMN arrived INTEGER;
ALTER TABLE tasks ADD COLUMN tip INTEGER NOT NULL DEFAULT 0 CHECK(tip>=0);
ALTER TABLE tasks ADD COLUMN completed INTEGER;
UPDATE tasks SET arrival_code=printf('%06d',abs(random()%1000000)) WHERE status='AGREED';
UPDATE tasks SET completed=coalesce((SELECT max(l.created_at) FROM ledger_entries l JOIN escrow_transactions e ON l.transaction_id=e.id JOIN orders o ON e.order_id=o.id WHERE o.task_id=tasks.id AND e.kind='release'), created_at) WHERE status IN ('RELEASED','PAID_OUT');
CREATE TRIGGER completion_time AFTER UPDATE OF status ON tasks WHEN NEW.status IN ('RELEASED','PAID_OUT') AND OLD.completed IS NULL
BEGIN UPDATE tasks SET completed=unixepoch() WHERE id=NEW.id; END;
CREATE TRIGGER price_locked BEFORE UPDATE OF agreed,provider ON tasks WHEN OLD.arrived IS NOT NULL
BEGIN SELECT RAISE(ABORT,'Price locked'); END;
COMMIT;
