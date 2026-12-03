SELECT name, version, provenance, status FROM ai_models WHERE status = 'ACTIVE' ORDER BY name;
SELECT status, to_char(created_at, 'YYYY-MM-DD HH24:MI') AS requested,
       round(extract(epoch FROM finished_at - started_at)::numeric, 1) AS seconds,
       (SELECT count(*) FROM jsonb_object_keys(model_versions)) AS models
FROM ai_jobs ORDER BY created_at DESC LIMIT 6;
