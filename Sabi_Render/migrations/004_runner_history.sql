BEGIN;
-- Add a completed demo job without altering any existing reviews.
INSERT INTO tasks(client,provider,category_id,title,pickup,zone_id,deadline,estimate,status,created_at,agreed)
SELECT 1,2,1,'Deliver printed lecture notes',1,2,unixepoch()-86400,180000,'RELEASED',unixepoch()-90000,180000
WHERE EXISTS (SELECT 1 FROM users WHERE id=2 AND email='demo2@example.org');
INSERT INTO orders(client,provider,task_id,amount,status,reference,currency)
SELECT 1,2,last_insert_rowid(),180000,'RELEASED','DEMO-RUNNER-HISTORY','NGN' WHERE changes()=1;
INSERT INTO reviews(order_id,user_id,recipient,rating,body)
SELECT id,client,provider,5,'Delivered the notes before class and kept me updated.'
FROM orders WHERE reference='DEMO-RUNNER-HISTORY';
INSERT INTO tasks(client,provider,category_id,title,pickup,zone_id,deadline,estimate,status,created_at,agreed)
SELECT 1,2,2,'Collect folded laundry',2,1,unixepoch()-3600,220000,'RELEASED',unixepoch()-7200,220000
WHERE EXISTS (SELECT 1 FROM users WHERE id=2 AND email='demo2@example.org');
INSERT INTO orders(client,provider,task_id,amount,status,reference,currency)
SELECT 1,2,last_insert_rowid(),220000,'RELEASED','DEMO-AWAITING-REVIEW','NGN' WHERE changes()=1;
CREATE UNIQUE INDEX one_rating_per_client_order ON reviews(order_id,user_id);
COMMIT;
