extends RefCounted
## Session reset / settlement helpers (EndSession lives on the engine).


static func reset_session_state(engine) -> void:
	engine.game_frame = 0
	engine.wave = 0
	engine.score = 0
	engine.hp = int(engine.cfg["player"]["max_hp"])
	engine.invuln_frames = 0
	engine.bullets = []
	engine.next_bullet_id = 0
	engine.rng = engine.prng_script.new(engine.seed_value)
	engine.player_x = float(engine.cfg["player"]["start_x"])
	engine.player_y = float(engine.cfg["player"]["start_y"])
	engine.touch_x = engine.player_x
	engine.touch_y = engine.player_y


static func end_session(engine, reason: String) -> void:
	engine.result_reason = reason
	if reason == "time_survived":
		engine.result_state = "victory"
		engine.score += int(engine.cfg["score"]["clear_bonus"])
	else:
		engine.result_state = "defeat"
	engine.scene = "end"
