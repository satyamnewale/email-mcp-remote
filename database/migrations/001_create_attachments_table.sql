
CREATE TABLE IF NOT EXISTS attachments (
    id UUID PRIMARY KEY,

    user_id TEXT NOT NULL,
    message_id TEXT NOT NULL,

    attachment_id TEXT,
    part_id TEXT,

    filename TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    size_bytes BIGINT NOT NULL,

    bucket_name TEXT,
    object_key TEXT,

    status TEXT NOT NULL DEFAULT 'PENDING_UPLOAD',

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,

    CONSTRAINT attachments_size_positive
        CHECK (size_bytes > 0),

    CONSTRAINT attachments_expiry_valid
        CHECK (expires_at > created_at),

    CONSTRAINT attachments_status_valid
        CHECK (
            status IN (
                'PENDING_UPLOAD',
                'ACTIVE',
                'FAILED',
                'EXPIRED',
                'DELETED'
            )
        ),

    CONSTRAINT attachments_identifier_present
        CHECK (
            attachment_id IS NOT NULL
            OR part_id IS NOT NULL
        ),

    CONSTRAINT attachments_object_fields_consistent
        CHECK (
            (bucket_name IS NULL AND object_key IS NULL)
            OR
            (bucket_name IS NOT NULL AND object_key IS NOT NULL)
        )
);

-- Find a user's attachments efficiently.
CREATE INDEX IF NOT EXISTS idx_attachments_user_created
    ON attachments (user_id, created_at DESC);

-- Find attachments belonging to a Gmail message.
CREATE INDEX IF NOT EXISTS idx_attachments_user_message
    ON attachments (user_id, message_id);

-- Find expired records for cleanup.
CREATE INDEX IF NOT EXISTS idx_attachments_expiry
    ON attachments (expires_at)
    WHERE status IN ('PENDING_UPLOAD', 'ACTIVE', 'FAILED');

-- Find records by their S3 object location.
CREATE INDEX IF NOT EXISTS idx_attachments_object
    ON attachments (bucket_name, object_key)
    WHERE object_key IS NOT NULL;
