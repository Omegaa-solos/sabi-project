CREATE TABLE profiles (
 id INTEGER PRIMARY KEY,
 user_id INTEGER NOT NULL REFERENCES users(id),
 bio TEXT NOT NULL,
 skills TEXT NOT NULL
);
CREATE TABLE verification_records (
 id INTEGER PRIMARY KEY,
 user_id INTEGER NOT NULL REFERENCES users(id),
 kind TEXT NOT NULL,
 status TEXT NOT NULL,
 reviewer INTEGER REFERENCES users(id)
);
CREATE TABLE task_events (
 id INTEGER PRIMARY KEY,
 task_id INTEGER NOT NULL REFERENCES tasks(id),
 actor INTEGER NOT NULL REFERENCES users(id),
 status TEXT NOT NULL,
 created_at INTEGER NOT NULL
);
CREATE TABLE bids (
 id INTEGER PRIMARY KEY,
 task_id INTEGER NOT NULL REFERENCES tasks(id),
 user_id INTEGER NOT NULL REFERENCES users(id),
 amount INTEGER NOT NULL CHECK(amount>0),
 timeline TEXT NOT NULL,
 message TEXT NOT NULL
);
CREATE TABLE services (
 id INTEGER PRIMARY KEY,
 user_id INTEGER NOT NULL REFERENCES users(id),
 category_id INTEGER NOT NULL REFERENCES categories(id),
 title TEXT NOT NULL,
 price INTEGER NOT NULL CHECK(price>0)
);
CREATE TABLE service_packages (
 id INTEGER PRIMARY KEY,
 service_id INTEGER NOT NULL REFERENCES services(id),
 title TEXT NOT NULL,
 price INTEGER NOT NULL CHECK(price>0)
);
CREATE TABLE portfolio_items (
 id INTEGER PRIMARY KEY,
 service_id INTEGER NOT NULL REFERENCES services(id),
 url TEXT NOT NULL
);
CREATE TABLE listings (
 id INTEGER PRIMARY KEY,
 user_id INTEGER NOT NULL REFERENCES users(id),
 category_id INTEGER NOT NULL REFERENCES categories(id),
 title TEXT NOT NULL,
 price INTEGER NOT NULL CHECK(price>0),
 zone_id INTEGER NOT NULL REFERENCES zones(id),
 condition TEXT NOT NULL,
 photo TEXT
);
CREATE TABLE orders (
 id INTEGER PRIMARY KEY,
 client INTEGER NOT NULL REFERENCES users(id),
 provider INTEGER REFERENCES users(id),
 task_id INTEGER REFERENCES tasks(id),
 listing_id INTEGER REFERENCES listings(id),
 service_id INTEGER REFERENCES services(id),
 amount INTEGER NOT NULL CHECK(amount>0),
 status TEXT NOT NULL,
 reference TEXT NOT NULL UNIQUE,
 currency TEXT NOT NULL
);
CREATE TABLE escrow_transactions (
 id INTEGER PRIMARY KEY,
 order_id INTEGER NOT NULL REFERENCES orders(id),
 kind TEXT NOT NULL,
 amount INTEGER NOT NULL CHECK(amount>0),
 reference TEXT NOT NULL UNIQUE
);
CREATE TABLE ledger_entries (
 id INTEGER PRIMARY KEY,
 transaction_id INTEGER NOT NULL REFERENCES escrow_transactions(id),
 debit TEXT NOT NULL,
 credit TEXT NOT NULL,
 amount INTEGER NOT NULL CHECK(amount>0),
 created_at INTEGER NOT NULL
);
CREATE TABLE payouts (
 id INTEGER PRIMARY KEY,
 user_id INTEGER NOT NULL REFERENCES users(id),
 amount INTEGER NOT NULL CHECK(amount>0),
 reference TEXT NOT NULL UNIQUE,
 status TEXT NOT NULL
);
CREATE TABLE wallets (
 id INTEGER PRIMARY KEY,
 user_id INTEGER NOT NULL UNIQUE REFERENCES users(id),
 account TEXT NOT NULL UNIQUE
);
CREATE TABLE conversations (
 id INTEGER PRIMARY KEY,
 order_id INTEGER NOT NULL REFERENCES orders(id)
);
CREATE TABLE messages (
 id INTEGER PRIMARY KEY,
 conversation_id INTEGER NOT NULL REFERENCES conversations(id),
 user_id INTEGER NOT NULL REFERENCES users(id),
 body TEXT NOT NULL,
 created_at INTEGER NOT NULL,
 flagged INTEGER NOT NULL
);
CREATE TABLE reviews (
 id INTEGER PRIMARY KEY,
 order_id INTEGER NOT NULL REFERENCES orders(id),
 user_id INTEGER NOT NULL REFERENCES users(id),
 recipient INTEGER NOT NULL REFERENCES users(id),
 rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5),
 body TEXT NOT NULL
);
CREATE TABLE disputes (
 id INTEGER PRIMARY KEY,
 order_id INTEGER NOT NULL REFERENCES orders(id),
 user_id INTEGER NOT NULL REFERENCES users(id),
 reason TEXT NOT NULL,
 status TEXT NOT NULL
);
CREATE TABLE dispute_evidence (
 id INTEGER PRIMARY KEY,
 dispute_id INTEGER NOT NULL REFERENCES disputes(id),
 url TEXT NOT NULL
);
CREATE TABLE badges (
 id INTEGER PRIMARY KEY,
 title TEXT NOT NULL UNIQUE,
 issuer TEXT NOT NULL
);
CREATE TABLE user_badges (
 id INTEGER PRIMARY KEY,
 user_id INTEGER NOT NULL REFERENCES users(id),
 badge_id INTEGER NOT NULL REFERENCES badges(id)
);
CREATE TABLE notifications (
 id INTEGER PRIMARY KEY,
 user_id INTEGER NOT NULL REFERENCES users(id),
 body TEXT NOT NULL,
 seen INTEGER NOT NULL
);
CREATE TABLE recurring_tasks (
 id INTEGER PRIMARY KEY,
 task_id INTEGER NOT NULL REFERENCES tasks(id),
 interval_days INTEGER NOT NULL,
 next_at INTEGER NOT NULL
);
CREATE TABLE organisations (
 id INTEGER PRIMARY KEY,
 owner INTEGER NOT NULL REFERENCES users(id),
 name TEXT NOT NULL
);
CREATE TABLE insurance_claims (
 id INTEGER PRIMARY KEY,
 dispute_id INTEGER NOT NULL REFERENCES disputes(id),
 amount INTEGER NOT NULL CHECK(amount>0),
 status TEXT NOT NULL
);
CREATE TABLE reports (
 id INTEGER PRIMARY KEY,
 user_id INTEGER NOT NULL REFERENCES users(id),
 target TEXT NOT NULL,
 reason TEXT NOT NULL,
 status TEXT NOT NULL
);
CREATE TABLE webhook_events (
 id INTEGER PRIMARY KEY,
 reference TEXT NOT NULL UNIQUE,
 payload TEXT NOT NULL,
 status TEXT NOT NULL,
 attempts INTEGER NOT NULL,
 next_at INTEGER NOT NULL
);
CREATE TABLE settings (
 id INTEGER PRIMARY KEY,
 name TEXT NOT NULL UNIQUE,
 value TEXT NOT NULL
);
CREATE TABLE audit_logs (
 id INTEGER PRIMARY KEY,
 actor INTEGER NOT NULL REFERENCES users(id),
 action TEXT NOT NULL,
 created_at INTEGER NOT NULL
);
CREATE TABLE sessions (
 id INTEGER PRIMARY KEY,
 user_id INTEGER NOT NULL REFERENCES users(id),
 token TEXT NOT NULL UNIQUE,
 expires INTEGER NOT NULL
);
CREATE TABLE zones (
 id INTEGER PRIMARY KEY,
 name TEXT NOT NULL UNIQUE
);
CREATE TABLE categories (
 id INTEGER PRIMARY KEY,
 name TEXT NOT NULL UNIQUE
);
CREATE TABLE users (
 id INTEGER PRIMARY KEY,
 name TEXT NOT NULL,
 email TEXT NOT NULL UNIQUE,
 matric TEXT NOT NULL UNIQUE,
 phone TEXT UNIQUE,
 password TEXT,
 role TEXT NOT NULL,
 level INTEGER NOT NULL,
 zone_id INTEGER NOT NULL REFERENCES zones(id)
);
CREATE TABLE tasks (
 id INTEGER PRIMARY KEY,
 client INTEGER NOT NULL REFERENCES users(id),
 provider INTEGER REFERENCES users(id),
 category_id INTEGER NOT NULL REFERENCES categories(id),
 title TEXT NOT NULL,
 pickup INTEGER NOT NULL REFERENCES zones(id),
 zone_id INTEGER NOT NULL REFERENCES zones(id),
 deadline INTEGER NOT NULL,
 budget INTEGER NOT NULL CHECK(budget>0),
 status TEXT NOT NULL,
 created_at INTEGER NOT NULL
);
CREATE INDEX profiles_user_id ON profiles(user_id);
CREATE INDEX verification_records_user_id ON verification_records(user_id);
CREATE INDEX verification_records_status ON verification_records(status);
CREATE INDEX verification_records_reviewer ON verification_records(reviewer);
CREATE INDEX task_events_task_id ON task_events(task_id);
CREATE INDEX task_events_actor ON task_events(actor);
CREATE INDEX task_events_status ON task_events(status);
CREATE INDEX bids_task_id ON bids(task_id);
CREATE INDEX bids_user_id ON bids(user_id);
CREATE INDEX services_user_id ON services(user_id);
CREATE INDEX services_category_id ON services(category_id);
CREATE INDEX service_packages_service_id ON service_packages(service_id);
CREATE INDEX portfolio_items_service_id ON portfolio_items(service_id);
CREATE INDEX listings_user_id ON listings(user_id);
CREATE INDEX listings_category_id ON listings(category_id);
CREATE INDEX listings_zone_id ON listings(zone_id);
CREATE INDEX orders_client ON orders(client);
CREATE INDEX orders_provider ON orders(provider);
CREATE INDEX orders_task_id ON orders(task_id);
CREATE INDEX orders_listing_id ON orders(listing_id);
CREATE INDEX orders_service_id ON orders(service_id);
CREATE INDEX orders_status ON orders(status);
CREATE INDEX escrow_transactions_order_id ON escrow_transactions(order_id);
CREATE INDEX ledger_entries_transaction_id ON ledger_entries(transaction_id);
CREATE INDEX payouts_user_id ON payouts(user_id);
CREATE INDEX payouts_status ON payouts(status);
CREATE INDEX conversations_order_id ON conversations(order_id);
CREATE INDEX messages_conversation_id ON messages(conversation_id);
CREATE INDEX messages_user_id ON messages(user_id);
CREATE INDEX reviews_order_id ON reviews(order_id);
CREATE INDEX reviews_user_id ON reviews(user_id);
CREATE INDEX reviews_recipient ON reviews(recipient);
CREATE INDEX disputes_order_id ON disputes(order_id);
CREATE INDEX disputes_user_id ON disputes(user_id);
CREATE INDEX disputes_status ON disputes(status);
CREATE INDEX dispute_evidence_dispute_id ON dispute_evidence(dispute_id);
CREATE INDEX user_badges_user_id ON user_badges(user_id);
CREATE INDEX user_badges_badge_id ON user_badges(badge_id);
CREATE INDEX notifications_user_id ON notifications(user_id);
CREATE INDEX recurring_tasks_task_id ON recurring_tasks(task_id);
CREATE INDEX organisations_owner ON organisations(owner);
CREATE INDEX insurance_claims_dispute_id ON insurance_claims(dispute_id);
CREATE INDEX insurance_claims_status ON insurance_claims(status);
CREATE INDEX reports_user_id ON reports(user_id);
CREATE INDEX reports_status ON reports(status);
CREATE INDEX webhook_events_status ON webhook_events(status);
CREATE INDEX audit_logs_actor ON audit_logs(actor);
CREATE INDEX sessions_user_id ON sessions(user_id);
CREATE INDEX users_zone_id ON users(zone_id);
CREATE INDEX tasks_client ON tasks(client);
CREATE INDEX tasks_provider ON tasks(provider);
CREATE INDEX tasks_category_id ON tasks(category_id);
CREATE INDEX tasks_pickup ON tasks(pickup);
CREATE INDEX tasks_zone_id ON tasks(zone_id);
CREATE INDEX tasks_deadline ON tasks(deadline);
CREATE INDEX tasks_status ON tasks(status);
CREATE TRIGGER immutable_UPDATE BEFORE UPDATE ON ledger_entries BEGIN SELECT RAISE(ABORT,'Immutable ledger'); END;
CREATE TRIGGER immutable_DELETE BEFORE DELETE ON ledger_entries BEGIN SELECT RAISE(ABORT,'Immutable ledger'); END;
