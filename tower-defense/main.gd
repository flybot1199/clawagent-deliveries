extends Node2D
## main.gd — 塔线防区 (Tower Line Defense) entry script, Godot 4.3.
## Mirrors web-export/engine.js one-for-one. All gameplay tunables are read
## from res://config/game_config.json (+ TD_* environment overrides).
##
## Entry points:
##   RunSession(seed)   -> reset per-seed state, spawn wave 1
##   OnFrame(dt)        -> advance one tick, append one trajectory event
##   EndSession(reason) -> "victory" | "defeat" | "manual"
##
## Headless simulation (for CI / evidence):
##   godot --headless --path tower-defense -- --simulate --scene=gate-01 \
##     --seed=20260701 --plan=run-001 --out=/tmp/events.jsonl

const WaveLogicScript = preload("res://wave_logic.gd")
const EventRecorderScript = preload("res://event_recorder.gd")

const LOGICAL_W := 192.0
const LOGICAL_H := 144.0
const VIEW_SCALE := 4.0
const MARGIN_X := 32.0
const MARGIN_Y := 24.0
const CELL_PX := 16.0

var config: Dictionary = {}
var scene_name: String = ""
var scene_config: Dictionary = {}
var version_sha: String = "000000000000"
var wave_logic
var recorder
var plan_actions_by_frame: Dictionary = {}
var pending_inputs: Array = []

# Run state (all integers for cross-build determinism)
var seed_value: int = 0
var rng_state: int = 0
var ended: bool = false
var end_reason: String = ""
var end_frame: int = -1
var frame_index: int = 0
var wave: int = 0
var wave_state: String = "idle"
var spawn_queue: int = 0
var spawn_cooldown: int = 0
var gap_timer: int = 0
var base_hp: int = 0
var gold: int = 0
var score: int = 0
var enemies: Array = []
var towers: Array = []
var next_enemy_id: int = 1
var next_tower_id: int = 1
var current_fx = null
var last_state: Dictionary = {}

var path_segments: Array = []
var path_cells: Dictionary = {}
var path_total_steps: int = 0

# Interactive UI state
var paused: bool = false
var selected_tower: String = "arrow"
var tick_accumulator: float = 0.0
var simulate_mode: bool = false
var textures: Dictionary = {}
var user_args: Dictionary = {}


func _ready() -> void:
	user_args = _parse_user_args()
	simulate_mode = user_args.has("simulate")
	_load_config()
	_load_plan()
	_load_version()
	_load_textures()
	_init_path()
	wave_logic = WaveLogicScript.new(config)
	recorder = EventRecorderScript.new()

	if simulate_mode:
		_run_simulation()
		return

	var start_seed := int(user_args.get("seed", str(int(config["seed_default"]))))
	RunSession(start_seed)


func _load_config() -> void:
	var text := FileAccess.get_file_as_string("res://config/game_config.json")
	var parsed = JSON.parse_string(text)
	if typeof(parsed) != TYPE_DICTIONARY:
		push_error("Failed to parse game_config.json")
		return
	config = parsed
	_apply_env_overrides()


func _apply_env_overrides() -> void:
	var env_map: Dictionary = config.get("env_overrides", {})
	for env_name in env_map.keys():
		var raw := OS.get_environment(str(env_name))
		if raw != "":
			if raw.is_valid_int():
				config[str(env_map[env_name])] = int(raw)
			else:
				push_error("Invalid integer for %s: %s" % [env_name, raw])


func _load_version() -> void:
	if FileAccess.file_exists("res://version.json"):
		var parsed = JSON.parse_string(FileAccess.get_file_as_string("res://version.json"))
		if typeof(parsed) == TYPE_DICTIONARY and parsed.has("version_sha"):
			version_sha = str(parsed["version_sha"])


func _load_plan() -> void:
	var plan_name := str(user_args.get("plan", "run-001" if simulate_mode else "none"))
	var plan_scene := ""
	var plan_seed = null
	if plan_name != "none" and FileAccess.file_exists("res://config/input_plan.json"):
		var doc = JSON.parse_string(FileAccess.get_file_as_string("res://config/input_plan.json"))
		if typeof(doc) == TYPE_DICTIONARY and doc.has("plans") and doc["plans"].has(plan_name):
			var entry: Dictionary = doc["plans"][plan_name]
			if entry.has("scene"):
				plan_scene = str(entry["scene"])
			if entry.has("seed"):
				plan_seed = int(entry["seed"])
			var actions: Array = entry.get("actions", [])
			for action in actions:
				_add_plan_action(action)
	if user_args.has("quit-frame"):
		_add_plan_action({"frame": int(user_args["quit-frame"]), "action": "quit"})
	if not user_args.has("scene") and plan_scene != "":
		user_args["scene"] = plan_scene
	if not user_args.has("seed") and plan_seed != null:
		user_args["seed"] = str(plan_seed)


func _add_plan_action(action: Dictionary) -> void:
	var f := int(action["frame"])
	if not plan_actions_by_frame.has(f):
		plan_actions_by_frame[f] = []
	plan_actions_by_frame[f].append(action)


func _parse_user_args() -> Dictionary:
	var result: Dictionary = {}
	for token in OS.get_cmdline_user_args():
		if token.begins_with("--"):
			var body := token.substr(2)
			var eq := body.find("=")
			if eq >= 0:
				result[body.substr(0, eq)] = body.substr(eq + 1)
			else:
				result[body] = "true"
	return result


func _load_textures() -> void:
	for tex_name in ["tile_ground", "tower_arrow", "tower_cannon", "tower_frost",
			"enemy_grunt", "enemy_runner", "enemy_tank", "base_core"]:
		var tex_path := "res://assets/%s.png" % tex_name
		if ResourceLoader.exists(tex_path):
			textures[tex_name] = load(tex_path)


func _init_path() -> void:
	scene_name = str(user_args.get("scene", config["default_scene"]))
	var scenes: Dictionary = config["scenes"]
	if not scenes.has(scene_name):
		push_error("Unknown scene: " + scene_name)
		return
	scene_config = scenes[scene_name]
	var cell_steps := int(config["cell_steps"])
	var waypoints: Array = scene_config["path"]
	var points: Array = []
	for p in waypoints:
		points.append([int(p[0]) * cell_steps, int(p[1]) * cell_steps])
	path_segments = []
	path_cells = {}
	path_total_steps = 0
	var offset := 0
	for i in range(points.size() - 1):
		var x1: int = points[i][0]
		var y1: int = points[i][1]
		var x2: int = points[i + 1][0]
		var y2: int = points[i + 1][1]
		var seg_len: int = abs(x2 - x1) + abs(y2 - y1)
		path_segments.append({
			"x1": x1, "y1": y1, "x2": x2, "y2": y2, "start": offset, "len": seg_len
		})
		var cx1 := int(waypoints[i][0])
		var cy1 := int(waypoints[i][1])
		var cx2 := int(waypoints[i + 1][0])
		var cy2 := int(waypoints[i + 1][1])
		var csx := 0 if cx1 == cx2 else (1 if cx2 > cx1 else -1)
		var csy := 0 if cy1 == cy2 else (1 if cy2 > cy1 else -1)
		var cx := cx1
		var cy := cy1
		path_cells["%d,%d" % [cx, cy]] = true
		while cx != cx2 or cy != cy2:
			cx += csx
			cy += csy
			path_cells["%d,%d" % [cx, cy]] = true
		offset += seg_len
	path_total_steps = offset


func _path_position(pos_steps: int) -> Array:
	var clamped: int = clampi(pos_steps, 0, path_total_steps)
	for seg in path_segments:
		var seg_start := int(seg["start"])
		var seg_len := int(seg["len"])
		if clamped <= seg_start + seg_len:
			var d := clamped - seg_start
			var x1 := int(seg["x1"])
			var y1 := int(seg["y1"])
			var x2 := int(seg["x2"])
			var y2 := int(seg["y2"])
			var dx := 0 if x2 == x1 else (1 if x2 > x1 else -1)
			var dy := 0 if y2 == y1 else (1 if y2 > y1 else -1)
			return [x1 + dx * d, y1 + dy * d]
	if path_segments.is_empty():
		return [0, 0]
	var last: Dictionary = path_segments[path_segments.size() - 1]
	return [int(last["x2"]), int(last["y2"])]


@warning_ignore("integer_division")
func _idiv(a: int, b: int) -> int:
	return a / b


func _next_random() -> int:
	var x: int = rng_state & 0xFFFFFFFF
	x = x ^ ((x << 13) & 0xFFFFFFFF)
	x = x & 0xFFFFFFFF
	x = x ^ (x >> 17)
	x = x ^ ((x << 5) & 0xFFFFFFFF)
	x = x & 0xFFFFFFFF
	rng_state = x
	return x


func RunSession(seed_in: int) -> bool:
	seed_value = seed_in & 0xFFFFFFFF
	rng_state = 0x9E3779B9 if seed_value == 0 else seed_value
	ended = false
	end_reason = ""
	end_frame = -1
	frame_index = 0
	wave = 0
	wave_state = "idle"
	spawn_queue = 0
	spawn_cooldown = 0
	gap_timer = 0
	base_hp = int(config["base_hp"])
	gold = int(scene_config["starting_gold"])
	score = 0
	enemies = []
	towers = []
	next_enemy_id = 1
	next_tower_id = 1
	current_fx = null
	pending_inputs = []
	recorder = EventRecorderScript.new()
	last_state = {}
	return wave_logic.SpawnWave(1, self)


func QueueInput(action: Dictionary) -> void:
	pending_inputs.append(action)


func beginWave(n: int) -> void:
	wave = n
	wave_state = "spawning"
	spawn_queue = wave_logic.WaveEnemyCount(n, scene_config)
	spawn_cooldown = 0
	if current_fx != null:
		current_fx.append("wave_start:%d" % n)


func EndSession(reason: String) -> void:
	if ended:
		return
	if reason != "victory" and reason != "defeat" and reason != "manual":
		push_error("Unsupported end reason: " + reason)
		return
	ended = true
	end_reason = reason
	end_frame = frame_index
	if current_fx != null:
		current_fx.append("end:%s" % reason)


func _format_input(action: Dictionary) -> String:
	var act := str(action.get("action", ""))
	if act == "build":
		var cell: Array = action.get("cell", [0, 0])
		return "build:%s@%d,%d" % [str(action.get("tower", "")), int(cell[0]), int(cell[1])]
	if act == "quit":
		return "quit"
	return act if act != "" else "none"


func _collect_inputs(frame: int) -> Array:
	var actions: Array = []
	if plan_actions_by_frame.has(frame):
		for a in plan_actions_by_frame[frame]:
			actions.append(a)
	for p in pending_inputs:
		actions.append(p)
	pending_inputs = []
	return actions


func _apply_build(action: Dictionary, fx: Array) -> void:
	var tower_type := str(action.get("tower", ""))
	var cell: Array = action.get("cell", [0, 0])
	var x := int(cell[0])
	var y := int(cell[1])
	var towers_cfg: Dictionary = config["towers"]
	if not towers_cfg.has(tower_type):
		fx.append("reject:unknown_tower:%s" % tower_type)
		return
	var spec: Dictionary = towers_cfg[tower_type]
	if x < 0 or y < 0 or x >= int(config["grid_cols"]) or y >= int(config["grid_rows"]):
		fx.append("reject:out_of_bounds:%s@%d,%d" % [tower_type, x, y])
		return
	var key := "%d,%d" % [x, y]
	if path_cells.has(key):
		fx.append("reject:on_path:%s@%d,%d" % [tower_type, x, y])
		return
	for t in towers:
		if int(t["x"]) == x and int(t["y"]) == y:
			fx.append("reject:occupied:%s@%d,%d" % [tower_type, x, y])
			return
	if gold < int(spec["cost"]):
		fx.append("reject:no_gold:%s@%d,%d" % [tower_type, x, y])
		return
	var tower := {"id": next_tower_id, "type": tower_type, "x": x, "y": y, "cooldown": 0}
	next_tower_id += 1
	gold -= int(spec["cost"])
	towers.append(tower)
	fx.append("build:%d:%s@%d,%d" % [int(tower["id"]), tower_type, x, y])


func _spawn_enemy(fx: Array) -> void:
	var wave_base_hp: int = wave_logic.WaveBaseHp(wave)
	var scene_hp := _idiv(wave_base_hp * int(scene_config["enemy_hp_percent"]) + 50, 100)
	var min_pct := int(config["enemy_hp_variance_percent_min"])
	var max_pct := int(config["enemy_hp_variance_percent_max"])
	var roll := _next_random() % (max_pct - min_pct + 1)
	var hp := _idiv(scene_hp * (min_pct + roll) + 50, 100)
	if hp < 1:
		hp = 1
	var enemy := {
		"id": next_enemy_id, "hp": hp, "pos": 0, "slow_frames": 0, "slow_percent": 0
	}
	next_enemy_id += 1
	enemies.append(enemy)
	fx.append("spawn:%d" % int(enemy["id"]))


func _snapshot_state(fx: Array) -> Dictionary:
	var enemies_sorted := enemies.duplicate()
	enemies_sorted.sort_custom(func(a, b): return int(a["id"]) < int(b["id"]))
	var enemy_rows: Array = []
	for e in enemies_sorted:
		enemy_rows.append([int(e["id"]), int(e["hp"]), int(e["pos"]),
			int(e["slow_frames"]), int(e["slow_percent"])])
	var towers_sorted := towers.duplicate()
	towers_sorted.sort_custom(func(a, b): return int(a["id"]) < int(b["id"]))
	var tower_rows: Array = []
	for t in towers_sorted:
		tower_rows.append([int(t["id"]), str(t["type"]), int(t["x"]), int(t["y"]),
			int(t["cooldown"])])
	return {
		"wave": wave,
		"wave_state": wave_state,
		"base_hp": base_hp,
		"gold": gold,
		"score": score,
		"enemies": enemy_rows,
		"towers": tower_rows,
		"fx": fx.duplicate()
	}


func OnFrame(_dt: float):
	if ended:
		return null
	var frame := frame_index
	var tick_rate := int(config["tick_rate_hz"])
	var fx: Array = []
	current_fx = fx

	var inputs := _collect_inputs(frame)
	var input_parts := PackedStringArray()
	for action in inputs:
		input_parts.append(_format_input(action))
	var input_text := "none" if inputs.is_empty() else ";".join(input_parts)

	for action in inputs:
		var act := str(action.get("action", ""))
		if act == "build":
			_apply_build(action, fx)
		elif act == "quit":
			fx.append("quit")
			EndSession("manual")

	var leaked := false
	var wave_cleared := false

	if not ended:
		# 1) Spawn phase
		if wave_state == "spawning" and spawn_queue > 0:
			if spawn_cooldown > 0:
				spawn_cooldown -= 1
			if spawn_cooldown == 0:
				_spawn_enemy(fx)
				spawn_queue -= 1
				spawn_cooldown = int(config["spawn_interval_frames"])

		# 2) Tower fire phase (build order = ascending id)
		var towers_sorted := towers.duplicate()
		towers_sorted.sort_custom(func(a, b): return int(a["id"]) < int(b["id"]))
		var cell_steps := int(config["cell_steps"])
		for tower in towers_sorted:
			if int(tower["cooldown"]) > 0:
				tower["cooldown"] = int(tower["cooldown"]) - 1
				continue
			var spec: Dictionary = config["towers"][str(tower["type"])]
			var tx := int(tower["x"]) * cell_steps + _idiv(cell_steps, 2)
			var ty := int(tower["y"]) * cell_steps + _idiv(cell_steps, 2)
			var range_steps := int(spec["range_steps"])
			var range2 := range_steps * range_steps
			var target = null
			for enemy in enemies:
				var ep := _path_position(int(enemy["pos"]))
				var dx := int(ep[0]) - tx
				var dy := int(ep[1]) - ty
				if dx * dx + dy * dy <= range2:
					if target == null or int(enemy["pos"]) > int(target["pos"]) or (
							int(enemy["pos"]) == int(target["pos"]) and int(enemy["id"]) < int(target["id"])):
						target = enemy
			if target != null:
				target["hp"] = int(target["hp"]) - int(spec["damage"])
				if int(spec["slow_frames"]) > 0:
					target["slow_frames"] = int(spec["slow_frames"])
					target["slow_percent"] = int(spec["slow_percent"])
				fx.append("shot:%d->%d" % [int(tower["id"]), int(target["id"])])
				tower["cooldown"] = int(spec["cooldown_frames"])
				if int(target["hp"]) <= 0:
					score += int(config["score_per_kill"])
					gold += int(config["gold_per_kill"])
					fx.append("kill:%d" % int(target["id"]))
					var remaining: Array = []
					for enemy in enemies:
						if int(enemy["id"]) != int(target["id"]):
							remaining.append(enemy)
					enemies = remaining

		# 3) Enemy movement phase
		var survivors: Array = []
		var base_speed := int(scene_config["enemy_speed_steps_per_frame"])
		for enemy in enemies:
			var speed := base_speed
			if int(enemy["slow_frames"]) > 0:
				var slowed := _idiv(base_speed * (100 - int(enemy["slow_percent"])), 100)
				speed = 1 if slowed < 1 else slowed
			enemy["pos"] = int(enemy["pos"]) + speed
			if int(enemy["slow_frames"]) > 0:
				enemy["slow_frames"] = int(enemy["slow_frames"]) - 1
				if int(enemy["slow_frames"]) == 0:
					enemy["slow_percent"] = 0
			if int(enemy["pos"]) >= path_total_steps:
				leaked = true
				fx.append("leak:%d" % int(enemy["id"]))
				base_hp -= int(config["leak_damage"])
			else:
				survivors.append(enemy)
		enemies = survivors
		if base_hp <= 0:
			base_hp = 0
			EndSession("defeat")

		# 4) Wave progression phase
		if not ended:
			if wave_state == "spawning" and spawn_queue == 0 and enemies.is_empty():
				score += int(config["score_per_wave"])
				gold += int(config["gold_per_wave"])
				wave_cleared = true
				fx.append("wave_clear:%d" % wave)
				if wave >= int(config["max_waves"]):
					wave_logic.SpawnWave(wave + 1, self)
				else:
					wave_state = "gap"
					gap_timer = int(config["wave_gap_frames"])
			elif wave_state == "gap":
				if gap_timer > 0:
					gap_timer -= 1
				if gap_timer == 0:
					wave_logic.SpawnWave(wave + 1, self)

		# 5) Safety frame limit
		if not ended and frame >= int(config["max_frames"]):
			EndSession("defeat")

	var result_state := "running"
	if ended:
		if end_reason == "victory":
			result_state = "victory"
		elif end_reason == "manual":
			result_state = "manual_quit"
		else:
			result_state = "defeat"
	elif wave_cleared:
		result_state = "wave_cleared"
	elif leaked:
		result_state = "enemy_reached_core"

	var state := _snapshot_state(fx)
	last_state = state
	var visible_action := EventRecorderScript.build_visible_action(scene_name, state)
	recorder.Record(frame, tick_rate, input_text, visible_action, result_state,
		scene_name, version_sha, seed_value, state)
	current_fx = null
	frame_index += 1
	queue_redraw()
	return recorder.events[recorder.events.size() - 1]


func _run_simulation() -> void:
	var start_seed := int(user_args.get("seed", str(int(config["seed_default"]))))
	RunSession(start_seed)
	var max_frames := int(user_args.get("max-frames", str(int(config["max_frames"]) + 2)))
	var guard := 0
	var tick_dt := 1.0 / float(int(config["tick_rate_hz"]))
	while not ended and guard < max_frames:
		OnFrame(tick_dt)
		guard += 1
	var lines := recorder.ToJsonLines()
	if user_args.has("out"):
		var out_path := str(user_args["out"])
		var f := FileAccess.open(out_path, FileAccess.WRITE)
		if f != null:
			f.store_string(lines)
			f.close()
		else:
			push_error("Cannot write output: " + out_path)
	else:
		print(lines)
	var summary := {
		"scene_name": scene_name,
		"seed": seed_value,
		"version_sha": version_sha,
		"frame_count": recorder.events.size(),
		"end_reason": end_reason,
		"end_frame": end_frame,
		"final_base_hp": base_hp,
		"final_score": score,
		"max_waves": int(config["max_waves"]),
		"tick_rate_hz": int(config["tick_rate_hz"])
	}
	print(JSON.stringify(summary))
	get_tree().quit(0)


func _process(delta: float) -> void:
	if simulate_mode:
		return
	if paused or ended:
		queue_redraw()
		return
	var tick_dt := 1.0 / float(int(config["tick_rate_hz"]))
	tick_accumulator += delta
	while tick_accumulator >= tick_dt and not ended:
		OnFrame(tick_dt)
		tick_accumulator -= tick_dt
	queue_redraw()


func _draw() -> void:
	draw_set_transform(Vector2.ZERO, 0.0, Vector2(VIEW_SCALE, VIEW_SCALE))
	draw_rect(Rect2(0, 0, LOGICAL_W, LOGICAL_H), Color(0.08, 0.09, 0.12))
	var cols := int(config["grid_cols"])
	var rows := int(config["grid_rows"])
	for cy in range(rows):
		for cx in range(cols):
			var rect := Rect2(MARGIN_X + cx * CELL_PX, MARGIN_Y + cy * CELL_PX, CELL_PX, CELL_PX)
			var key := "%d,%d" % [cx, cy]
			var is_path := path_cells.has(key)
			if textures.has("tile_ground") and not is_path:
				draw_texture_rect(textures["tile_ground"], rect, false)
			else:
				var color := Color(0.32, 0.28, 0.22) if is_path else Color(0.16, 0.20, 0.16)
				draw_rect(rect, color)
	var state := last_state
	if state.is_empty():
		return
	# Base core at last waypoint
	if not scene_config.is_empty():
		var path_pts: Array = scene_config["path"]
		var last_pt: Array = path_pts[path_pts.size() - 1]
		var base_rect := Rect2(MARGIN_X + int(last_pt[0]) * CELL_PX, MARGIN_Y + int(last_pt[1]) * CELL_PX, CELL_PX, CELL_PX)
		if textures.has("base_core"):
			draw_texture_rect(textures["base_core"], base_rect, false)
		else:
			draw_rect(base_rect, Color(0.2, 0.6, 0.9))
	# Towers
	for t in state["towers"]:
		var tex_key := "tower_" + str(t[1])
		var trect := Rect2(MARGIN_X + int(t[2]) * CELL_PX, MARGIN_Y + int(t[3]) * CELL_PX, CELL_PX, CELL_PX)
		if textures.has(tex_key):
			draw_texture_rect(textures[tex_key], trect, false)
		else:
			draw_rect(trect.grow(-2), Color(0.9, 0.8, 0.3))
	# Enemies
	var cell_steps := int(config["cell_steps"])
	for e in state["enemies"]:
		var pos := _path_position(int(e[2]))
		var px := MARGIN_X + (float(pos[0]) / float(cell_steps)) * CELL_PX
		var py := MARGIN_Y + (float(pos[1]) / float(cell_steps)) * CELL_PX
		var enemy_rect := Rect2(px - CELL_PX / 2.0, py - CELL_PX / 2.0, CELL_PX, CELL_PX)
		var sprite_names := ["enemy_grunt", "enemy_runner", "enemy_tank"]
		var sprite_key: String = sprite_names[int(e[0]) % 3]
		if textures.has(sprite_key):
			draw_texture_rect(textures[sprite_key], enemy_rect, false)
		else:
			draw_rect(enemy_rect.grow(-3), Color(0.9, 0.3, 0.3))
	# HUD
	var font := ThemeDB.fallback_font
	var hud := "wave %d/%d  hp %d  gold %d  score %d  [%s]  %s" % [
		int(state["wave"]), int(config["max_waves"]), int(state["base_hp"]),
		int(state["gold"]), int(state["score"]), selected_tower,
		"END:" + end_reason if ended else ("PAUSED" if paused else str(state["wave_state"]))
	]
	draw_string(font, Vector2(4, 12), hud, HORIZONTAL_ALIGNMENT_LEFT, -1, 6, Color(0.9, 0.95, 1.0))


func _unhandled_input(event: InputEvent) -> void:
	if simulate_mode:
		return
	if event is InputEventKey and event.pressed and not event.echo:
		match event.keycode:
			KEY_1:
				selected_tower = "arrow"
			KEY_2:
				selected_tower = "cannon"
			KEY_3:
				selected_tower = "frost"
			KEY_Q:
				QueueInput({"action": "quit"})
			KEY_R:
				RunSession(seed_value)
				paused = false
			KEY_SPACE:
				paused = not paused
	elif event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT:
		var logical := event.position / VIEW_SCALE
		var cx := int((logical.x - MARGIN_X) / CELL_PX)
		var cy := int((logical.y - MARGIN_Y) / CELL_PX)
		QueueInput({"action": "build", "tower": selected_tower, "cell": [cx, cy]})
