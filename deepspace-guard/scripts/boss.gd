extends Node2D
## Boss phase overlay: pulsing warning frame drawn with the configured playfield size.

var playfield_size: Vector2 = Vector2(360.0, 640.0)
var t: float = 0.0


func configure(cfg: Dictionary) -> void:
	playfield_size = Vector2(float(cfg["playfield"]["width"]), float(cfg["playfield"]["height"]))


func _process(delta: float) -> void:
	t += delta
	queue_redraw()


func _draw() -> void:
	var alpha: float = 0.35 + 0.25 * sin(t * 4.0)
	draw_rect(Rect2(Vector2.ZERO, playfield_size), Color(1.0, 0.2, 0.55, alpha), false, 6.0)
