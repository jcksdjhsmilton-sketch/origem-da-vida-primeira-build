# -*- coding: utf-8 -*-
# HUD de jogo em AZUL (estilo do vídeo de exemplo): caixa nome/LV/HP/ARM, ERA, chat do servidor,
# NOVA BUILD REGISTRADA, CRIAR BUILD (ON/OFF), DICA x/3, linha do tempo e legendas pixel com palavra-chave amarela.
import math, os, bisect
from PIL import Image, ImageDraw, ImageFont

AZUL = (46, 155, 255); CIANO = (92, 225, 255); NAVY = (6, 18, 44); BRANCO = (240, 248, 255)
AZ_ESC = (20, 60, 120); AMARELO = (255, 214, 60); VERMELHO = (255, 95, 95); CINZA = (150, 175, 210)

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def ease(t): t = clamp(t); return t * t * (3 - 2 * t)
def lerp(a, b, t): return a + (b - a) * t

def fmt_idade(a):
    if a <= 0: return "HOJE"
    if a >= 1e9:
        s = ("%.1f" % (a / 1e9)).replace(".", ",").replace(",0", "")
        return "HÁ ~%s %s DE ANOS" % (s, "BILHÃO" if s == "1" else "BILHÕES")
    if a >= 1e6:
        v = a / 1e6; s = ("%.0f" % v) if v >= 10 else ("%.1f" % v).replace(".", ",").replace(",0", "")
        return "HÁ ~%s %s DE ANOS" % (s, "MILHÃO" if s == "1" else "MILHÕES")
    return "HÁ ~%d MIL ANOS" % round(a / 1e3)

class HUD:
    def __init__(self, cenas, stats, tempos, W=1080, H=1920, fonte_dir=".", legendas=True, toggles=None):
        self.cenas, self.stats, self.T = cenas, stats, tempos
        self.W, self.H = W, H; self.s = W / 1080.0; self.fonte_dir = fonte_dir; self.legendas = legendas
        self.TOGG = toggles or []
        self.fps = tempos["fps"]; self.total = tempos["total_frames"]
        self.f0 = [c["f0"] for c in tempos["cenas"]]; self.f1 = [c["f1"] for c in tempos["cenas"]]
        self.fontes = {}; self.cache = {}
        self.palavras = tempos["palavras"]; self._chunks()
        self.botao = self._botao()
        self.ids_dica = [c["id"] for c in cenas if c.get("dica")]

    # ───── fontes / medidas
    def F(self, tam, forte=True, pixel=False):
        k = (int(tam * self.s), forte, pixel)
        if k not in self.fontes:
            cand = []
            if pixel: cand.append(os.path.join(self.fonte_dir, "PressStart2P-Regular.ttf"))
            cand += [os.path.join(self.fonte_dir, "Rajdhani-Bold.ttf" if forte else "Rajdhani-Medium.ttf"),
                     "/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
            f = None
            for c in cand:
                try: f = ImageFont.truetype(c, k[0]); break
                except Exception: pass
            self.fontes[k] = f or ImageFont.load_default()
        return self.fontes[k]

    def sc(self, v): return int(round(v * self.s))
    def larg(self, t, tam, forte=True, pixel=False): return self.F(tam, forte, pixel).getlength(t) / self.s
    def fit(self, t, tam, maxw, forte=True, pixel=False):
        while tam > 12 and self.larg(t, tam, forte, pixel) > maxw: tam -= 2
        return tam

    def painel(self, d, xy, raio=10, alfa=185, borda=AZUL, larg=3):
        d.rounded_rectangle([self.sc(v) for v in xy], self.sc(raio), fill=NAVY + (int(alfa),), outline=borda + (235,), width=self.sc(larg))

    def texto(self, d, xy, t, tam, cor=BRANCO, forte=True, alfa=255, ancora="la", pixel=False):
        d.text((self.sc(xy[0]), self.sc(xy[1])), t, font=self.F(tam, forte, pixel), fill=cor + (int(alfa),), anchor=ancora)

    def camada(self, ov, fn, alfa=1.0):
        """Desenha numa camada própria e aplica transparência geral (para fade)."""
        if alfa <= 0.01: return
        lay = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0)); fn(ImageDraw.Draw(lay))
        if alfa < 0.99: lay.putalpha(lay.getchannel("A").point(lambda v: int(v * alfa)))
        ov.alpha_composite(lay)

    def cena_de(self, g):
        for i in range(len(self.f0)):
            if g < self.f1[i]: return i
        return len(self.f0) - 1

    # ───── botão de inscrição (cena final)
    def _botao(self):
        w, h = self.sc(700), self.sc(170); ox = oy = self.sc(30)
        im = Image.new("RGBA", (w + 2 * ox, h + 2 * oy), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle([ox, oy, ox + w, oy + h], self.sc(24), fill=(24, 110, 235, 255), outline=BRANCO + (255,), width=self.sc(6))
        t = "INSCREVA-SE"; f = self.F(self.fit(t, 84, 440)); bb = d.textbbox((0, 0), t, font=f)
        d.text((ox + self.sc(175) + (w - self.sc(195) - (bb[2] - bb[0])) / 2, oy + (h - (bb[3] - bb[1])) / 2 - bb[1]), t, font=f, fill=BRANCO)
        cx, cy = ox + self.sc(95), oy + h // 2
        d.pieslice([cx - self.sc(34), cy - self.sc(40), cx + self.sc(34), cy + self.sc(30)], 180, 360, fill=BRANCO)
        d.rectangle([cx - self.sc(34), cy - self.sc(10), cx + self.sc(34), cy + self.sc(22)], fill=BRANCO)
        d.rounded_rectangle([cx - self.sc(44), cy + self.sc(18), cx + self.sc(44), cy + self.sc(32)], self.sc(6), fill=BRANCO)
        d.ellipse([cx - self.sc(12), cy + self.sc(34), cx + self.sc(12), cy + self.sc(56)], fill=BRANCO)
        return im

    # ───── legendas (fonte pixel, palavra-chave amarela)
    def _chunks(self):
        pal = self.palavras; self.ch = []; i = 0
        while i < len(pal):
            j = i; n = 0
            while j < len(pal):
                n += len(pal[j][0].replace("*", "")) + 1; j += 1
                fim = pal[j - 1][0].replace("*", "")[-1:]
                if n >= 17 or (j - i) >= 4 or fim in ".?!:;,": break
            self.ch.append((i, j)); i = j
        self.ch_ini = [pal[a][1] for a, b in self.ch]

    def _caption(self, ci):
        if ci in self.cache: return self.cache[ci]
        a, b = self.ch[ci]; pal = [p[0] for p in self.palavras[a:b]]
        limpa = [p.replace("*", "").upper() for p in pal]; dest = ["*" in p for p in pal]
        tam = self.fit(" ".join(limpa), 58, 900, True, True); f = self.F(tam, True, True)
        tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10))); esp = self.sc(tam * 0.9)
        larg = [tmp.textlength(p, font=f) for p in limpa]; tot = sum(larg) + esp * (len(limpa) - 1)
        im = Image.new("RGBA", (self.W, self.sc(tam * 1.9)), (0, 0, 0, 0)); d = ImageDraw.Draw(im); x = (self.W - tot) / 2
        for p, lw, dz in zip(limpa, larg, dest):
            d.text((x, self.sc(tam * 0.4)), p, font=f, fill=(AMARELO if dz else BRANCO) + (255,), stroke_width=self.sc(max(4, tam * 0.14)), stroke_fill=(0, 0, 0, 255)); x += lw + esp
        self.cache[ci] = im; return im

    def legenda(self, ov, t):
        k = bisect.bisect_right(self.ch_ini, t - 0.04) - 1
        if k < 0: return
        a, b = self.ch[k]; fim = self.palavras[b - 1][2] + 0.18
        if t > fim and (k + 1 >= len(self.ch) or t < self.ch_ini[k + 1] - 0.04): return
        ov.alpha_composite(self._caption(k), (0, self.sc(1150)))

    # ───── blocos do HUD
    def barra(self, d, x0, y, x1, v, cor=AZUL, h=14):
        d.rectangle([self.sc(x0), self.sc(y), self.sc(x1), self.sc(y + h)], fill=(10, 25, 60, 255))
        d.rectangle([self.sc(x0), self.sc(y), self.sc(x0 + (x1 - x0) * clamp(v)), self.sc(y + h)], fill=cor + (255,))

    def caixa_nome(self, d, c, i, seg):
        x0, y0, w = 48, 48, 400
        self.painel(d, (x0, y0, x0 + w, y0 + 128))
        self.texto(d, (x0 + 16, y0 + 8), c["nome"], self.fit(c["nome"], 30, 250), BRANCO)
        self.texto(d, (x0 + w - 16, y0 + 12), c["lv"], 26, CIANO, True, 255, "ra")
        for r, (rot, ch) in enumerate((("HP", "HP"), ("ARM", "ARM"))):
            vals = self.stats[ch]; v0 = vals[i - 1] if i > 0 else 0.0; v = lerp(v0, vals[i], ease(seg / 1.2)); y = y0 + 54 + 32 * r
            self.texto(d, (x0 + 16, y - 2), rot, 20, CINZA, False); self.barra(d, x0 + 84, y + 4, x0 + w - 16, v, AZUL if r == 0 else CIANO, 14)

    def caixa_era(self, d, c):
        t = "ERA: " + c["era"]; self.painel(d, (600, 48, 1032, 108))
        self.texto(d, (816, 60), t, self.fit(t, 30, 400), BRANCO, True, 255, "ma")

    def f_chat(self, d, c, seg):
        linhas = c["chat"]; h = 64 + 40 * len(linhas)
        self.painel(d, (48, 200, 1032, 200 + h))
        self.texto(d, (68, 212), "CHAT DO SERVIDOR", 22, CINZA); self.texto(d, (1012, 212), "x", 22, CINZA, True, 255, "ra")
        for k, (tx, cor) in enumerate(linhas):
            if seg > 0.35 + 0.9 * k:
                self.texto(d, (68, 252 + 40 * k), tx, self.fit(tx, 28, 940), VERMELHO if cor == "r" else BRANCO)

    def f_banner(self, d, c):
        nome, sub = c["banner"]; self.painel(d, (48, 200, 1032, 400))
        self.texto(d, (540, 222), "NOVA BUILD REGISTRADA", 22, CINZA, False, 255, "ma")
        self.texto(d, (540, 268), nome, self.fit(nome, 72, 900), BRANCO, True, 255, "ma")
        self.texto(d, (540, 350), sub, self.fit(sub, 26, 900), AMARELO, True, 255, "ma")

    def f_build(self, d, i, c, seg):
        toggles = self.TOGG; n = len(toggles); h = 62 + 36 * 2 + 14 + 38 * n
        self.painel(d, (48, 200, 600, 200 + h))
        self.texto(d, (68, 210), "CRIAR BUILD // VIDA", 22, CIANO)
        self.texto(d, (68, 248), "BASE:", 22, CINZA, False); self.texto(d, (580, 248), "MOLÉCULAS", 22, BRANCO, True, 255, "ra")
        tv = self.stats["TAMANHO"]; v0 = tv[i - 1] if i > 0 else 0.0; v = lerp(v0, tv[i], ease((seg - 3.0) / 1.5))
        self.texto(d, (68, 284), "TAMANHO", 22, CINZA, False); self.barra(d, 200, 290, 480, v, AZUL, 14)
        self.texto(d, (580, 284), "%d%%" % round(100 * v), 22, BRANCO, True, 255, "ra")
        for k, (nome, cid) in enumerate(toggles):
            y = 330 + 38 * k; on = c["id"] > cid or (c["id"] == cid and seg > 4.2)
            self.texto(d, (68, y), nome, 24, BRANCO)
            for bx, rot, ativo in ((470, "ON", on), (530, "OFF", not on)):
                d.rounded_rectangle([self.sc(bx), self.sc(y), self.sc(bx + 52), self.sc(y + 28)], self.sc(6), fill=(AZUL if ativo and rot == "ON" else (12, 30, 70)) + (255,), outline=AZUL + (255,), width=self.sc(2))
                self.texto(d, (bx + 26, y + 3), rot, 18, BRANCO if ativo else CINZA, True, 255, "ma")

    def f_dica(self, d, c):
        k = self.ids_dica.index(c["id"]) + 1; self.painel(d, (48, 640, 1032, 790))
        self.texto(d, (68, 654), "O QUE ELE VAI VIRAR???", 26, CIANO); self.texto(d, (1012, 654), "DICA %d/3" % k, 26, AMARELO, True, 255, "ra")
        for q in range(3):
            d.rectangle([self.sc(68 + 34 * q), self.sc(696), self.sc(92 + 34 * q), self.sc(720)], fill=(AZUL if q < k else (12, 30, 70)) + (255,), outline=AZUL + (255,), width=self.sc(2))
        self.texto(d, (68, 740), c["dica"], self.fit(c["dica"], 32, 940), BRANCO)

    def timeline(self, d, i, lt, c):
        n = len(self.cenas); x0, x1, y = 90, 990, 1560
        a0, a1 = c["ini"], c["fim"]
        a = 0 if (a0 <= 0 or a1 <= 0) else math.exp(lerp(math.log(a0), math.log(a1), ease(lt)))
        self.texto(d, (540, y - 52), fmt_idade(a), 24, CIANO, True, 255, "ma")
        d.line([(self.sc(x0), self.sc(y)), (self.sc(x1), self.sc(y))], fill=AZ_ESC + (255,), width=self.sc(6))
        px = x0 + (x1 - x0) * clamp((i + lt) / (n - 1))
        d.line([(self.sc(x0), self.sc(y)), (self.sc(px), self.sc(y))], fill=AZUL + (255,), width=self.sc(6))
        for k in range(n):
            x = x0 + (x1 - x0) * k / (n - 1); r = 13 if k == i else 8
            d.ellipse([self.sc(x - r), self.sc(y - r), self.sc(x + r), self.sc(y + r)], fill=(CIANO if k <= i else NAVY) + (255,), outline=AZUL + (255,), width=self.sc(3))

    def cta(self, ov, d, lt, seg):
        pop = ease(seg / 0.5); sobe = 1 + 0.10 * math.sin(clamp(seg / 0.5) * math.pi) * (1 if seg < 0.5 else 0)
        e = clamp(pop * (1 + 0.025 * math.sin(seg * 7)) * sobe, 0.01, 1.4)
        b = self.botao.resize((max(2, int(self.botao.width * e)), max(2, int(self.botao.height * e))), Image.LANCZOS)
        ov.alpha_composite(b, (int((self.W - b.width) / 2), self.sc(760) - b.height // 2))
        if seg > 0.6:
            al = ease((seg - 0.6) / 0.4); self.texto(d, (540, 880), "PRÓXIMA BUILD CARREGANDO...  %d%%" % int(100 * ease(lt)), 36, BRANCO, True, 255 * al, "ma")
            d.rectangle([self.sc(190), self.sc(940), self.sc(890), self.sc(962)], fill=(10, 30, 70, int(255 * al)))
            d.rectangle([self.sc(190), self.sc(940), self.sc(190 + 700 * ease(lt)), self.sc(962)], fill=AZUL + (int(255 * al),))

    def transicao(self, ov, g):
        for fb in self.f0[1:]:
            k = g - fb
            if 0 <= k <= 6:
                lay = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
                d.rectangle([0, 0, self.W, self.H], fill=(255, 255, 255, int(120 * (1 - k / 6.0)))); ov.alpha_composite(lay); return

    # ───── frame
    def desenhar(self, base, g):
        W, H = self.W, self.H
        if base.size != (W, H): base = base.resize((W, H), Image.LANCZOS)
        base = base.convert("RGBA")
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
        i = self.cena_de(g); c = self.cenas[i]; n = max(1, self.f1[i] - self.f0[i]); lt = clamp((g - self.f0[i]) / n)
        seg = (g - self.f0[i]) / self.fps; t = g / self.fps
        self.caixa_nome(d, c, i, seg); self.caixa_era(d, c)
        if c.get("chat"): self.camada(ov, lambda dd: self.f_chat(dd, c, seg), 1.0)
        if c.get("banner"): self.camada(ov, lambda dd: self.f_banner(dd, c), ease(seg / 0.25) * (1 - ease((seg - 2.8) / 0.4)))
        if 3 <= c["id"] <= 7 and seg >= 3.0:
            self.camada(ov, lambda dd: self.f_build(dd, i, c, seg), ease((seg - 3.0) / 0.4))
        if c.get("dica") and 0.52 < lt < 0.97:
            self.camada(ov, lambda dd: self.f_dica(dd, c), ease((lt - 0.52) / 0.06) * (1 - ease((lt - 0.93) / 0.04)))
        if c["id"] == 9: self.cta(ov, d, lt, seg)
        if self.legendas: self.legenda(ov, t)
        self.timeline(d, i, lt, c)
        self.transicao(ov, g)
        return Image.alpha_composite(base, ov).convert("RGB")