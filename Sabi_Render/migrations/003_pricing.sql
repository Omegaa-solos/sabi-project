BEGIN;
ALTER TABLE tasks ADD COLUMN fixed INTEGER CHECK(fixed>0);
UPDATE tasks SET fixed=estimate WHERE status='OPEN' AND id IN (7,19,31,43,55)
 AND NOT EXISTS (SELECT 1 FROM chats WHERE task=tasks.id);
COMMIT;
