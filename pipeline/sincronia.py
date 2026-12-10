# -*- coding: utf-8 -*-
# Calcula em que frame cada cena começa/termina a partir da duração do áudio
# (e, se houver, dos tempos de cada palavra medidos pelo Whisper).
def calcular_tempos(cenas, dur_audio, fps=25, palavras_whisper=None, cauda=0.7, antecipar=0.12):
    textos = [c["texto"] for c in cenas]
    todas = [w for t in textos for w in t.split()]
    N = len(todas)
    # tempo de cada palavra do roteiro
    if palavras_whisper and len(palavras_whisper) >= 0.6 * N:
        M = len(palavras_whisper); pal = []
        for i, w in enumerate(todas):
            j = min(M - 1, int(round(i * M / float(N))))
            j2 = min(M - 1, int(round((i + 1) * M / float(N))) - 1) if i + 1 < N else M - 1
            j2 = max(j, j2)
            pal.append([w, float(palavras_whisper[j][1]), float(palavras_whisper[j2][2])])
    else:  # proporcional ao número de letras (+ pausa maior após pontuação)
        pesos = [len(w) + (4 if w[-1] in ".?!" else 2 if w[-1] in ",:;" else 0) for w in todas]
        tot = float(sum(pesos)); t = 0.15; falar = max(0.5, dur_audio - 0.35); pal = []
        for w, p in zip(todas, pesos):
            d = falar * p / tot; pal.append([w, t, t + d * 0.92]); t += d
    # fronteiras das cenas: início da 1ª palavra de cada cena
    ini_idx = []; k = 0
    for tx in textos: ini_idx.append(k); k += len(tx.split())
    total_s = dur_audio + cauda
    total_f = int(round(total_s * fps))
    f0 = [0]
    for idx in ini_idx[1:]:
        f0.append(int(round(max(0.0, pal[idx][1] - antecipar) * fps)))
    for i in range(1, len(f0)):  # mínimo de 12 frames por cena
        f0[i] = max(f0[i], f0[i - 1] + 12)
    f0 = [min(x, total_f - 12 * (len(f0) - i)) for i, x in enumerate(f0)]
    f1 = f0[1:] + [total_f]
    return {"fps": fps, "dur_audio": dur_audio, "total_frames": total_f,
            "cenas": [{"id": cenas[i]["id"], "f0": f0[i], "f1": f1[i], "n": f1[i] - f0[i]} for i in range(len(cenas))],
            "palavras": pal}