import os
import re
import asyncio
import zipfile
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import yt_dlp
import edge_tts

app = Flask(__name__)
CORS(app)

def limpar_titulo(titulo):
    # Remove sujeiras comuns de vídeos do YouTube sem depender de API paga
    sujeiras = [
        r'\(Official Video\)', r'\[Official Video\]', r'\(Clipe Oficial\)',
        r'\[Clipe Oficial\]', r'\(Vídeo Oficial\)', r'\[Vídeo Oficial\]',
        r'\(Audio Oficial\)', r'\[Audio Oficial\]', r'\(Lyric Video\)',
        r'\(Ao Vivo\)', r'\[Ao Vivo\]', r'\b4K\b', r'\bHD\b', r'\b1080p\b'
    ]
    limpo = titulo
    for padrao in sujeiras:
        limpo = re.sub(padrao, '', limpo, flags=re.IGNORECASE)
    # Normaliza travessões diferentes para o padrão " - "
    limpo = limpo.replace('–', '-').replace('—', '-')
    return re.sub(r'\s+', ' ', limpo).strip()

@app.route('/locucao', methods=['POST'])
def gerar_locucao():
    data = request.json or {}
    texto = data.get('texto', '')
    velocidade = data.get('velocidade', '+0%')
    output_path = '/tmp/locucao_radio.mp3'
    
    async def _gerar():
        communicate = edge_tts.Communicate(texto, "pt-BR-AntonioNeural", rate=velocidade)
        await communicate.save(output_path)
        
    try:
        asyncio.run(_gerar())
        return send_file(output_path, mimetype='audio/mpeg', as_attachment=True, download_name='locucao.mp3')
    except Exception as e:
        return jsonify({"erro": str(e)}), 500

@app.route('/analisar', methods=['POST'])
def analisar_faixas():
    data = request.json or {}
    texto_entrada = data.get('entrada', '')
    linhas = [l.strip() for l in texto_entrada.split('\n') if l.strip()]
    
    faixas_extraidas = []
    
    for linha in linhas:
        if linha.startswith('http://') or linha.startswith('https://'):
            try:
                ydl_opts = {
                    'extract_flat': True,
                    'noplaylist': False,
                    'quiet': True
                }
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(linha, download=False)
                    if 'entries' in info:
                        for entry in info['entries']:
                            if entry and entry.get('title'):
                                faixas_extraidas.append(limpar_titulo(entry['title']))
                    elif info.get('title'):
                        faixas_extraidas.append(limpar_titulo(info['title']))
            except Exception as e:
                print(f"Erro ao extrair link {linha}: {e}")
                return jsonify({"erro": f"Não foi possível ler o link no servidor: {str(e)}"}), 400
        else:
            faixas_extraidas.append(limpar_titulo(linha))
            
    # Remove duplicadas mantendo a ordem
    faixas_unicas = list(dict.fromkeys([f for f in faixas_extraidas if f]))
    return jsonify({"faixas": faixas_unicas})

@app.route('/baixar', methods=['POST'])
def baixar_musicas():
    data = request.json or {}
    lista_musicas = data.get('musicas', [])
    
    output_dir = '/tmp/downloads'
    os.makedirs(output_dir, exist_ok=True)
    
    # Limpa downloads anteriores para não misturar pacotes
    for f in os.listdir(output_dir):
        try:
            os.remove(os.path.join(output_dir, f))
        except:
            pass
            
    baixados = []
    for musica in lista_musicas:
        if not musica:
            continue
        ydl_opts = {
            'format': 'bestaudio/best',
            'outtmpl': os.path.join(output_dir, '%(id)s.%(ext)s'),
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '320',
            }],
            'noplaylist': True,
            'quiet': True
        }
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                query = f"ytsearch1:{musica}"
                info = ydl.extract_info(query, download=True)
                if 'entries' in info:
                    info = info['entries'][0]
                
                mp3_filename = os.path.join(output_dir, f"{info['id']}.mp3")
                nome_seguro = re.sub(r'[\\/*?:"<>|]', '-', str(musica).strip())
                final_name = os.path.join(output_dir, f"{nome_seguro}.mp3")
                
                if os.path.exists(mp3_filename):
                    os.rename(mp3_filename, final_name)
                    baixados.append(final_name)
        except Exception as e:
            print(f"Erro ao baixar {musica}: {e}")

    if not baixados:
        return jsonify({"erro": "Nenhuma música pôde ser baixada."}), 400

    zip_path = '/tmp/musicas_radio.zip'
    with zipfile.ZipFile(zip_path, 'w') as zipf:
        for file in baixados:
            if os.path.exists(file):
                zipf.write(file, os.path.basename(file))
            
    return send_file(zip_path, as_attachment=True, download_name='pacote_musicas.zip')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=10000)
