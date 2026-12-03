SELECT seq, to_char(occurred_at, 'MM-DD HH24:MI:SS') AS at, action, outcome,
       left(prev_hash, 12) AS prev_hash, left(row_hash, 12) AS row_hash
FROM audit_logs ORDER BY seq DESC LIMIT 10;
