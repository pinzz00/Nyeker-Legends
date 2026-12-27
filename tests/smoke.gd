extends SceneTree

func _init() -> void:
	var main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await process_frame
	main.go.pressed.emit()
	for i in 1200:
		if main.pause > 0:
			main.pause -= 0.05
		else:
			main._step(0.05)
		if i % 23 == 0:
			main.pad.serang = i % 46 == 0
			for id in ["a", "b", "c", "d"]:
				main._tekan(id)
				main._lepas(id, 0.6, main.pad.serang)
	var ok: bool = main.playing and not main.menu.visible and main.time_left < 180.0
	print("SMOKE OK" if ok else "SMOKE FAIL")
	quit(0 if ok else 1)
