SELECT source_file, raw_rows, inserted_rows, duplicate_rows, rejected_rows,
       raw_rows - inserted_rows - duplicate_rows - rejected_rows AS difference
FROM pipeline_audit ORDER BY loaded_at;
