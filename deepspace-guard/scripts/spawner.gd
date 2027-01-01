extends RefCounted
## SpawnWave(n): deterministic enemy-bullet pattern generator.
## All tunables come from game_config.json; see scripts/check_no_hardcode.py.


static func spawn_wave(engine, wave: int) -> void:
	var cfg: Dictionary = engine.cfg
	var waves: Dictionary = cfg["waves"]
	var count: int = int(waves["base_count"]) + (wave - 1) * int(waves["count_step"])
	var boss_phase: bool = wave >= int(cfg["session"]["boss_start_wave"])
	var speed: float = float(cfg["bullet"]["speed"])
	if boss_phase:
		speed *= float(cfg["bullet"]["boss_speed_multiplier"])
	var width: float = float(cfg["playfield"]["width"])
	var radius: float = float(cfg["bullet"]["radius"])
	var aimed_modulo: int = int(waves["aimed_modulo"])
	for i in range(count):
		var r_aim: float = engine.rng.next_float()
		var r_x: float = engine.rng.next_float()
		var x: float
		if aimed_modulo > 0 and i % aimed_modulo == 0:
			x = engine.player_x + (r_aim * 2.0 - 1.0) * float(waves["aim_jitter"])
		else:
			x = r_x * width
		x = clampf(x, radius, width - radius)
		var y: float = -(radius + i * float(waves["spawn_spacing"]))
		var vx: float = float(cfg["bullet"]["drift"]) * (r_aim * 2.0 - 1.0)
		var kind: String = "boss" if boss_phase else "normal"
		engine.bullets.append({
			"id": engine.next_bullet_id,
			"x": x,
			"y": y,
			"vx": vx,
			"vy": speed,
			"kind": kind,
		})
		engine.next_bullet_id += 1
