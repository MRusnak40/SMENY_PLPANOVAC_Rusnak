-- Generated from backend/models.py. Review before execution.

BEGIN;

CREATE TABLE users (
	id SERIAL NOT NULL, 
	email VARCHAR(254) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	full_name VARCHAR(150) NOT NULL, 
	role VARCHAR(20) DEFAULT 'staff' NOT NULL, 
	is_active BOOLEAN DEFAULT true NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_users_role CHECK (role IN ('staff', 'manager'))
);

CREATE UNIQUE INDEX uq_users_email_lower ON users (lower(email));

CREATE TABLE qualifications (
	id SERIAL NOT NULL, 
	name VARCHAR(150) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_qualifications_name_not_blank CHECK (length(btrim(name)) > 0), 
	UNIQUE (name)
);

CREATE TABLE planning_periods (
	month DATE NOT NULL, 
	cutoff_date DATE NOT NULL, 
	from_date DATE, 
	to_date DATE, 
	is_selected BOOLEAN DEFAULT false NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (month), 
	CONSTRAINT ck_planning_periods_custom_range CHECK ((from_date IS NULL AND to_date IS NULL) OR (from_date IS NOT NULL AND to_date IS NOT NULL AND from_date <= to_date AND to_date - from_date < 366 AND date_trunc('month', from_date)::date = month)), 
	CONSTRAINT ck_planning_periods_month_start CHECK (EXTRACT(DAY FROM month) = 1), 
	CONSTRAINT ck_planning_periods_cutoff_date CHECK (cutoff_date <= COALESCE(from_date, month))
);

CREATE UNIQUE INDEX uq_planning_periods_selected ON planning_periods (is_selected) WHERE is_selected;

CREATE TABLE employees (
	user_id INTEGER NOT NULL, 
	profession VARCHAR(100) NOT NULL, 
	profession_type VARCHAR(10) NOT NULL, 
	min_shifts INTEGER, 
	max_shifts INTEGER, 
	max_hours NUMERIC(6, 2), 
	PRIMARY KEY (user_id), 
	CONSTRAINT ck_employees_profession_type CHECK (profession_type IN ('doctor', 'nurse')), 
	CONSTRAINT ck_employees_nonnegative_limits CHECK (min_shifts >= 0 AND max_shifts >= 0 AND max_hours >= 0), 
	CONSTRAINT ck_employees_shift_range CHECK (min_shifts <= max_shifts), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE settings (
	id INTEGER DEFAULT '1' NOT NULL, 
	day_total INTEGER NOT NULL, 
	night_total INTEGER NOT NULL, 
	day_doctors INTEGER NOT NULL, 
	night_doctors INTEGER NOT NULL, 
	day_nurses INTEGER NOT NULL, 
	night_nurses INTEGER NOT NULL, 
	cutoff_days INTEGER NOT NULL, 
	coverage VARCHAR(8) NOT NULL, 
	limit_scope VARCHAR(6) NOT NULL, 
	min_day INTEGER NOT NULL, 
	max_day INTEGER NOT NULL, 
	min_night INTEGER NOT NULL, 
	max_night INTEGER NOT NULL, 
	min_total INTEGER NOT NULL, 
	max_total INTEGER NOT NULL, 
	max_hours NUMERIC(6, 2) NOT NULL, 
	max_consecutive_days INTEGER NOT NULL, 
	max_consecutive_nights INTEGER NOT NULL, 
	rest_enabled BOOLEAN NOT NULL, 
	rest_hours NUMERIC(5, 2) NOT NULL, 
	no_double BOOLEAN NOT NULL, 
	no_day_after_night BOOLEAN NOT NULL, 
	qualification_id INTEGER, 
	qualification_day INTEGER NOT NULL, 
	qualification_night INTEGER NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_settings_singleton CHECK (id = 1), 
	CONSTRAINT ck_settings_coverage CHECK (coverage IN ('weekdays', 'weekends')), 
	CONSTRAINT ck_settings_limit_scope CHECK (limit_scope IN ('week', 'period')), 
	CONSTRAINT ck_settings_staffing_counts CHECK (day_total BETWEEN 0 AND 100 AND night_total BETWEEN 0 AND 100 AND day_doctors BETWEEN 0 AND 100 AND night_doctors BETWEEN 0 AND 100 AND day_nurses BETWEEN 0 AND 100 AND night_nurses BETWEEN 0 AND 100), 
	CONSTRAINT ck_settings_cutoff_days CHECK (cutoff_days BETWEEN 0 AND 60), 
	CONSTRAINT ck_settings_shift_limits CHECK (min_day BETWEEN 0 AND 31 AND max_day BETWEEN min_day AND 31 AND min_night BETWEEN 0 AND 31 AND max_night BETWEEN min_night AND 31 AND min_total BETWEEN 0 AND 62 AND max_total BETWEEN min_total AND 62), 
	CONSTRAINT ck_settings_max_hours CHECK (max_hours BETWEEN 0 AND 744), 
	CONSTRAINT ck_settings_consecutive_limits CHECK (max_consecutive_days BETWEEN 1 AND 31 AND max_consecutive_nights BETWEEN 1 AND 31), 
	CONSTRAINT ck_settings_rest_hours CHECK (rest_hours BETWEEN 0 AND 72 AND (NOT rest_enabled OR rest_hours >= 12)), 
	CONSTRAINT ck_settings_qualification_counts CHECK (qualification_day BETWEEN 0 AND 100 AND qualification_night BETWEEN 0 AND 100), 
	CONSTRAINT ck_settings_qualification_selection CHECK (qualification_id IS NOT NULL OR (qualification_day = 0 AND qualification_night = 0)), 
	FOREIGN KEY(qualification_id) REFERENCES qualifications (id)
);

CREATE TABLE generation_jobs (
	id SERIAL NOT NULL, 
	period_month DATE NOT NULL, 
	created_by INTEGER NOT NULL, 
	mode VARCHAR(10) NOT NULL, 
	processes INTEGER NOT NULL, 
	solution_limit INTEGER, 
	timeout_seconds INTEGER, 
	status VARCHAR(10) DEFAULT 'running' NOT NULL, 
	stale BOOLEAN DEFAULT false NOT NULL, 
	input_snapshot JSONB NOT NULL, 
	reason TEXT, 
	elapsed_ms BIGINT DEFAULT '0' NOT NULL, 
	resumed_at TIMESTAMP WITH TIME ZONE, 
	started_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	finished_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_generation_jobs_mode CHECK (mode IN ('UNLIMITED', 'LIMIT', 'TIMEOUT')), 
	CONSTRAINT ck_generation_jobs_processes CHECK (processes BETWEEN 1 AND 32), 
	CONSTRAINT ck_generation_jobs_mode_configuration CHECK ((mode = 'UNLIMITED' AND solution_limit IS NULL AND timeout_seconds IS NULL) OR (mode = 'LIMIT' AND solution_limit IS NOT NULL AND solution_limit BETWEEN 1 AND 100 AND timeout_seconds IS NULL) OR (mode = 'TIMEOUT' AND timeout_seconds IS NOT NULL AND timeout_seconds BETWEEN 1 AND 3600 AND solution_limit IS NULL)), 
	CONSTRAINT ck_generation_jobs_status CHECK (status IN ('running', 'paused', 'completed', 'stopped', 'failed')), 
	CONSTRAINT ck_generation_jobs_snapshot_object CHECK (jsonb_typeof(input_snapshot) = 'object'), 
	CONSTRAINT ck_generation_jobs_elapsed CHECK (elapsed_ms >= 0), 
	CONSTRAINT ck_generation_jobs_finish_time CHECK (finished_at IS NULL OR finished_at >= started_at), 
	FOREIGN KEY(period_month) REFERENCES planning_periods (month), 
	FOREIGN KEY(created_by) REFERENCES users (id)
);

CREATE INDEX ix_generation_jobs_period_month ON generation_jobs (period_month);

CREATE UNIQUE INDEX uq_generation_jobs_active ON generation_jobs ((true)) WHERE status IN ('running', 'paused');

CREATE TABLE auth_sessions (
	token_hash VARCHAR(64) NOT NULL, 
	user_id INTEGER NOT NULL, 
	csrf_hash VARCHAR(64) NOT NULL, 
	credential_hash VARCHAR(64) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (token_hash), 
	CONSTRAINT ck_auth_sessions_expiry CHECK (expires_at > created_at), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE INDEX ix_auth_sessions_expires_at ON auth_sessions (expires_at);

CREATE INDEX ix_auth_sessions_user_id ON auth_sessions (user_id);

CREATE TABLE refresh_tokens (
	token_hash VARCHAR(64) NOT NULL, 
	family_id VARCHAR(32) NOT NULL, 
	user_id INTEGER NOT NULL, 
	access_token_hash VARCHAR(64) NOT NULL, 
	csrf_hash VARCHAR(64) NOT NULL, 
	credential_hash VARCHAR(64) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	used_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (token_hash), 
	CONSTRAINT ck_refresh_tokens_expiry CHECK (expires_at > created_at), 
	CONSTRAINT ck_refresh_tokens_use_time CHECK (used_at IS NULL OR used_at >= created_at), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE INDEX ix_refresh_tokens_user_id ON refresh_tokens (user_id);

CREATE UNIQUE INDEX uq_refresh_tokens_active_family ON refresh_tokens (family_id) WHERE used_at IS NULL;

CREATE INDEX ix_refresh_tokens_access_token_hash ON refresh_tokens (access_token_hash);

CREATE INDEX ix_refresh_tokens_family_id ON refresh_tokens (family_id);

CREATE INDEX ix_refresh_tokens_expires_at ON refresh_tokens (expires_at);

CREATE TABLE coverage_profiles (
	day_kind VARCHAR(8) NOT NULL, 
	shift_type VARCHAR(5) NOT NULL, 
	total INTEGER NOT NULL, 
	doctors INTEGER NOT NULL, 
	nurses INTEGER NOT NULL, 
	qualification_id INTEGER, 
	qualification_count INTEGER DEFAULT '0' NOT NULL, 
	PRIMARY KEY (day_kind, shift_type), 
	CONSTRAINT ck_coverage_profiles_kind CHECK (day_kind IN ('weekdays', 'weekends') AND shift_type IN ('day', 'night')), 
	CONSTRAINT ck_coverage_profiles_counts CHECK (total BETWEEN 0 AND 100 AND doctors >= 0 AND nurses >= 0 AND doctors + nurses <= total AND qualification_count BETWEEN 0 AND total AND qualification_count + nurses <= total), 
	CONSTRAINT ck_coverage_profiles_qualification CHECK (qualification_id IS NOT NULL OR qualification_count = 0), 
	FOREIGN KEY(qualification_id) REFERENCES qualifications (id)
);

CREATE TABLE employee_qualifications (
	employee_id INTEGER NOT NULL, 
	qualification_id INTEGER NOT NULL, 
	PRIMARY KEY (employee_id, qualification_id), 
	FOREIGN KEY(employee_id) REFERENCES employees (user_id), 
	FOREIGN KEY(qualification_id) REFERENCES qualifications (id)
);

CREATE TABLE employee_links (
	employee_id INTEGER NOT NULL, 
	colleague_id INTEGER NOT NULL, 
	relation_type VARCHAR(8) NOT NULL, 
	PRIMARY KEY (employee_id, colleague_id), 
	CONSTRAINT ck_employee_links_distinct_employees CHECK (employee_id <> colleague_id), 
	CONSTRAINT ck_employee_links_relation_type CHECK (relation_type IN ('blocked', 'required')), 
	FOREIGN KEY(employee_id) REFERENCES employees (user_id), 
	FOREIGN KEY(colleague_id) REFERENCES employees (user_id)
);

CREATE TABLE requests (
	id SERIAL NOT NULL, 
	employee_id INTEGER NOT NULL, 
	kind VARCHAR(20) NOT NULL, 
	from_date DATE NOT NULL, 
	to_date DATE NOT NULL, 
	shift_type VARCHAR(5) DEFAULT 'both' NOT NULL, 
	status VARCHAR(8) DEFAULT 'draft' NOT NULL, 
	colleague_id INTEGER, 
	recurring BOOLEAN DEFAULT false NOT NULL, 
	recurring_days INTEGER[] DEFAULT '{}'::integer[] NOT NULL, 
	reviewed_by INTEGER, 
	reviewed_at TIMESTAMP WITH TIME ZONE, 
	submitted_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_requests_kind CHECK (kind IN ('vacation', 'available', 'unavailable', 'prefer_day', 'prefer_night', 'prefer_colleague')), 
	CONSTRAINT ck_requests_date_range CHECK (from_date <= to_date), 
	CONSTRAINT ck_requests_shift_type CHECK (shift_type IN ('day', 'night', 'both')), 
	CONSTRAINT ck_requests_status CHECK (status IN ('draft', 'pending', 'recorded', 'approved', 'rejected')), 
	CONSTRAINT ck_requests_colleague_kind CHECK ((kind = 'prefer_colleague' AND colleague_id IS NOT NULL) OR (kind <> 'prefer_colleague' AND colleague_id IS NULL)), 
	CONSTRAINT ck_requests_distinct_colleague CHECK (colleague_id IS NULL OR colleague_id <> employee_id), 
	CONSTRAINT ck_requests_weekday_values CHECK (array_position(recurring_days, NULL) IS NULL AND recurring_days <@ ARRAY[0, 1, 2, 3, 4, 5, 6]::integer[]), 
	CONSTRAINT ck_requests_recurrence CHECK ((recurring AND cardinality(recurring_days) > 0) OR (NOT recurring AND cardinality(recurring_days) = 0)), 
	FOREIGN KEY(employee_id) REFERENCES employees (user_id), 
	FOREIGN KEY(colleague_id) REFERENCES employees (user_id), 
	FOREIGN KEY(reviewed_by) REFERENCES users (id)
);

CREATE INDEX ix_requests_employee_id ON requests (employee_id);

CREATE TABLE generation_workers (
	id SERIAL NOT NULL, 
	job_id INTEGER NOT NULL, 
	worker_no INTEGER NOT NULL, 
	status VARCHAR(12) DEFAULT 'queued' NOT NULL, 
	found INTEGER DEFAULT '0' NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_generation_workers_job_number UNIQUE (job_id, worker_no), 
	CONSTRAINT ck_generation_workers_number CHECK (worker_no BETWEEN 1 AND 32), 
	CONSTRAINT ck_generation_workers_status CHECK (status IN ('queued', 'running', 'paused', 'completed', 'stopped', 'failed')), 
	CONSTRAINT ck_generation_workers_found CHECK (found >= 0), 
	FOREIGN KEY(job_id) REFERENCES generation_jobs (id)
);

CREATE TABLE schedules (
	id SERIAL NOT NULL, 
	period_month DATE NOT NULL, 
	job_id INTEGER, 
	name VARCHAR(150) NOT NULL, 
	status VARCHAR(9) DEFAULT 'draft' NOT NULL, 
	created_by INTEGER NOT NULL, 
	published_by INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	published_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_schedules_name_not_blank CHECK (length(btrim(name)) > 0), 
	CONSTRAINT ck_schedules_status CHECK (status IN ('draft', 'published')), 
	CONSTRAINT ck_schedules_publication_metadata CHECK ((status = 'draft' AND published_by IS NULL AND published_at IS NULL) OR (status = 'published' AND published_by IS NOT NULL AND published_at IS NOT NULL)), 
	CONSTRAINT ck_schedules_publication_time CHECK (published_at IS NULL OR published_at >= created_at), 
	FOREIGN KEY(period_month) REFERENCES planning_periods (month), 
	FOREIGN KEY(job_id) REFERENCES generation_jobs (id), 
	FOREIGN KEY(created_by) REFERENCES users (id), 
	FOREIGN KEY(published_by) REFERENCES users (id)
);

CREATE UNIQUE INDEX uq_schedules_published_period ON schedules (period_month) WHERE status = 'published';

CREATE INDEX ix_schedules_job_id ON schedules (job_id);

CREATE INDEX ix_schedules_period_month ON schedules (period_month);

CREATE TABLE limit_rules (
	id SERIAL NOT NULL, 
	employee_id INTEGER, 
	scope VARCHAR(6) NOT NULL, 
	from_date DATE, 
	to_date DATE, 
	min_day INTEGER, 
	max_day INTEGER, 
	min_night INTEGER, 
	max_night INTEGER, 
	min_total INTEGER, 
	max_total INTEGER, 
	max_consecutive_days INTEGER, 
	max_consecutive_nights INTEGER, 
	max_hours NUMERIC(8, 2), 
	rest_hours NUMERIC(8, 2), 
	rest_enabled BOOLEAN, 
	no_double BOOLEAN, 
	no_day_after_night BOOLEAN, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_limit_rules_scope CHECK (scope IN ('week', 'period')), 
	CONSTRAINT ck_limit_rules_dates CHECK ((from_date IS NULL AND to_date IS NULL) OR (from_date IS NOT NULL AND to_date IS NOT NULL AND from_date <= to_date)), 
	CONSTRAINT ck_limit_rules_nonnegative CHECK (min_day >= 0 AND max_day >= 0 AND min_night >= 0 AND max_night >= 0 AND min_total >= 0 AND max_total >= 0 AND max_hours >= 0), 
	CONSTRAINT ck_limit_rules_ranges CHECK (min_day <= max_day AND min_night <= max_night AND min_total <= max_total), 
	CONSTRAINT ck_limit_rules_scope_bounds CHECK (COALESCE(min_day, 0) <= CASE WHEN scope = 'week' THEN 7 ELSE 366 END AND COALESCE(max_day, 0) <= CASE WHEN scope = 'week' THEN 7 ELSE 366 END AND COALESCE(min_night, 0) <= CASE WHEN scope = 'week' THEN 7 ELSE 366 END AND COALESCE(max_night, 0) <= CASE WHEN scope = 'week' THEN 7 ELSE 366 END AND COALESCE(min_total, 0) <= CASE WHEN scope = 'week' THEN 14 ELSE 732 END AND COALESCE(max_total, 0) <= CASE WHEN scope = 'week' THEN 14 ELSE 732 END AND COALESCE(max_hours, 0) <= CASE WHEN scope = 'week' THEN 168 ELSE 8784 END), 
	CONSTRAINT ck_limit_rules_consecutive CHECK (max_consecutive_days BETWEEN 1 AND 366 AND max_consecutive_nights BETWEEN 1 AND 366), 
	CONSTRAINT ck_limit_rules_rest CHECK (rest_hours BETWEEN 0 AND 72 AND (rest_enabled IS NOT TRUE OR (rest_hours IS NOT NULL AND rest_hours >= 12))), 
	FOREIGN KEY(employee_id) REFERENCES employees (user_id)
);

CREATE INDEX ix_limit_rules_employee_id ON limit_rules (employee_id);

CREATE TABLE cooperation_rules (
	id SERIAL NOT NULL, 
	employee_id INTEGER NOT NULL, 
	relation_type VARCHAR(8) NOT NULL, 
	enabled BOOLEAN DEFAULT true NOT NULL, 
	from_date DATE, 
	to_date DATE, 
	shift_type VARCHAR(5) DEFAULT 'both' NOT NULL, 
	weekdays_mask INTEGER DEFAULT '127' NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_cooperation_rules_kind CHECK (relation_type IN ('blocked', 'required') AND shift_type IN ('day', 'night', 'both')), 
	CONSTRAINT ck_cooperation_rules_weekdays CHECK (weekdays_mask BETWEEN 1 AND 127), 
	CONSTRAINT ck_cooperation_rules_dates CHECK ((from_date IS NULL AND to_date IS NULL) OR (from_date IS NOT NULL AND to_date IS NOT NULL AND from_date <= to_date)), 
	CONSTRAINT ck_cooperation_rules_suspension CHECK (enabled OR from_date IS NOT NULL), 
	FOREIGN KEY(employee_id) REFERENCES employees (user_id)
);

CREATE INDEX ix_cooperation_rules_employee_id ON cooperation_rules (employee_id);

CREATE TABLE shifts (
	id SERIAL NOT NULL, 
	schedule_id INTEGER NOT NULL, 
	shift_date DATE NOT NULL, 
	type VARCHAR(5) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_shifts_schedule_date_type UNIQUE (schedule_id, shift_date, type), 
	CONSTRAINT ck_shifts_type CHECK (type IN ('day', 'night')), 
	FOREIGN KEY(schedule_id) REFERENCES schedules (id)
);

CREATE TABLE cooperation_members (
	rule_id INTEGER NOT NULL, 
	colleague_id INTEGER NOT NULL, 
	PRIMARY KEY (rule_id, colleague_id), 
	FOREIGN KEY(rule_id) REFERENCES cooperation_rules (id) ON DELETE CASCADE, 
	FOREIGN KEY(colleague_id) REFERENCES employees (user_id)
);

CREATE TABLE assignments (
	id SERIAL NOT NULL, 
	shift_id INTEGER NOT NULL, 
	employee_id INTEGER NOT NULL, 
	assigned_by INTEGER NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_assignments_shift_employee UNIQUE (shift_id, employee_id), 
	FOREIGN KEY(shift_id) REFERENCES shifts (id), 
	FOREIGN KEY(employee_id) REFERENCES employees (user_id), 
	FOREIGN KEY(assigned_by) REFERENCES users (id)
);

CREATE INDEX ix_assignments_employee_id ON assignments (employee_id);

CREATE TABLE swaps (
	id SERIAL NOT NULL, 
	sender_id INTEGER NOT NULL, 
	offered_shift_id INTEGER NOT NULL, 
	status VARCHAR(9) DEFAULT 'pending' NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	resolved_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_swaps_status CHECK (status IN ('pending', 'accepted', 'rejected', 'cancelled')), 
	CONSTRAINT ck_swaps_resolution_metadata CHECK ((status = 'pending' AND resolved_at IS NULL) OR (status <> 'pending' AND resolved_at IS NOT NULL)), 
	CONSTRAINT ck_swaps_resolution_time CHECK (resolved_at IS NULL OR resolved_at >= created_at), 
	FOREIGN KEY(sender_id) REFERENCES employees (user_id), 
	FOREIGN KEY(offered_shift_id) REFERENCES shifts (id)
);

CREATE INDEX ix_swaps_offered_shift_id ON swaps (offered_shift_id);

CREATE INDEX ix_swaps_sender_id ON swaps (sender_id);

CREATE TABLE swap_candidates (
	id SERIAL NOT NULL, 
	swap_id INTEGER NOT NULL, 
	position INTEGER NOT NULL, 
	recipient_id INTEGER NOT NULL, 
	target_shift_id INTEGER NOT NULL, 
	status VARCHAR(9) DEFAULT 'pending' NOT NULL, 
	responded_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_swap_candidates_recipient UNIQUE (swap_id, recipient_id), 
	CONSTRAINT uq_swap_candidates_position UNIQUE (swap_id, position), 
	CONSTRAINT ck_swap_candidates_position CHECK (position >= 0), 
	CONSTRAINT ck_swap_candidates_status CHECK (status IN ('pending', 'accepted', 'rejected', 'cancelled')), 
	CONSTRAINT ck_swap_candidates_response_time CHECK (status NOT IN ('accepted', 'rejected') OR responded_at IS NOT NULL), 
	CONSTRAINT ck_swap_candidates_pending_response CHECK (status <> 'pending' OR responded_at IS NULL), 
	FOREIGN KEY(swap_id) REFERENCES swaps (id), 
	FOREIGN KEY(recipient_id) REFERENCES employees (user_id), 
	FOREIGN KEY(target_shift_id) REFERENCES shifts (id)
);

CREATE INDEX ix_swap_candidates_recipient_id ON swap_candidates (recipient_id);

CREATE INDEX ix_swap_candidates_target_shift_id ON swap_candidates (target_shift_id);

CREATE UNIQUE INDEX uq_swap_candidates_accepted ON swap_candidates (swap_id) WHERE status = 'accepted';

COMMIT;

