# Como era antes da primeira Build — pipeline de vídeo 3D

Pipeline derivado do notebook anexado, com o mesmo roteiro, cenas 3D procedurais, HUD/legendas e narração. O workflow do GitHub Actions prepara o áudio, faz um teste real de um frame e renderiza o restante em blocos independentes antes de montar o MP4.

## Qualidade e execução

A configuração solicitada é **máxima**: 1080×1920 (vertical), 25 fps e 48 samples do Cycles. Para contornar o erro do OptiX que ocorreu no Colab, os jobs usam CPU + OpenImageDenoise. Os runners padrão do GitHub não fornecem a GPU NVIDIA T4 que o notebook usava; por isso o render pode levar várias horas. Os blocos têm 30 frames e há um limite de seis horas por job hospedado; o teste inicial roda antes de iniciar a matriz para detectar falhas de ambiente.

No GitHub, abra **Actions → “Render máximo — origem da vida” → Run workflow**. Mantenha a transcrição por Whisper ativada para obter o melhor alinhamento da narração; desative-a apenas se preferir sincronização proporcional mais rápida. Quando todos os blocos passarem, o workflow publica o MP4 como artefato e em uma Release pública.

## Conteúdo público

Este repositório é público. O arquivo `audio/narracao.mp3`, o código e as Releases podem ser vistos e baixados por qualquer pessoa. O áudio foi incluído a pedido do proprietário do projeto. Não adicione tokens, senhas nem credenciais ao repositório.

## Arquivos

- `pipeline/roteiro.py`: roteiro, cenas, stats e toggles extraídos do notebook.
- `pipeline/sincronia.py`: alinhamento das cenas com a narração.
- `pipeline/cena3d.py`: cenas procedurais Blender; usa OpenImageDenoise no workflow para não depender do OptiX.
- `pipeline/hud.py`: HUD e legendas.
- `pipeline/prepare.py`: preparação do áudio e manifesto da matriz.
- `pipeline/render_chunk.py` / `pipeline/compose_chunk.py`: render Blender e composição dos blocos.
- `pipeline/finalize.py`: montagem, áudio e validação do MP4 final.
- `.github/workflows/render.yml`: execução manual, teste e publicação da Release.

## Reproduzir fora do GitHub Actions

Requer Blender 4.5.3, FFmpeg e as dependências em `pipeline/requirements.txt`. O renderizador de blocos recebe o nome de um segmento do manifesto preparado pelo workflow. No Actions, os temporários são mantidos como artefatos por um dia; o vídeo final fica no artefato por sete dias e na Release pública.
