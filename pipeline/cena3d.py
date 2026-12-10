# -*- coding: utf-8 -*-
# Roda DENTRO do Blender:  blender -b -P cena3d.py -- --cena 3 --n 120 --out pasta ...
# Cada cena é montada do zero (procedural) e animada em função de t = 0..1,
# então a duração real da cena (definida pelo áudio) pode ser qualquer uma.
import bpy, sys, os, math, random, time, argparse
from mathutils import Vector

P = None  # argumentos

# ───────────────────────── utilidades gerais ─────────────────────────
def parse():
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--cena", type=int, required=True)
    ap.add_argument("--n", type=int, required=True)          # frames totais da cena
    ap.add_argument("--ini", type=int, default=1)
    ap.add_argument("--fim", type=int, default=0)
    ap.add_argument("--frames", default="")                  # ex.: "30,31" (preview)
    ap.add_argument("--out", required=True)
    ap.add_argument("--w", type=int, default=1080)
    ap.add_argument("--h", type=int, default=1920)
    ap.add_argument("--amostras", type=int, default=20)
    ap.add_argument("--fps", type=int, default=25)
    ap.add_argument("--cpu", action="store_true")
    return ap.parse_args(argv)

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def lerp(a, b, t): return a + (b - a) * t
def ease(t): t = clamp(t); return t * t * (3 - 2 * t)
def janela(t, a, b): return ease((t - a) / (b - a)) if b > a else (1.0 if t >= a else 0.0)
def vlerp(a, b, t): return tuple(lerp(a[i], b[i], t) for i in range(3))

def fr(t):  # t (0..1) -> número do frame
    return 1 + int(round(clamp(t) * (P.n - 1)))

def ligar(ob):
    bpy.context.scene.collection.objects.link(ob); return ob

def anim(obj, attr, fn, passos=12):
    """Keyframes em 'attr' amostrando fn(t). Aceita Object ou dados (luz/câmera)."""
    for k in range(passos + 1):
        t = k / passos
        setattr(obj, attr, fn(t))
        obj.keyframe_insert(data_path=attr, frame=fr(t))

def visivel(obj, janelas):
    """Visível só dentro das janelas [(t0,t1),...] (hide_render)."""
    obj.hide_render = True; obj.keyframe_insert("hide_render", frame=1)
    for a, b in janelas:
        obj.hide_render = False; obj.keyframe_insert("hide_render", frame=fr(a))
        obj.hide_render = True;  obj.keyframe_insert("hide_render", frame=min(P.n, fr(b)))

def liso(ob):
    return ob  # low-poly: mantém sombreamento chapado (flat)

# ───────────────────────── materiais ─────────────────────────
def si(no, nomes, val):
    for n in (nomes if isinstance(nomes, (list, tuple)) else [nomes]):
        if n in no.inputs:
            try:
                no.inputs[n].default_value = val; return True
            except Exception: pass
    return False

def novo_mat(nome):
    m = bpy.data.materials.new(nome); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    return m, nt

def rampa(nt, pontos):
    r = nt.nodes.new("ShaderNodeValToRGB"); el = r.color_ramp.elements
    el[0].position, el[0].color = pontos[0][0], (*pontos[0][1], 1)
    el[1].position, el[1].color = pontos[1][0], (*pontos[1][1], 1)
    for pos, cor in pontos[2:]:
        e = el.new(pos); e.color = (*cor, 1)
    return r

def mat_pbr(nome, cor, rug=0.5, met=0.0, em=None, em_f=0.0, trans=0.0, ior=1.4):
    m, nt = novo_mat(nome)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    si(b, "Base Color", (*cor, 1)); si(b, "Roughness", rug); si(b, "Metallic", met)
    si(b, ["Transmission Weight", "Transmission"], trans); si(b, "IOR", ior)
    if em is not None:
        si(b, ["Emission Color", "Emission"], (*em, 1)); si(b, "Emission Strength", em_f)
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"]); return m

def mat_brilho(nome, cor, forca=5.0):
    m, nt = novo_mat(nome)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*cor, 1); e.inputs["Strength"].default_value = 1.0 if forca < 20 else 4.0
    nt.links.new(e.outputs["Emission"], out.inputs["Surface"]); return m

def mat_membrana(nome, cor, forca=6.0, miolo=0.25, corte=0.05):
    """Low-poly: vidro colorido translúcido e chapado."""
    m, nt = novo_mat(nome)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    cl = tuple(min(1.0, c * 0.7 + 0.3) for c in cor)
    si(b, "Base Color", (*cl, 1)); si(b, "Roughness", 1.0); si(b, "Alpha", 0.55)
    si(b, ["Emission Color", "Emission"], (*cl, 1)); si(b, "Emission Strength", 0.35)
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"]); return m

def mat_lava(nome, esc=2.5):
    m, nt = novo_mat(nome)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord"); no = nt.nodes.new("ShaderNodeTexNoise")
    no.inputs["Scale"].default_value = esc; no.inputs["Detail"].default_value = 10; no.inputs["Roughness"].default_value = 0.6
    rp = rampa(nt, [(0.30, (0.01, 0.005, 0.004)), (0.46, (0.5, 0.03, 0.0)), (0.56, (1.0, 0.3, 0.02)), (0.74, (1.0, 0.85, 0.35))])
    nt.links.new(tc.outputs["Object"], no.inputs["Vector"]); nt.links.new(no.outputs["Fac"], rp.inputs["Fac"])
    nt.links.new(rp.outputs["Color"], b.inputs["Base Color"])
    for nm in ("Emission Color", "Emission"):
        if nm in b.inputs:
            nt.links.new(rp.outputs["Color"], b.inputs[nm]); break
    si(b, "Emission Strength", 1.4); si(b, "Roughness", 0.9)
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"]); return m

def mat_planeta(nome):
    m, nt = novo_mat(nome)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); b = nt.nodes.new("ShaderNodeBsdfPrincipled")
    tc = nt.nodes.new("ShaderNodeTexCoord"); no = nt.nodes.new("ShaderNodeTexNoise")
    no.inputs["Scale"].default_value = 2.4; no.inputs["Detail"].default_value = 8
    rp = rampa(nt, [(0.0, (0.01, 0.07, 0.35)), (0.50, (0.02, 0.12, 0.5)), (0.53, (0.12, 0.28, 0.07)), (0.7, (0.25, 0.2, 0.08)), (0.9, (0.9, 0.9, 0.95))])
    nt.links.new(tc.outputs["Object"], no.inputs["Vector"]); nt.links.new(no.outputs["Fac"], rp.inputs["Fac"])
    nt.links.new(rp.outputs["Color"], b.inputs["Base Color"]); si(b, "Roughness", 0.55)
    nt.links.new(b.outputs["BSDF"], out.inputs["Surface"]); return m

def mat_nuvens(nome):
    m, nt = novo_mat(nome)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); tc = nt.nodes.new("ShaderNodeTexCoord"); no = nt.nodes.new("ShaderNodeTexNoise")
    no.inputs["Scale"].default_value = 3.2; no.inputs["Detail"].default_value = 7
    rp = rampa(nt, [(0.48, (0, 0, 0)), (0.7, (1, 1, 1))])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); di = nt.nodes.new("ShaderNodeBsdfDiffuse"); di.inputs["Color"].default_value = (0.9, 0.95, 1, 1)
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tc.outputs["Object"], no.inputs["Vector"]); nt.links.new(no.outputs["Fac"], rp.inputs["Fac"])
    nt.links.new(rp.outputs["Color"], mx.inputs["Fac"]); nt.links.new(tr.outputs["BSDF"], mx.inputs[1]); nt.links.new(di.outputs["BSDF"], mx.inputs[2])
    nt.links.new(mx.outputs["Shader"], out.inputs["Surface"]); return m

# ───────────────────────── geometria ─────────────────────────
def _fim(ob, mat, loc=None, escala=None, liso_=True):
    if mat is not None: ob.data.materials.append(mat)
    if loc is not None: ob.location = loc
    if escala is not None: ob.scale = escala
    if liso_: liso(ob)
    return ob

def esfera(loc, r, mat, seg=32, aneis=16, escala=None):
    seg, aneis = min(seg, 14), min(aneis, 9)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=aneis, radius=r, location=loc)
    return _fim(bpy.context.object, mat, None, escala)

def ico(loc, r, mat, sub=4):
    sub = min(sub, 3)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, radius=r, location=loc)
    return _fim(bpy.context.object, mat)

def toro(loc, R, r, mat, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=48, minor_segments=12, location=loc, rotation=rot)
    return _fim(bpy.context.object, mat)

def cone(loc, r1, r2, h, mat, seg=32):
    bpy.ops.mesh.primitive_cone_add(vertices=seg, radius1=r1, radius2=r2, depth=h, location=loc)
    return _fim(bpy.context.object, mat)

def disco(loc, r, mat, seg=48):
    bpy.ops.mesh.primitive_circle_add(vertices=seg, radius=r, fill_type='NGON', location=loc)
    return _fim(bpy.context.object, mat, liso_=False)

def cilindro_entre(p1, p2, r, mat):
    a, b = Vector(p1), Vector(p2); d = b - a; L = d.length
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=r, depth=max(L, 1e-4), location=tuple((a + b) / 2))
    ob = bpy.context.object
    ob.rotation_euler = Vector((0, 0, 1)).rotation_difference(d).to_euler()
    return _fim(ob, mat)

def lathe(perfil, mat, seg=48, nome="lathe"):
    seg = min(seg, 14)
    """Sólido de revolução em torno de Z. perfil = [(raio, z), ...]"""
    v, f, n = [], [], len(perfil)
    for (r, z) in perfil:
        for k in range(seg):
            a = 2 * math.pi * k / seg; v.append((r * math.cos(a), r * math.sin(a), z))
    for i in range(n - 1):
        for k in range(seg):
            a = i * seg + k; b = i * seg + (k + 1) % seg
            f.append((a, b, b + seg, a + seg))
    me = bpy.data.meshes.new(nome); me.from_pydata(v, [], f); me.update()
    ob = bpy.data.objects.new(nome, me); ligar(ob)
    return _fim(ob, mat)

def vazio(loc=(0, 0, 0)):
    e = bpy.data.objects.new("vazio", None); e.location = loc; return ligar(e)

def deslocar(ob, forca=0.2, escala=0.9, prof=4):
    t = bpy.data.textures.new("tex", 'CLOUDS'); t.noise_scale = escala; t.noise_depth = prof
    md = ob.modifiers.new("desloca", 'DISPLACE'); md.texture = t; md.strength = forca; md.mid_level = 0.5
    return ob

# ───────────────────────── luzes, câmera, mundo ─────────────────────────
def sol(direcao, energia, cor=(1, 1, 1)):
    ld = bpy.data.lights.new("sol", 'SUN'); ld.energy = energia; ld.color = cor
    ob = bpy.data.objects.new("sol", ld); ligar(ob)
    ob.rotation_euler = Vector((0, 0, -1)).rotation_difference(Vector(direcao).normalized()).to_euler(); return ob

def ponto(loc, energia, cor=(1, 1, 1), raio=0.3):
    ld = bpy.data.lights.new("pt", 'POINT'); ld.energy = energia; ld.color = cor; ld.shadow_soft_size = raio
    ob = bpy.data.objects.new("pt", ld); ob.location = loc; return ligar(ob)

def camera(loc, alvo, lente=28):
    cd = bpy.data.cameras.new("cam"); cd.lens = lente; cd.clip_end = 2000
    cam = bpy.data.objects.new("cam", cd); cam.location = loc; ligar(cam)
    al = vazio(alvo)
    c = cam.constraints.new('TRACK_TO'); c.target = al; c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'
    bpy.context.scene.camera = cam; return cam, al

def mundo(cor=(0.002, 0.004, 0.01), forca=1.0, estrelas=0.0, esc=70.0):
    w = bpy.data.worlds.new("mundo"); bpy.context.scene.world = w; w.use_nodes = True
    nt = w.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld"); bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (*cor, 1); bg.inputs["Strength"].default_value = forca
    if estrelas <= 0:
        nt.links.new(bg.outputs["Background"], out.inputs["Surface"]); return w
    tc = nt.nodes.new("ShaderNodeTexCoord"); vo = nt.nodes.new("ShaderNodeTexVoronoi")
    vo.feature = 'F1'; vo.inputs["Scale"].default_value = esc
    d = rampa(nt, [(0.0, (1, 1, 1)), (0.07, (0, 0, 0))])
    sp = nt.nodes.new("ShaderNodeSeparateColor")
    gt = nt.nodes.new("ShaderNodeMath"); gt.operation = 'GREATER_THAN'; gt.inputs[1].default_value = 0.62
    mu = nt.nodes.new("ShaderNodeMath"); mu.operation = 'MULTIPLY'
    es = nt.nodes.new("ShaderNodeBackground"); es.inputs["Color"].default_value = (0.85, 0.92, 1, 1)
    nt.links.new(tc.outputs["Generated"], vo.inputs["Vector"]); nt.links.new(vo.outputs["Distance"], d.inputs["Fac"])
    nt.links.new(vo.outputs["Color"], sp.inputs[0]); nt.links.new(sp.outputs["Red"], gt.inputs[0])
    nt.links.new(d.outputs["Color"], mu.inputs[0]); nt.links.new(gt.outputs["Value"], mu.inputs[1])
    mu2 = nt.nodes.new("ShaderNodeMath"); mu2.operation = 'MULTIPLY'; mu2.inputs[1].default_value = estrelas
    nt.links.new(mu.outputs["Value"], mu2.inputs[0]); nt.links.new(mu2.outputs["Value"], es.inputs["Strength"])
    ad = nt.nodes.new("ShaderNodeAddShader")
    nt.links.new(bg.outputs["Background"], ad.inputs[0]); nt.links.new(es.outputs["Background"], ad.inputs[1])
    nt.links.new(ad.outputs["Shader"], out.inputs["Surface"]); return w

def brilho(sc, mix=-0.9, limiar=1.2):
    """Bloom no compositor (se falhar, segue sem)."""
    try:
        sc.use_nodes = True; nt = sc.node_tree; nt.nodes.clear()
        rl = nt.nodes.new("CompositorNodeRLayers"); gl = nt.nodes.new("CompositorNodeGlare"); co = nt.nodes.new("CompositorNodeComposite")
        for k, v in (("glare_type", 'BLOOM'), ("quality", 'MEDIUM'), ("threshold", limiar), ("size", 7), ("mix", mix)):
            try: setattr(gl, k, v)
            except Exception: pass
        nt.links.new(rl.outputs["Image"], gl.inputs["Image"]); nt.links.new(gl.outputs["Image"], co.inputs["Image"])
        try: sc.render.compositor_device = 'CPU'
        except Exception: pass
    except Exception as e:
        print("aviso: sem bloom:", e)

# ───────────────────────── objetos temáticos ─────────────────────────
CPK = {"C": (0.10, 0.12, 0.2), "N": (0.08, 0.3, 1.0), "O": (1.0, 0.12, 0.18), "H": (0.9, 0.95, 1.0), "P": (1.0, 0.5, 0.1)}
_mat_atomo = {}
def mat_atomo(el):
    if el not in _mat_atomo:
        _mat_atomo[el] = mat_pbr("at" + el, CPK[el], rug=0.25, em=CPK[el], em_f=0.7)
    return _mat_atomo[el]

MOLS = {
 "agua":   [("O", (0, 0, 0)), ("H", (0.75, 0, 0.55)), ("H", (-0.75, 0, 0.55))],
 "amino":  [("N", (-1.3, 0, 0.3)), ("C", (-0.3, 0, 0)), ("C", (0.8, 0, 0.5)), ("O", (1.7, 0, 0.1)), ("O", (0.9, 0, 1.6)), ("H", (-0.4, 0, -0.95)), ("H", (-1.9, 0, 0.95))],
 "acucar": [("C", (1, 0, 0)), ("C", (0.5, 0, 0.87)), ("C", (-0.5, 0, 0.87)), ("C", (-1, 0, 0)), ("C", (-0.5, 0, -0.87)), ("O", (0.5, 0, -0.87)),
            ("O", (1.9, 0, 0)), ("O", (-1.9, 0.2, 0.0)), ("H", (-0.9, 0, 1.7))],
}
def molecula(centro, tipo, esc=0.3, rot=(0, 0, 0)):
    raiz = vazio(centro); raiz.rotation_euler = rot; raiz.scale = (esc, esc, esc)
    atomos = MOLS[tipo]
    for el, p in atomos:
        a = esfera(p, 0.42 if el != "H" else 0.28, mat_atomo(el), seg=16, aneis=8); a.parent = raiz
    for i in range(len(atomos) - 1):
        if tipo == "acucar" and i >= 5: break
        b = cilindro_entre(atomos[i][1], atomos[i + 1][1], 0.09, mat_atomo("C")); b.parent = raiz
    return raiz

def meteoro(inicio, fim, t0, t1, r=0.12, cor_calor=(1, 0.45, 0.1)):
    a, b = Vector(inicio), Vector(fim); vel = (b - a).normalized()
    m = ico(inicio, r, mat_pbr("met", (0.06, 0.05, 0.05), rug=0.9, em=cor_calor, em_f=2.5), sub=2)
    m.rotation_euler = Vector((0, 0, 1)).rotation_difference(-vel).to_euler()
    c = cone((0, 0, 0), r * 0.9, 0.0, r * 14, mat_brilho("trilha", cor_calor, 6.0))
    c.parent = m; c.location = (0, 0, r * 7)
    anim(m, "location", lambda t: tuple(vlerp(inicio, fim, clamp((t - t0) / (t1 - t0)))), 24)
    visivel(m, [(t0, t1)])
    return m

def pulso(ob, t0, dur, smax, passos=30):
    anim(ob, "scale", lambda t: (smax * math.sin(math.pi * clamp((t - t0) / dur)),) * 3 if t0 <= t <= t0 + dur else (0.0001,) * 3, passos)

def membrana_esf(loc, r, cor, escala=None, forca=6.0, miolo=0.25, seg=40):
    return esfera(loc, r, mat_membrana("mb", cor, forca, miolo), seg=seg, aneis=20, escala=escala)

def nucleo(loc, r, cor=(0.2, 0.8, 1.0), f=6.0):
    return esfera(loc, r, mat_brilho("nuc", cor, f), seg=16, aneis=8)

# ───────────────────────── CENAS ─────────────────────────
AZUL = (0.1, 0.45, 1.0); CIANO = (0.1, 0.8, 0.95); LARANJA = (1.0, 0.45, 0.05); VIOLETA = (0.6, 0.35, 1.0)

def cena1():  # Terra em chamas
    mundo((0.45, 0.10, 0.04), 1.0)
    pl = ico((0, 0, -0.6), 3.0, mat_lava("lava"), sub=6); deslocar(pl, 0.2, 0.9)
    anim(pl, "rotation_euler", lambda t: (0.25, 0.0, 0.7 * t), 6)
    atm = ico((0, 0, -0.6), 3.14, mat_membrana("atm", LARANJA, 5.0, 0.15, 0.1), sub=5)
    sol((0.6, 1.0, -0.5), 3.0, (1.0, 0.75, 0.55)); sol((-0.8, 0.5, -0.3), 2.0, (0.25, 0.5, 1.0))
    cam, al = camera((0, -13.0, 1.2), (0, 0, 0.2))
    anim(cam, "location", lambda t: (0, lerp(-13.0, -9.6, ease(t)), lerp(1.2, 0.8, t)), 8)
    rnd = random.Random(7)
    for i in range(18):
        t0 = rnd.uniform(0.0, 0.75); t1 = t0 + rnd.uniform(0.18, 0.3)
        fim = Vector((rnd.uniform(-2.4, 2.4), rnd.uniform(-3.0, -1.2), rnd.uniform(-1.6, 1.8) - 0.6)); fim = fim.normalized() * 3.15 + Vector((0, 0, -0.6))
        ini = fim + Vector((rnd.uniform(-5, 5), rnd.uniform(-6, -3), rnd.uniform(4, 8)))
        meteoro(tuple(ini), tuple(fim), t0, min(t1, 1.0), r=rnd.uniform(0.07, 0.16))
        f = esfera(tuple(fim), 0.12, mat_brilho("imp", (1, 0.7, 0.3), 25), seg=12, aneis=6); pulso(f, min(t1, 0.97), 0.06, 2.4, 12)

def cena2():  # sopa primordial: raios, vulcão, mar, meteoros, moléculas
    mundo((0.16, 0.20, 0.28), 1.0)
    mar = None
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 25, 0)); mar = bpy.context.object
    try:
        o = mar.modifiers.new("oc", 'OCEAN'); o.geometry_mode = 'GENERATE'; o.repeat_x = 3; o.repeat_y = 3
        o.resolution = 12; o.spatial_size = 40; o.wave_scale = 0.9; o.choppiness = 1.2; o.wind_velocity = 14
        anim(o, "time", lambda t: 8.0 * t, 8)
    except Exception as e:
        print("aviso: oceano:", e); deslocar(mar, 0.3, 1.0)
    mar.data.materials.append(mat_pbr("mar", (0.01, 0.05, 0.08), rug=0.07, met=0.0))
    vc = cone((-13, 38, 3.2), 9, 1.6, 7.0, mat_pbr("rocha", (0.03, 0.025, 0.025), rug=0.95)); deslocar(vc, 0.8, 1.2)
    disco((-13, 38, 6.75), 1.55, mat_brilho("lavaboca", (1.0, 0.35, 0.05), 14))
    ponto((-13, 36, 9), 8000, (1.0, 0.4, 0.1), 1.5)
    # raio
    rnd = random.Random(11); pts = [(3.5, 26, 16)]
    for i in range(1, 9): pts.append((3.5 + rnd.uniform(-1.3, 1.3), 26 + rnd.uniform(-0.6, 0.6), 16 - i * 2.0))
    cv = bpy.data.curves.new("raio", 'CURVE'); cv.dimensions = '3D'; sp = cv.splines.new('POLY'); sp.points.add(len(pts) - 1)
    for p, c in zip(sp.points, pts): p.co = (c[0], c[1], c[2], 1)
    cv.bevel_depth = 0.07; raio = bpy.data.objects.new("raio", cv); ligar(raio); cv.materials.append(mat_brilho("raiomat", (0.75, 0.88, 1.0), 60))
    jan = [(0.10, 0.125), (0.14, 0.16), (0.46, 0.485), (0.52, 0.54), (0.78, 0.80)]
    visivel(raio, jan)
    lz = ponto((3.5, 24, 6), 0.0, (0.7, 0.85, 1.0), 2.0)
    anim(lz.data, "energy", lambda t: 1.2e5 if any(a <= t <= b for a, b in jan) else 0.0, 160)
    # meteoros no mar
    for i, (t0, x) in enumerate([(0.05, -3.0), (0.28, 6.0), (0.5, -7.0), (0.62, 1.5), (0.8, 8.0)]):
        fim = (x, 14 + 3 * i, 0.3); ini = (x - 9, fim[1] + 8, 24)
        meteoro(ini, fim, t0, t0 + 0.22, r=0.22)
        f = esfera(fim, 0.3, mat_brilho("sp", (1.0, 0.75, 0.4), 18), seg=16, aneis=8); pulso(f, t0 + 0.2, 0.08, 3.0, 20)
    # moléculas subindo da água
    tipos = ["amino", "acucar", "agua"]
    for i in range(14):
        x = rnd.uniform(-3.4, 3.4); y = rnd.uniform(0.0, 9.0); z0 = rnd.uniform(0.2, 1.5)
        m = molecula((x, y, z0), tipos[i % 3], esc=rnd.uniform(0.26, 0.42))
        ph = rnd.uniform(0, 6.28); sob = rnd.uniform(1.5, 3.5)
        anim(m, "location", lambda t, x=x, y=y, z0=z0, ph=ph, sob=sob: (x + 0.25 * math.sin(6 * t + ph), y, z0 + sob * t + 0.15 * math.sin(9 * t + ph)), 16)
        anim(m, "rotation_euler", lambda t, ph=ph: (ph + 3 * t, 1.5 * t, ph + 4 * t), 8)
    cam, al = camera((0, -6, 2.2), (0, 20, 4.2))
    anim(cam, "location", lambda t: (lerp(-0.6, 0.6, t), lerp(-6, -2.5, ease(t)), lerp(2.2, 2.7, t)), 8)
    anim(al, "location", lambda t: (0, 20, lerp(4.4, 3.6, t)), 4)
    sol((0.3, 0.6, -0.8), 0.6, (0.4, 0.55, 1.0))

def cena3():  # protocélulas capturando moléculas
    mundo((0.10, 0.45, 0.65), 1.0)
    gotas = [((-1.6, 0, 3.4), 1.1), ((1.7, 0.5, 2.0), 0.9), ((-0.4, 1.0, 0.2), 1.3), ((2.0, -0.5, -1.6), 0.8), ((-1.8, 0.4, -2.4), 1.0), ((0.3, -0.8, -4.0), 0.7)]
    rnd = random.Random(5); G = []
    for k, (c, r) in enumerate(gotas):
        g = membrana_esf(c, r, CIANO if k % 2 == 0 else AZUL, forca=7.0, miolo=0.4); n = nucleo(c, r * 0.28, (0.4, 0.9, 1.0), 5.0)
        g0 = 0.05 + 0.08 * k
        anim(g, "scale", lambda t, g0=g0: (ease((t - g0) / 0.3) + 0.001,) * 3 if t > 0 else (0.001,) * 3, 14)
        anim(n, "scale", lambda t, g0=g0: (0.2 + 1.3 * ease((t - 0.45 - g0 * 0.3) / 0.5),) * 3, 10)
        G.append((c, r))
    tipos = ["amino", "acucar", "agua", "amino"]
    for i in range(34):
        p0 = (rnd.uniform(-3.8, 3.8), rnd.uniform(-2.5, 4.0), rnd.uniform(-5.2, 5.2))
        j = min(range(len(G)), key=lambda q: sum((p0[a] - G[q][0][a]) ** 2 for a in range(3)))
        a0 = rnd.uniform(0.2, 0.6); a1 = a0 + rnd.uniform(0.2, 0.35); ph = rnd.uniform(0, 6.28)
        m = molecula(p0, tipos[i % 4], esc=rnd.uniform(0.2, 0.34))
        def pos(t, p0=p0, c=G[j][0], a0=a0, a1=a1, ph=ph):
            k = ease((t - a0) / (a1 - a0)); d = vlerp(p0, c, k)
            return (d[0] + 0.2 * math.sin(7 * t + ph) * (1 - k), d[1], d[2] + 0.2 * math.cos(6 * t + ph) * (1 - k))
        anim(m, "location", pos, 28)
        anim(m, "scale", lambda t, a1=a1, e=m.scale[0]: (e * (1 - ease((t - (a1 - 0.07)) / 0.07)) + 0.0001,) * 3, 28)
        anim(m, "rotation_euler", lambda t, ph=ph: (ph + 5 * t, 2 * t, ph + 3 * t), 8)
    for i in range(50):
        d = esfera((rnd.uniform(-4.5, 4.5), rnd.uniform(-3, 6), rnd.uniform(-6, 6)), rnd.uniform(0.02, 0.05), mat_brilho("p", (0.4, 0.8, 1), 6), seg=8, aneis=4)
    cam, al = camera((0, -11, 0), (0, 0, 0))
    anim(cam, "location", lambda t: (11 * math.sin(lerp(0.0, 0.7, t)), -11 * math.cos(lerp(0.0, 0.7, t)), lerp(0.0, 1.0, t)), 10)
    sol((0.2, 0.7, -0.5), 0.8, (0.6, 0.8, 1.0))

def celula_corpo(cor, seed):
    rnd = random.Random(seed); raiz = vazio()
    sh = membrana_esf((0, 0, 0), 1.6, cor, escala=(1.0, 1.0, 1.55), forca=7.5, miolo=0.5); sh.parent = raiz
    for i in range(16):
        a, b, c = rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1)
        if a * a + b * b + c * c > 0.9: continue
        r = esfera((a * 1.15, b * 1.15, c * 2.0), 0.08, mat_brilho("rb", (0.7, 0.9, 1.0), 4.0), seg=10, aneis=6); r.parent = raiz
    return raiz

def cena4():  # primeira célula: se alimenta e se copia
    mundo((0.14, 0.55, 0.78), 1.0)
    A = celula_corpo(AZUL, 1); B = celula_corpo(CIANO, 2)
    dna1 = toro((0, 0, 0), 0.75, 0.07, mat_brilho("dna", (0.3, 0.9, 1.0), 7), rot=(1.2, 0.3, 0)); dna1.parent = A
    dna2 = toro((0, 0, 0), 0.75, 0.07, mat_brilho("dna2", (0.3, 0.9, 1.0), 7), rot=(1.2, 0.3, 0)); dna2.parent = B
    anim(dna2, "scale", lambda t: (0.001 + ease((t - 0.30) / 0.2),) * 3, 12)
    anim(dna1, "rotation_euler", lambda t: (1.2, 0.3, 4 * t), 10); anim(dna2, "rotation_euler", lambda t: (1.2, 0.3, 4 * t + 1), 10)
    sep = lambda t: 2.1 * ease((t - 0.58) / 0.42)
    anim(A, "location", lambda t: (0, 0, sep(t)), 14); anim(B, "location", lambda t: (0, 0, -sep(t)), 14)
    esc = lambda t: lerp(1.0, 1.1, ease(t / 0.35)) if t < 0.58 else lerp(1.1, 0.78, ease((t - 0.58) / 0.42))
    anim(A, "scale", lambda t: (esc(t),) * 3, 14); anim(B, "scale", lambda t: (esc(t),) * 3, 14)
    rnd = random.Random(21); tipos = ["amino", "acucar", "agua"]
    for i in range(22):
        ang = rnd.uniform(0, 6.28); rr = rnd.uniform(4.0, 6.0); p0 = (rr * math.cos(ang), rnd.uniform(-1, 3), rr * math.sin(ang) * 1.3)
        a0 = rnd.uniform(0.0, 0.35); a1 = a0 + rnd.uniform(0.2, 0.3)
        m = molecula(p0, tipos[i % 3], esc=rnd.uniform(0.2, 0.3))
        anim(m, "location", lambda t, p0=p0, a0=a0, a1=a1: vlerp(p0, (0, 0, 0), ease((t - a0) / (a1 - a0))), 20)
        anim(m, "scale", lambda t, a1=a1, e=m.scale[0]: (e * (1 - ease((t - (a1 - 0.05)) / 0.05)) + 0.0001,) * 3, 20)
        anim(m, "rotation_euler", lambda t, i=i: (i + 6 * t, 2 * t, i), 6)
    cam, al = camera((0, -11, 0.5), (0, 0, 0))
    anim(cam, "location", lambda t: (lerp(-0.5, 0.5, t), lerp(-11.5, -9.6, ease(t)), 0.5), 6)
    sol((0.2, 0.8, -0.5), 0.9, (0.6, 0.8, 1.0))

def mitocondria(loc, esc=1.0, rot=(0, 0, 0)):
    raiz = vazio(loc); raiz.rotation_euler = rot; raiz.scale = (esc,) * 3
    ext = lathe([(0.001, -1.05), (0.28, -0.98), (0.45, -0.75), (0.52, -0.4), (0.53, 0.0), (0.52, 0.4), (0.45, 0.75), (0.28, 0.98), (0.001, 1.05)],
                mat_membrana("mt", LARANJA, 8.0, 0.35, 0.03), seg=32); ext.parent = raiz
    for i in range(6):
        z = -0.72 + 0.29 * i; lado = 1 if i % 2 == 0 else -1
        c = lathe([(0.001, -0.02), (0.36, -0.02), (0.36, 0.02), (0.001, 0.02)], mat_brilho("cr", (1.0, 0.75, 0.3), 3.0), seg=20)
        c.parent = raiz; c.location = (0.12 * lado, 0, z)
    return raiz

def cena5():  # a engolida que virou usina de energia
    mundo((0.20, 0.60, 0.85), 1.0)
    hosp = ico((0, 0, 0.3), 2.5, mat_membrana("host", AZUL, 7.0, 0.45), sub=5)
    deslocar(hosp, 0.18, 0.8)
    for i in range(8):
        a = i * 0.8; nucleo((1.2 * math.cos(a), 0.2 * math.sin(a * 3), 0.3 + 1.2 * math.sin(a)), 0.1, (0.5, 0.9, 1.0), 4.0)
    anim(hosp, "scale", lambda t: ((1 + 0.10 * math.sin(34 * t) * (1 - ease((t - 0.42) / 0.2)) * (1 if 0.35 < t < 0.65 else 0)),) * 2 + (1 + 0.10 * math.cos(30 * t) * (1 if 0.35 < t < 0.6 else 0),), 80)
    bac = mitocondria((2.6, 0, -6.0), 1.1, (0.2, 1.4, 0.3))
    anim(bac, "location", lambda t: vlerp((3.0, 0, -6.5), (0.0, 0, 0.2), ease((t - 0.10) / 0.40)), 16)
    anim(bac, "rotation_euler", lambda t: (0.2, 1.4, lerp(0.3, 1.2, t)), 6)
    m2 = mitocondria((-1.2, -0.3, 1.9), 0.6, (0.4, 0.2, 0.7)); m3 = mitocondria((1.4, 0.0, -1.3), 0.55, (0.1, 0.8, 0.2))
    for m in (m2, m3):
        e = m.scale[0]; anim(m, "scale", lambda t, e=e: (0.001 + e * ease((t - 0.72) / 0.2),) * 3, 12)
    rnd = random.Random(2)
    for i in range(36):
        d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))).normalized()
        f = esfera((0, 0, 0.2), 0.06, mat_brilho("fa", (1.0, 0.8, 0.3), 12), seg=8, aneis=4)
        anim(f, "location", lambda t, d=d: tuple(Vector((0, 0, 0.2)) + d * 3.0 * ease((t - 0.55) / 0.35)), 12)
        anim(f, "scale", lambda t: (0.0001 + (1 - ease((t - 0.6) / 0.3)) * (1 if t > 0.55 else 0),) * 3, 12)
    cam, al = camera((0, -11, 0.3), (0, 0, 0.2))
    anim(cam, "location", lambda t: (0, lerp(-11.5, -10.0, ease(t)), 0.3), 4)
    sol((0.2, 0.8, -0.5), 0.9, (0.6, 0.8, 1.0)); ponto((0, -3, 0.5), 400, (1.0, 0.55, 0.2), 1.0)

def medusa(centro, R=1.5):
    raiz = vazio(centro)
    perfil = [(R * math.sin(a) * (1 + 0.06 * math.sin(4 * a)), R * 0.85 * math.cos(a)) for a in [i * (1.9 / 18) for i in range(19)]]
    bell = lathe(perfil, mat_membrana("bell", (0.55, 0.35, 1.0), 7.0, 0.5, 0.02), seg=48); bell.parent = raiz
    for i in range(5):
        a = i * 1.26; n = nucleo((0.45 * math.cos(a), 0.45 * math.sin(a), 0.35), 0.17, (0.4, 0.9, 1.0), 5.0); n.parent = raiz
    rnd = random.Random(9); mt = mat_brilho("tent", (0.5, 0.75, 1.0), 4.0)
    for k in range(12):
        a = 2 * math.pi * k / 12; x0, y0 = 0.82 * R * math.cos(a), 0.82 * R * math.sin(a); ph = rnd.uniform(0, 6.28)
        for j in range(11):
            b = esfera((x0, y0, -0.6 - j * 0.34), 0.07 * (1 - j / 16), mt, seg=8, aneis=4); b.parent = raiz
            anim(b, "location", lambda t, x0=x0, y0=y0, j=j, ph=ph: (x0 + 0.05 * j * math.sin(12 * t - j * 0.5 + ph), y0 + 0.04 * j * math.cos(10 * t - j * 0.5 + ph), -0.6 - j * 0.34), 30)
    anim(bell, "scale", lambda t: (1 + 0.05 * math.sin(26 * t), 1 + 0.05 * math.sin(26 * t), 1 - 0.12 * math.sin(26 * t)), 40)
    return raiz

def cena6():  # multicelular -> primeiros animais
    mundo((0.25, 0.62, 0.90), 1.0)
    cl = vazio((0, 0, 1.0)); n = 44; cores = [AZUL, CIANO, VIOLETA]; rnd = random.Random(4)
    for i in range(n):
        z = 1 - 2 * (i + 0.5) / n; r = math.sqrt(1 - z * z); a = i * 2.39996
        p = (1.75 * r * math.cos(a), 1.75 * r * math.sin(a), 1.75 * z)
        c = membrana_esf(p, 0.62, cores[i % 3], forca=7.0, miolo=0.5, seg=24); c.parent = cl
        nu = nucleo(p, 0.15, (1.0, 0.95, 0.7), 5.0); nu.parent = cl
        t0 = 0.04 + 0.42 * i / n
        anim(c, "scale", lambda t, t0=t0: (0.001 + ease((t - t0) / 0.08),) * 3, 10); anim(nu, "scale", lambda t, t0=t0: (0.001 + ease((t - t0) / 0.08),) * 3, 10)
    anim(cl, "rotation_euler", lambda t: (0.3 * t, 0.0, 1.8 * t), 8)
    anim(cl, "scale", lambda t: (1 - ease((t - 0.52) / 0.12) + 0.001,) * 3, 24)
    md = medusa((0, 0, 0.8), 1.5)
    anim(md, "scale", lambda t: (0.001 + ease((t - 0.52) / 0.15),) * 3, 24)
    anim(md, "location", lambda t: (0, 0, lerp(0.0, 1.4, ease((t - 0.5) / 0.5))), 10)
    cam, al = camera((0, -11.5, 0.5), (0, 0, 0.6))
    anim(cam, "location", lambda t: (lerp(-0.6, 0.6, t), lerp(-12.5, -10.5, ease(t)), 0.5), 6)
    sol((0.3, 0.8, -0.6), 1.0, (0.7, 0.85, 1.0))

def hominideo(loc, esc=1.0):
    raiz = vazio(loc); raiz.scale = (esc,) * 3
    pele = mat_pbr("pele", (0.06, 0.035, 0.025), rug=0.75)
    torso = lathe([(0.001, 0.0), (0.16, 0.0), (0.21, 0.18), (0.22, 0.38), (0.24, 0.55), (0.2, 0.7), (0.1, 0.78), (0.001, 0.8)], pele); torso.parent = raiz; torso.location = (0, 0, 0.9)
    pesc = lathe([(0.001, 0.0), (0.075, 0.0), (0.07, 0.12), (0.001, 0.12)], pele); pesc.parent = raiz; pesc.location = (0, 0, 1.68)
    for s in (-1, 1):
        perna = lathe([(0.001, 0.0), (0.09, 0.02), (0.11, 0.3), (0.08, 0.55), (0.07, 0.9), (0.001, 0.92)], pele); perna.parent = raiz
        perna.location = (0.1 * s, 0, 0.0); perna.rotation_euler = (0, 0, 0)
        braco = lathe([(0.001, 0.0), (0.055, 0.02), (0.07, 0.3), (0.05, 0.62), (0.001, 0.65)], pele); braco.parent = raiz
        braco.location = (0.27 * s, 0, 1.55); braco.rotation_euler = (math.pi, 0.12 * s, 0)
    cab = esfera((0, 0, 1.86), 0.14, pele, seg=24, aneis=12); cab.parent = raiz
    return raiz, cab

def cena7():  # África: seca e fartura -> cérebro
    mundo((0.45, 0.72, 1.0), 1.0)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=140, y_subdivisions=140, size=80, location=(0, 14, 0)); ch = bpy.context.object
    ch.data.materials.append(mat_pbr("terra", (0.32, 0.17, 0.07), rug=0.95)); deslocar(ch, 0.9, 1.6); liso(ch)
    lago = disco((0, 7, 0.2), 5.0, mat_pbr("agua", (0.02, 0.14, 0.3), rug=0.04), seg=64)
    anim(lago, "scale", lambda t: (lerp(0.25, 1.15, 0.5 + 0.5 * math.sin(2 * math.pi * (t * 1.5) - 1.2)),) * 2 + (1,), 40)
    rnd = random.Random(3)
    for i in range(9):
        x = rnd.uniform(-9, 9); y = rnd.uniform(11, 26); h = rnd.uniform(3.5, 5.0)
        lathe([(0.001, 0), (0.17, 0.0), (0.12, h * 0.6), (0.1, h)], mat_pbr("tronco", (0.07, 0.04, 0.02), rug=0.9), seg=10).location = (x, y, 0.1)
        esfera((x, y, h + 0.25), 2.3, mat_pbr("copa", (0.07, 0.13, 0.02), rug=0.9), seg=20, aneis=10, escala=(1.0, 1.0, 0.22))
    hom, cab = hominideo((-1.5, 3.2, 0.3), 1.15)
    anim(hom, "rotation_euler", lambda t: (0, 0, 0.8 + 0.1 * math.sin(6 * t)), 10)
    casca = membrana_esf((0, 0, 1.86), 0.19, CIANO, forca=9.0, miolo=0.6, seg=24); casca.parent = hom
    cer = esfera((0, 0, 1.87), 0.13, mat_brilho("cer", (0.3, 0.9, 1.0), 7), seg=20, aneis=10); cer.parent = hom; deslocar(cer, 0.025, 0.05, 3)
    visivel(cab, [(0.0, 0.55)]); anim(casca, "scale", lambda t: (0.001 + ease((t - 0.55) / 0.12) * lerp(1.0, 1.5, ease((t - 0.6) / 0.4)),) * 3, 12)
    anim(cer, "scale", lambda t: (0.001 + ease((t - 0.56) / 0.1) * lerp(0.8, 1.7, ease((t - 0.6) / 0.4)),) * 3, 12)
    s = sol((0.5, 0.4, -0.6), 4.0, (1.0, 0.72, 0.45))
    anim(s.data, "energy", lambda t: lerp(5.0, 2.0, 0.5 + 0.5 * math.sin(2 * math.pi * 1.5 * t)), 30)
    cam, al = camera((1.0, -3.0, 2.0), (-0.3, 6.5, 1.6))
    anim(cam, "location", lambda t: vlerp((1.0, -3.0, 2.0), (-1.5, 1.3, 2.55), ease((t - 0.45) / 0.55)) if t > 0.45 else vlerp((2.5, -3.5, 2.2), (1.0, -3.0, 2.0), ease(t / 0.45)), 14)
    anim(al, "location", lambda t: vlerp((-0.3, 6.5, 1.6), (-1.5, 3.2, 2.44), ease((t - 0.45) / 0.55)), 10)

def cena8():  # Terra vira um pontinho: universo vazio
    mundo((0.0005, 0.0008, 0.002), 1.0, estrelas=7.0, esc=110)
    ter = ico((0, 0, 0), 1.0, mat_planeta("terra"), sub=5); anim(ter, "rotation_euler", lambda t: (0.4, 0, 3 * t), 6)
    nuv = ico((0, 0, 0), 1.025, mat_nuvens("nuv"), sub=5); anim(nuv, "rotation_euler", lambda t: (0.4, 0, 3.4 * t), 6)
    ico((0, 0, 0), 1.07, mat_membrana("atmT", (0.2, 0.55, 1.0), 6.0, 0.08, 0.15), sub=4)
    sol((0.7, 0.8, -0.3), 4.5, (1.0, 0.95, 0.9)); sol((-0.6, 0.3, -0.2), 0.4, (0.3, 0.5, 1.0))
    rnd = random.Random(8)
    for i in range(240):
        d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
        if d.length < 0.05: continue
        p = d.normalized() * rnd.uniform(30, 150); r = rnd.uniform(0.15, 0.55)
        s = esfera(tuple(p), r, mat_brilho("est", (0.85, 0.92, 1.0) if i % 3 else (1.0, 0.8, 0.5), 10), seg=8, aneis=4)
        anim(s, "scale", lambda t: (1 - ease((t - 0.62) / 0.3) + 0.001,) * 3, 6)
    d0, d1 = 3.2, 95.0
    cam, al = camera((0, -d0, 0.2), (0, 0, 0))
    anim(cam, "location", lambda t: (0.0, -d0 * (d1 / d0) ** ease(t), 0.2 + 3.0 * ease(t)), 16)

def cena9():  # DNA girando: "próxima build carregando"
    mundo((0.002, 0.008, 0.028), 1.0, estrelas=2.5, esc=90)
    raiz = vazio((0, 0, 0)); raiz.rotation_euler = (0.25, 0.2, 0)
    ma = mat_brilho("fa", CIANO, 6.0); mb = mat_brilho("fb", AZUL, 6.0); mr = mat_brilho("rung", (0.7, 0.9, 1.0), 2.5)
    n = 64
    for i in range(n):
        z = -5.0 + 10.0 * i / (n - 1); a = i * 0.30
        p1 = (1.15 * math.cos(a), 1.15 * math.sin(a), z); p2 = (-p1[0], -p1[1], z)
        esfera(p1, 0.17, ma, seg=12, aneis=6).parent = raiz; esfera(p2, 0.17, mb, seg=12, aneis=6).parent = raiz
        if i % 2 == 0: cilindro_entre(p1, p2, 0.035, mr).parent = raiz
    anim(raiz, "rotation_euler", lambda t: (0.25, 0.2, 2 * math.pi * 0.7 * t), 10)
    cam, al = camera((0, -12.5, 0), (0, 0, 0))
    anim(cam, "location", lambda t: (0, lerp(-13.5, -12.0, t), 0), 4)
    sol((0.3, 0.8, -0.4), 0.7, (0.6, 0.8, 1.0))

CENAS = {1: cena1, 2: cena2, 3: cena3, 4: cena4, 5: cena5, 6: cena6, 7: cena7, 8: cena8, 9: cena9}

# ───────────────────────── render ─────────────────────────
def configurar(sc):
    sc.render.engine = 'CYCLES'
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = P.w, P.h, 100
    sc.render.fps = P.fps; sc.frame_start, sc.frame_end = 1, P.n
    sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGB'
    cy = sc.cycles; cy.samples = P.amostras; cy.use_adaptive_sampling = True; cy.adaptive_threshold = 0.03
    try: cy.adaptive_min_samples = 4
    except Exception: pass
    cy.use_denoising = True
    cy.max_bounces = 4; cy.diffuse_bounces = 2; cy.glossy_bounces = 2; cy.transmission_bounces = 4
    cy.transparent_max_bounces = 12; cy.volume_bounces = 0
    cy.caustics_reflective = False; cy.caustics_refractive = False; cy.sample_clamp_indirect = 4.0
    sc.render.use_persistent_data = True
    tipo = 'CPU'
    if not P.cpu:
        try:
            cp = bpy.context.preferences.addons['cycles'].preferences
            for cand in ('OPTIX', 'CUDA'):
                try:
                    cp.compute_device_type = cand; cp.get_devices(); uso = False
                    for d in cp.devices:
                        d.use = (d.type != 'CPU'); uso = uso or d.use
                    if uso: tipo = cand; break
                except Exception as e:
                    print("gpu", cand, "falhou:", e)
        except Exception as e:
            print("sem addon cycles:", e)
    cy.device = 'GPU' if tipo != 'CPU' else 'CPU'
    # OptiX denoising can fail on some Colab GPU runtimes; keep GPU rendering but use OIDN.
    try: cy.denoiser = 'OPENIMAGEDENOISE'
    except Exception: pass
    try: sc.view_settings.view_transform = 'Standard'
    except Exception: pass
    try: sc.view_settings.look = 'None'
    except Exception: pass
    print("DISPOSITIVO", cy.device, tipo, flush=True)

def principal():
    global P
    P = parse()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    configurar(sc)
    CENAS[P.cena]()
    if P.cena not in (8, 9): sol((0.4, 0.5, -0.8), 3.0, (1.0, 0.97, 0.9))
    brilho(sc)
    os.makedirs(P.out, exist_ok=True)
    if P.frames: lista = [int(x) for x in P.frames.split(",") if x]
    else: lista = list(range(max(1, P.ini), (P.fim or P.n) + 1))
    for f in lista:
        arq = os.path.join(P.out, "%04d.png" % f)
        if os.path.exists(arq) and not P.frames: continue
        t0 = time.time(); sc.frame_set(f); sc.render.filepath = arq
        bpy.ops.render.render(write_still=True)
        print("TEMPO_FRAME %d %.2f" % (f, time.time() - t0), flush=True)
    print("CENA_OK", P.cena, flush=True)

if __name__ == "__main__":
    principal()