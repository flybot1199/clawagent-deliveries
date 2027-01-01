extends Node
## Touch input mapping: viewport pixels -> playfield coordinates (portrait 360x640).

signal touch_event(x: float, y: float)

var playfield_size: Vector2 = Vector2(360.0, 640.0)


func configure(cfg: Dictionary) -> void:
	playfield_size = Vector2(float(cfg["playfield"]["width"]), float(cfg["playfield"]["height"]))


func _to_playfield(pos: Vector2) -> Vector2:
	var vp: Vector2 = get_viewport().get_visible_rect().size
	if vp.x <= 0.0 or vp.y <= 0.0:
		return pos
	return Vector2(pos.x / vp.x * playfield_size.x, pos.y / vp.y * playfield_size.y)


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventScreenTouch and event.pressed:
		var p := _to_playfield(event.position)
		touch_event.emit(p.x, p.y)
	elif event is InputEventScreenDrag:
		var p2 := _to_playfield(event.position)
		touch_event.emit(p2.x, p2.y)
	elif event is InputEventMouseMotion and (event.button_mask & MOUSE_BUTTON_MASK_LEFT) != 0:
		var p3 := _to_playfield(event.position)
		touch_event.emit(p3.x, p3.y)
