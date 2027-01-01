extends Node2D
## Scene controller for scene table menu / main / boss / end.
## Fixed 60 Hz stepping keeps live recording aligned with the trajectory schema.

const ConfigScript = preload("res://scripts/game_config.gd")
const EngineScript = preload("res://scripts/game_engine.gd")
const LoggerScript = preload("res://scripts/trajectory_logger.gd")

var cfg: Dictionary = {}
var engine
var frame_index: int = 0
var pending_event = null
var logger = null
var record_enabled: bool = false

@onready var menu_layer: Control = $Menu
@onready var end_layer: Control = $EndScreen
@onready var boss_layer: Node2D = $BossLayer
@onready var touch_input = $TouchInput


func _ready() -> void:
	cfg = ConfigScript.load_config()
	engine = EngineScript.new(cfg, null, ["victory"])
	menu_layer.apply_config(cfg)
	end_layer.apply_config(cfg)
	boss_layer.configure(cfg)
	touch_input.configure(cfg)
	menu_layer.start_requested.connect(_on_start_requested)
	end_layer.retry_requested.connect(_on_retry_requested)
	touch_input.touch_event.connect(_on_touch_event)
	record_enabled = OS.get_environment("DSG_RECORD") == "1"
	if record_enabled:
		var path := OS.get_environment("DSG_RECORD_PATH")
		if path == "":
			path = "user://trajectory.jsonl"
		logger = LoggerScript.new(path)
	_sync_layers()
	queue_redraw()


func _physics_process(_delta: float) -> void:
	var ev = pending_event
	pending_event = null
	var rec: Dictionary = engine.step(frame_index, ev)
	frame_index += 1
	if logger != null:
		logger.write_record(rec)
	_sync_layers()
	queue_redraw()


func _on_start_requested() -> void:
	var btn: Dictionary = cfg["touch"]["start_button"]
	pending_event = {
		"type": "tap",
		"x": float(btn["x"]) + float(btn["w"]) / 2.0,
		"y": float(btn["y"]) + float(btn["h"]) / 2.0,
	}


func _on_retry_requested() -> void:
	var btn: Dictionary = cfg["touch"]["retry_button"]
	pending_event = {
		"type": "tap",
		"x": float(btn["x"]) + float(btn["w"]) / 2.0,
		"y": float(btn["y"]) + float(btn["h"]) / 2.0,
	}


func _on_touch_event(x: float, y: float) -> void:
	pending_event = {"type": "touch", "x": x, "y": y}


func _sync_layers() -> void:
	menu_layer.visible = engine.scene == "menu"
	boss_layer.visible = engine.scene == "boss"
	end_layer.visible = engine.scene == "end"
	if engine.scene == "end":
		end_layer.set_result(engine.result_state)


func _draw() -> void:
	var width: float = float(cfg["playfield"]["width"])
	var height: float = float(cfg["playfield"]["height"])
	var bg := Color(0.031, 0.039, 0.094)
	if engine.scene == "boss":
		bg = Color(0.118, 0.031, 0.086)
	elif engine.scene == "end":
		bg = Color(0.031, 0.118, 0.086) if engine.result_state == "victory" else Color(0.133, 0.039, 0.039)
	draw_rect(Rect2(0.0, 0.0, width, height), bg)
	var bullet_radius: float = float(cfg["bullet"]["radius"])
	for b in engine.bullets:
		var color := Color(1.0, 0.35, 0.78) if str(b["kind"]) == "boss" else Color(1.0, 0.35, 0.31)
		draw_circle(Vector2(float(b["x"]), float(b["y"])), bullet_radius, color)
	draw_circle(Vector2(engine.player_x, engine.player_y), float(cfg["player"]["radius"]), Color(0.31, 0.86, 1.0))
	var max_hp: float = float(cfg["player"]["max_hp"])
	var hp_ratio: float = clampf(float(engine.hp) / max_hp, 0.0, 1.0)
	draw_rect(Rect2(8.0, 8.0, 120.0, 10.0), Color(0.16, 0.17, 0.24))
	draw_rect(Rect2(8.0, 8.0, 120.0 * hp_ratio, 10.0), Color(0.31, 0.9, 0.47))
