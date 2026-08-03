CREATE TABLE IF NOT EXISTS guild_settings (
    guild_id                    BIGINT PRIMARY KEY,
    guild_name                  TEXT NOT NULL DEFAULT '',
    afk_channel_id              BIGINT,
    afk_interval_seconds        INTEGER NOT NULL DEFAULT 300,
    verification_timeout_seconds INTEGER NOT NULL DEFAULT 60,
    skip_camera                 BOOLEAN NOT NULL DEFAULT FALSE,
    tracked_channels            BIGINT[] NOT NULL DEFAULT '{}',
    ignored_channels            BIGINT[] NOT NULL DEFAULT '{}',
    ignored_roles               BIGINT[] NOT NULL DEFAULT '{}',
    ignored_users               BIGINT[] NOT NULL DEFAULT '{}',
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS users (
    user_id                  BIGINT NOT NULL,
    guild_id                 BIGINT NOT NULL,
    username                 TEXT,
    display_name             TEXT,
    avatar_url               TEXT,
    total_vc_seconds         BIGINT NOT NULL DEFAULT 0,
    total_mute_seconds       BIGINT NOT NULL DEFAULT 0,
    total_deafen_seconds     BIGINT NOT NULL DEFAULT 0,
    total_stream_seconds     BIGINT NOT NULL DEFAULT 0,
    total_camera_seconds     BIGINT NOT NULL DEFAULT 0,
    total_activity_seconds   BIGINT NOT NULL DEFAULT 0,
    total_afk_seconds        BIGINT NOT NULL DEFAULT 0,
    total_afk_detections     BIGINT NOT NULL DEFAULT 0,
    total_joins              BIGINT NOT NULL DEFAULT 0,
    first_joined_at          TIMESTAMPTZ,
    last_seen_at             TIMESTAMPTZ,
    PRIMARY KEY (user_id, guild_id)
);

CREATE INDEX IF NOT EXISTS idx_users_guild
    ON users (guild_id);

CREATE TABLE IF NOT EXISTS sessions (
    session_id          TEXT PRIMARY KEY,
    guild_id            BIGINT NOT NULL,
    user_id             BIGINT NOT NULL,
    channel_id          BIGINT,
    joined_at           TIMESTAMPTZ NOT NULL,
    left_at             TIMESTAMPTZ,
    duration_seconds    BIGINT NOT NULL DEFAULT 0,
    mute_seconds        BIGINT NOT NULL DEFAULT 0,
    deafen_seconds      BIGINT NOT NULL DEFAULT 0,
    stream_seconds      BIGINT NOT NULL DEFAULT 0,
    camera_seconds      BIGINT NOT NULL DEFAULT 0,
    activity_seconds    BIGINT NOT NULL DEFAULT 0,
    afk_seconds         BIGINT NOT NULL DEFAULT 0,
    afk_detections      INTEGER NOT NULL DEFAULT 0,
    vc_switches         INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_sessions_user
    ON sessions (guild_id, user_id);

CREATE INDEX IF NOT EXISTS idx_sessions_open
    ON sessions (left_at) WHERE left_at IS NULL;

CREATE TABLE IF NOT EXISTS afk_logs (
    id              BIGSERIAL PRIMARY KEY,
    guild_id        BIGINT NOT NULL,
    user_id         BIGINT NOT NULL,
    channel_id      BIGINT,
    afk_channel_id  BIGINT,
    responded       BOOLEAN NOT NULL DEFAULT FALSE,
    outcome         TEXT NOT NULL DEFAULT '',
    triggered_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_afk_logs_guild
    ON afk_logs (guild_id, user_id);

CREATE TABLE IF NOT EXISTS activity_logs (
    id          BIGSERIAL PRIMARY KEY,
    guild_id    BIGINT NOT NULL,
    user_id     BIGINT NOT NULL,
    event_type  TEXT NOT NULL,
    detail      TEXT NOT NULL DEFAULT '',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_activity_logs_guild
    ON activity_logs (guild_id, user_id, created_at DESC);

CREATE OR REPLACE FUNCTION increment_user_stats(
    p_user_id       BIGINT,
    p_guild_id      BIGINT,
    p_username      TEXT DEFAULT NULL,
    p_display_name  TEXT DEFAULT NULL,
    p_avatar_url    TEXT DEFAULT NULL,
    d_vc_seconds       BIGINT DEFAULT 0,
    d_mute_seconds     BIGINT DEFAULT 0,
    d_deafen_seconds   BIGINT DEFAULT 0,
    d_stream_seconds   BIGINT DEFAULT 0,
    d_camera_seconds   BIGINT DEFAULT 0,
    d_activity_seconds BIGINT DEFAULT 0,
    d_afk_seconds      BIGINT DEFAULT 0,
    d_afk_detections   BIGINT DEFAULT 0,
    d_joins            BIGINT DEFAULT 0
)
RETURNS void
LANGUAGE plpgsql
VOLATILE
AS $$
BEGIN
    INSERT INTO users (
        user_id, guild_id, username, display_name, avatar_url,
        total_vc_seconds, total_mute_seconds, total_deafen_seconds,
        total_stream_seconds, total_camera_seconds, total_activity_seconds,
        total_afk_seconds, total_afk_detections, total_joins,
        first_joined_at, last_seen_at
    ) VALUES (
        p_user_id, p_guild_id, p_username, p_display_name, p_avatar_url,
        d_vc_seconds, d_mute_seconds, d_deafen_seconds,
        d_stream_seconds, d_camera_seconds, d_activity_seconds,
        d_afk_seconds, d_afk_detections, d_joins,
        now(), now()
    )
    ON CONFLICT (user_id, guild_id) DO UPDATE SET
        username                 = COALESCE(EXCLUDED.username, users.username),
        display_name             = COALESCE(EXCLUDED.display_name, users.display_name),
        avatar_url               = COALESCE(EXCLUDED.avatar_url, users.avatar_url),
        total_vc_seconds         = users.total_vc_seconds + EXCLUDED.total_vc_seconds,
        total_mute_seconds       = users.total_mute_seconds + EXCLUDED.total_mute_seconds,
        total_deafen_seconds     = users.total_deafen_seconds + EXCLUDED.total_deafen_seconds,
        total_stream_seconds     = users.total_stream_seconds + EXCLUDED.total_stream_seconds,
        total_camera_seconds     = users.total_camera_seconds + EXCLUDED.total_camera_seconds,
        total_activity_seconds   = users.total_activity_seconds + EXCLUDED.total_activity_seconds,
        total_afk_seconds        = users.total_afk_seconds + EXCLUDED.total_afk_seconds,
        total_afk_detections     = users.total_afk_detections + EXCLUDED.total_afk_detections,
        total_joins              = users.total_joins + EXCLUDED.total_joins,
        last_seen_at             = now();
END;
$$;
