class_name FrameLogger
extends RefCounted
## Writes trajectory/events.jsonl with the three aligned elements:
##   frame, input, result_state, ts_ms
## ts_ms = frame * 1000 / fps (drift vs MPC timecode <= 33 ms).

var _file: FileAccess
var fps: int
var frame_index: int = 0


func _init(path: String, fps_in: int) -> void:
	fps = fps_in
	_file = FileAccess.open(path, FileAccess.WRITE)
	if _file == null:
		push_error("FrameLogger cannot open: " + path)


func log_frame(input_dx: int, state: Dictionary) -> void:
	if _file == null:
		return
	var ts_ms: float = round(float(frame_index) * 1000.0 / float(fps) * 1000.0) / 1000.0
	var record: Dictionary = {
		"frame": frame_index,
		"input": {"dx": input_dx},
		"result_state": state,
		"ts_ms": ts_ms,
	}
	_file.store_line(JSON.stringify(record))
	frame_index += 1


func close() -> void:
	if _file != null:
		_file.close()
		_file = null
