extends RefCounted
## event_recorder.gd — trajectory frame recorder (mirrors web-export/event_recorder.js).
## One JSON object per frame with the mandatory fields:
##   frame, input, visible_action, result_state, ts_ms
## plus provenance (scene_name, version_sha, seed) and draw state.

var events: Array = []


## Round-half-up integer conversion from frame index to milliseconds.
static func ts_ms_for(frame: int, tick_rate_hz: int) -> int:
	return int((frame * 1000 + int(tick_rate_hz / 2)) / tick_rate_hz)


static func build_visible_action(scene_name: String, state: Dictionary) -> String:
	var fx_arr: Array = state["fx"]
	var fx_text := "-"
	if not fx_arr.is_empty():
		var parts := PackedStringArray()
		for item in fx_arr:
			parts.append(str(item))
		fx_text = ",".join(parts)
	return "draw|scene=%s|wave=%d|wave_state=%s|base_hp=%d|gold=%d|score=%d|towers=%d|enemies=%d|fx=%s" % [
		scene_name,
		int(state["wave"]),
		str(state["wave_state"]),
		int(state["base_hp"]),
		int(state["gold"]),
		int(state["score"]),
		state["towers"].size(),
		state["enemies"].size(),
		fx_text
	]


func Record(frame: int, tick_rate_hz: int, input_text: String, visible_action: String,
		result_state: String, scene_name: String, version_sha: String, seed_value: int,
		state: Dictionary) -> Dictionary:
	var event := {
		"frame": frame,
		"ts_ms": ts_ms_for(frame, tick_rate_hz),
		"input": input_text,
		"visible_action": visible_action,
		"result_state": result_state,
		"scene_name": scene_name,
		"version_sha": version_sha,
		"seed": seed_value,
		"state": state
	}
	events.append(event)
	return event


func ToJsonLines() -> String:
	var lines := PackedStringArray()
	for event in events:
		lines.append(JSON.stringify(event))
	return "\n".join(lines) + "\n"
