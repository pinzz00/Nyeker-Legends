extends SkeletonModifier3D
# Fisika gerak prosedural untuk semua animasi: transisi inersia, pegas badan/lengan,
# pinggul membal, kaki IK menapak, dan dorongan benturan. Diisi dari main.gd dan pemain.gd.

const KUAT := 0.7        # pegas badan: 0 = mati
const INERSIA := 1.4     # seberapa keras percepatan mendorong badan dan lengan
const PUTAR := 0.6       # puntiran badan atas saat berbalik arah
const TRANSISI := 24.0   # makin besar makin cepat ganti gerak
const MEMBAL := 1.0      # pinggul/lutut: 0 = mati
const BENTUR := 2.2      # reaksi tabrakan, tendangan, dan bola
const KAKI := true       # IK kaki
const TAPAK := 0.056     # tinggi mata kaki menapak (ruang tulang)
const MENAPAK := 0.08    # di bawah ini kaki dianggap menapak
const LEPAS := 0.07      # geser maksimum sebelum tapak diseret
const KUNCI_MAKS := 2.5   # m/s; di atas ini tapak tidak dikunci (langkah klip tak sepanjang lajunya)
# tulang: [anak (arah tulang), kekakuan rad/s, redaman 0..1, bobot inersia, batas simpang rad]
const TULANG := [
	["spine", "chest", 20.0, 0.5, 1.2, 0.2],
	["chest", "head", 18.0, 0.45, 1.5, 0.2],
	["head", "", 16.0, 0.4, 1.8, 0.28],
	["armL", "foreL", 22.0, 0.45, 3.0, 0.55],
	["armR", "foreR", 22.0, 0.45, 3.0, 0.55],
	["foreL", "handL", 20.0, 0.4, 3.5, 0.65],
	["foreR", "handR", 20.0, 0.4, 3.5, 0.65],
	["handL", "fingAL", 24.0, 0.38, 2.5, 0.45],
	["handR", "fingAR", 24.0, 0.38, 2.5, 0.45],
]
# kuda-kuda kiper (putaran di ruang tulang): condong, lengan ke depan dan terbuka
const KUDA := [["spine", Vector3(0.18, 0, 0)], ["head", Vector3(-0.14, 0, 0)],
	["armL", Vector3(-0.45, 0, 0.35)], ["armR", Vector3(-0.45, 0, -0.35)],
	["foreL", Vector3(-0.7, 0, 0)], ["foreR", Vector3(-0.7, 0, 0)]]
# jari-jari bagian badan, untuk menahan tubuh di atas tanah saat menukik atau jatuh
const TEBAL := [["footL", 0.045], ["footR", 0.045], ["handL", 0.03], ["handR", 0.03], ["hips", 0.08],
	["toeL", 0.035], ["toeR", 0.035], ["head", 0.172, Vector3(-0.005, 0.171, 0.048)], ["chest", 0.07, Vector3(-0.001, 0.099, 0.046)]]
const TUNGKAI := [["thighL", "shinL", "footL"], ["thighR", "shinR", "footR"]]

var transisi := TRANSISI
var percepatan := Vector3.ZERO  # m/s2, ruang model (+Z depan)
var putar := 0.0                # percepatan sudut badan, rad/s2
var jauh := false               # di luar layar: cukup transisi
var kaki := true                # false saat menjatuhkan diri atau meluncur
var laju := 0.0                 # m/s
var belok := 0.0                # laju putar badan, rad/s
var siaga := 0.0                # 1 = kuda-kuda kiper
var jejak := 0.0                # m/s, geser menyamping (kiri positif)
var kaku := false               # tangkapan/tepisan: lengan harus tepat ke bola

# kontak bola: anggota badan mengejar bola saat aksi
const KAKI_AKSI := ["tembak", "oper", "kontrol", "tekel"]
const JANGKAU := 0.45    # bola sedekat ini mulai dikejar (ruang tulang)
const GESER_MAKS := 0.22 # koreksi kaki maksimum
static var bola_dunia := Vector3.ZERO
var aksi := "":
	set(v):
		aksi = v
		_ta = 0.0
var _ta := 0.0
var _wk := 0.0
var jari := 0.0          # tekukan jari kaki kanan, dipakai Toleh di pemain.gd

var _d := []
var _tungkai := []
var _hips := -1
var _ganti := false
var _segar := true
var _dorong := Vector3.ZERO
var _out: Array[Quaternion] = []
var _lalu: Array[Quaternion] = []
var _off := PackedVector3Array()
var _offv := PackedVector3Array()
var _p := Vector3.ZERO
var _plalu := Vector3.ZERO
var _poff := Vector3.ZERO
var _poffv := Vector3.ZERO
var _dtlalu := 0.016
var _y := 0.0
var _vy := 0.0
var _jatuh := 0.0
var _rendah := 0.0
var _hy := 0.0
var _hvy := 0.0
var _bobot := 1.0
var _siaga := 0.0
var _jejak := 0.0
var _sisi := 1.0
var _fase := 0.0
var _akhir: Array[Quaternion] = []
var _akhir_p := Vector3.ZERO


func ganti() -> void:
	_ganti = true


func segarkan() -> void:
	_segar = true


# arah dan kuat dorongan, ruang model
func dorong(v: Vector3) -> void:
	v = v.limit_length(4.0)
	_dorong += v
	_vy -= v.length() * 0.07 * MEMBAL


func _vektor(q: Quaternion) -> Vector3:
	if q.w < 0.0:
		q = -q
	var v := Vector3(q.x, q.y, q.z)
	var n := v.length()
	return v * (2.0 * atan2(n, q.w) / n) if n > 0.00001 else Vector3.ZERO


func _quat(v: Vector3) -> Quaternion:
	var n := v.length()
	return Quaternion(v / n, n) if n > 0.00001 else Quaternion.IDENTITY


func _putaran(s: Skeleton3D, b: int) -> Quaternion:
	return s.get_bone_global_pose(b).basis.get_rotation_quaternion()


func _siapkan(s: Skeleton3D) -> void:
	_hips = s.find_bone("hips")
	for c in TULANG:
		_d.append({"b": s.find_bone(c[0]), "anak": s.find_bone(c[1]) if c[1] else -1,
			"q": Quaternion.IDENTITY, "w": Vector3.ZERO})
	for c in TUNGKAI:
		_tungkai.append({"paha": s.find_bone(c[0]), "betis": s.find_bone(c[1]), "tapak": s.find_bone(c[2]),
			"kunci": false, "langkah": 0.0, "titik": Vector3.ZERO, "geser": Vector3.ZERO})
	var n := s.get_bone_count()
	_out.resize(n)
	_lalu.resize(n)
	_off.resize(n)
	_offv.resize(n)


func _process_modification_with_delta(delta: float) -> void:
	var s := get_skeleton()
	if _d.is_empty():
		_siapkan(s)
	var dt := minf(delta, 0.05)
	if dt <= 0.0:
		# skeleton diperbarui ulang di frame yang sama: pakai hasil terakhir agar tidak berkedip
		if not _akhir.is_empty():
			for b in _akhir.size():
				s.set_bone_pose_rotation(b, _akhir[b])
			s.set_bone_pose_position(_hips, _akhir_p)
		return
	_transisi(s, dt)
	if _segar or jauh:
		for d in _d:
			d.q = s.get_bone_pose_rotation(d.b)
			d.w = Vector3.ZERO
		for t in _tungkai:
			t.kunci = false
			t.geser = Vector3.ZERO
		_y = 0.0
		_vy = 0.0
		_jatuh = 0.0
		_hy = _p.y
		_hvy = 0.0
		_dorong = Vector3.ZERO
		_segar = false
		_simpan(s)
		return
	# mendarat setelah melompat atau jatuh: badan atas ikut terhentak
	var hvy := (_p.y - _hy) / dt
	if _hvy < -0.8 and hvy > -0.2:
		_dorong.y += maxf(_hvy, -2.0) * 0.8
	_hy = _p.y
	_hvy = hvy
	_kuda(s, dt)
	_pegas(s, dt)
	if KAKI:
		_kaki(s, dt)
		if _bobot < 1.0:
			_jaga_tanah(s)
	_kontak(s, dt)
	_simpan(s)


func _jaga_tanah(s: Skeleton3D) -> void:
	var g := s.global_transform
	var dasar := g.origin.y / g.basis.get_scale().x
	var angkat := 0.0
	for c in TEBAL:
		var tebal: float = c[1]
		var titik: Vector3 = s.get_bone_global_pose(s.find_bone(c[0])) * (c[2] if c.size() > 2 else Vector3.ZERO)
		angkat = maxf(angkat, tebal - titik.y - dasar)
	if angkat > 0.0:
		s.set_bone_pose_position(_hips, s.get_bone_pose_position(_hips) + Vector3(0, angkat * (1.0 - _bobot), 0))


func _simpan(s: Skeleton3D) -> void:
	_akhir.resize(s.get_bone_count())
	for b in _akhir.size():
		_akhir[b] = s.get_bone_pose_rotation(b)
	_akhir_p = s.get_bone_pose_position(_hips)


func _kuda(s: Skeleton3D, dt: float) -> void:
	_siaga = move_toward(_siaga, siaga, dt * 4.0)
	if _siaga <= 0.0:
		return
	for c in KUDA:
		var b := s.find_bone(c[0])
		var v: Vector3 = c[1]
		var induk := _putaran(s, s.get_bone_parent(b))
		s.set_bone_pose_rotation(b, induk.inverse() * _quat(v * _siaga) * induk * s.get_bone_pose_rotation(b))


# inertialization: selisih pose saat ganti gerak diredam habis, tanpa cross-fade
func _transisi(s: Skeleton3D, dt: float) -> void:
	var hp := s.get_bone_pose_position(_hips)
	if _segar:
		for b in _out.size():
			_out[b] = s.get_bone_pose_rotation(b)
			_lalu[b] = _out[b]
			_off[b] = Vector3.ZERO
			_offv[b] = Vector3.ZERO
		_p = hp
		_plalu = hp
		_poff = Vector3.ZERO
		_poffv = Vector3.ZERO
		_ganti = false
	var e := exp(-transisi * dt)
	for b in _out.size():
		var anim := s.get_bone_pose_rotation(b)
		var x := _off[b]
		var v := _offv[b]
		if _ganti:
			x = _vektor(_out[b] * anim.inverse())
			v = (_vektor(_out[b] * _lalu[b].inverse()) / _dtlalu).limit_length(6.0)
			if v.dot(x) > 0.0:
				v = Vector3.ZERO
		var j := v + x * transisi
		_off[b] = (x + j * dt) * e
		_offv[b] = (v - j * transisi * dt) * e
		var q := (_quat(_off[b]) * anim).normalized()
		_lalu[b] = _out[b]
		_out[b] = q
		s.set_bone_pose_rotation(b, q)
	if _ganti:
		_poff = _p - hp
		_poffv = ((_p - _plalu) / _dtlalu).limit_length(1.0)
		_ganti = false
	var pj := _poffv + _poff * transisi
	_poff = (_poff + pj * dt) * e
	_poffv = (_poffv - pj * transisi * dt) * e
	_plalu = _p
	_p = hp + _poff
	_dtlalu = dt
	s.set_bone_pose_position(_hips, _p)


func _pegas(s: Skeleton3D, dt: float) -> void:
	var n := ceili(dt * 90.0)
	var h := dt / n
	for i in TULANG.size():
		var c: Array = TULANG[i]
		var d: Dictionary = _d[i]
		var b: int = d.b
		var anim := s.get_bone_pose_rotation(b)
		var pose := s.get_bone_global_pose(b)
		var arah := pose.basis.y
		if d.anak >= 0:
			arah = s.get_bone_global_pose(d.anak).origin - pose.origin
		arah = arah.normalized()
		var bobot: float = c[4]
		var gaya := arah.cross(-percepatan) * bobot * INERSIA * 0.6
		if i < 3:
			gaya.y -= putar * PUTAR
		var induk := _putaran(s, s.get_bone_parent(b)).inverse()
		gaya = induk * gaya
		var q: Quaternion = d.q
		var w: Vector3 = d.w
		w = (w + induk * (arah.cross(_dorong) * bobot * BENTUR)).limit_length(10.0)
		var k: float = c[2]
		var redam: float = c[3]
		for j in n:
			w += (_vektor(anim * q.inverse()) * k * k - w * 2.0 * redam * k + gaya) * h
			q = (_quat(w * h) * q).normalized()
		var simpang := _vektor(q * anim.inverse())
		var batas: float = c[5]
		if simpang.length() > batas:
			q = (_quat(simpang.limit_length(batas)) * anim).normalized()
			w *= 0.5
		d.q = q
		d.w = w
		s.set_bone_pose_rotation(b, anim.slerp(q, KUAT * (0.25 if kaku and i >= 3 else 1.0)))
	_dorong = Vector3.ZERO


func _kaki(s: Skeleton3D, dt: float) -> void:
	var asal: Array[Vector3] = []
	for t in _tungkai:
		asal.append(s.get_bone_global_pose(t.tapak).origin)
	# pinggul membal: mendarat setelah melayang, dan menahan saat ngerem
	var low := minf(asal[0].y, asal[1].y)
	if low > 0.095:
		_jatuh = maxf(_jatuh, maxf((_rendah - low) / dt, 0.01))
	elif _jatuh > 0.0 and low < MENAPAK + 0.005:
		_vy -= minf(_jatuh * 0.6, 0.8) * MEMBAL
		_jatuh = 0.0
	_rendah = low
	var jongkok := -minf(percepatan.length() * 0.0007, 0.02) * MEMBAL
	var n := ceili(dt * 90.0)
	var h := dt / n
	for j in n:
		_vy += ((jongkok - _y) * 324.0 - _vy * 18.0) * h
		_y = clampf(_y + _vy * h, -0.06, 0.02)
	_bobot = move_toward(_bobot, 1.0 if kaki else 0.0, dt * 8.0)
	if _bobot <= 0.0:
		for t in _tungkai:
			t.kunci = false
			t.geser = Vector3.ZERO
		return
	_jejak = move_toward(_jejak, clampf(absf(jejak) / 1.5, 0.0, 1.0), dt * 6.0)
	if absf(jejak) > 0.1:
		_sisi = signf(jejak)
	_fase = fmod(_fase + dt * minf(absf(jejak) / 0.49, 5.0), 1.0)
	s.set_bone_pose_position(_hips, _p + Vector3(0, (_y - 0.03 * _siaga - 0.012 * _jejak) * _bobot, 0))
	var g := s.global_transform
	var balik := g.affine_inverse()
	var skala := g.basis.get_scale().x
	var lantai := g.origin.y
	for i in 2:
		var t: Dictionary = _tungkai[i]
		# geser menyamping: separuh siklus menapak, separuh lagi melayang balik
		var u := fmod(_fase + i * 0.5, 1.0)
		var ayun := 1.0 - 4.0 * u if u < 0.5 else 4.0 * u - 3.0
		var tambah := Vector3((0.02 if i == 0 else -0.02) * _siaga + _sisi * 0.07 * ayun * _jejak, 0, 0)
		tambah.y = (sin((u - 0.5) * TAU) * 0.04 * _jejak) if u >= 0.5 else 0.0
		var anim := g * (asal[i] + tambah)
		var tapak := asal[i].y < MENAPAK
		var boleh := tapak and _bobot > 0.9 and laju < KUNCI_MAKS and absf(belok) < 2.5 and _jejak < 0.05 and lantai < 0.02
		var geser: Vector3 = t.geser
		if boleh:
			if not t.kunci:
				t.kunci = true
				t.titik = anim + geser
			geser = t.titik - anim
			geser.y = 0.0
			if geser.length() > 0.5:
				# dipindah mendadak (kickoff): tapak ulang
				geser = Vector3.ZERO
				t.titik = anim
			elif geser.length() > LEPAS * skala:
				geser = geser.limit_length(LEPAS * skala)
				t.titik = anim + geser
		else:
			t.kunci = false
			geser *= exp(-18.0 * dt)
		# badan sudah diam tapi kaki tertinggal: angkat dan langkahkan balik, satu-satu
		var langkah: float = t.langkah
		if langkah <= 0.0 and boleh and laju < 0.2 and geser.length() > 0.05 and _tungkai[1 - i].langkah <= 0.0:
			langkah = 1.0
		var angkat := 0.0
		if langkah > 0.0:
			langkah = maxf(0.0, langkah - dt / 0.18)
			geser *= exp(-16.0 * dt)
			t.titik = anim + geser
			angkat = sin(PI * (1.0 - langkah)) * 0.06
		t.langkah = langkah
		t.geser = geser
		var tuju := anim + geser
		var tinggi_kaki := asal[i].y + tambah.y if tapak else (tuju.y - lantai) / skala
		tuju.y = lantai + maxf(tinggi_kaki, TAPAK) * skala + angkat
		var sasaran := balik * tuju
		# kaki tidak boleh bersilangan karena tapak yang tertahan
		if i == 0:
			sasaran.x = maxf(sasaran.x, minf(asal[i].x, 0.03))
		else:
			sasaran.x = minf(sasaran.x, maxf(asal[i].x, -0.03))
		var kini := s.get_bone_global_pose(t.tapak).origin
		_ik(s, t.paha, t.betis, t.tapak, kini.lerp(sasaran, _bobot))


func _pos(s: Skeleton3D, nama: String) -> Vector3:
	return s.get_bone_global_pose(s.find_bone(nama)).origin


# putar tulang agar ujungnya mengarah ke sasaran, dibatasi "maks" radian
func _arah(s: Skeleton3D, tulang: String, ujung: String, tuju: Vector3, w: float, maks: float) -> void:
	var b := s.find_bone(tulang)
	var a := s.get_bone_global_pose(b).origin
	var v := _vektor(Quaternion((_pos(s, ujung) - a).normalized(), (tuju - a).normalized()))
	var induk := _putaran(s, s.get_bone_parent(b))
	s.set_bone_pose_rotation(b, induk.inverse() * _quat(v.limit_length(maks) * w) * _putaran(s, b))


func _kontak(s: Skeleton3D, dt: float) -> void:
	_ta += dt
	var bola := s.global_transform.affine_inverse() * bola_dunia
	var tangan := aksi == "tangkap" or aksi.begins_with("tepis") or aksi.begins_with("rendah") or aksi.begins_with("samping")
	var pusat := "footR" if aksi in KAKI_AKSI else ("chest" if tangan else "head")
	var aktif := (aksi in KAKI_AKSI and _ta < 0.45) or (tangan and _ta < 0.8) or (aksi == "sundul" and _ta < 0.6)
	var w := 0.0
	if aktif:
		var jangkau := JANGKAU * (2.0 if tangan else 1.0)
		w = clampf((jangkau - _pos(s, pusat).distance_to(bola)) / (jangkau * 0.5), 0.0, 1.0)
	_wk = move_toward(_wk, w, dt * 10.0)
	jari = _wk if aksi == "tembak" else 0.0
	if _wk <= 0.0:
		return
	if aksi in KAKI_AKSI:
		var geser := bola - _pos(s, "toeR")
		geser -= geser.normalized() * minf(0.07, geser.length())  # permukaan bola, bukan pusatnya
		var t: Dictionary = _tungkai[1]
		_ik(s, t.paha, t.betis, t.tapak, _pos(s, "footR") + geser.limit_length(GESER_MAKS) * _wk)
	elif tangan:
		var dekat := "L" if _pos(s, "handL").distance_to(bola) < _pos(s, "handR").distance_to(bola) else "R"
		for sisi in (["L", "R"] if aksi == "tangkap" else [dekat]):
			var samping := Vector3((0.06 if sisi == "L" else -0.06) if aksi == "tangkap" else 0.0, 0, 0)
			_arah(s, "arm" + sisi, "hand" + sisi, bola + samping, _wk, 1.8)
			_arah(s, "fore" + sisi, "hand" + sisi, bola + samping, _wk, 1.4)
	else:
		_arah(s, "chest", "head", bola, _wk, 0.35)
		_arah(s, "neck", "head", bola, _wk, 0.3)


# IK dua tulang: tekuk lutut sampai jaraknya pas, lalu ayun paha ke sasaran
func _ik(s: Skeleton3D, paha: int, betis: int, tapak: int, tuju: Vector3) -> void:
	var gh := s.get_bone_global_pose(paha)
	var a := gh.origin
	var b := s.get_bone_global_pose(betis).origin
	var c := s.get_bone_global_pose(tapak).origin
	if c.distance_squared_to(tuju) < 0.000004:
		return
	var ab := b - a
	var bc := c - b
	var l1 := ab.length()
	var l2 := bc.length()
	var sumbu := gh.basis.x.normalized()
	var d := clampf(a.distance_to(tuju), absf(l1 - l2) + 0.001, (l1 + l2) * 0.999)
	var tekuk := PI - acos(clampf((l1 * l1 + l2 * l2 - d * d) / (2.0 * l1 * l2), -1.0, 1.0))
	var rk := Quaternion(sumbu, tekuk - ab.signed_angle_to(bc, sumbu))
	var ayun := Quaternion((ab + rk * bc).normalized(), (tuju - a).normalized())
	var qh := _putaran(s, paha)
	var qb := _putaran(s, betis)
	var qt := _putaran(s, tapak)
	var induk := _putaran(s, s.get_bone_parent(paha))
	s.set_bone_pose_rotation(paha, induk.inverse() * ayun * qh)
	s.set_bone_pose_rotation(betis, qh.inverse() * rk * qb)
	s.set_bone_pose_rotation(tapak, (ayun * rk * qb).inverse() * qt)
