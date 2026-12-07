import os
import re
import asyncio
import zipfile
from datetime import datetime
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import yt_dlp
import edge_tts
from pydub import AudioSegment

app = Flask(__name__)
CORS(app)

def limpar_titulo(titulo):
    sujeiras = [
        r'\(Official Video\)', r'\[Official Video\]', r'\(Clipe Oficial\)',
        r'\[Clipe Oficial\]', r'\(Vídeo Oficial\)', r'\[Vídeo Oficial\]',
        r'\(Audio Oficial\)', r'\[Audio Oficial\]', r'\(Lyric Video\)',
        r'\(Ao Vivo\)', r'\[Ao Vivo\]', r'\b4K\b', r'\bHD\b', r'\b1080p\b'
    ]
    limpo = titulo
    for padrao in sujeiras:
        limpo = re.sub(padrao, '', limpo, flags=re.IGNORECASE)
    limpo = limpo.replace('–', '-').replace('—', '-')
    return re.sub(r'\s+', ' ', limpo).strip()

@app.route('/locucao', methods=['POST'])
def gerar_locucao():
    data = request.json or {}
    texto = data.get('texto', '')
    voz = data.get('voz', 'pt-BR-AntonioNeural')
    velocidade = data.get('velocidade', '+0%')
    output_path = '/tmp/locucao_radio.mp3'
    
    async def _gerar():
        communicate = edge_tts.Communicate(texto, voz, rate=velocidade)
        await communicate.save(output_path)
        
    try:
        asyncio.run(_gerar())
        return send_file(output_path, mimetype='audio/mpeg', as_attachment=True, download_name='locucao.mp3')
    except Exception as e:
        return jsonify({"erro": str(e)}), 500

@app.route('/lote-locucao', methods=['POST'])
def gerar_lote_locucao():
    data = request.json or {}
    itens = data.get('itens', [])
    voz = data.get('voz', 'pt-BR-AntonioNeural')
    velocidade = data.get('velocidade', '+0%')
    
    output_dir = '/tmp/lote_locucoes'
    os.makedirs(output_dir, exist_ok=True)
    
    for f in os.listdir(output_dir):
        try:
            os.remove(os.path.join(output_dir, f))
        except:
            pass

    ano_atual = datetime.now().year
    arquivos_gerados = []

    async def _gerar_item(texto, caminho_saida):
        communicate = edge_tts.Communicate(texto, voz, rate=velocidade)
        await communicate.save(caminho_saida)

    for item in itens:
        raw_data = item.get('data', '01/01')
        texto = item.get('texto', '')
        if not texto:
            continue
            
        match = re.search(r'(\d{1,2})[/\.-](\d{1,2})', raw_data)
        if match:
            dia, mes = match.groups()
            nome_arquivo = f"{ano_atual}.{int(mes):02d}.{int(dia):02d}.mp3"
        else:
            nome_arquivo = f"{ano_atual}.01.01.mp3"

        caminho_mp3 = os.path.join(output_dir, nome_arquivo)
        try:
            asyncio.run(_gerar_item(texto, caminho_mp3))
            if os.path.exists(caminho_mp3):
                arquivos_gerados.append(caminho_mp3)
        except Exception as e:
            print(f"Erro no lote: {e}")

    if not arquivos_gerados:
        return jsonify({"erro": "Nenhum áudio gerado no lote."}), 400

    zip_path = '/tmp/lote_locucoes.zip'
    with zipfile.ZipFile(zip_path, 'w') as zipf:
        for file in arquivos_gerados:
            if os.path.exists(file):
                zipf.write(file, os.path.basename(file))
            
    return send_file(zip_path, as_attachment=True, download_name='locucoes_lote.zip')

@app.route('/ducking', methods=['POST'])
def processar_ducking():
    try:
        voz_file = request.files.get('voz')
        trilha_file = request.files.get('trilha')
        intro_seg = float(request.form.get('intro', 3.0))
        outro_seg = float(request.form.get('outro', 3.0))
        
        if not voz_file or not trilha_file:
            return jsonify({"erro": "Arquivos obrigatórios."}), 400

        path_voz = '/tmp/voz_temp.mp3'
        path_trilha = '/tmp/trilha_temp.mp3'
        voz_file.save(path_voz)
        trilha_file.save(path_trilha)

        voz = AudioSegment.from_file(path_voz)
        trilha = AudioSegment.from_file(path_trilha)

        duracao_voz = len(voz)
        tempo_total_desejado = duracao_voz + int((intro_seg + outro_seg) * 1000)
        
        if len(trilha) < tempo_total_desejado:
            vezes = (tempo_total_desejado // len(trilha)) + 1
            trilha = trilha * vezes
            
        trilha = trilha[:tempo_total_desejado]
        intro_ms = int(intro_seg * 1000)
        outro_ms = int(outro_seg * 1000)
        
        trilha_inicio = trilha[:intro_ms]
        trilha_meio = trilha[intro_ms : len(trilha) - outro_ms] - 15
        trilha_fim = trilha[len(trilha) - outro_ms:]

        trilha_ducked = trilha_inicio + trilha_meio + trilha_fim
        voz_posicionada = AudioSegment.silent(duration=intro_ms) + voz
        
        if len(voz_posicionada) < len(trilha_ducked):
            voz_posicionada = voz_posicionada + AudioSegment.silent(duration=len(trilha_ducked) - len(voz_posicionada))
        else:
            trilha_ducked = trilha_ducked + AudioSegment.silent(duration=len(voz_posicionada) - len(trilha_ducked))

        mix = trilha_ducked.overlay(voz_posicionada)
        output_final = '/tmp/final_ducking.mp3'
        mix.export(output_final, format='mp3', bitrate='320k')

        return send_file(output_final, mimetype='audio/mpeg', as_attachment=True, download_name='mix.mp3')
    except Exception as e:
        return jsonify({"erro": str(e)}), 500

@app.route('/analisar', methods=['POST'])
def analisar_faixas():
    data = request.json or {}
    texto_entrada = data.get('entrada', '')
    linhas = [l.strip() for l in texto_entrada.split('\n') if l.strip()]
    
    faixas_extraidas = []
    for linha in linhas:
        if linha.startswith('http'):
            try:
                ydl_opts = {'extract_flat': True, 'quiet': True}
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(linha, download=False)
                    if 'entries' in info:
                        for entry in info['entries']:
                            if entry and entry.get('title'):
                                faixas_extraidas.append(limpar_titulo(entry['title']))
            except:
                pass
        else:
            faixas_extraidas.append(limpar_titulo(linha))
            
    faixas_unicas = list(dict.fromkeys([f for f in faixas_extraidas if f]))
    return jsonify({"faixas": faixas_unicas})

@app.route('/baixar', methods=['POST'])
def baixar_musicas():
    data = request.json or {}
    lista_musicas = data.get('musicas', []) or data.get('tracks', [])
    if not lista_musicas and isinstance(data, list):
        lista_musicas = data
        
    output_dir = '/tmp/downloads'
    os.makedirs(output_dir, exist_ok=True)
    
    for f in os.listdir(output_dir):
        try:
            os.remove(os.path.join(output_dir, f))
        except:
            pass
            
    baixados = []
    for musica in lista_musicas:
        if not musica:
            continue
        if isinstance(musica, dict):
            artista = musica.get('artista', '')
            nome_musica = musica.get('musica', '')
            termo = f"{nome_musica} {artista}".replace(',', '').strip()
            nome_original = f"{artista} - {nome_musica}" if artista else nome_musica
        else:
            termo = str(musica).replace(',', '').strip()
            nome_original = termo
            
        if not termo:
            continue

        nome_seguro = re.sub(r'[\\/*?:"<>|]', '-', nome_original)
        final_name = os.path.join(output_dir, f"{nome_seguro}.mp3")
        
        ydl_opts = {
            'format': 'bestaudio/best',
            'outtmpl': os.path.join(output_dir, '%(id)s.%(ext)s'),
            'postprocessors': [{'key': 'FFmpegExtractAudio', 'preferredcodec': 'mp3', 'preferredquality': '320'}],
            'noplaylist': True,
            'quiet': True,
            'ignoreerrors': True
        }
        
        baixou = False
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(f"ytsearch1:{termo}", download=True)
                if info and 'entries' in info and info['entries']:
                    info = info['entries'][0]
                if info and 'id' in info:
                    vid = info['id']
                    mp3_f = os.path.join(output_dir, f"{vid}.mp3")
                    if os.path.exists(mp3_f):
                        os.rename(mp3_f, final_name)
                        baixados.append(final_name)
                        baixou = True
                    else:
                        for arq in os.listdir(output_dir):
                            if arq.startswith(vid) and arq.endswith('.mp3'):
                                os.rename(os.path.join(output_dir, arq), final_name)
                                baixados.append(final_name)
                                baixou = True
                                break
        except:
            pass

        if not baixou:
            try:
                texto_aviso = f"Atenção: A música {nome_original} está indisponível para download automático no momento."
                temp_tts = os.path.join(output_dir, "temp_aviso.mp3")
                
                async def _gerar_aviso():
                    communicate = edge_tts.Communicate(texto_aviso, "pt-BR-AntonioNeural")
                    await communicate.save(temp_tts)
                
                asyncio.run(_gerar_aviso())
                
                if os.path.exists(temp_tts):
                    os.rename(temp_tts, final_name)
                    baixados.append(final_name)
            except Exception as e:
                print(f"Erro no fallback TTS: {e}")

    if not baixados:
        return jsonify({"erro": "Erro ao gerar pacote de músicas."}), 400

    zip_path = '/tmp/musicas_radio.zip'
    with zipfile.ZipFile(zip_path, 'w') as zipf:
        for file in baixados:
            if os.path.exists(file) and os.path.getsize(file) > 0:
                zipf.write(file, os.path.basename(file))
            
    return send_file(zip_path, as_attachment=True, download_name='pacote.zip')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=10000)
