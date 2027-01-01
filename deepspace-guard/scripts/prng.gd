extends RefCounted
## Deterministic mulberry32 PRNG; mirrors scripts/prng.py and web-export/prng.js.

var state: int = 0


func _init(seed_value: int = 0) -> void:
	state = seed_value & 0xFFFFFFFF


func _imul(a: int, b: int) -> int:
	return ((a & 0xFFFFFFFF) * (b & 0xFFFFFFFF)) & 0xFFFFFFFF


func next_float() -> float:
	state = (state + 0x6D2B79F5) & 0xFFFFFFFF
	var a := state
	var t := _imul(a ^ (a >> 15), 1 | a)
	t = ((t + _imul(t ^ (t >> 7), 61 | t)) & 0xFFFFFFFF) ^ t
	t = t & 0xFFFFFFFF
	return float((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296.0
