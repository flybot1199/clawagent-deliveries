extends RefCounted
## Loads config/game_config.json (or DSG_CONFIG_PATH) and applies DSG_* env overrides.

const DEFAULT_PATH := "res://config/game_config.json"


static func load_config(path: String = "") -> Dictionary:
	var resolved := path
	if resolved == "":
		resolved = OS.get_environment("DSG_CONFIG_PATH")
	if resolved == "":
		resolved = DEFAULT_PATH
	var text := FileAccess.get_file_as_string(resolved)
	if text == "":
		push_error("Unable to read config: " + resolved)
		return {}
	var parsed = JSON.parse_string(text)
	if typeof(parsed) != TYPE_DICTIONARY:
		push_error("Invalid config JSON: " + resolved)
		return {}
	return apply_env_overrides(parsed)


static func apply_env_overrides(cfg: Dictionary) -> Dictionary:
	var overrides: Dictionary = cfg.get("env_overrides", {})
	for env_name in overrides.keys():
		var raw := OS.get_environment(env_name)
		if raw == "":
			continue
		var dotted: String = str(overrides[env_name])
		var parts := dotted.split(".")
		var node: Dictionary = cfg
		for i in range(parts.size() - 1):
			node = node[parts[i]]
		var key: String = parts[parts.size() - 1]
		var current = node[key]
		if typeof(current) == TYPE_INT:
			node[key] = int(raw.to_float())
		elif typeof(current) == TYPE_FLOAT:
			node[key] = raw.to_float()
		else:
			node[key] = raw
	return cfg
