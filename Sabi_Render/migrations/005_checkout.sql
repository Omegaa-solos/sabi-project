BEGIN;
ALTER TABLE orders ADD COLUMN checkout TEXT;
ALTER TABLE orders ADD COLUMN flagged INTEGER NOT NULL DEFAULT 0;
CREATE UNIQUE INDEX one_novac_order ON orders(task_id) WHERE substr(reference,1,4)='SABI';
COMMIT;
