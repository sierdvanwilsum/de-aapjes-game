ALTER TABLE public.aapjes_sessions
    ADD COLUMN IF NOT EXISTS game_id text NOT NULL DEFAULT 'legacy';

ALTER TABLE public.aapjes_sessions
    DROP CONSTRAINT IF EXISTS aapjes_sessions_room_id_sequence_no_key;

ALTER TABLE public.aapjes_sessions
    ADD CONSTRAINT aapjes_sessions_room_game_sequence_unique
    UNIQUE (room_id, game_id, sequence_no);

ALTER TABLE public.aapjes_scores
    ALTER COLUMN points TYPE numeric(10, 2) USING points::numeric;

ALTER TABLE public.aapjes_rankings
    ALTER COLUMN total_score TYPE numeric(10, 2) USING total_score::numeric;

CREATE OR REPLACE FUNCTION public.aapjes_commit_state(
    p_room_id uuid,
    p_expected_revision bigint,
    p_state jsonb
)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_revision bigint;
    v_status text;
    v_catalog record;
    v_item jsonb;
    v_position integer;
    v_round jsonb;
    v_session_id uuid;
    v_game_id text;
    v_sequence_no integer;
    v_game_kind text;
    v_phase text;
    v_results jsonb;
    v_submissions jsonb;
    v_player_id text;
    v_answer jsonb;
    v_detail jsonb;
    v_rank jsonb;
    v_step integer;
BEGIN
    v_revision := (p_state->>'revision')::bigint;
    UPDATE public.aapjes_game_states
    SET state = p_state,
        revision = v_revision,
        updated_at = now()
    WHERE room_id = p_room_id
      AND revision = p_expected_revision;

    IF NOT FOUND THEN
        RETURN false;
    END IF;

    v_status := CASE
        WHEN (p_state->>'awards_stage')::integer >= 0 THEN 'awards'
        WHEN p_state->'current' IS NOT NULL AND p_state->'current' <> 'null'::jsonb THEN 'playing'
        ELSE 'lobby'
    END;

    UPDATE public.aapjes_rooms
    SET room_code = p_state->>'room',
        host_token_hash = encode(sha256(convert_to(p_state->>'host_token', 'UTF8')), 'hex'),
        status = v_status,
        updated_at = now()
    WHERE id = p_room_id;

    INSERT INTO public.aapjes_players (
        id, room_id, token_hash, display_name, is_bot, claimable, profile
    )
    SELECT
        player->>'id',
        p_room_id,
        encode(sha256(convert_to(player->>'token', 'UTF8')), 'hex'),
        left(player->>'name', 30),
        coalesce((player->>'bot')::boolean, false),
        coalesce((player->>'claimable')::boolean, false),
        player - 'token'
    FROM jsonb_array_elements(coalesce(p_state->'players', '[]'::jsonb)) AS player
    ON CONFLICT (id) DO UPDATE SET
        room_id = EXCLUDED.room_id,
        token_hash = EXCLUDED.token_hash,
        display_name = EXCLUDED.display_name,
        is_bot = EXCLUDED.is_bot,
        claimable = EXCLUDED.claimable,
        profile = EXCLUDED.profile;

    DELETE FROM public.aapjes_players existing
    WHERE existing.room_id = p_room_id
      AND NOT EXISTS (
          SELECT 1
          FROM jsonb_array_elements(coalesce(p_state->'players', '[]'::jsonb)) AS player
          WHERE player->>'id' = existing.id
      );

    INSERT INTO public.aapjes_budgets (player_id, remaining, spent)
    SELECT player->>'id',
           greatest(0, coalesce((player->>'budget')::integer, 0)),
           greatest(0, coalesce((player->'stats'->>'spent')::integer, 0))
    FROM jsonb_array_elements(coalesce(p_state->'players', '[]'::jsonb)) AS player
    ON CONFLICT (player_id) DO UPDATE SET
        remaining = EXCLUDED.remaining,
        spent = EXCLUDED.spent,
        updated_at = now();

    INSERT INTO public.aapjes_settings (room_id, setting_key, setting_value)
    VALUES (p_room_id, 'game', coalesce(p_state->'settings', '{}'::jsonb))
    ON CONFLICT (room_id, setting_key) DO UPDATE SET
        setting_value = EXCLUDED.setting_value,
        updated_at = now();

    DELETE FROM public.aapjes_minigames WHERE room_id = p_room_id;
    FOR v_catalog IN
        SELECT key, value
        FROM jsonb_each(coalesce(p_state->'catalog', '{}'::jsonb))
    LOOP
        IF jsonb_typeof(v_catalog.value) = 'array' THEN
            v_position := 0;
            FOR v_item IN
                SELECT value FROM jsonb_array_elements(v_catalog.value)
            LOOP
                INSERT INTO public.aapjes_minigames (
                    room_id, game_kind, content_key, position, content
                )
                VALUES (
                    p_room_id, v_catalog.key,
                    v_catalog.key || ':' || v_position::text,
                    v_position, v_item
                );
                v_position := v_position + 1;
            END LOOP;
        END IF;
    END LOOP;

    INSERT INTO public.aapjes_rankings (
        room_id, player_id, total_score, final_rank, awards
    )
    SELECT p_room_id, ranked.id, ranked.score, ranked.place, '[]'::jsonb
    FROM (
        SELECT
            player->>'id' AS id,
            coalesce((player->>'score')::numeric, 0) AS score,
            rank() OVER (ORDER BY coalesce((player->>'score')::numeric, 0) DESC) AS place
        FROM jsonb_array_elements(coalesce(p_state->'players', '[]'::jsonb)) AS player
    ) AS ranked
    ON CONFLICT (room_id, player_id) DO UPDATE SET
        total_score = EXCLUDED.total_score,
        final_rank = EXCLUDED.final_rank,
        updated_at = now();

    DELETE FROM public.aapjes_rankings existing
    WHERE existing.room_id = p_room_id
      AND NOT EXISTS (
          SELECT 1
          FROM jsonb_array_elements(coalesce(p_state->'players', '[]'::jsonb)) AS player
          WHERE player->>'id' = existing.player_id
      );

    FOR v_round IN
        SELECT history_round.value
        FROM jsonb_array_elements(coalesce(p_state->'history', '[]'::jsonb)) AS history_round
        UNION ALL
        SELECT p_state->'current'
        WHERE p_state->'current' IS NOT NULL
          AND p_state->'current' <> 'null'::jsonb
          AND NOT EXISTS (
              SELECT 1
              FROM jsonb_array_elements(coalesce(p_state->'history', '[]'::jsonb)) AS history_round
              WHERE history_round.value->>'id' = p_state->'current'->>'id'
          )
    LOOP
        v_game_id := coalesce(p_state->>'session_id', 'legacy');
        v_session_id := md5(p_room_id::text || ':' || v_game_id || ':' || (v_round->>'id'))::uuid;
        v_sequence_no := coalesce(nullif(v_round->>'number', '')::integer, 1);
        v_game_kind := coalesce(v_round->>'kind', 'unknown');
        v_phase := coalesce(v_round->>'phase', 'results');
        v_results := coalesce(v_round->'results', '{}'::jsonb);

        INSERT INTO public.aapjes_sessions (
            id, room_id, game_id, sequence_no, game_kind, phase, state, started_at, completed_at
        )
        VALUES (
            v_session_id, p_room_id, v_game_id, v_sequence_no, v_game_kind, v_phase, v_round,
            CASE WHEN nullif(v_round->>'started_at', '') IS NULL THEN NULL
                 ELSE to_timestamp((v_round->>'started_at')::double precision) END,
            CASE WHEN v_phase IN ('results', 'subresults', 'awards')
                   OR v_round->'results' IS NOT NULL
                 THEN now() ELSE NULL END
        )
        ON CONFLICT (id) DO UPDATE SET
            phase = EXCLUDED.phase,
            state = EXCLUDED.state,
            started_at = coalesce(EXCLUDED.started_at, public.aapjes_sessions.started_at),
            completed_at = coalesce(EXCLUDED.completed_at, public.aapjes_sessions.completed_at);

        IF v_game_kind = 'auction' AND jsonb_typeof(v_results->'bids') = 'object' THEN
            v_submissions := v_results->'bids';
            FOR v_player_id, v_answer IN
                SELECT key, value FROM jsonb_each(v_submissions)
            LOOP
                INSERT INTO public.aapjes_bids (
                    session_id, player_id, amount, revealed_at
                )
                VALUES (
                    v_session_id, v_player_id, (v_answer #>> '{}')::integer, now()
                )
                ON CONFLICT (session_id, player_id) DO UPDATE SET
                    amount = EXCLUDED.amount,
                    revealed_at = EXCLUDED.revealed_at;
            END LOOP;
        ELSIF v_game_kind = 'auction' AND jsonb_typeof(v_round->'submissions') = 'object' THEN
            FOR v_player_id, v_answer IN
                SELECT key, value FROM jsonb_each(v_round->'submissions')
            LOOP
                INSERT INTO public.aapjes_bids (session_id, player_id, amount)
                VALUES (v_session_id, v_player_id, (v_answer #>> '{}')::integer)
                ON CONFLICT (session_id, player_id) DO UPDATE SET
                    amount = EXCLUDED.amount;
            END LOOP;
        ELSIF jsonb_typeof(v_round->'submissions') = 'object' THEN
            v_submissions := v_round->'submissions';
            v_detail := coalesce(v_results->'detail', '{}'::jsonb);
            v_step := coalesce(nullif(v_round->>'step_index', '')::integer, 0);
            FOR v_player_id, v_answer IN
                SELECT key, value FROM jsonb_each(v_submissions)
            LOOP
                INSERT INTO public.aapjes_answers (
                    session_id, player_id, step, answer, is_correct
                )
                VALUES (
                    v_session_id, v_player_id, v_step, v_answer,
                    CASE WHEN v_detail->v_player_id ? 'correct'
                         THEN (v_detail->v_player_id->>'correct')::boolean
                         ELSE NULL END
                )
                ON CONFLICT (session_id, player_id, step) DO UPDATE SET
                    answer = EXCLUDED.answer,
                    is_correct = coalesce(EXCLUDED.is_correct, public.aapjes_answers.is_correct);
            END LOOP;
        END IF;

        IF jsonb_typeof(v_results->'ranks') = 'object' THEN
            FOR v_player_id, v_rank IN
                SELECT key, value FROM jsonb_each(v_results->'ranks')
            LOOP
                IF nullif(v_rank->>'points', '') IS NOT NULL THEN
                    INSERT INTO public.aapjes_scores (session_id, player_id, points, details)
                    VALUES (
                        v_session_id, v_player_id,
                        (v_rank->>'points')::numeric,
                        v_rank
                    )
                    ON CONFLICT (session_id, player_id) DO UPDATE SET
                        points = EXCLUDED.points,
                        details = EXCLUDED.details;
                END IF;
            END LOOP;
        END IF;
    END LOOP;

    RETURN true;
END;
$$;

REVOKE ALL ON FUNCTION public.aapjes_commit_state(uuid, bigint, jsonb)
FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.aapjes_commit_state(uuid, bigint, jsonb)
TO service_role;
