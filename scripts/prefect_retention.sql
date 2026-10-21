-- Prefect retention: keep the last 14 days of flow runs and logs in prefect_db.
--
-- Prefect OSS keeps flow runs, task runs, their states and logs forever (only events have a
-- built-in retention), so the database grows until the server thrashes against its memory cap.
-- Deleting a flow_run cascades to its states, task runs, task-run states and inputs; log has no
-- foreign key and is deleted by timestamp. Batched so no lock is held for long.
--
-- Run (cron, weekly; see the crontab entry):
--   docker exec -i my-postgres psql -U liuhaochen -d prefect_db -q < scripts/prefect_retention.sql

\timing off
\set ON_ERROR_STOP on
-- No parallel workers: they allocate in the container's /dev/shm (64 MB by default) and the batch
-- subqueries overflow it ("could not resize shared memory segment ... No space left on device").
SET max_parallel_workers_per_gather = 0;
SET max_parallel_maintenance_workers = 0;

SELECT now() AS started,
       (SELECT count(*) FROM flow_run) AS flow_runs,
       (SELECT count(*) FROM task_run) AS task_runs,
       (SELECT count(*) FROM log)      AS logs;

DO $$
DECLARE n int;
BEGIN
  LOOP
    DELETE FROM flow_run WHERE id IN (
      SELECT id FROM flow_run WHERE created < now() - interval '14 days' LIMIT 5000);
    GET DIAGNOSTICS n = ROW_COUNT;
    EXIT WHEN n = 0;
    COMMIT;
  END LOOP;
  LOOP
    DELETE FROM log WHERE id IN (
      SELECT id FROM log WHERE timestamp < now() - interval '14 days' LIMIT 50000);
    GET DIAGNOSTICS n = ROW_COUNT;
    EXIT WHEN n = 0;
    COMMIT;
  END LOOP;
END $$;

-- Plain VACUUM marks the freed space reusable (the files do not shrink; that is VACUUM FULL,
-- which copies each table and is a one-off, not for cron).
VACUUM ANALYZE flow_run, flow_run_state, task_run, task_run_state, log, flow_run_input;

SELECT now() AS finished,
       (SELECT count(*) FROM flow_run) AS flow_runs,
       (SELECT count(*) FROM task_run) AS task_runs,
       (SELECT count(*) FROM log)      AS logs,
       pg_size_pretty(pg_database_size('prefect_db')) AS db_size;
