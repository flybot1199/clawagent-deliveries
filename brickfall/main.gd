extends Node2D
## BrickFall 崩落砖块 - Godot 4.3 mobile entry scene.
## Scene: Main (res://Main.tscn). Loads res://config.json; every gameplay
## parameter comes from that file (no gameplay constants in this script).

const LogicScript = preload("res://game_logic.gd")
const LoggerScript = preload("res://frame_logger.gd")

var cfg: Dictionary
var logic: BrickFallLogic
var logger: FrameLogger
var autopilot: bool = true
var pointer_target: float = -1.0
var key_left: bool = false
var key_right: bool = false
var _accum: float = 0.0


func _ready() -> void:
	cfg = _load_config()
	logic = LogicScript.new(cfg)
	logic.RunSession(int(cfg["trajectory"]["seed"]))
	if OS.get_environment("BRICKFALL_SEED") != "":
		logic.RunSession(int(OS.get_environment("BRICKFALL_SEED")))
	var log_path: String = ProjectSettings.globalize_path("res://" + str(cfg["trajectory"]["events_file"]))
	if OS.get_environment("BRICKFALL_LOG") == "1":
		logger = LoggerScript.new(log_path, int(cfg["game"]["fps"]))
	queue_redraw()


func _load_config() -> Dictionary:
	var raw: String = FileAccess.get_file_as_string("res://config.json")
	var parsed = JSON.parse_string(raw)
	if typeof(parsed) != TYPE_DICTIONARY:
		push_error("res://config.json is missing or invalid")
		return {}
	return parsed


func _physics_process(delta: float) -> void:
	if logic == null or logic.ended:
		return
	var dt: float = 1.0 / float(cfg["game"]["fps"])
	_accum += delta
	var steps: int = 0
	while _accum >= dt and steps < 4:
		_accum -= dt
		steps += 1
		var dx: int = _read_input()
		logic.ApplyInput(dx)
		logic.OnFrame(dt)
		if logger != null:
			logger.log_frame(dx, logic.result_state())
		if logic.ended:
			break
	queue_redraw()


func _read_input() -> int:
	if key_left and not key_right:
		return -1
	if key_right and not key_left:
		return 1
	if autopilot:
		return logic.autopilot_input(cfg["trajectory"]["autopilot_offsets"], float(cfg["game"]["paddle_deadzone"]))
	if pointer_target >= 0.0:
		var delta: float = pointer_target - logic.paddle_x
		if abs(delta) <= float(cfg["game"]["paddle_deadzone"]):
			return 0
		return 1 if delta > 0.0 else -1
	return 0


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		if event.pressed:
			pointer_target = event.position.x
		else:
			pointer_target = -1.0
	elif event is InputEventScreenDrag:
		pointer_target = event.position.x
	elif event is InputEventKey:
		if event.keycode == KEY_LEFT or event.keycode == KEY_A:
			key_left = event.pressed
		elif event.keycode == KEY_RIGHT or event.keycode == KEY_D:
			key_right = event.pressed


func _draw() -> void:
	if logic == null:
		return
	var g: Dictionary = cfg["game"]
	draw_rect(Rect2(0, 0, g["width"], g["height"]), Color("#0f1226"))
	var row_colors = [Color("#3b82f6"), Color("#22c55e"), Color("#f97316"), Color("#ef4444"), Color("#a855f7")]
	var total: int = int(g["brick_rows"]) * int(g["brick_cols"])
	for index in range(total):
		if not ((logic.bricks_alive >> index) & 1):
			continue
		var row: int = index / int(g["brick_cols"])
		var col: int = index % int(g["brick_cols"])
		var x: float = float(g["brick_left"]) + col * (float(g["brick_width"]) + float(g["brick_gap_x"]))
		var y: float = float(g["brick_top"]) + row * (float(g["brick_height"]) + float(g["brick_gap_y"]))
		var rect := Rect2(x, y, g["brick_width"], g["brick_height"])
		draw_rect(rect, row_colors[row % row_colors.size()])
		if (logic.bricks_tough >> index) & 1:
			draw_rect(rect, Color("#ffffff"), false, 1.0)
	var paddle_rect := Rect2(
		logic.paddle_x - float(g["paddle_width"]) / 2.0,
		float(g["paddle_y"]),
		g["paddle_width"],
		g["paddle_height"]
	)
	draw_rect(paddle_rect, Color("#e2e8f0"))
	draw_circle(Vector2(logic.ball_x, logic.ball_y), float(g["ball_radius"]), Color("#facc15"))
