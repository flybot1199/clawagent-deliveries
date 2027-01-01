class_name BrickFallLogic
extends RefCounted
## Deterministic BrickFall gameplay core (Godot 4.3 / GDScript).
## Mirrors brickfall/engine/sim.py and brickfall/web-export/game.js.
## All gameplay values come from brickfall/config.json (passed in as cfg).

var cfg: Dictionary
var game: Dictionary
var seed_value: int

var width: float
var height: float
var fps: int
var paddle_width: float
var paddle_height: float
var paddle_y: float
var paddle_speed: float
var paddle_deadzone: float
var ball_radius: float
var ball_speed: float
var launch_vx_factor: float
var bounce_max_factor: float
var brick_rows: int
var brick_cols: int
var brick_width: float
var brick_height: float
var brick_left: float
var brick_top: float
var brick_gap_x: float
var brick_gap_y: float
var hp_choices: Array
var score_per_hit: int
var score_clear_bonus: int

var bricks_alive: int = 0
var bricks_tough: int = 0
var paddle_x: float = 0.0
var ball_x: float = 0.0
var ball_y: float = 0.0
var ball_vx: float = 0.0
var ball_vy: float = 0.0
var score: int = 0
var status: String = "running"
var end_reason: String = ""
var frame: int = 0
var paddle_bounces: int = 0
var pending_input: int = 0
var ended: bool = false

var _rng_state: int = 0


func _init(config: Dictionary) -> void:
	cfg = config
	game = cfg["game"]
	width = game["width"]
	height = game["height"]
	fps = game["fps"]
	paddle_width = game["paddle_width"]
	paddle_height = game["paddle_height"]
	paddle_y = game["paddle_y"]
	paddle_speed = game["paddle_speed"]
	paddle_deadzone = game["paddle_deadzone"]
	ball_radius = game["ball_radius"]
	ball_speed = game["ball_speed"]
	launch_vx_factor = game["launch_vx_factor"]
	bounce_max_factor = game["bounce_max_factor"]
	brick_rows = game["brick_rows"]
	brick_cols = game["brick_cols"]
	brick_width = game["brick_width"]
	brick_height = game["brick_height"]
	brick_left = game["brick_left"]
	brick_top = game["brick_top"]
	brick_gap_x = game["brick_gap_x"]
	brick_gap_y = game["brick_gap_y"]
	hp_choices = game["brick_hp_choices"]
	score_per_hit = game["score_per_hit"]
	score_clear_bonus = game["score_clear_bonus"]


func _mulberry32_next() -> float:
	_rng_state = (_rng_state + 0x6D2B79F5) & 0xFFFFFFFF
	var t: int = (_rng_state ^ (_rng_state >> 15)) & 0xFFFFFFFF
	t = (t * (t | 1)) & 0xFFFFFFFF
	var inner: int = ((t ^ (t >> 7)) * (61 | t)) & 0xFFFFFFFF
	t = ((t + inner) & 0xFFFFFFFF) ^ t
	return float((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296.0


func RunSession(seed_in: int) -> void:
	seed_value = seed_in
	_rng_state = seed_in & 0xFFFFFFFF
	bricks_alive = 0
	bricks_tough = 0
	var total: int = brick_rows * brick_cols
	for index in range(total):
		bricks_alive |= (1 << index)
		var hp: int = hp_choices[int(_mulberry32_next() * hp_choices.size())]
		if hp > 1:
			bricks_tough |= (1 << index)
	paddle_x = width / 2.0
	ball_x = width / 2.0
	ball_y = paddle_y - ball_radius - 1.0
	var direction: int = 1 if int(_mulberry32_next() * 2.0) == 0 else -1
	ball_vx = ball_speed * launch_vx_factor * direction
	ball_vy = -sqrt(max(0.0, ball_speed * ball_speed - ball_vx * ball_vx))
	score = 0
	status = "running"
	end_reason = ""
	frame = 0
	paddle_bounces = 0
	pending_input = 0
	ended = false


func ApplyInput(dx: int) -> void:
	if dx > 1:
		pending_input = 1
	elif dx < -1:
		pending_input = -1
	else:
		pending_input = dx


func OnFrame(dt: float) -> void:
	if ended:
		return
	var steps: int = int(round(dt * float(fps)))
	if steps < 1:
		steps = 1
	for _i in range(steps):
		if ended:
			break
		_step()
	if not ended and frame >= int(game["max_frames"]):
		EndSession("timeout")


func EndSession(reason: String) -> void:
	ended = true
	end_reason = reason
	if reason == "win":
		status = "win"
	elif reason == "ball_lost":
		status = "lose"
	else:
		status = "timeout"


func _step() -> void:
	var dx: int = pending_input
	pending_input = 0
	paddle_x = clamp(paddle_x + dx * paddle_speed, paddle_width / 2.0, width - paddle_width / 2.0)

	ball_x += ball_vx
	ball_y += ball_vy

	if ball_x - ball_radius < 0.0:
		ball_x = ball_radius
		ball_vx = abs(ball_vx)
	elif ball_x + ball_radius > width:
		ball_x = width - ball_radius
		ball_vx = -abs(ball_vx)
	if ball_y - ball_radius < 0.0:
		ball_y = ball_radius
		ball_vy = abs(ball_vy)

	_collide_paddle()
	_collide_brick()
	frame += 1

	if bricks_alive == 0:
		score += score_clear_bonus
		EndSession("win")
		return
	if ball_y - ball_radius > height:
		EndSession("ball_lost")


func _collide_paddle() -> void:
	var half: float = paddle_width / 2.0
	if ball_vy <= 0.0:
		return
	if ball_y + ball_radius < paddle_y:
		return
	if ball_y - ball_radius > paddle_y + paddle_height:
		return
	if ball_x < paddle_x - half - ball_radius:
		return
	if ball_x > paddle_x + half + ball_radius:
		return
	var offset: float = clamp((ball_x - paddle_x) / half, -1.0, 1.0)
	ball_vx = offset * bounce_max_factor * ball_speed
	ball_vy = -sqrt(max(0.0, ball_speed * ball_speed - ball_vx * ball_vx))
	ball_y = paddle_y - ball_radius
	paddle_bounces += 1


func _brick_rect(index: int) -> Array:
	var row: int = index / brick_cols
	var col: int = index % brick_cols
	var bx: float = brick_left + col * (brick_width + brick_gap_x)
	var by: float = brick_top + row * (brick_height + brick_gap_y)
	return [bx, by, bx + brick_width, by + brick_height]


func _collide_brick() -> void:
	var total: int = brick_rows * brick_cols
	for index in range(total):
		if not ((bricks_alive >> index) & 1):
			continue
		var r: Array = _brick_rect(index)
		var bx0: float = r[0]
		var by0: float = r[1]
		var bx1: float = r[2]
		var by1: float = r[3]
		var cx: float = clamp(ball_x, bx0, bx1)
		var cy: float = clamp(ball_y, by0, by1)
		var ddx: float = ball_x - cx
		var ddy: float = ball_y - cy
		if ddx * ddx + ddy * ddy > ball_radius * ball_radius:
			continue
		var overlap_x: float = min(ball_x + ball_radius, bx1) - max(ball_x - ball_radius, bx0)
		var overlap_y: float = min(ball_y + ball_radius, by1) - max(ball_y - ball_radius, by0)
		if overlap_y <= overlap_x:
			if ball_vy > 0.0:
				ball_y = by0 - ball_radius
			else:
				ball_y = by1 + ball_radius
			ball_vy = -ball_vy
		else:
			if ball_vx > 0.0:
				ball_x = bx0 - ball_radius
			else:
				ball_x = bx1 + ball_radius
			ball_vx = -ball_vx
		var bit: int = 1 << index
		if (bricks_tough & bit) != 0:
			bricks_tough &= ~bit
		else:
			bricks_alive &= ~bit
		score += score_per_hit
		return


func autopilot_input(offsets: Array, deadzone: float) -> int:
	var offset: float = offsets[paddle_bounces % offsets.size()]
	var target: float = ball_x + offset
	var delta: float = target - paddle_x
	if abs(delta) <= deadzone:
		return 0
	return 1 if delta > 0.0 else -1


func result_state() -> Dictionary:
	return {
		"ball": [_round3(ball_x), _round3(ball_y)],
		"vel": [_round3(ball_vx), _round3(ball_vy)],
		"paddle": _round3(paddle_x),
		"bricks_alive": bricks_alive,
		"bricks_tough": bricks_tough,
		"score": score,
		"status": status,
	}


func _round3(v: float) -> float:
	return floor(v * 1000.0 + 0.5) / 1000.0
