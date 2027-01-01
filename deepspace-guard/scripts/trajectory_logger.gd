extends RefCounted
## Optional JSONL recorder for live Godot sessions (enable with DSG_RECORD=1).
## Output path: DSG_RECORD_PATH or user://trajectory.jsonl.

var path: String = ""
var file: FileAccess = null


func _init(output_path: String) -> void:
	path = output_path
	file = FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		push_error("Unable to open trajectory output: " + path)


func write_record(rec: Dictionary) -> void:
	if file == null:
		return
	file.store_line(JSON.stringify(rec))


func close() -> void:
	if file != null:
		file.flush()
		file.close()
		file = null
