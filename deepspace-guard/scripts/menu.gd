extends Control
## Menu scene: title + start button whose rect comes from config.touch.start_button.

signal start_requested

@onready var start_button: Button = $StartButton


func _ready() -> void:
	start_button.pressed.connect(func() -> void: start_requested.emit())


func apply_config(cfg: Dictionary) -> void:
	var btn: Dictionary = cfg["touch"]["start_button"]
	start_button.position = Vector2(float(btn["x"]), float(btn["y"]))
	start_button.size = Vector2(float(btn["w"]), float(btn["h"]))
