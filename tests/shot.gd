extends SceneTree

func _init() -> void:
	var main = load("res://main.tscn").instantiate()
	root.add_child(main)
	await _shot("1-menu", 30)
	main.go.pressed.emit()
	await _shot("2-kickoff", 30)
	await _shot("3-main", 240)
	quit()

func _shot(n: String, frames: int) -> void:
	for i in frames:
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://%s.png" % n)
