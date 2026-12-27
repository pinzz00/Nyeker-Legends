extends Node3D
# Model anak ber-tulang + animasi prosedural. Model menghadap +Z, diputar ke +X.

const MODEL := preload("res://model/karakter_pemain_anak_1.glb")
const MODEL_KIPER := preload("res://model/karakter_kiper_anak_1.glb")
const MODEL_RINGAN := preload("res://model/penonton.glb")
const WAJAH_TEX := preload("res://model/wajah.png")
const SHADER := """
shader_type spatial;
uniform sampler2D tex : source_color, filter_linear_mipmap;
uniform sampler2D muka_tex : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec3 baju : source_color;
uniform bool detail = true;
uniform bool kiper = false;
uniform float iris = 0.0172;
void fragment() {
	vec3 c = texture(tex, UV).rgb;
	vec3 muka = texture(muka_tex, (UV2 - vec2(-0.128, 0.986)) / vec2(0.256, -0.256)).rgb;
	float kasar = 0.85;
	vec3 kilau = vec3(0.0);
	if (detail && UV2.x > 3.5) {
		// bola mata: UV = posisi di bola, ikut berputar saat melirik
		float d = length(UV);
		float a = atan(UV.y, UV.x);
		c = vec3(0.76, 0.72, 0.68) * (1.0 - 0.45 * smoothstep(0.017, 0.031, d));
		float serat = 0.8 + 0.2 * sin(a * 31.0 + 2.0 * sin(a * 9.0));
		vec3 ir = mix(vec3(0.16, 0.065, 0.02), vec3(0.05, 0.018, 0.006), smoothstep(0.55, 0.85, d / iris)) * serat;
		ir = mix(ir, vec3(0.012, 0.005, 0.003), smoothstep(0.86, 0.96, d / iris));
		ir = mix(vec3(0.003), ir, smoothstep(0.45, 0.54, d / iris));
		c = mix(ir, c, smoothstep(iris - 0.0006, iris + 0.0006, d));
		kasar = 0.1;
		kilau = vec3(0.85) * (1.0 - smoothstep(0.0026, 0.0034, length(UV - vec2(-0.0062, 0.0062))));
	} else if (detail && UV2.x > 1.5) {
		// gigi, lidah, rongga, bulu mata: warna vertex, alpha = kekasaran
		c = COLOR.rgb;
		kasar = COLOR.a;
	} else {
		if (detail) c = mix(c, muka, COLOR.a);
		if (UV2.y > 0.36 && UV2.y < 0.73 && c.r > c.g * 2.6) c = baju * min(c.r / 0.65, 1.2);
	}
	if (kiper && UV2.y > 0.5) c = baju * clamp(dot(texture(tex, UV).rgb, vec3(0.333)) / 0.65, 0.5, 1.1);
	ALBEDO = c;
	ROUGHNESS = kasar;
	EMISSION = kilau;
}
"""
static var shader: Shader
static var bahan := {}
const Pegas := preload("res://fisika.gd")
const LANGKAH := ["jalan", "lari", "sprint"]
const ULANG := ["idle", "lari", "pusing", "gol", "jalan", "sprint"]

var ap: AnimationPlayer
var sk: Skeleton3D
var kini := ""
var mi: MeshInstance3D
var mat: ShaderMaterial
var kalah := false
var muka := {"senang": 0.0, "sedih": 0.0, "marah": 0.0, "teriak": 0.0, "kaget": 0.0, "rapat": 0.0}
var lid := 0.0
var t_kedip := randf() * 4.0
var t := randf() * 9.0
# gaya tiap anak beda, reaksinya tidak serempak
var gaya := randf_range(0.8, 1.15)
var jeda := randf_range(0.0, 0.18)
var eks := "idle"
var eks_baru := "idle"
var tunggu := 0.0
var umur := 9.0
var lihat := Vector3.ZERO
var lirik := Vector2.ZERO
var toleh: Toleh
var pegas: Pegas
var balon: Label3D
var bicara := 0.0
var _tw: Tween
var mulut: AudioStreamPlayer


# menoleh ditambahkan setelah animasi
class Toleh extends SkeletonModifier3D:
	var yaw := 0.0
	var pitch := 0.0

	func _process_modification_with_delta(_delta: float) -> void:
		var s := get_skeleton()
		var b := s.find_bone("head")
		s.set_bone_pose_rotation(b, Quaternion(Vector3.UP, yaw) * Quaternion(Vector3.RIGHT, -pitch) * s.get_bone_pose_rotation(b))

# ekspresi per animasi
const WAJAH := {
	"idle": {},
	"lari": {"marah": 0.25, "teriak": 0.12},
	"jalan": {},
	"sprint": {"marah": 0.45, "teriak": 0.2},
	"kontrol": {"rapat": 0.4},
	"sundul": {"marah": 0.8, "rapat": 0.5},
	"tekel": {"marah": 0.9},
	"tangkap": {"rapat": 0.6, "marah": 0.4},
	"tepisL": {"teriak": 0.6, "kaget": 0.4},
	"tepisR": {"teriak": 0.6, "kaget": 0.4},
	"rendahL": {"teriak": 0.5, "marah": 0.4},
	"rendahR": {"teriak": 0.5, "marah": 0.4},
	"sampingL": {"rapat": 0.5},
	"sampingR": {"rapat": 0.5},
	"jatuh": {"sedih": 0.7, "teriak": 0.5},
	"oper": {"rapat": 0.6, "marah": 0.2},
	"tembak": {"marah": 0.8, "teriak": 0.35},
	"rebut": {"marah": 0.9},
	"pusing": {"sedih": 0.6, "kaget": 0.35},
	"gol": {"senang": 1.0, "teriak": 0.7},
	"kalah": {"sedih": 1.0},
}


func setup(warna: String, ringan := false, kiper := false) -> void:
	var m: Node3D = (MODEL_RINGAN if ringan else MODEL_KIPER if kiper else MODEL).instantiate()
	m.rotation.y = PI / 2
	m.scale = Vector3.ONE * 1.75
	add_child(m)
	sk = m.find_children("*", "Skeleton3D", true, false)[0]
	ap = m.find_children("*", "AnimationPlayer", true, false)[0]
	for n in ULANG.filter(ap.has_animation):
		ap.get_animation(n).loop_mode = Animation.LOOP_LINEAR
	main("idle")
	ap.seek(randf() * 3.0, true)
	if ringan:
		ap.pause()
	mi = m.find_children("*", "MeshInstance3D", true, false)[0]
	var key := warna + str(ringan) + str(kiper)
	if not bahan.has(key):
		if not shader:
			shader = Shader.new()
			shader.code = SHADER
		mat = ShaderMaterial.new()
		mat.shader = shader
		mat.set_shader_parameter("tex", mi.mesh.surface_get_material(0).albedo_texture)
		mat.set_shader_parameter("muka_tex", WAJAH_TEX)
		mat.set_shader_parameter("detail", not ringan)
		mat.set_shader_parameter("baju", Color(warna))
		mat.set_shader_parameter("kiper", kiper)
		bahan[key] = mat
	mat = bahan[key] if ringan else bahan[key].duplicate()
	mi.material_override = mat
	set_process(not ringan)
	if not ringan:
		pegas = Pegas.new()
		sk.add_child(pegas)
		toleh = Toleh.new()
		sk.add_child(toleh)
	if ringan:
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func nama(teks: String, nomor: int) -> void:
	var at := BoneAttachment3D.new()
	sk.add_child(at)
	at.bone_name = "chest"
	for d in [[teks, 30, 0.055], [str(nomor), 90, -0.04]]:
		var l := Label3D.new()
		l.text = d[0]
		l.font_size = d[1]
		l.outline_size = 10
		l.pixel_size = 0.0012
		l.double_sided = false
		# punggung ada di -Z; 0.54 = tinggi tulang chest
		l.position = Vector3(0, d[2], -0.094)
		l.rotation.y = PI
		at.add_child(l)


# tengah kedua telapak tangan, posisi dunia
func tangan() -> Vector3:
	var a := sk.get_bone_global_pose(sk.find_bone("handL")).origin
	var b := sk.get_bone_global_pose(sk.find_bone("handR")).origin
	return sk.global_transform * ((a + b) * 0.5)


# celetukan di atas kepala, mulut ikut bergerak
func ucap(teks: String, suara: AudioStream, db := 0.0) -> void:
	if not mulut:
		mulut = AudioStreamPlayer.new()
		add_child(mulut)
	mulut.stream = suara
	mulut.volume_db = db
	mulut.play()
	var lama := maxf(1.2, suara.get_length() + 0.3)
	if not balon:
		balon = Label3D.new()
		balon.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		balon.no_depth_test = true
		balon.render_priority = 2
		balon.outline_render_priority = 1
		balon.pixel_size = 0.008
		balon.font_size = 48
		balon.outline_size = 22
		balon.modulate = Color("17261b")
		balon.outline_modulate = Color("fffdf2")
		balon.position.y = 2.3
		add_child(balon)
	balon.text = teks
	balon.show()
	bicara = suara.get_length()
	if _tw:
		_tw.kill()
	_tw = create_tween()
	_tw.tween_interval(lama)
	_tw.tween_callback(balon.hide)


func diam() -> void:
	if balon:
		balon.hide()
	if mulut:
		mulut.stop()
	bicara = 0.0


# pindah animasi dengan blend halus; aksi sekali jalan diulang dari awal bila ulang = true
func main(nama_anim: String, cepat := 1.0, ulang := false) -> void:
	ap.speed_scale = cepat
	if nama_anim == kini and not ulang:
		return
	if ulang and nama_anim == kini:
		ap.stop(true)
	# jalan/lari/sprint pindah di fase langkah yang sama
	var fase := -1.0
	if nama_anim != kini and nama_anim in LANGKAH and kini in LANGKAH:
		fase = ap.current_animation_position / ap.current_animation_length
	kini = nama_anim
	if pegas:
		pegas.ganti()
		var menukik := nama_anim.begins_with("tepis") or nama_anim.begins_with("rendah") or nama_anim.begins_with("samping")
		pegas.kaki = not (menukik or nama_anim in ["jatuh", "rebut"])
		pegas.kaku = menukik or nama_anim == "tangkap"
	ap.play(nama_anim, 0.0 if pegas else 0.16)
	if fase >= 0.0:
		ap.seek(fase * ap.current_animation_length)


func _process(dt: float) -> void:
	if toleh == null:
		set_process(false)
		return
	t += dt
	t_kedip -= dt
	if t_kedip < -0.16:
		t_kedip = randf_range(1.8, 4.5)
	var ekspresi := "kalah" if kalah and kini == "idle" else kini
	if ekspresi != eks_baru:
		eks_baru = ekspresi
		tunggu = jeda
	tunggu -= dt
	if eks != eks_baru and tunggu <= 0.0:
		eks = eks_baru
		umur = 0.0
	umur += dt
	var target: Dictionary = WAJAH.get(eks, {})
	# gol: kaget sebentar dulu, baru teriak senang
	if eks == "gol" and umur < 0.35:
		target = {"kaget": 0.9}
	elif eks == "idle" and fmod(t, 11.0) > 9.0:
		target = {"senang": 0.45}

	# mata bergerak dulu, lalu kepala, alis, mulut
	var l := to_local(lihat)
	var yaw := atan2(-l.z, l.x)
	var pitch := atan2(l.y - 1.45, Vector2(l.x, l.z).length())
	if eks == "gol" or eks == "kalah" or eks == "pusing" or absf(yaw) > 2.2:
		yaw = 0.0
		pitch = -0.35 if eks == "kalah" else 0.0
	var mata := Vector2(clampf((yaw - toleh.yaw) * 0.02, -0.008, 0.008), clampf((pitch - toleh.pitch) * 0.02, -0.006, 0.006))
	if eks == "pusing":
		mata = Vector2(cos(t * 7.0), sin(t * 7.0)) * 0.005
	lirik = lirik.lerp(mata, minf(1.0, dt * 20.0))
	toleh.yaw = lerpf(toleh.yaw, clampf(yaw, -0.6, 0.6), minf(1.0, dt * 6.0))
	toleh.pitch = lerpf(toleh.pitch, clampf(pitch, -0.35, 0.25), minf(1.0, dt * 6.0))

	for n in muka:
		muka[n] = lerpf(muka[n], target.get(n, 0.0) * gaya, minf(1.0, dt * 12.0))
	var napas := 0.08 * maxf(0.0, sin(t * 7.0)) if eks == "lari" else 0.0
	var dasar := 0.0
	if eks == "pusing" or eks == "kalah":
		dasar = 0.4
	elif eks == "gol" and umur > 0.35:
		dasar = 0.0
	else:
		dasar = 0.18 * muka.marah
	lid = lerpf(lid, dasar, minf(1.0, dt * 14.0))
	var k := 1.0 - absf(t_kedip + 0.08) / 0.08 if t_kedip < 0.0 else 0.0
	bicara -= dt
	var cuap := 0.4 * absf(sin(t * 11.0)) if bicara > 0.0 else 0.0
	for n in muka:
		_morph(n, minf(1.0, muka[n] + (napas + cuap if n == "teriak" else 0.0)))
	_morph("kedip", clampf(maxf(lid, k), 0.0, 1.0))
	_morph("sipit", clampf(0.45 * muka.senang + 0.25 * muka.marah, 0.0, 0.7) * (1.0 - clampf(maxf(lid, k), 0.0, 1.0)))
	_morph("lirik_x", lirik.x / 0.008)
	_morph("lirik_y", lirik.y / 0.008)
	mat.set_shader_parameter("iris", 0.0172 - 0.0028 * clampf(muka.kaget, 0.0, 1.0))


func _morph(n: String, v: float) -> void:
	var i := mi.find_blend_shape_by_name(n)
	if i >= 0:
		mi.set_blend_shape_value(i, v)
