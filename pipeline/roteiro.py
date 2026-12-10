# -*- coding: utf-8 -*-
# Roteiro no estilo do canal: frases curtas, zoeira, palavra-chave entre *asteriscos* (fica amarela na legenda).
TOGGLES = [("MEMBRANA", 3), ("METABOLISMO", 4), ("MITOCÔNDRIA", 5), ("MULTICELULAR", 6), ("CÉREBRO", 7)]  # (nome, cena em que liga)
CENAS = [
 dict(id=1, texto="Como era o jogo *antes* da primeira Build? *Lava*, pedra e meteoro. Zero vida.",
      nome="??????", lv="LV.??", era="???", ini=4.5e9, fim=4.2e9, banner=None,
      chat=[("[SERVIDOR] 4.812 REPORTS: MAPA VAZIO", "r"), ("METEORO_01: ATUALIZAÇÃO NOVA LIBERADA", "w"), ("LAVA_01: CADÊ O JOGADOR??", "w")]),
 dict(id=2, texto="Aí veio a *sopa*. Raio, vulcão e molécula boiando: a teoria de Oparin e Haldane. Os meteoros ainda entregavam aminoácido e açúcar de brinde. Isso não é vida, é *ingrediente*.",
      nome="SOPA", lv="LV.1", era="HADEANO", ini=4.2e9, fim=3.9e9, banner=("SOPA PRIMORDIAL", "INGREDIENTES, AINDA SEM VIDA")),
 dict(id=3, texto="Gota de gordura virou *bolha*: a protocélula. Ela *capturava* molécula perdida.",
      nome="PROTOCÉLULA", lv="LV.2", era="ARQUEANO", ini=3.9e9, fim=3.8e9, banner=("PROTOCÉLULA", "BOLHA DE GORDURA COM MOLÉCULA DENTRO")),
 dict(id=4, texto="Quando a bolha aprendeu a *comer* e se *copiar*, nasceu a primeira célula.",
      nome="CÉLULA", lv="LV.3", era="ARQUEANO", ini=3.8e9, fim=3.5e9, banner=("PRIMEIRA CÉLULA", "ANCESTRAL DE TODO MUNDO"),
      dica="UMA CÉLULA VAI ENGOLIR OUTRA… E DAR ERRADO."),
 dict(id=5, texto="Dois bilhões de anos atrás, uma célula tentou *engolir* outra e *engasgou*. A engasgada virou a usina de energia: a *mitocôndria*.",
      nome="EUCARIOTO", lv="LV.4", era="PROTEROZOICO", ini=2.0e9, fim=1.8e9, banner=("EUCARIOTO", "A CÉLULA QUE ENGASGOU"),
      dica="AS CÉLULAS VÃO DECIDIR FICAR JUNTAS."),
 dict(id=6, texto="Depois as células se *juntaram*. Virou corpo, virou *animal*.",
      nome="COLÔNIA", lv="LV.5", era="PROTEROZOICO", ini=1.0e9, fim=5.5e8, banner=("COLÔNIA", "PARENTE ANTIGO DOS ANIMAIS"),
      dica="UM CLIMA INSTÁVEL VAI PREMIAR QUEM SE ADAPTA."),
 dict(id=7, texto="Na África o clima era uma *desgraça*: seca, fartura, seca. Quem adaptava rápido sobrevivia, e o *cérebro* cresceu.",
      nome="HOMININO", lv="LV.6", era="PLEISTOCENO", ini=2.0e6, fim=3.0e5, banner=("HOMININO", "PARENTE ANTIGO DE VOCÊ")),
 dict(id=8, texto="Então por que o universo parece tão *vazio*? Comenta aí.",
      nome="TERRA", lv="LV.7", era="HOLOCENO", ini=0, fim=0, banner=None,
      chat=[("[SERVIDOR] 0 JOGADORES ENCONTRADOS", "r"), ("ALIEN_01: ALGUÉM AÍ??", "w"), ("TERRA_01: SERÁ QUE SOMOS OS ÚNICOS?", "w"), ("[SERVIDOR] COMENTE SUA TEORIA", "r")]),
 dict(id=9, texto="Se inscreve que a próxima *Build* já tá carregando.",
      nome="PRÓXIMA BUILD", lv="LV.??", era="CARREGANDO", ini=0, fim=0, banner=None),
]
# barras e porcentagem do painel "CRIAR BUILD" (0..1) ao FIM de cada cena
STATS = {
 "HP":      [0.10, 0.18, 0.28, 0.40, 0.58, 0.72, 0.90, 0.90, 0.90],
 "ARM":     [0.00, 0.05, 0.20, 0.30, 0.55, 0.65, 0.75, 0.75, 0.75],
 "TAMANHO": [0.00, 0.01, 0.02, 0.04, 0.12, 0.30, 1.00, 1.00, 1.00],
}
def texto_elevenlabs():
    return "\n\n".join(c["texto"].replace("*", "") for c in CENAS)
if __name__ == "__main__":
    t = texto_elevenlabs(); print(t); print("\nPALAVRAS:", len(t.split()))