-- prida volitelne intervaly do existujiciho mesicniho schematu; zadne radky nemaze.
BEGIN;
ALTER TABLE planning_periods ADD COLUMN IF NOT EXISTS from_date DATE;
ALTER TABLE planning_periods ADD COLUMN IF NOT EXISTS to_date DATE;
ALTER TABLE planning_periods ADD COLUMN IF NOT EXISTS is_selected BOOLEAN NOT NULL DEFAULT false;
ALTER TABLE planning_periods DROP CONSTRAINT IF EXISTS ck_planning_periods_cutoff_date;
ALTER TABLE planning_periods ADD CONSTRAINT ck_planning_periods_cutoff_date
    CHECK (cutoff_date <= COALESCE(from_date, month));
CREATE UNIQUE INDEX IF NOT EXISTS uq_planning_periods_selected
    ON planning_periods (is_selected) WHERE is_selected;
DO $migration$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conrelid = 'planning_periods'::regclass
          AND conname = 'ck_planning_periods_custom_range'
    ) THEN
        ALTER TABLE planning_periods ADD CONSTRAINT ck_planning_periods_custom_range
        CHECK (
            (from_date IS NULL AND to_date IS NULL) OR
            (from_date IS NOT NULL AND to_date IS NOT NULL AND from_date <= to_date
             AND to_date - from_date < 366 AND date_trunc('month', from_date)::date = month)
        );
    END IF;
END
$migration$;
COMMIT;
