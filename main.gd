extends Node3D

const Pemain := preload("res://pemain.gd")
const NAMA := ["UJANG", "ASEP", "DODI", "BUDI", "JOKO", "UDIN", "UCOK", "AGUS", "BAYU", "DEDI"]
const OMONGAN := {
	"siuuu": ["SIUUUU!"],
	"mulai": ["Ayo mulai!", "Siap-siap!", "Gas, bro!"],
	"minta": ["Oper sini!", "Gue kosong!", "Sini, sini!", "Jangan maruk!"],
	"oper": ["Nih, ambil!", "Tangkep!", "Lanjut!"],
	"tembak": ["Rasain nih!", "Hiyaaat!"],
	"rebut": ["Dapet!", "Makasih ya!", "Kecolongan lu!"],
	"direbut": ["Woy, pelanggaran!", "Aduh, kaki gue!", "Curang lu!"],
	"lolos": ["Eits, nggak kena!", "Kurang cepet!"],
	"kiper": ["Aman!", "Nggak bakal masuk!", "Gampang!"],
	"meleset": ["Yaah, melenceng!", "Dikit lagi!"],
	"gol": ["GOOOL!", "Mantap jiwa!", "Siapa dulu dong!"],
	"kebobolan": ["Kiper tidur!", "Ah, elah!"],
	"waktu": ["Buruan, mau Maghrib!", "Tinggal dikit lagi!"],
	"penonton": ["Wooo!", "Hebat euy!", "Lagi, lagi!"],
}
const G := 13.0          # gravitasi (1 unit sekitar 0,75 m)
const SERET := 0.01     # hambatan udara
const GESEK := 3.0      # gesekan tanah saat menggelinding
# lendutan jaring dibaca dari tekstur hasil simulasi; UV2.x = kelenturan
const JARING_SHADER := """
shader_type spatial;
render_mode cull_disabled;
uniform sampler2D tex : source_color, filter_linear_mipmap;
uniform sampler2D lendut : filter_linear, repeat_disable;
void vertex() {
	float w = UV2.x;
	if (w > 0.0) {
		float v = clamp(VERTEX.y / 2.4, 0.0, 1.0);
		bool samping = abs(VERTEX.z) > 2.86;
		float u = samping ? VERTEX.x / 1.7 : (VERTEX.z + 3.0) / 6.0;
		float kolom = clamp(u, 0.0, 1.0) * (samping ? 12.0 : 24.0);
		float baris = v * 12.0 + (samping ? (VERTEX.z < 0.0 ? 13.0 : 26.0) : 0.0);
		float d = textureLod(lendut, vec2((kolom + 0.5) / 25.0, (baris + 0.5) / 39.0), 0.0).r;
		VERTEX += (samping ? vec3(0.0, 0.0, sign(VERTEX.z)) : vec3(0.816, 0.578, 0.0)) * d * smoothstep(0.0, 0.15, w);
		VERTEX.x += 0.02 * sin(TIME * 1.7 + VERTEX.y * 3.0 + VERTEX.z * 1.5) * w;
	}
}
void fragment() {
	ALBEDO = texture(tex, UV).rgb;
	ROUGHNESS = 0.85;
}
"""
const BALL_SHADER := """
shader_type spatial;
varying vec3 n;
void vertex() { n = VERTEX; }
void fragment() {
	vec3 d = normalize(abs(n));
	// 12 pusat segi lima (ikosahedron), pakai simetri abs()
	vec3 v = vec3(0.0, 0.5257, 0.8507);
	float a = dot(d, v), b = dot(d, v.yzx), c = dot(d, v.zxy);
	float m = max(a, max(b, c));
	float seam = m - max(min(a, b), min(max(a, b), c));
	vec3 col = m > 0.935 ? vec3(0.07) : vec3(0.96);
	if (m <= 0.935 && seam < 0.012) col = vec3(0.45);
	ALBEDO = col;
	ROUGHNESS = 0.45;
}
"""

# selembar jaring: gelombang pada kisi, tepinya terikat di rangka
class Lembar:
	var nx: int
	var ny: int
	var dx: float
	var dy: float
	var d := PackedFloat32Array()
	var v := PackedFloat32Array()
	var bebas := PackedInt32Array()

	func _init(kolom: int, baris: int, lebar: float, tinggi: float, segitiga: bool) -> void:
		nx = kolom
		ny = baris
		dx = lebar / (kolom - 1)
		dy = tinggi / (baris - 1)
		d.resize(nx * ny)
		v.resize(nx * ny)
		for j in range(1, ny - 1):
			for i in range(1, nx - 1):
				if not segitiga or float(i) / (nx - 1) + float(j) / (ny - 1) < 0.99:
					bebas.append(j * nx + i)

	func langkah(h: float) -> void:
		var cx := 144.0 / (dx * dx)
		var cy := 144.0 / (dy * dy)
		for k in bebas:
			var lap := cx * (d[k - 1] + d[k + 1] - 2.0 * d[k]) + cy * (d[k - nx] + d[k + nx] - 2.0 * d[k])
			v[k] += (lap - 3.2 * v[k]) * h
		for k in bebas:
			d[k] += v[k] * h

	# bola mendorong simpul di sekitarnya
	func tekan(a: float, b: float, dalam: float, laju: float) -> void:
		for k in bebas:
			var r := Vector2((k % nx) * dx - a, (k / nx) * dy - b).length_squared() / 0.36
			if r < 1.0 and d[k] < dalam * (1.0 - r):
				d[k] = dalam * (1.0 - r)
				v[k] = maxf(v[k], laju * 0.6 * (1.0 - r))


# condong badan: pegas, jadi ada ayunan balik saat ngerem
const CONDONG := 1.0       # kekuatan, 0 = mati
const CONDONG_KAKU := 10.0
const CONDONG_REDAM := 0.55


# gerakan kiper saat bola bisa berada di tangan
const TANGKAPAN := ["tangkap", "tepisL", "tepisR", "rendahL", "rendahR", "sampingL", "sampingR"]


class Kid:
	var g: Node3D
	var m: Pemain
	var lari := false
	var aksi := ""
	var aksi_t := 0.0
	var aksi_d := 1.0
	var baru := false
	var t := 0
	var i := 0
	var home := Vector2.ZERO
	var titik := Vector2.ZERO   # titik temu umpan
	var p := Vector2.ZERO
	var face := Vector2.RIGHT
	var cd := 0.0
	var stun := 0.0
	var phase := 0.0
	var jeda_omong := 0
	var v := Vector2.ZERO
	var mau := Vector2.ZERO
	var tenaga := 1.0
	var luncur := 0.0
	var terbang := 0.0   # kiper sedang menjatuhkan diri
	var tinggi := 0.0    # lompatan dari tanah
	var vt := 0.0
	var tunda := 0.0     # ancang-ancang sebelum bola lepas
	var tendangan := []
	var vlama := Vector2.ZERO
	var condong := Vector2.ZERO
	var condong_v := Vector2.ZERO
	var halus := Vector2.ZERO
	var yaw := 0.0
	var putar := 0.0
	var kena := false

var mats := {}
var P: Array[Kid] = []
var me: Kid
var penendang: Kid
var fans: Array[Kid] = []
var diingatkan := false
var ball_owner: Kid
var bp := Vector2.ZERO
var bv := Vector2.ZERO
var by := 0.3
var vy := 0.0
var score := [0, 0]
var gol_tim := -1
var arah_lari := Vector2.DOWN   # arah selebrasi, diacak tiap gol
var putar_pesawat := 1.0
var selebran: Kid   # pencetak gol terakhir
var selebrasi := "siuuu"   # siuuu / lutut / pesawat, diacak tiap gol
var time_left := 0.0
var playing := false
var pause := 0.0
var mat_dunia: ShaderMaterial
var zoom := 0.0   # 0 kamera main, 1 dekat pencetak gol
var fokus := Vector3.ZERO
var diam := Vector3.ZERO   # posisi kamera saat gol
var bola: Node3D
var ring: Node3D
var cam: Camera3D
var pad: Pad
var hud: Label
var menu: Control
var title: Label
var go: Button
var size_opt: OptionButton
var dur_opt: OptionButton
var spin := 0.0
var lanjut := -1
var jaring := {}   # sisi (-1/1) -> {lembar, gambar, tekstur, aktif}
var penerima: Kid
var antre := []
var kunci_ganti := 0.0
var hening := 0   # tidak ada celetukan santai sebelum waktu ini (ms)


# Joystick mengambang dan tombol kontekstual (serang / bertahan).
class Pad extends Control:
	signal ditekan(id: String)
	signal dilepas(id: String, daya: float, saat_serang: bool, geser: Vector2)
	const LABEL := {
		"a": ["Tembak", "Tekel"], "b": ["Umpan", "Ganti"],
		"c": ["Terobos", "Tekan"], "lari": ["Lari", "Lari"],
	}
	var joy := Vector2.ZERO
	var sprint := false
	var serang := true
	var tenaga := 1.0
	var joy_finger := -1
	var pusat := Vector2.ZERO
	var fingers := {}   # jari -> [id, waktu tekan, mode serang, titik awal, geseran]

	func buttons() -> Dictionary:
		var s := size
		return {
			"a": [Vector2(s.x - 68, s.y - 178), 42.0],
			"b": [Vector2(s.x - 172, s.y - 62), 40.0],
			"c": [Vector2(s.x - 170, s.y - 172), 38.0],
			"lari": [Vector2(s.x - 66, s.y - 66), 44.0],
		}

	func tahan(id: String) -> bool:
		for f in fingers.values():
			if f[0] == id:
				return true
		return false

	# geseran jari pada tombol yang sedang ditahan
	func geser(id: String) -> Vector2:
		for f in fingers.values():
			if f[0] == id:
				return f[4]
		return Vector2.ZERO

	func _daya(mulai: int) -> float:
		return clampf((Time.get_ticks_msec() - mulai) / 800.0, 0.0, 1.0)

	func release_all() -> void:
		joy = Vector2.ZERO
		sprint = false
		joy_finger = -1
		fingers.clear()
		queue_redraw()

	func _input(e: InputEvent) -> void:
		if not visible:
			return
		if e is InputEventScreenTouch:
			var pos: Vector2 = make_input_local(e).position
			if e.pressed:
				if pos.x < size.x * 0.45 and joy_finger < 0:
					joy_finger = e.index
					pusat = pos
				else:
					for id in buttons():
						var b: Array = buttons()[id]
						if pos.distance_to(b[0]) < b[1] + 8.0:
							fingers[e.index] = [id, Time.get_ticks_msec(), serang, pos, Vector2.ZERO]
							ditekan.emit(id)
							break
			else:
				if e.index == joy_finger:
					joy_finger = -1
					joy = Vector2.ZERO
				if fingers.has(e.index):
					var f: Array = fingers[e.index]
					fingers.erase(e.index)
					dilepas.emit(f[0], _daya(f[1]), f[2], make_input_local(e).position - f[3])
			sprint = tahan("lari")
		elif e is InputEventScreenDrag and fingers.has(e.index):
			fingers[e.index][4] = make_input_local(e).position - fingers[e.index][3]
		elif e is InputEventScreenDrag and e.index == joy_finger:
			joy = ((make_input_local(e).position - pusat) / 55.0).limit_length(1.0)

	func _process(_dt: float) -> void:
		if visible:
			queue_redraw()

	func _draw() -> void:
		var c: Vector2 = pusat if joy_finger >= 0 else Vector2(105, size.y - 100)
		draw_circle(c, 62, Color(0, 0, 0, 0.2))
		draw_circle(c + joy * 45.0, 27, Color(1, 1, 1, 0.8))
		var font := ThemeDB.fallback_font
		for id in buttons():
			var b: Array = buttons()[id]
			var r: float = b[1]
			draw_circle(b[0], r, Color(0.3, 0.5, 0.3, 0.9) if tahan(id) else Color(0.14, 0.27, 0.16, 0.75))
			draw_arc(b[0], r, 0, TAU, 32, Color(1, 1, 1, 0.5), 2.0)
			draw_string(font, b[0] + Vector2(-r, 5), LABEL[id][0 if serang else 1], HORIZONTAL_ALIGNMENT_CENTER, r * 2, 13)
		for f in fingers.values():
			if f[2] and f[0] != "lari":
				var w := size.x * 0.24
				var o := Vector2((size.x - w) / 2, size.y - 26)
				var d := _daya(f[1])
				draw_rect(Rect2(o, Vector2(w, 10)), Color(0, 0, 0, 0.4))
				draw_rect(Rect2(o, Vector2(w * d, 10)), Color(1.0, 1.0 - d * 0.8, 0.15))


func _ready() -> void:
	_world()
	_ui()
	_setup(3)
	for p in P:
		p.p = p.home


func _mat(hex: String) -> StandardMaterial3D:
	if not mats.has(hex):
		var m := StandardMaterial3D.new()
		m.albedo_color = Color(hex)
		m.roughness = 1.0
		mats[hex] = m
	return mats[hex]


func _mesh(mesh: Mesh, hex: String, pos: Vector3, parent: Node3D = self) -> MeshInstance3D:
	var n := MeshInstance3D.new()
	n.mesh = mesh
	n.material_override = _mat(hex)
	n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	n.position = pos
	parent.add_child(n)
	return n


func _box(w: float, h: float, d: float) -> BoxMesh:
	var m := BoxMesh.new()
	m.size = Vector3(w, h, d)
	return m


func _cyl(top: float, bottom: float, h: float, seg := 6) -> CylinderMesh:
	var m := CylinderMesh.new()
	m.top_radius = top
	m.bottom_radius = bottom
	m.height = h
	m.radial_segments = seg
	m.rings = 0
	return m


func _sphere(r: float) -> SphereMesh:
	var m := SphereMesh.new()
	m.radius = r
	m.height = r * 2.0
	m.radial_segments = 16
	m.rings = 8
	return m


func _world() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("9fd3e6")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("c8d4c0")
	env.ambient_light_energy = 0.5
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-55, 35, 0)
	sun.light_color = Color("fff1d0")
	sun.light_energy = 0.5
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
	sun.directional_shadow_max_distance = 34.0
	add_child(sun)
	cam = Camera3D.new()
	cam.fov = 42
	cam.position = Vector3(0, 13, 19)
	add_child(cam)
	cam.look_at(Vector3.ZERO)

	_dunia()
	_pohon()
	_kampung()
	_gawang_3d()
	_penonton()

	var bm := _sphere(0.3)
	bm.radial_segments = 32
	bm.rings = 16
	bola = _mesh(bm, "ffffff", Vector3(0, 0.3, 0))
	var sh := Shader.new()
	sh.code = BALL_SHADER
	var sm := ShaderMaterial.new()
	sm.shader = sh
	bola.material_override = sm
	bola.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	var tor := TorusMesh.new()
	tor.inner_radius = 0.53
	tor.outer_radius = 0.67
	ring = _mesh(tor, "ffe14d", Vector3(0, 0.08, 0))


# lapangan kampung: model dari tools/dunia.py, penonton di dalamnya melompat lewat shader
func _pohon() -> void:
	var data: Array = preload("res://pohon_posisi.gd").DATA
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	mat.roughness = 1.0
	var model := [preload("res://model/pohon_mangga_1.glb"), preload("res://model/pohon_bambu_1.glb"), preload("res://model/pohon_kelapa_1.glb"),
			preload("res://model/pohon_mangga_ringan_1.glb"), preload("res://model/pohon_bambu_ringan_1.glb"), preload("res://model/pohon_kelapa_ringan_1.glb")]
	var petak := {}
	for d: Array in data:
		var kunci := Vector3i(d[2], floori(float(d[0]) / 30.0), floori(float(d[1]) / 30.0))
		if not petak.has(kunci):
			petak[kunci] = []
		petak[kunci].append(d)
	var mesh: Array[Mesh] = []
	for p: PackedScene in model:
		var n: Node = p.instantiate()
		mesh.append((n.find_children("*", "MeshInstance3D", true, false)[0] as MeshInstance3D).mesh)
		n.free()
	for kunci: Vector3i in petak:
		var daftar: Array = petak[kunci]
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = mesh[kunci.x]
		mm.instance_count = daftar.size()
		for i in daftar.size():
			var d: Array = daftar[i]
			var t := Basis(Vector3.UP, d[4]).scaled(Vector3.ONE * float(d[3]))
			mm.set_instance_transform(i, Transform3D(t, Vector3(d[0], 0, d[1])))
		var mi := MultiMeshInstance3D.new()
		mi.multimesh = mm
		mi.material_override = mat
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(mi)


# enam penonton duduk di bangku tengah, belakang pagar (bangku ada di dunia.glb)
func _penonton() -> void:
	var bapak := preload("res://model/karakter_penonton_bapak_duduk_1.glb")
	var ibu := preload("res://model/karakter_penonton_ibu_duduk_1.glb")
	var remaja := preload("res://model/karakter_penonton_remaja_perempuan_duduk_1.glb")
	var anak := preload("res://model/karakter_penonton_anak_perempuan_duduk_1.glb")
	# [model, tinggi berdiri, x, putar]
	for d: Array in [[ibu, 1.6, -2.5, 0.12], [remaja, 1.5, -1.5, -0.1], [bapak, 1.7, -0.55, 0.05],
			[anak, 1.25, 0.45, -0.08], [remaja, 1.5, 1.45, 0.15], [ibu, 1.6, 2.45, -0.14]]:
		var fan := Kid.new()
		fan.g = Node3D.new()
		fan.g.position = Vector3(d[2], 0, -13.82)
		add_child(fan.g)
		var n: Node3D = (d[0] as PackedScene).instantiate()
		var h: float = d[1]
		n.scale = Vector3.ONE * h
		n.position.y = 0.5 - 0.46 * h
		n.rotation.y = d[3]
		n.set_meta("y", n.position.y)
		fan.g.add_child(n)
		for m: MeshInstance3D in n.find_children("*", "MeshInstance3D", true, false):
			m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		fan.m = Pemain.new()   # hanya untuk balon celetukan
		fan.m.position.y = -0.6
		fan.g.add_child(fan.m)
		fans.append(fan)


# rumah, warung, dan penjualnya: [model, posisi, tinggi]
func _kampung() -> void:
	for b: Array in [
			[preload("res://model/rumah_panggung_1.glb"), Vector3(-16.5, 0, -20.5), 3.8, 0.6],
			[preload("res://model/rumah_panggung_1.glb"), Vector3(28, 0, 15), 3.8, -2.0],
			[preload("res://model/rumah_panggung_1.glb"), Vector3(-4, 0, 31), 3.8, 3.3],
			[preload("res://model/rumah_tembok_1.glb"), Vector3(4.5, 0, -27), 3.8, -0.4],
			[preload("res://model/rumah_tembok_1.glb"), Vector3(-37, 0, -17), 3.8, 1.1],
			[preload("res://model/rumah_tembok_1.glb"), Vector3(-17, 0, 26), 3.8, 2.8],
			[preload("res://model/rumah_bata_1.glb"), Vector3(20, 0, 29), 3.8, -2.6],
			[preload("res://model/rumah_bata_1.glb"), Vector3(-28, 0, 15), 3.8, 1.7],
			[preload("res://model/rumah_bata_1.glb"), Vector3(38, 0, -18), 3.8, -1.0],
			[preload("res://model/rumah_bilik_1.glb"), Vector3(-28, 0, -28), 3.6, 0.5],
			[preload("res://model/rumah_bilik_1.glb"), Vector3(-31, 0, 3), 3.6, 1.8],
			[preload("res://model/rumah_bilik_1.glb"), Vector3(27, 0, -9), 3.6, -1.3],
			[preload("res://model/rumah_joglo_1.glb"), Vector3(20, 0, -25), 4.3, -0.5],
			[preload("res://model/rumah_joglo_1.glb"), Vector3(32, 0, 3), 4.3, -1.8],
			[preload("res://model/pos_ronda_1.glb"), Vector3(-27, 0, -8), 3.0, 1.4],
			[preload("res://model/pos_ronda_1.glb"), Vector3(9, 0, 25), 3.0, 3.0],
			[preload("res://model/mushola_1.glb"), Vector3(-7, 0, -26), 7.4, 0.2],
			[preload("res://model/warung_kayu_1.glb"), Vector3(11.5, 0, -17), 3.8, 0],
			[preload("res://model/karakter_penjual_bapak_1.glb"), Vector3(11.2, 0.55, -16.05), 1.75]]:
		var n: Node3D = (b[0] as PackedScene).instantiate()
		n.position = b[1]
		n.scale = Vector3.ONE * float(b[2])
		if b.size() > 3:
			n.rotation.y = b[3]
		add_child(n)
		for m: MeshInstance3D in n.find_children("*", "MeshInstance3D", true, false):
			m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func _dunia() -> void:
	var sh := Shader.new()
	sh.code = """
shader_type spatial;
render_mode cull_disabled, specular_disabled;
uniform float sorak = 0.0;
uniform sampler2D tanah : filter_linear_mipmap_anisotropic, repeat_enable;
varying vec3 dunia;
void vertex() {
	dunia = VERTEX;
	if (UV.x > 0.0) {
		VERTEX.y += abs(sin(TIME * (3.0 + UV.x * 2.0) + UV.x * 40.0)) * (0.03 + 0.22 * sorak * UV.x);
	}
}
void fragment() {
	ALBEDO = COLOR.rgb;
	if (UV.x < -0.5) {
		// dua skala, yang kedua diputar, supaya pengulangan tidak kelihatan
		float a = texture(tanah, dunia.xz / 4.0).r * 2.0;
		float b = texture(tanah, mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8)) * dunia.xz / 11.0).r * 2.0;
		ALBEDO *= pow(mix(1.0, a * mix(1.0, b, 0.45), 0.55), 2.2);
	}
	ROUGHNESS = 1.0;
}
"""
	mat_dunia = ShaderMaterial.new()
	mat_dunia.shader = sh
	mat_dunia.set_shader_parameter("tanah", preload("res://model/tanah.png"))
	var d: Node = preload("res://model/dunia.glb").instantiate()
	add_child(d)
	for m: MeshInstance3D in d.find_children("*", "MeshInstance3D", true, false):
		m.material_override = mat_dunia
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	get_viewport().msaa_3d = Viewport.MSAA_2X


# paksa = kejadian penting, abaikan jeda dan batas jumlah
func _ucap(p: Kid, jenis: String, peluang := 1.0, paksa := false) -> void:
	var kini := Time.get_ticks_msec()
	if not paksa:
		if kini < hening or kini < p.jeda_omong or randf() > peluang * 0.6:
			return
		if P.any(func(q): return q.m.balon and q.m.balon.visible):
			return
	p.jeda_omong = kini + 15000
	hening = kini + randi_range(5000, 11000)
	# nomor kalimat sama dengan nomor file suaranya
	var n: int = randi() % OMONGAN[jenis].size()
	var file := "res://suara/%s_%d.mp3" % [jenis, n + 1]
	var suara: AudioStream = load(file) if ResourceLoader.exists(file) else null
	p.m.ucap(OMONGAN[jenis][n], suara, -6.0 if jenis == "penonton" else 0.0)


func _kid(shirt: String, h: float, ringan := false, kiper := false) -> Kid:
	var o := Kid.new()
	o.g = Node3D.new()
	add_child(o.g)
	o.m = Pemain.new()
	o.g.add_child(o.m)
	o.m.setup("#" + shirt, ringan, kiper)
	o.g.scale = Vector3.ONE * h
	return o


func _ui() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	pad = Pad.new()
	pad.set_anchors_preset(Control.PRESET_FULL_RECT)
	pad.mouse_filter = Control.MOUSE_FILTER_IGNORE
	pad.visible = false
	pad.ditekan.connect(_tekan)
	pad.dilepas.connect(_lepas)
	layer.add_child(pad)
	hud = Label.new()
	hud.set_anchors_preset(Control.PRESET_TOP_WIDE)
	hud.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	hud.add_theme_color_override("font_outline_color", Color("24452a"))
	hud.add_theme_constant_override("outline_size", 8)
	hud.offset_top = 8
	layer.add_child(hud)

	menu = ColorRect.new()
	menu.color = Color(0.09, 0.19, 0.13, 0.87)
	menu.set_anchors_preset(Control.PRESET_FULL_RECT)
	layer.add_child(menu)
	var center := CenterContainer.new()
	center.set_anchors_preset(Control.PRESET_FULL_RECT)
	menu.add_child(center)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 14)
	center.add_child(box)
	title = Label.new()
	title.text = "Nyeker Legends"
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 34)
	box.add_child(title)
	size_opt = OptionButton.new()
	size_opt.add_item("3 lawan 3", 3)
	size_opt.add_item("5 lawan 5", 5)
	dur_opt = OptionButton.new()
	for m in [2, 3, 5]:
		dur_opt.add_item("%d menit" % m, m)
	dur_opt.select(1)
	go = Button.new()
	go.text = "Mulai main"
	go.pressed.connect(start_match)
	for c in [size_opt, dur_opt, go]:
		c.custom_minimum_size = Vector2(240, 48)
		box.add_child(c)


func start_match() -> void:
	_setup(size_opt.get_selected_id())
	score = [0, 0]
	time_left = dur_opt.get_selected_id() * 60.0
	_kickoff(0)
	_hud()
	diingatkan = false
	penendang = null
	hening = 0
	for p in P:
		p.m.diam()
	_ucap(ball_owner, "mulai", 1.0, true)
	playing = true
	menu.hide()
	pad.show()


func _dir(t: int) -> int:
	return -1 if t else 1


func _setup(n: int) -> void:
	for p in P:
		p.g.queue_free()
	P.clear()
	var spots := [[18, 0], [7, 4], [3, -3]] if n == 3 else [[18, 0], [11, -6], [11, 6], [4, -4], [2, 4]]
	for t in 2:
		for i in spots.size():
			var shirt: String = ("2f62b5" if t else "c93a32") if i else ("8fd0ff" if t else "f2c14e")
			var p := _kid(shirt, randf_range(0.95, 1.08), false, i == 0)
			p.m.nama(NAMA[t * spots.size() + i], i + 1)
			p.t = t
			p.i = i
			p.home = Vector2(-_dir(t) * spots[i][0], spots[i][1])
			p.face = Vector2(_dir(t), 0)
			P.append(p)
	me = P[n - 1]


func _kickoff(t: int) -> void:
	selebran = null
	for p in P:
		p.p = p.home
		p.face = Vector2(_dir(p.t), 0)
		p.stun = 0.0
	var per := P.size() / 2
	var s := P[t * per + per - 1]
	s.p = Vector2(-_dir(t) * 0.8, 0)
	ball_owner = s
	bp = Vector2.ZERO
	bv = Vector2.ZERO
	by = 0.3
	vy = 0.0
	spin = 0.0
	me = s if t == 0 else P[per - 1]
	pause = 0.8
	gol_tim = -1
	lanjut = -1
	penerima = null
	antre.clear()
	for p in P:
		p.aksi_t = 0.0
		p.v = Vector2.ZERO
		p.mau = Vector2.ZERO
		p.luncur = 0.0
		p.terbang = 0.0
		p.tunda = 0.0
		p.tinggi = 0.0
		p.vt = 0.0
		p.vlama = Vector2.ZERO
		p.halus = Vector2.ZERO
		p.condong = Vector2.ZERO
		p.condong_v = Vector2.ZERO
		if p.m.pegas:
			p.m.pegas.segarkan()


func _hud(msg := "") -> void:
	var s := maxi(0, ceili(time_left))
	hud.text = msg if msg else "Kampung Kita %d - %d Kampung Sebelah | %d:%02d" % [score[0], score[1], s / 60, s % 60]


func _kick(p: Kid, arah: Vector2, speed: float, lift: float, curve := 0.0, tujuan: Kid = null) -> void:
	if ball_owner != p or p.tunda > 0:
		return
	var keras := speed >= 17
	p.tunda = 0.18 if keras else 0.1
	p.tendangan = [arah.normalized(), speed, lift, curve, tujuan]
	p.face = arah.normalized()
	p.v *= 0.6
	_aksi(p, "tembak" if keras else "oper", 0.7 if keras else 0.5)


# bola lepas saat kaki menyentuhnya; bisa direbut selama ancang-ancang
func _lepaskan(p: Kid) -> void:
	var d: Vector2 = p.tendangan[0]
	var speed: float = p.tendangan[1]
	var lift: float = p.tendangan[2]
	var curve: float = p.tendangan[3]
	var tujuan: Kid = p.tendangan[4]
	_dorong(p, -d, speed * 0.08)
	ball_owner = null
	penendang = p
	penerima = null
	bv = d * speed
	vy = lift
	spin = curve
	p.cd = 0.45
	penerima = tujuan
	if tujuan and p.t == 0:
		me = tujuan


func _tertekan(p: Kid) -> bool:
	return P.any(func(q): return q.t != p.t and q.p.distance_to(p.p) < 1.8)


func _tembak(p: Kid, daya: float, bidik: float) -> void:
	var galat := randf_range(-1.0, 1.0) * (0.2 + daya * 0.9 + (0.7 if _tertekan(p) else 0.0))
	var arah := Vector2(_dir(p.t) * 20.3, clampf(bidik * 3.0, -3.0, 3.0) + galat) - bp
	var curve := clampf(p.face.angle_to(arah), -1.0, 1.0) * 0.3
	_kick(p, arah.rotated(curve * 0.12), lerpf(13.0, 25.0, daya), lerpf(0.4, 6.5, daya * daya), curve)
	_ucap(p, "tembak", 0.8)


# jenis: "umpan", "terobosan", "lambung", atau "cungkil" (terobosan lambung)
func _umpan(p: Kid, jenis: String, daya: float, bidik: Vector2) -> void:
	if ball_owner != p:
		return
	var aim := bidik.normalized() if bidik.length() > 0.2 else p.face
	var best: Kid
	var nilai := -1e9
	var terobos := jenis in ["terobosan", "cungkil"]
	var lambung := jenis in ["lambung", "cungkil"]
	for q in P:
		if q.t != p.t or q == p:
			continue
		var r := q.p - p.p
		var n := r.normalized().dot(aim) * 20.0 - r.length() * 0.2 - (0.0 if q.i else 5.0)
		if terobos:
			n += r.x * _dir(p.t) * 0.3
		if n > nilai:
			nilai = n
			best = q
	# arah lari yang dituju bola terobosan: gerak teman, condong ke gawang lawan
	var lari := (best.v + Vector2(_dir(p.t) * 4.0, 0.0)).normalized()
	var tiba := 4.0 if terobos else 5.0   # laju bola saat sampai
	var tuju := best.p
	for k in 4:
		var d := bp.distance_to(tuju)
		var awal := sqrt(tiba * tiba + 2.0 * GESEK * d)
		var waktu := clampf(d / 11.0, 0.8, 1.7) if lambung else (awal - tiba) / GESEK
		if terobos:
			tuju = best.p + lari * minf(3.0 + daya * 4.0, 6.5 * waktu)
		else:
			tuju = best.p + best.v * waktu * (0.8 if lambung else 1.0)
		tuju = tuju.clamp(Vector2(-19, -11), Vector2(19, 11))
	best.titik = tuju
	var jarak := bp.distance_to(tuju)
	if lambung:
		var waktu := clampf(jarak / 11.0, 0.8, 1.7)
		_kick(p, tuju - bp, jarak / waktu * (1.02 + jarak * 0.006) * (0.9 + daya * 0.25), G * waktu * 0.52, 0.0, best)
	else:
		var laju := sqrt(tiba * tiba + 2.0 * GESEK * jarak) * (0.97 + daya * 0.15)
		_kick(p, tuju - bp, clampf(laju, 8.0, 21.0), 0.0, 0.0, best)
	_ucap(p, "oper", 0.35)


# bola masih menuju titik temu umpan
func _jemput(p: Kid) -> bool:
	return p == penerima and not ball_owner and bv.dot(p.titik - bp) > 0 and bp.distance_to(p.titik) > 1.2


func _rebut(p: Kid) -> void:
	var o := ball_owner
	if p.cd > 0 or p.stun > 0 or not o or o.t == p.t or bp.distance_to(p.p) > 1.3 or _memegang(o):
		return
	var belakang := o.face.dot((p.p - o.p).normalized()) < -0.3
	var terjangkau := bp.distance_to(p.p) < 0.95 and bp.distance_to(p.p) < bp.distance_to(o.p) + 0.25
	var tabrak := belakang and p.p.distance_to(o.p) < 0.9
	if not terjangkau and not tabrak:
		return
	p.cd = 0.9
	_aksi(p, "tekel", 0.6)
	if not belakang:
		_dorong(o, o.p - p.p, 2.0)
		ball_owner = p
		o.aksi_t = 0.0
		o.stun = 0.5
		o.cd = 0.8
		_ucap(p, "rebut", 0.6)
		_ucap(o, "direbut", 0.5)
	else:
		p.stun = 0.4
		_dorong(p, p.face, 1.8)
		_ucap(o, "lolos", 0.5)


func _sliding(p: Kid) -> void:
	if p.cd > 0 or p.stun > 0:
		return
	p.cd = 1.5
	p.luncur = 0.5
	p.kena = false
	p.v = p.face * 9.5
	_aksi(p, "rebut", 0.6)


func _cek_sliding(p: Kid) -> void:
	if p.kena:
		return
	var o := ball_owner
	if (not o or (o.t != p.t and not _memegang(o))) and by < 0.9 and bp.distance_to(p.p) < 0.95:
		p.kena = true
		ball_owner = null
		penendang = p
		penerima = null
		bv = p.face * 11.0
		vy = 1.2
		if o:
			o.stun = 0.7
			o.cd = 0.9
			_ucap(p, "rebut", 0.6)
		return
	for q in P:
		if q.t != p.t and q.stun <= 0 and q.p.distance_to(p.p) < 0.85:
			p.kena = true
			q.stun = 1.2
			_dorong(q, p.face, 3.0)
			_aksi(q, "jatuh", 1.2)
			q.cd = 1.2
			if q == ball_owner:
				ball_owner = null
				bv = q.v * 0.6
			_ucap(q, "direbut", 0.7)
			return


func _serang() -> bool:
	if ball_owner:
		return ball_owner.t == 0
	return penendang != null and penendang.t == 0


func _tekan(id: String) -> void:
	if not playing or pause > 0 or pad.serang:
		return
	if id == "b":
		var urut := P.filter(func(q): return q.t == 0 and q.i and q != me)
		urut.sort_custom(func(a, b): return a.p.distance_to(bp) < b.p.distance_to(bp))
		if urut:
			me = urut[0]
			kunci_ganti = 1.5


func _lepas(id: String, daya: float, saat_serang: bool, geser := Vector2.ZERO) -> void:
	if not playing or pause > 0 or id == "lari":
		return
	if not saat_serang:
		if id == "a":
			# ketuk: tekel berdiri; geser: sliding
			if geser.length() > 30.0:
				_sliding(me)
			elif me.cd <= 0 and me.stun <= 0:
				_rebut(me)
				if me.cd <= 0:
					me.cd = 0.5
					_aksi(me, "tekel", 0.4)
		return
	# geser tombol Umpan atau Terobos: versi lambung
	if geser.length() > 30.0:
		id = {"b": "d", "c": "e"}.get(id, id)
	# ditekan sebelum bola sampai: dijalankan saat diterima
	antre = [id, daya, 0.9]


func _aksi_serang(p: Kid) -> void:
	var id: String = antre[0]
	var daya: float = antre[1]
	antre.clear()
	if id == "a":
		_tembak(p, daya, pad.joy.y)
	else:
		var jenis: String = {"b": "umpan", "c": "terobosan", "d": "lambung", "e": "cungkil"}[id]
		_umpan(p, jenis, daya, pad.joy)


# dorongan benturan ke badan; arah di lapangan
func _dorong(p: Kid, arah: Vector2, kuat: float) -> void:
	if p.m.pegas:
		var kanan := Vector2(-p.face.y, p.face.x)
		p.m.pegas.dorong(Vector3(-arah.dot(kanan), 0.0, arah.dot(p.face)).normalized() * kuat)


func _memegang(p: Kid) -> bool:
	return p.i == 0 and p.aksi_t > 0 and p.aksi in TANGKAPAN


func _move(p: Kid, v: Vector2, sp: float, lari := false) -> void:
	if lari and p.tenaga > 0.05 and v.length() > 0.5:
		sp *= 1.45
	if ball_owner == p:
		sp *= 0.92
	p.mau = v.limit_length(1.0) * sp


# percepatan, pengereman, belok, stamina, dan tabrakan badan
func _fisika(dt: float) -> void:
	for p in P:
		if p.terbang > 0:
			p.terbang -= dt
			# jangkauan sama seperti biasa, lalu gesekan tanah saat sudah rebah
			p.v = p.v.move_toward(Vector2.ZERO, (9.0 if p.terbang > 0.35 else 22.0) * dt)
		elif p.luncur > 0:
			p.luncur -= dt
			p.v = p.v.move_toward(Vector2.ZERO, 11.0 * dt)
			if p.luncur <= 0:
				p.stun = maxf(p.stun, 0.45)
		else:
			var tuju := Vector2.ZERO if p.stun > 0 else p.mau
			var rem := tuju.length() < p.v.length() or tuju.dot(p.v) < 0
			p.v = p.v.move_toward(tuju, (22.0 if rem else 14.0) * dt)
			var hadap := p.v if p.v.length() > 0.4 else Vector2.ZERO
			# kiper menghadap bola selama tidak sedang berlari jauh
			if p.i == 0 and p != selebran and ball_owner != p and p.v.length() < 4.5 and (bp.x - p.p.x) * _dir(p.t) > 0.5:
				hadap = bp - p.p
			if hadap != Vector2.ZERO and p.stun <= 0:
				p.face = p.face.rotated(clampf(p.face.angle_to(hadap), -11.0 * dt, 11.0 * dt))
		var boros := p.v.length() > 6.0
		p.tenaga = clampf(p.tenaga + dt * (-0.14 if boros else 0.1), 0.0, 1.0)
		p.p = (p.p + p.v * dt).clamp(Vector2(-19.7, -11.7), Vector2(19.7, 11.7))
		p.phase += dt * p.v.length() * 2.2
		p.lari = p.v.length() > 0.45
		if p.tinggi > 0.0 or p.vt > 0.0:
			p.vt -= G * dt
			p.tinggi += p.vt * dt
			if p.tinggi <= 0.0:
				if p.vt < -2.0 and p.m.pegas:
					p.m.pegas.dorong(Vector3(0, p.vt * 0.6, 0))
				p.tinggi = 0.0
				p.vt = 0.0
		p.mau = Vector2.ZERO
	for i in P.size():
		for j in range(i + 1, P.size()):
			var a := P[i]
			var b := P[j]
			var d := b.p - a.p
			var l := d.length()
			if l < 0.8 and l > 0.001:
				var n := d / l
				a.p -= n * (0.8 - l) * 0.5
				b.p += n * (0.8 - l) * 0.5
				var rel := (a.v - b.v).dot(n)
				if rel > 1.5:
					_dorong(a, -n, rel * 0.4)
					_dorong(b, n, rel * 0.4)
				if rel > 0:
					a.v -= n * rel * 0.6
					b.v += n * rel * 0.6


func _bola(dt: float) -> void:
	if ball_owner:
		var o := ball_owner
		if _memegang(o):
			var h: Vector3 = o.m.tangan() - o.g.position + Vector3(o.p.x, o.tinggi, o.p.y)
			var ikut := 1.0 - exp(-30.0 * dt)
			bp = bp.lerp(Vector2(clampf(h.x, -19.9, 19.9), h.z), ikut)
			by = lerpf(by, maxf(h.y, 0.3), ikut)
			vy = 0.0
			spin = 0.0
			bv = o.v
			return
		var jarak := 0.55 + o.v.length() * 0.05 * (1.0 + 0.8 * absf(sin(o.phase)))
		bp = bp.lerp(o.p + o.face * jarak, 1.0 - exp(-16.0 * dt))
		by = move_toward(by, 0.3, 7.0 * dt)
		vy = 0.0
		spin = 0.0
		bv = o.v
		_gulung(dt)
		_cek_gol()
		return
	var langkah := ceili(dt * 120.0)
	var h := dt / langkah
	for k in langkah:
		var f := maxf(0.0, 1.0 - SERET * Vector2(bv.length(), vy).length() * h)
		bv *= f
		vy *= f
		if by > 0.31 or vy > 0.0:
			vy -= G * h
			bv += bv.orthogonal() * spin * h
		else:
			bv = bv.move_toward(Vector2.ZERO, GESEK * h)
		spin *= exp(-1.2 * h)
		bp += bv * h
		by += vy * h
		if by < 0.3:
			by = 0.3
			if vy < -1.5:
				vy = -vy * 0.62
				bv *= 0.86
			else:
				vy = 0.0
		_gawang()
		if gol_tim >= 0:
			_tahan_jaring(h)
		_gulung(h)
		_cek_gol()


func _gulung(h: float) -> void:
	if bv.length() > 0.05:
		bola.rotate(Vector3(bv.y, 0, -bv.x).normalized(), bv.length() * h / 0.3)


func _gawang_3d() -> void:
	var asal: Node = load("res://model/gawang.glb").instantiate()
	var model: MeshInstance3D = asal.find_children("*", "MeshInstance3D", true, false)[0]
	var sh := Shader.new()
	sh.code = JARING_SHADER
	for s in [-1, 1]:
		var mat := ShaderMaterial.new()
		mat.shader = sh
		mat.set_shader_parameter("tex", load("res://model/gawang.jpg"))
		var kosong := Image.create(25, 39, false, Image.FORMAT_RF)
		var tekstur := ImageTexture.create_from_image(kosong)
		mat.set_shader_parameter("lendut", tekstur)
		var lembar := [Lembar.new(25, 13, 6.0, 2.4, false), Lembar.new(13, 13, 1.7, 2.4, true), Lembar.new(13, 13, 1.7, 2.4, true)]
		jaring[s] = {"lembar": lembar, "tekstur": tekstur, "aktif": 0.0}
		var g := MeshInstance3D.new()
		g.mesh = model.mesh
		g.material_override = mat
		g.position = Vector3(s * 20, 0, 0)
		g.rotation.y = 0.0 if s > 0 else PI
		add_child(g)
	asal.free()


func _ayun_jaring(dt: float) -> void:
	for s in jaring:
		var j: Dictionary = jaring[s]
		if j.aktif <= 0.0:
			continue
		j.aktif -= dt
		var data := PackedFloat32Array()
		data.resize(25 * 39)
		for n in 3:
			var l: Lembar = j.lembar[n]
			for k in ceili(dt * 120.0):
				l.langkah(minf(dt / ceili(dt * 120.0), 1.0 / 100.0))
			for k in l.d.size():
				data[(n * 13 + k / l.nx) * 25 + k % l.nx] = l.d[k]
		j.tekstur.update(Image.create_from_data(25, 39, false, Image.FORMAT_RF, data.to_byte_array()))


# bola ditahan jaring seperti pegas: melendut dulu, lalu terlempar pelan dan jatuh
func _tahan_jaring(h: float) -> void:
	var s := 1 if bp.x > 0 else -1
	var pos := Vector3(s * bp.x - 20.0, by, s * bp.y)
	var laju := Vector3(s * bv.x, vy, s * bv.y)
	var j: Dictionary = jaring[s]
	var normal := Vector3(0.816, 0.578, 0.0)
	var dalam := minf((2.4 * pos.x + 1.7 * pos.y - 4.08) / 2.941 + 0.3, 1.3)
	if dalam > 0.0 and absf(pos.z) < 3.0:
		var tepi := maxf(0.0, minf(3.0 - absf(pos.z), 2.4 - pos.y))
		var vn := laju.dot(normal)
		laju -= normal * (200.0 * (1.0 + 2.0 * exp(-tepi / 0.3)) * dalam + 10.0 * maxf(vn, 0.0)) * h
		laju -= (laju - normal * laju.dot(normal)) * minf(1.0, 4.0 * h)
		j.lembar[0].tekan(pos.z + 3.0, pos.y, dalam, vn)
		j.aktif = 3.0
	dalam = minf(absf(pos.z) - 2.7, 1.0)
	if dalam > 0.0 and pos.x > 0.0 and pos.x < 1.7 * (1.0 - pos.y / 2.4) + 0.3:
		var sisi := signf(pos.z)
		var vz := laju.z * sisi
		laju.z -= sisi * (260.0 * dalam + 10.0 * maxf(vz, 0.0)) * h
		j.lembar[1 if sisi < 0 else 2].tekan(pos.x, pos.y, dalam, vz)
		j.aktif = 3.0
	bv = Vector2(s * laju.x, s * laju.z)
	vy = laju.y


# tiang, mistar, jaring, dan tembok
func _gawang() -> void:
	for tiang in [Vector2(-20, -3), Vector2(-20, 3), Vector2(20, -3), Vector2(20, 3)]:
		var d: Vector2 = bp - tiang
		if by < 2.5 and d.length() < 0.42 and bv.dot(d) < 0:
			bv = bv.bounce(d.normalized()) * 0.7
			bp = tiang + d.normalized() * 0.42
	var n := Vector2(bp.x - signf(bp.x) * 20.0, by - 2.4)
	var vv := Vector2(bv.x, vy)
	if absf(bp.y) < 3.0 and n.length() < 0.4 and vv.dot(n) < 0:
		vv = vv.bounce(n.normalized()) * 0.7
		bv.x = vv.x
		vy = vv.y
	if gol_tim >= 0:
		return
	if absf(bp.y) > 11.8:
		bp.y = signf(bp.y) * 11.8
		bv.y *= -0.6
	if absf(bp.x) > 20.0 and not (absf(bp.y) < 3.0 and by < 2.4):
		if penendang and bv.length() > 8.0:
			_ucap(penendang, "meleset", 0.8)
		bp.x = signf(bp.x) * 20.0
		bv.x *= -0.55


func _cek_gol() -> void:
	if gol_tim >= 0 or absf(bp.x) <= 20.3 or absf(bp.y) >= 3.0 or by >= 2.4:
		return
	var t := 0 if bp.x > 0 else 1
	score[t] += 1
	ball_owner = null
	lanjut = 1 - t
	pause = 3.2   # 0,7 dtk lari + selebrasi
	gol_tim = t
	antre.clear()
	_hud("GOOOL!")
	for p in P:
		p.m.diam()
	var pencetak := penendang if penendang and penendang.t == t else _nearest(t)
	selebran = pencetak
	selebrasi = ["siuuu", "lutut", "pesawat"].pick_random()
	arah_lari = Vector2(randf_range(-1.0, 1.0), randf_range(0.3, 1.0)).normalized()
	if selebrasi == "siuuu":   # siuuu boleh lari menjauhi kamera
		arah_lari.y *= [-1.0, 1.0].pick_random()
	putar_pesawat = [-1.0, 1.0].pick_random()
	pencetak.luncur = 0.0
	pencetak.stun = 0.0
	pencetak.terbang = 0.0
	# teriak pas mendarat
	get_tree().create_timer(1.75).timeout.connect(func():
		if pause > 0 and is_instance_valid(pencetak.m):
			_ucap(pencetak, "siuuu" if selebrasi == "siuuu" else "gol", 1.0, true))
	if randf() < 0.5:
		_ucap(fans.pick_random(), "penonton", 1.0, true)
	# balasan lawan menyusul supaya suara tidak bertumpuk
	var lawan := _nearest(1 - t)
	get_tree().create_timer(1.4).timeout.connect(func():
		if is_instance_valid(lawan.m) and randf() < 0.4:
			_ucap(lawan, "kebobolan", 1.0, true))


# kontrol bola lepas: tangkapan kiper, kontrol, sundulan, dan pantulan badan
func _sentuh() -> void:
	# pemain terdekat dapat kesempatan lebih dulu
	var urut: Array[Kid] = P.duplicate()
	urut.sort_custom(func(a, b): return a.p.distance_to(bp) < b.p.distance_to(bp))
	for p in urut:
		var d := p.p.distance_to(bp)
		if p.cd > 0 or p.stun > 0 or p.luncur > 0 or by > 2.3 or d > 1.15:
			continue
		if not p.i:
			var laju := bv.length()
			var tembakan := penendang != null and penendang.t != p.t and laju > 8.0
			var samping := (bp - p.p).dot(Vector2(-p.face.y, p.face.x))
			if p.terbang <= 0:
				_aksi(p, "tangkap" if absf(samping) < 0.45 else ("rendah" if by < 0.5 else "samping") + ("R" if samping > 0 else "L"), 0.7)
			_dorong(p, bv, laju * 0.14)
			p.cd = 0.5
			if laju < 16.0 or randf() < 0.35:
				ball_owner = p
			else:
				var normal := (bp - p.p).normalized() if d > 0.01 else Vector2(_dir(p.t), 0)
				if bv.dot(normal) < 0:
					bv = bv.bounce(normal)
				bv = (bv * 0.45).rotated(randf_range(-0.35, 0.35))
				bv.x = absf(bv.x) * _dir(p.t)
				vy = maxf(absf(vy) * 0.5, 3.0)
			if tembakan:
				_ucap(p, "kiper", 0.9)
			return
		if by < 1.2 and d < 0.8:
			_dorong(p, bv, (bv - p.v).length() * 0.1)
			if (bv - p.v).length() > 15.0 and randf() < 0.45:
				bv = bv.rotated(randf_range(-0.8, 0.8)) * 0.35
				p.cd = 0.3
			else:
				ball_owner = p
				if (bv - p.v).length() > 5.0:
					_aksi(p, "kontrol", 0.35)
			return
		if by >= 1.2 and d < 0.7:
			_dorong(p, bv, 1.2)
			var gx := _dir(p.t) * 20.0
			var arah := Vector2(gx, randf_range(-2.5, 2.5)) - bp if absf(p.p.x - gx) < 9.0 else Vector2(_dir(p.t), randf_range(-0.5, 0.5))
			bv = arah.normalized() * 12.0
			vy = 1.5
			penendang = p
			penerima = null
			p.cd = 0.5
			_aksi(p, "sundul", 0.6)
			return


func _aksi(p: Kid, nama: String, durasi: float) -> void:
	p.aksi = nama
	p.aksi_t = durasi
	p.aksi_d = durasi
	p.baru = true


func _ai(p: Kid, chaser: Kid, dt: float) -> void:
	var d := _dir(p.t)
	var o := ball_owner
	var sp := 5.0 if p.t else 5.2
	if o == p and _memegang(p):
		return
	if o == p:
		var g := Vector2(d * 20, 0)
		if p.i:
			_move(p, (g - p.p).normalized(), sp, p.p.distance_to(g) > 14)
		if p.i and p.p.distance_to(g) < 11 and randf() < dt * 2.5:
			_tembak(p, randf_range(0.3, 0.7), randf_range(-0.9, 0.9))
		elif (not p.i or _tertekan(p)) and randf() < dt * (1.5 if p.i else 2.0):
			var jenis := "lambung" if not p.i and randf() < 0.4 else ("terobosan" if randf() < 0.25 else "umpan")
			_umpan(p, jenis, randf() * 0.4, Vector2(d, randf_range(-0.8, 0.8)))
		return
	var to: Vector2
	var lari := false
	if p.i == 0:
		var gx := -d * 19.2
		to = Vector2(gx, clampf(bp.y * 0.5, -2.2, 2.2))
		if not o and bv.x * d < -6.0 and absf(bp.x - gx) < 16.0:
			to.y = clampf(bp.y + bv.y * (gx - bp.x) / bv.x, -2.9, 2.9)
			lari = true
			# tidak sempat berlari: jatuhkan diri ke arah bola
			var geser := to.y - p.p.y
			if absf((gx - bp.x) / bv.x) < 0.35 and absf(geser) > 0.7 and p.terbang <= 0 and p.cd <= 0:
				var sisa := absf((gx - bp.x) / bv.x)
				var tiba := maxf(0.3, by + vy * sisa - 0.5 * G * sisa * sisa)  # tinggi bola saat sampai
				p.terbang = 0.8
				p.v = Vector2(0, signf(geser) * minf(7.5, absf(geser) * 4.0))
				p.face = Vector2(d, 0)
				var gaya := "rendah" if tiba < 0.6 else ("samping" if absf(geser) < 1.2 else "tepis")
				var puncak := 0.0 if gaya == "rendah" else clampf(tiba - 0.8, 0.1, 0.25 if gaya == "samping" else 0.6)
				p.vt = sqrt(2.0 * G * puncak)
				_aksi(p, gaya + ("R" if p.v.dot(Vector2(-p.face.y, p.face.x)) > 0 else "L"), 0.8)
	elif _jemput(p):
		to = p.titik
		lari = true
	elif p == chaser or p == penerima:
		to = bp + bv * 0.3 if not o else bp
		lari = p.p.distance_to(to) > 3.0
	else:
		var push := d * 5 if o and o.t == p.t else 0
		to = Vector2(clampf(p.home.x + bp.x * 0.7 + push, -17, 17), p.home.y + bp.y * 0.3)
	var v := to - p.p
	if v.length() > 0.25:
		_move(p, v.normalized() * minf(1.0, v.length()), sp if p.i else 6.0, lari)
	if o and o.t != p.t and p == chaser and randf() < dt * (1.6 if p.t == 0 else 1.2):
		_rebut(p)


func _nearest(t: int) -> Kid:
	var best: Kid
	for p in P:
		if p.t == t and p.i and (not best or p.p.distance_to(bp) < best.p.distance_to(bp)):
			best = p
	return best


func _step(dt: float) -> void:
	if lanjut >= 0:
		_kickoff(lanjut)
		return
	time_left -= dt
	if time_left < 20 and not diingatkan and ball_owner:
		diingatkan = true
		_ucap(ball_owner, "waktu", 1.0, true)
	if time_left <= 0:
		playing = false
		title.text = "Selesai! %d - %d" % [score[0], score[1]]
		go.text = "Main lagi"
		menu.show()
		pad.release_all()
		pad.hide()
		return
	kunci_ganti -= dt
	if ball_owner and ball_owner.t == 0:
		me = ball_owner
	elif penerima and penerima.t == 0 and not ball_owner:
		me = penerima
	elif kunci_ganti <= 0:
		var n := _nearest(0)
		if me.p.distance_to(bp) > n.p.distance_to(bp) + 3:
			me = n
	var chasers := [_nearest(0), _nearest(1)]
	# teman kosong minta bola
	if ball_owner and randf() < dt * 0.08:
		var teman := P.filter(func(q): return q.t == ball_owner.t and q.i and q != ball_owner)
		if teman:
			_ucap(teman.pick_random(), "minta")
	var bantu: Kid
	if pad.tahan("c") and not pad.serang and pad.geser("c").y < -30.0:
		for q in P:
			if q.t == 0 and q.i and q != me and (not bantu or q.p.distance_to(bp) < bantu.p.distance_to(bp)):
				bantu = q
	for p in P:
		p.cd -= dt
		p.stun -= dt
		if p == me:
			var arah := pad.joy
			# tombol Tekan, atau menjemput umpan saat joystick diam
			var kejar := (pad.tahan("c") and not pad.serang) or (p == penerima and not ball_owner and arah.length() < 0.2)
			if kejar:
				var ke := p.titik if _jemput(p) else bp + bv * 0.2
				var o := ball_owner
				# geser Tekan ke samping: membayangi tanpa menyerbu
				var bayang := pad.tahan("c") and not pad.serang and absf(pad.geser("c").x) > 30.0
				if o and o.t != p.t and (bayang or o.face.dot((p.p - o.p).normalized()) < -0.3):
					ke = o.p + (Vector2(-_dir(p.t) * 20.0, 0.0) - o.p).normalized() * (1.6 if bayang else 0.9)
				arah = (ke - p.p).limit_length(1.0)
				if pad.tahan("c") and not pad.serang and not bayang:
					_rebut(p)
			_move(p, arah, 5.3, pad.sprint)
		elif p == bantu:
			_move(p, (bp - p.p).normalized(), 5.2, true)
			_rebut(p)
		else:
			_ai(p, chasers[p.t], dt)
	_fisika(dt)
	for p in P:
		if p.tunda > 0:
			p.tunda -= dt
			if p.stun > 0:
				p.tunda = 0.0
			elif p.tunda <= 0 and ball_owner == p:
				_lepaskan(p)
		if p.luncur > 0:
			_cek_sliding(p)
	if not ball_owner and gol_tim < 0:
		_sentuh()
	_bola(dt)
	if not antre.is_empty():
		antre[2] -= dt
		if ball_owner == me and not _memegang(me):
			_aksi_serang(me)
		elif antre[2] <= 0:
			antre.clear()
	if gol_tim < 0:
		_hud()


func _process(delta: float) -> void:
	_ayun_jaring(delta)
	mat_dunia.set_shader_parameter("sorak", 1.0 if pause > 0 and gol_tim >= 0 else 0.0)
	var dt := minf(0.05, delta)
	var sorak := pause > 0 and gol_tim >= 0
	for i in fans.size():   # penonton bersorak: membal di bangku
		var n: Node3D = fans[i].g.get_child(0)
		var naik := absf(sin(Time.get_ticks_msec() * 0.009 + i * 1.7)) * 0.12 if sorak else 0.0
		n.position.y = float(n.get_meta("y")) + naik
	if playing:
		pad.serang = _serang()
		pad.tenaga = me.tenaga
		if pause > 0:
			pause -= dt
			if gol_tim >= 0:
				if selebran:
					if pause > 2.5:   # ancang-ancang lari
						selebran.mau = arah_lari * 4.5
					elif selebrasi == "lutut":   # meluncur ke arah kamera, makin pelan
						selebran.v = arah_lari * 4.5 * clampf((pause - 1.2) / 1.3, 0.0, 1.0)
						selebran.mau = selebran.v
					elif selebrasi == "pesawat":   # lari memutar
						selebran.mau = arah_lari.rotated((2.5 - pause) * 2.6 * putar_pesawat) * 4.0
					else:
						selebran.mau = Vector2.ZERO
				_fisika(dt)
				_bola(dt)
		else:
			_step(dt)
	for p in P:
		p.g.position = Vector3(p.p.x, p.tinggi, p.p.y)
		# badan condong mengikuti percepatan: ke depan saat mulai lari, miring saat belok
		var a := ((p.v - p.vlama) / maxf(dt, 0.001)).limit_length(30.0)
		p.vlama = p.v
		p.halus = p.halus.lerp(a, minf(1.0, dt * 14.0))
		var kanan := Vector2(-p.face.y, p.face.x)
		var tuju := Vector2(p.halus.dot(p.face) * 0.009 + p.v.length() * 0.008, p.halus.dot(kanan) * 0.013)
		if p.terbang > 0 or p.luncur > 0 or p.stun > 0:
			tuju = Vector2.ZERO
		tuju = tuju.clamp(Vector2(-0.18, -0.24), Vector2(0.22, 0.24)) * CONDONG
		p.condong_v += ((tuju - p.condong) * CONDONG_KAKU * CONDONG_KAKU - p.condong_v * 2.0 * CONDONG_REDAM * CONDONG_KAKU) * dt
		p.condong += p.condong_v * dt
		var yaw := atan2(-p.face.y, p.face.x)
		p.g.rotation = Vector3(p.condong.y, yaw, -p.condong.x)
		var putar := angle_difference(p.yaw, yaw) / maxf(dt, 0.001)
		p.yaw = yaw
		var lama := p.putar
		p.putar = lerpf(p.putar, putar, minf(1.0, dt * 14.0))
		if p.m.pegas:
			var titik := Vector3(p.p.x, 0.8, p.p.y)
			var tepi := titik.lerp(Vector3(cam.position.x, 0.8, p.p.y), 0.12)  # sedikit di luar layar masih dihitung
			p.m.pegas.jauh = not (cam.is_position_in_frustum(titik) or cam.is_position_in_frustum(tepi))
			p.m.pegas.belok = p.putar
			p.m.pegas.laju = p.v.length()
			p.m.pegas.percepatan = Vector3(-p.halus.dot(kanan), 0.0, p.halus.dot(p.face))
			p.m.pegas.putar = clampf((p.putar - lama) / maxf(dt, 0.001), -60.0, 60.0)
		p.aksi_t -= dt
		var aksi := ""
		if pause > 0 and p.t == gol_tim:
			aksi = "gol"
			if p == selebran:
				aksi = "lari" if pause > 2.5 else selebrasi
				# membelakangi kamera dulu, supaya habis putar 180 menghadap kamera
				if selebrasi == "siuuu" and pause <= 2.5:
					p.face = p.face.rotated(clampf(p.face.angle_to(Vector2(0, -1)), -12.0 * dt, 12.0 * dt))
		elif p.aksi_t > 0:
			aksi = p.aksi
		elif p.stun > 0 and playing:
			aksi = "pusing"
		if aksi == "":
			var laju := p.v.length()
			# ambang berbeda saat naik dan turun supaya tidak bolak-balik
			var batas_jalan := 3.3 if p.m.kini == "jalan" else 2.8
			var batas_sprint := 6.0 if p.m.kini == "sprint" else 6.5
			aksi = "idle" if not p.lari or (p.m.kini == "idle" and laju < 0.8) else ("jalan" if laju < batas_jalan else ("sprint" if laju > batas_sprint else "lari"))
		var cepat := 1.0
		var jejak := 0.0
		var mundur := false
		if p.i == 0 and aksi in ["idle", "jalan", "lari", "sprint"] and p.lari:
			var maju := p.v.dot(p.face)
			if absf(p.v.dot(kanan)) > absf(maju):
				# geser menyamping: kaki digerakkan prosedural (fisika.gd)
				aksi = "idle"
				jejak = -p.v.dot(kanan)
			else:
				mundur = maju < -0.3
		# langkah diselaraskan dengan kecepatan agar kaki tidak meluncur
		var acuan: float = {"jalan": 1.9, "lari": 4.3, "sprint": 6.25, "pesawat": 4.3}.get(aksi, 0.0)
		if acuan > 0.0:
			cepat = clampf(p.v.length() / acuan, 0.6, 1.4) * (-1.0 if mundur else 1.0)
		p.m.main(aksi, cepat, p.baru and aksi == p.aksi)
		if p.m.pegas:
			p.m.pegas.jejak = jejak
			var waspada := p.i == 0 and playing and ball_owner != p and aksi in ["idle", "jalan"] and p.p.distance_to(bp) < 14.0
			p.m.pegas.siaga = 1.0 if waspada else 0.0
		p.baru = false
		p.m.lelah = 1.0 - p.tenaga
		p.m.kalah = pause > 0 and gol_tim >= 0 and p.t != gol_tim
		p.lari = false
		p.m.lihat = Vector3(bp.x, by, bp.y)
	bola.position = Vector3(bp.x, by, bp.y)
	preload("res://fisika.gd").bola_dunia = bola.global_position
	ring.position = Vector3(me.p.x, 0.08, me.p.y)
	# zoom ke pencetak gol selama selebrasi, lalu kembali halus
	var rayakan := pause > 0 and gol_tim >= 0 and is_instance_valid(selebran)
	if rayakan:
		var titik := Vector3(selebran.p.x, selebran.tinggi * 0.5, selebran.p.y)
		fokus = titik if zoom <= 0.0 else fokus.lerp(titik, 1.0 - exp(-10.0 * delta))
	if rayakan and zoom <= 0.0:
		diam = cam.position
	zoom = move_toward(zoom, 1.0 if rayakan else 0.0, delta * 1.8)
	var z := smoothstep(0.0, 1.0, zoom)
	var pos := Vector3(bp.x * 0.85, 6.4, 12.5 + bp.y * 0.6)
	var arah := Vector3(bp.x * 0.85, 1.0, bp.y * 0.6 - 3.5)
	# kamera diam di tempat: cuma menoleh ke pencetak gol lalu memperbesar (fov)
	cam.position = diam if rayakan else pos.lerp(diam, z)
	var sasaran := fokus + Vector3(0, 0.9, 0)
	cam.look_at(arah.lerp(sasaran, z))
	# tinggi pandangan sekitar 3,6 m di jarak pencetak gol
	var dekat := rad_to_deg(2.0 * atan(1.8 / maxf(cam.position.distance_to(sasaran), 2.0)))
	cam.fov = lerpf(42.0, minf(dekat, 42.0), z)
