-- How many rows the main tables hold: counts only, no names or results.
SELECT t.name AS "table", t.n AS "rows" FROM (
  SELECT 1 AS o, 'users' AS name, count(*) AS n FROM users UNION ALL
  SELECT 2, 'roles', count(*) FROM roles UNION ALL
  SELECT 3, 'facilities', count(*) FROM facilities UNION ALL
  SELECT 4, 'patients', count(*) FROM patients UNION ALL
  SELECT 5, 'clinical_records', count(*) FROM clinical_records UNION ALL
  SELECT 6, 'consents', count(*) FROM consents UNION ALL
  SELECT 7, 'imaging_studies', count(*) FROM imaging_studies UNION ALL
  SELECT 8, 'histopathology_specimens', count(*) FROM histopathology_specimens UNION ALL
  SELECT 9, 'ai_models', count(*) FROM ai_models UNION ALL
  SELECT 10, 'ai_jobs', count(*) FROM ai_jobs UNION ALL
  SELECT 11, 'explainability_artifacts', count(*) FROM explainability_artifacts UNION ALL
  SELECT 12, 'notifications', count(*) FROM notifications UNION ALL
  SELECT 13, 'sync_operations', count(*) FROM sync_operations UNION ALL
  SELECT 14, 'audit_logs', count(*) FROM audit_logs
) t ORDER BY t.o;
