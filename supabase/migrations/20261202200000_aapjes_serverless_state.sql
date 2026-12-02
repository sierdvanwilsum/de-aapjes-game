CREATE OR REPLACE FUNCTION public.aapjes_load_state(
    p_room_id uuid,
    p_initial_state jsonb,
    p_host_token_hash text
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_room_id uuid;
    v_revision bigint;
    v_state jsonb;
BEGIN
    PERFORM pg_advisory_xact_lock(hashtextextended('aapjes-single-room', 0));

    SELECT room_id, revision, state
    INTO v_room_id, v_revision, v_state
    FROM public.aapjes_game_states
    ORDER BY updated_at
    LIMIT 1
    FOR UPDATE;

    IF FOUND THEN
        RETURN jsonb_build_object(
            'room_id', v_room_id,
            'revision', v_revision,
            'state', v_state
        );
    END IF;

    INSERT INTO public.aapjes_rooms (id, room_code, host_token_hash)
    VALUES (
        p_room_id,
        p_initial_state->>'room',
        p_host_token_hash
    );

    INSERT INTO public.aapjes_game_states (room_id, revision, state)
    VALUES (
        p_room_id,
        (p_initial_state->>'revision')::bigint,
        p_initial_state
    );

    RETURN jsonb_build_object(
        'room_id', p_room_id,
        'revision', (p_initial_state->>'revision')::bigint,
        'state', p_initial_state
    );
END;
$$;

REVOKE ALL ON FUNCTION public.aapjes_load_state(uuid, jsonb, text)
FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.aapjes_load_state(uuid, jsonb, text)
TO service_role;
