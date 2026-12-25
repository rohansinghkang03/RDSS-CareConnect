-- Apply explicitly before enabling REPLY_RECOVERY_ENABLED. Never runs on import.
-- Temporary undelivered reply content is private; sent/superseded content is cleared.
BEGIN;
DO $$ BEGIN
 IF to_regclass('whatsapp_receipts') IS NULL THEN RAISE EXCEPTION 'Apply phase2_schema.sql first'; END IF;
END $$;
CREATE TABLE IF NOT EXISTS whatsapp_reply_recovery (
 message_hash TEXT PRIMARY KEY REFERENCES whatsapp_receipts(message_hash) ON DELETE CASCADE,
 sender_hash TEXT NOT NULL,
 state_after TEXT NOT NULL,
 payload JSONB,
 outcome TEXT NOT NULL CHECK(outcome IN ('prepared','sending','failed','unknown','sent','superseded')),
 attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts>=0),
 updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
 created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS whatsapp_reply_recovery_sender ON whatsapp_reply_recovery(sender_hash,created_at DESC);
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM (VALUES ('message_hash','text'),('sender_hash','text'),('state_after','text'),('payload','jsonb'),('outcome','text'),('attempts','integer'),('updated_at','timestamp with time zone'),('created_at','timestamp with time zone')) AS expected(name,kind)
 LEFT JOIN information_schema.columns c ON c.table_schema=current_schema() AND c.table_name='whatsapp_reply_recovery' AND c.column_name=expected.name
 WHERE c.data_type IS DISTINCT FROM expected.kind) THEN RAISE EXCEPTION 'Incompatible reply recovery schema'; END IF;
 IF NOT EXISTS(SELECT 1 FROM pg_constraint WHERE conrelid='whatsapp_reply_recovery'::regclass AND contype='p' AND pg_get_constraintdef(oid)='PRIMARY KEY (message_hash)')
 OR NOT EXISTS(SELECT 1 FROM pg_constraint WHERE conrelid='whatsapp_reply_recovery'::regclass AND contype='f' AND confrelid='whatsapp_receipts'::regclass AND confdeltype='c')
 THEN RAISE EXCEPTION 'Reply recovery keys are incompatible'; END IF;
 IF NOT EXISTS(SELECT 1 FROM pg_constraint WHERE conrelid='whatsapp_reply_recovery'::regclass AND contype='c' AND pg_get_constraintdef(oid) LIKE '%outcome%' AND pg_get_constraintdef(oid) LIKE '%prepared%' AND pg_get_constraintdef(oid) LIKE '%superseded%')
 THEN RAISE EXCEPTION 'Reply recovery outcome constraint missing'; END IF;
END $$;
COMMIT;
