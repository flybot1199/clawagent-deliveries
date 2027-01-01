extends RefCounted
## Deep Space Guard deterministic core (Godot 4.3 / GDScript).
## Mirrors scripts/ref_engine.py and web-export/game.js. All tunables come from
## config/game_config.json; see scripts/check_no_hardcode.py for the AST scan.

const PrngScript = preload("res://scripts/prng.gd")
const SpawnerScript = preload("res://scripts/spawner.gd")
const SessionScript = preload("res://scripts/session.gd")

var cfg: Dictionary = {}
var seed_value: int = 0
var expected_results: Array = []
var prng_script = PrngScript
var rng
var scene: String = "menu"
var result_state: String = "menu"
var result_reason: String = ""
var session_index: int = 0
var game_frame: int = 0
var wave: int = 0
var score: int = 0
var hp: int = 0
var invuln_frames: int = 0
var bullets: Array = []
var next_bullet_id: int = 0
var player_x: float = 0.0
var player_y: float = 0.0
var touch_x: float = 0.0
var touch_y: float = 0.0
var last_input: Dictionary = {"type": "none", "x": 0.0, "y": 0.0}


func _init(config: Dictionary, seed_override = null, expected: Array = []) -> void:
	cfg = config.duplicate(true)
	if seed_override == null:
		seed_value = int(cfg["rng"]["seed_default"])
	else:
		seed_value = int(seed_override)
	expected_results = expected.duplicate()
	if expected_results.is_empty():
		expected_results = ["victory"]
	rng = prng_script.new(seed_value)
	SessionScript.reset_session_state(self)
	scene = "menu"
	result_state = "menu"
	result_reason = ""
	session_index = 0
	last_input = {"type": "none", "x": 0.0, "y": 0.0}


func _button_hit(button_key: String, x: float, y: float) -> bool:
	var btn: Dictionary = cfg["touch"][button_key]
	return x >= float(btn["x"]) and x <= float(btn["x"]) + float(btn["w"]) \
		and y >= float(btn["y"]) and y <= float(btn["y"]) + float(btn["h"])


func apply_input(event = null) -> void:
	last_input = {"type": "none", "x": 0.0, "y": 0.0}
	if event == null or typeof(event) != TYPE_DICTIONARY or event.is_empty():
		return
	var kind: String = str(event.get("type", "none"))
	var x: float = float(event.get("x", 0.0))
	var y: float = float(event.get("y", 0.0))
	if kind == "tap":
		last_input = {"type": "tap", "x": x, "y": y}
		if scene == "menu" and _button_hit("start_button", x, y):
			start_session()
		elif scene == "end" and _button_hit("retry_button", x, y):
			retry_session()
	elif kind == "touch":
		last_input = {"type": "touch", "x": x, "y": y}
		if scene == "main" or scene == "boss":
			OnTouch(x, y)


func start_session() -> void:
	SessionScript.reset_session_state(self)
	scene = "main"
	result_state = "running"
	result_reason = ""


func retry_session() -> void:
	session_index += 1
	start_session()


func OnTouch(x: float, y: float) -> void:
	var margin: float = float(cfg["touch"]["margin"])
	touch_x = clampf(x, margin, float(cfg["playfield"]["width"]) - margin)
	touch_y = clampf(y, margin, float(cfg["playfield"]["height"]) - margin)


func SpawnWave(n: int) -> void:
	SpawnerScript.spawn_wave(self, n)


func EndSession(reason: String) -> void:
	SessionScript.end_session(self, reason)


func OnFrame(dt: float) -> void:
	if scene != "main" and scene != "boss":
		return
	var player: Dictionary = cfg["player"]
	var playfield: Dictionary = cfg["playfield"]
	var bullet_cfg: Dictionary = cfg["bullet"]
	var session_cfg: Dictionary = cfg["session"]
	var score_cfg: Dictionary = cfg["score"]

	game_frame += 1

	var dx: float = touch_x - player_x
	var dy: float = touch_y - player_y
	var dist: float = sqrt(dx * dx + dy * dy)
	var max_step: float = float(player["speed"]) * dt
	if dist <= max_step:
		player_x = touch_x
		player_y = touch_y
	elif dist > 0.0:
		player_x += dx / dist * max_step
		player_y += dy / dist * max_step
	player_x = clampf(player_x, float(player["radius"]), float(playfield["width"]) - float(player["radius"]))
	player_y = clampf(player_y, float(player["radius"]), float(playfield["height"]) - float(player["radius"]))

	var wave_frames: int = int(session_cfg["wave_frames"])
	wave = int(floor(float(game_frame - 1) / float(wave_frames))) + 1
	if (game_frame - 1) % wave_frames == 0:
		SpawnWave(wave)

	var radius: float = float(bullet_cfg["radius"])
	var moving: Array = []
	for b in bullets:
		b["x"] = float(b["x"]) + float(b["vx"]) * dt
		b["y"] = float(b["y"]) + float(b["vy"]) * dt
		if float(b["y"]) - radius <= float(playfield["height"]) \
			and -radius <= float(b["x"]) and float(b["x"]) <= float(playfield["width"]) + radius:
			moving.append(b)
	bullets = moving

	if invuln_frames > 0:
		invuln_frames -= 1

	var kept: Array = []
	var hit_r: float = float(player["hit_radius"]) + radius
	for b in bullets:
		var bx: float = float(b["x"]) - player_x
		var by: float = float(b["y"]) - player_y
		if invuln_frames <= 0 and bx * bx + by * by <= hit_r * hit_r:
			hp -= int(bullet_cfg["damage"])
			score -= int(score_cfg["hit_penalty"])
			if score < 0:
				score = 0
			invuln_frames = int(player["hit_invuln_frames"])
		else:
			kept.append(b)
	bullets = kept

	score += int(score_cfg["survive_per_frame"])
	scene = "boss" if wave >= int(session_cfg["boss_start_wave"]) else "main"

	if game_frame >= int(session_cfg["clear_frames"]):
		EndSession("time_survived")
	elif hp <= 0:
		EndSession("hp_depleted")


func _round_to(value: float, decimals: int) -> float:
	var fmt := "%." + str(decimals) + "f"
	var rounded := float(fmt % value)
	if rounded == 0.0:
		return 0.0
	return rounded


func _ts_ms(frame: int) -> int:
	var fps: int = int(cfg["timing"]["fps"])
	return int(floor(float(frame * 1000 + int(fps / 2)) / float(fps)))


func _expected() -> String:
	if scene == "menu":
		return "menu"
	if scene == "main" or scene == "boss":
		return "running"
	var idx: int = session_index
	if idx >= expected_results.size():
		idx = expected_results.size() - 1
	return str(expected_results[idx])


func record(frame: int) -> Dictionary:
	var decimals: int = int(cfg["trajectory"]["float_decimals"])
	var out_bullets: Array = []
	for b in bullets:
		out_bullets.append({
			"id": int(b["id"]),
			"x": _round_to(float(b["x"]), decimals),
			"y": _round_to(float(b["y"]), decimals),
			"kind": str(b["kind"]),
		})
	return {
		"frame": frame,
		"ts_ms": _ts_ms(frame),
		"scene_name": scene,
		"input": {
			"type": str(last_input["type"]),
			"x": _round_to(float(last_input["x"]), decimals),
			"y": _round_to(float(last_input["y"]), decimals),
		},
		"visible_action": {
			"scene": scene,
			"player": {"x": _round_to(player_x, decimals), "y": _round_to(player_y, decimals)},
			"bullets": out_bullets,
			"wave": wave,
			"hp": hp,
			"score": score,
		},
		"result_state": result_state,
		"result_reason": result_reason,
		"expected": _expected(),
	}


func step(frame: int, event = null) -> Dictionary:
	apply_input(event)
	var dt: float = 1.0 / float(cfg["timing"]["fps"])
	OnFrame(dt)
	return record(frame)
