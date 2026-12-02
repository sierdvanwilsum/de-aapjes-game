CREATE TABLE IF NOT EXISTS public.aapjes_rooms (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    room_code text NOT NULL UNIQUE CHECK (room_code ~ '^[A-Z2-9]{5}$'),
    host_token_hash text NOT NULL,
    status text NOT NULL DEFAULT 'lobby'
        CHECK (status IN ('lobby', 'playing', 'awards', 'finished')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.aapjes_game_states (
    room_id uuid PRIMARY KEY REFERENCES public.aapjes_rooms(id) ON DELETE CASCADE,
    revision bigint NOT NULL DEFAULT 0 CHECK (revision >= 0),
    state jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.aapjes_sessions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    room_id uuid NOT NULL REFERENCES public.aapjes_rooms(id) ON DELETE CASCADE,
    sequence_no integer NOT NULL CHECK (sequence_no > 0),
    game_kind text NOT NULL,
    phase text NOT NULL,
    state jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    started_at timestamptz,
    completed_at timestamptz,
    UNIQUE (room_id, sequence_no)
);

CREATE TABLE IF NOT EXISTS public.aapjes_players (
    id text PRIMARY KEY,
    room_id uuid NOT NULL REFERENCES public.aapjes_rooms(id) ON DELETE CASCADE,
    token_hash text NOT NULL,
    display_name text NOT NULL CHECK (length(display_name) BETWEEN 1 AND 30),
    is_bot boolean NOT NULL DEFAULT false,
    claimable boolean NOT NULL DEFAULT false,
    profile jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (room_id, token_hash)
);

CREATE UNIQUE INDEX IF NOT EXISTS aapjes_players_room_name_unique
    ON public.aapjes_players (room_id, lower(display_name));

CREATE TABLE IF NOT EXISTS public.aapjes_budgets (
    player_id text PRIMARY KEY REFERENCES public.aapjes_players(id) ON DELETE CASCADE,
    remaining integer NOT NULL CHECK (remaining >= 0),
    spent integer NOT NULL DEFAULT 0 CHECK (spent >= 0),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.aapjes_bids (
    session_id uuid NOT NULL REFERENCES public.aapjes_sessions(id) ON DELETE CASCADE,
    player_id text NOT NULL REFERENCES public.aapjes_players(id) ON DELETE CASCADE,
    amount integer NOT NULL CHECK (amount >= 0),
    submitted_at timestamptz NOT NULL DEFAULT now(),
    revealed_at timestamptz,
    PRIMARY KEY (session_id, player_id)
);

CREATE TABLE IF NOT EXISTS public.aapjes_answers (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id uuid NOT NULL REFERENCES public.aapjes_sessions(id) ON DELETE CASCADE,
    player_id text NOT NULL REFERENCES public.aapjes_players(id) ON DELETE CASCADE,
    step integer NOT NULL DEFAULT 0 CHECK (step >= 0),
    answer jsonb NOT NULL,
    is_correct boolean,
    submitted_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (session_id, player_id, step)
);

CREATE TABLE IF NOT EXISTS public.aapjes_minigames (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    room_id uuid NOT NULL REFERENCES public.aapjes_rooms(id) ON DELETE CASCADE,
    game_kind text NOT NULL,
    content_key text NOT NULL,
    position integer NOT NULL DEFAULT 0 CHECK (position >= 0),
    content jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (room_id, game_kind, content_key)
);

CREATE TABLE IF NOT EXISTS public.aapjes_scores (
    session_id uuid NOT NULL REFERENCES public.aapjes_sessions(id) ON DELETE CASCADE,
    player_id text NOT NULL REFERENCES public.aapjes_players(id) ON DELETE CASCADE,
    points integer NOT NULL DEFAULT 0,
    details jsonb NOT NULL DEFAULT '{}'::jsonb,
    PRIMARY KEY (session_id, player_id)
);

CREATE TABLE IF NOT EXISTS public.aapjes_rankings (
    room_id uuid NOT NULL REFERENCES public.aapjes_rooms(id) ON DELETE CASCADE,
    player_id text NOT NULL REFERENCES public.aapjes_players(id) ON DELETE CASCADE,
    total_score integer NOT NULL DEFAULT 0,
    final_rank integer CHECK (final_rank IS NULL OR final_rank > 0),
    awards jsonb NOT NULL DEFAULT '[]'::jsonb,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (room_id, player_id)
);

CREATE TABLE IF NOT EXISTS public.aapjes_settings (
    room_id uuid NOT NULL REFERENCES public.aapjes_rooms(id) ON DELETE CASCADE,
    setting_key text NOT NULL,
    setting_value jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (room_id, setting_key)
);

CREATE TABLE IF NOT EXISTS public.aapjes_command_results (
    request_id uuid PRIMARY KEY,
    room_id uuid NOT NULL REFERENCES public.aapjes_rooms(id) ON DELETE CASCADE,
    result jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE public.aapjes_rooms ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.aapjes_game_states ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.aapjes_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.aapjes_players ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.aapjes_budgets ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.aapjes_bids ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.aapjes_answers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.aapjes_minigames ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.aapjes_scores ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.aapjes_rankings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.aapjes_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.aapjes_command_results ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE
    public.aapjes_rooms,
    public.aapjes_game_states,
    public.aapjes_sessions,
    public.aapjes_players,
    public.aapjes_budgets,
    public.aapjes_bids,
    public.aapjes_answers,
    public.aapjes_minigames,
    public.aapjes_scores,
    public.aapjes_rankings,
    public.aapjes_settings,
    public.aapjes_command_results
FROM anon, authenticated;
GRANT ALL ON TABLE
    public.aapjes_rooms,
    public.aapjes_game_states,
    public.aapjes_sessions,
    public.aapjes_players,
    public.aapjes_budgets,
    public.aapjes_bids,
    public.aapjes_answers,
    public.aapjes_minigames,
    public.aapjes_scores,
    public.aapjes_rankings,
    public.aapjes_settings,
    public.aapjes_command_results
TO service_role;

INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
    'de-aapjes-media',
    'de-aapjes-media',
    false,
    52428800,
    ARRAY[
        'image/jpeg', 'image/png', 'image/webp', 'image/gif',
        'video/mp4', 'video/webm', 'audio/mp4'
    ]
)
ON CONFLICT (id) DO NOTHING;

CREATE OR REPLACE FUNCTION public.aapjes_broadcast_revision()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    PERFORM realtime.send(
        jsonb_build_object('room_id', NEW.room_id, 'revision', NEW.revision),
        'revision',
        'aapjes-room:' || NEW.room_id::text,
        false
    );
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS aapjes_game_state_revision_broadcast
    ON public.aapjes_game_states;
CREATE TRIGGER aapjes_game_state_revision_broadcast
    AFTER INSERT OR UPDATE OF revision ON public.aapjes_game_states
    FOR EACH ROW
    EXECUTE FUNCTION public.aapjes_broadcast_revision();

REVOKE ALL ON FUNCTION public.aapjes_broadcast_revision()
FROM PUBLIC, anon, authenticated;
