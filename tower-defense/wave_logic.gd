extends RefCounted
## wave_logic.gd — deterministic wave rules (mirrors web-export/wave_logic.js).
## All tunables come from res://config/game_config.json; no gameplay number is
## hard-coded here.

var config: Dictionary
var max_waves: int


func _init(cfg: Dictionary) -> void:
	config = cfg
	max_waves = int(cfg["max_waves"])


## SpawnWave(n): 1-based wave index, valid range [1, max_waves].
## Out-of-range calls end the session immediately:
##   n > max_waves -> EndSession("victory")
##   n < 1         -> EndSession("defeat")
func SpawnWave(n: int, session) -> bool:
	if n > max_waves:
		session.EndSession("victory")
		return false
	if n < 1:
		session.EndSession("defeat")
		return false
	session.beginWave(n)
	return true


func WaveEnemyCount(wave: int, scene_config: Dictionary) -> int:
	return int(config["wave_base_enemies"]) + int(scene_config["wave_enemy_growth"]) * (wave - 1)


func WaveBaseHp(wave: int) -> int:
	return int(config["enemy_hp_base"]) + int(config["enemy_hp_wave_growth"]) * (wave - 1)
