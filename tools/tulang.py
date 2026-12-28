# tambah tulang bantu (daun, animasi lama tidak berubah): python3 -I tools/tulang.py model.glb...
import sys, json, struct
import numpy as np
for f in sys.argv[1:]:
    b = open(f, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    j = json.loads(b[20:20+n])
    bin_ = bytearray(b[28+n:28+n+struct.unpack("<I", b[20+n:24+n])[0]])
    sk = j["skins"][0]; N = j["nodes"]
    nama = [N[i]["name"] for i in sk["joints"]]
    if "neck" in nama: continue
    def arr(a):
        A = j["accessors"][a]; V = j["bufferViews"][A["bufferView"]]
        t = {5121: np.uint8, 5126: np.float32}[A["componentType"]]
        k = {"VEC3": 3, "VEC4": 4, "MAT4": 16}[A["type"]]
        assert V.get("byteStride", k*np.dtype(t).itemsize) == k*np.dtype(t).itemsize
        return np.frombuffer(bytes(bin_), t, A["count"]*k, V.get("byteOffset", 0)+A.get("byteOffset", 0)).reshape(-1, k)
    ibm = arr(sk["inverseBindMatrices"]).copy()
    pos = {m: -ibm[i, 12:15] for i, m in enumerate(nama)}
    pr = j["meshes"][0]["primitives"][0]["attributes"]
    P = arr(pr["POSITION"]); J = arr(pr["JOINTS_0"]).copy(); W = arr(pr["WEIGHTS_0"]).copy()
    dense = np.zeros((len(P), len(nama)+6))
    for c in range(4): np.add.at(dense, (np.arange(len(P)), J[:, c]), W[:, c])
    def jarak(p): return np.linalg.norm(P - p, axis=1)
    baru = [("neck", "chest", pos["head"], ("chest", "head"), 0.6*np.clip(1-np.abs(P[:,1]-pos["head"][1])/0.05, 0, 1)),
            ("belly", "spine", (pos["spine"]+pos["chest"])/2, ("spine", "chest"), 0.6*np.clip(1-np.abs(P[:,1]-(pos["spine"][1]+pos["chest"][1])/2)/0.05, 0, 1))]
    for s in "LR":
        baru.append(("shoulder"+s, "chest", pos["arm"+s], ("chest", "arm"+s), 0.6*np.clip(1-jarak(pos["arm"+s])/0.08, 0, 1)))
        kaki = dense[:, nama.index("foot"+s)] > 0
        z = P[kaki, 2]; tekuk = pos["foot"+s][2] + 0.55*(z.max()-pos["foot"+s][2])
        ujung = np.array([pos["foot"+s][0], P[kaki, 1].min()+0.01, tekuk])
        baru.append(("toe"+s, "foot"+s, ujung, ("foot"+s,), np.clip((P[:,2]-tekuk)/0.02+0.5, 0, 1)))
    mats = list(ibm)
    for nm, induk, p, sumber, k in baru:
        i = len(nama); nama.append(nm)
        for s in sumber:
            c = nama.index(s); pindah = dense[:, c]*k
            dense[:, c] -= pindah; dense[:, i] += pindah
        ni = next(x for x in sk["joints"] if N[x]["name"] == induk)
        N.append({"name": nm, "translation": [float(v) for v in p-pos[induk]]})
        N[ni].setdefault("children", []).append(len(N)-1); sk["joints"].append(len(N)-1)
        m = np.eye(4, dtype=np.float32).flatten(); m[12:15] = -p; mats.append(m)
        print(nm, int((dense[:, i] > 0.05).sum()), end="; ")
    top = np.argsort(-dense, axis=1)[:, :4]
    w = np.take_along_axis(dense, top, 1); w /= w.sum(1, keepdims=True)
    arr(pr["JOINTS_0"])  # tulis di tempat
    for key, val in (("JOINTS_0", np.where(w > 0, top, 0).astype(np.uint8)), ("WEIGHTS_0", w.astype(np.float32))):
        A = j["accessors"][pr[key]]; V = j["bufferViews"][A["bufferView"]]
        o = V.get("byteOffset", 0)+A.get("byteOffset", 0); d = val.tobytes(); bin_[o:o+len(d)] = d
    d = np.array(mats, np.float32).tobytes()
    bin_ += b"\0"*(-len(bin_) % 4)
    j["bufferViews"].append({"buffer": 0, "byteOffset": len(bin_), "byteLength": len(d)}); bin_ += d
    j["accessors"].append({"bufferView": len(j["bufferViews"])-1, "componentType": 5126, "count": len(mats), "type": "MAT4"})
    sk["inverseBindMatrices"] = len(j["accessors"])-1
    j["buffers"][0]["byteLength"] = len(bin_)
    js = json.dumps(j, separators=(",", ":")).encode(); js += b" "*(-len(js) % 4)
    open(f, "wb").write(struct.pack("<III", 0x46546C67, 2, 28+len(js)+len(bin_)) + struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", len(bin_), 0x004E4942) + bin_)
    print(f)
