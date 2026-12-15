-- CampusFind database schema (PostgreSQL).
-- Generated from app/models.py by scripts/export_schema.py. The app creates these tables itself on startup.

CREATE TABLE alerts (
	id SERIAL NOT NULL, 
	rule VARCHAR(40) NOT NULL, 
	level VARCHAR(10) NOT NULL, 
	message VARCHAR(500) NOT NULL, 
	delivered BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);
CREATE INDEX ix_alerts_rule ON alerts (rule);

CREATE TABLE locations (
	id SERIAL NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name)
);

CREATE TABLE users (
	id SERIAL NOT NULL, 
	email VARCHAR(254) NOT NULL, 
	name VARCHAR(80) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	role VARCHAR(10) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_users_role CHECK (role IN ('user', 'admin')), 
	UNIQUE (email)
);

CREATE TABLE items (
	id SERIAL NOT NULL, 
	type VARCHAR(10) NOT NULL, 
	title VARCHAR(100) NOT NULL, 
	description TEXT NOT NULL, 
	category VARCHAR(20) NOT NULL, 
	location_id INTEGER NOT NULL, 
	location_detail VARCHAR(120), 
	date DATE NOT NULL, 
	status VARCHAR(10) NOT NULL, 
	secret_detail VARCHAR(200), 
	verification_prompt VARCHAR(200), 
	photo_path VARCHAR(255), 
	owner_id INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	resolved_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_items_type CHECK (type IN ('lost', 'found')), 
	CONSTRAINT ck_items_category CHECK (category IN ('electronics', 'documents', 'keys', 'bags', 'clothing', 'accessories', 'books', 'other')), 
	CONSTRAINT ck_items_status CHECK (status IN ('active', 'resolved')), 
	CONSTRAINT ck_items_secret_only_found CHECK (type = 'found' OR secret_detail IS NULL), 
	FOREIGN KEY(location_id) REFERENCES locations (id), 
	FOREIGN KEY(owner_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE INDEX ix_items_category ON items (category);
CREATE INDEX ix_items_date ON items (date);
CREATE INDEX ix_items_owner ON items (owner_id);
CREATE INDEX ix_items_status_type ON items (status, type);

CREATE TABLE claims (
	id SERIAL NOT NULL, 
	item_id INTEGER NOT NULL, 
	claimant_id INTEGER NOT NULL, 
	message TEXT NOT NULL, 
	verification_answer VARCHAR(300), 
	status VARCHAR(10) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	decided_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_claims_status CHECK (status IN ('pending', 'approved', 'rejected', 'withdrawn')), 
	FOREIGN KEY(item_id) REFERENCES items (id) ON DELETE CASCADE, 
	FOREIGN KEY(claimant_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE INDEX ix_claims_claimant ON claims (claimant_id);
CREATE INDEX ix_claims_item ON claims (item_id);

CREATE TABLE matches (
	id SERIAL NOT NULL, 
	lost_item_id INTEGER NOT NULL, 
	found_item_id INTEGER NOT NULL, 
	score INTEGER NOT NULL, 
	reason VARCHAR(300) NOT NULL, 
	source VARCHAR(20) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_matches_pair UNIQUE (lost_item_id, found_item_id), 
	CONSTRAINT ck_matches_score CHECK (score BETWEEN 0 AND 100), 
	FOREIGN KEY(lost_item_id) REFERENCES items (id) ON DELETE CASCADE, 
	FOREIGN KEY(found_item_id) REFERENCES items (id) ON DELETE CASCADE
);
CREATE INDEX ix_matches_found_item_id ON matches (found_item_id);
CREATE INDEX ix_matches_lost_item_id ON matches (lost_item_id);
