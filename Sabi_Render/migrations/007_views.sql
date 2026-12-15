BEGIN;
CREATE TABLE job_views (
    user_id INTEGER PRIMARY KEY REFERENCES users(id),
    layout TEXT NOT NULL CHECK(layout IN ('list','grid')),
    density TEXT NOT NULL CHECK(density IN ('compact','regular','roomy')),
    ordering TEXT NOT NULL CHECK(ordering IN ('default','recent','title','area','deadline','amount'))
);
ALTER TABLE tasks ADD COLUMN description TEXT NOT NULL DEFAULT '';
ALTER TABLE tasks ADD COLUMN meeting_point TEXT NOT NULL DEFAULT '';
ALTER TABLE tasks ADD COLUMN map_cell INTEGER CHECK(map_cell BETWEEN 1 AND 15);
ALTER TABLE tasks ADD COLUMN map_url TEXT NOT NULL DEFAULT '';
COMMIT;
