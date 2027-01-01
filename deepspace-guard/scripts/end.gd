extends Control
## End scene: victory/defeat result label + retry button from config.

signal retry_requested

@onready var result_label: Label = $ResultLabel
@onready var retry_button: Button = $RetryButton


func _ready() -> void:
	retry_button.pressed.connect(func() -> void: retry_requested.emit())


func apply_config(cfg: Dictionary) -> void:
	var btn: Dictionary = cfg["touch"]["retry_button"]
	retry_button.position = Vector2(float(btn["x"]), float(btn["y"]))
	retry_button.size = Vector2(float(btn["w"]), float(btn["h"]))


func set_result(result_state: String) -> void:
	if result_state == "victory":
		result_label.text = "VICTORY"
		result_label.modulate = Color(0.31, 0.9, 0.47)
	else:
		result_label.text = "DEFEAT"
		result_label.modulate = Color(0.94, 0.35, 0.35)
