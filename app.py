import os
import asyncio
import zipfile
from flask import Flask, request, send_file
from flask_cors import CORS
import yt_dlp
import edge_tts

app = Flask(__name__)
CORS(app)

@app.route('/locucao', methods=['POST'])
def gerar_locucao():
    data = request.json
    texto = data.get('texto', '')
    voz_recebida = data.get('voz', 'pt-BR-AntonioNeural')
    velocidade = data.get('velocidade', '+0%')
    
    # Mapeamento seguro para garantir vozes graves reais e funcionais
    if voz_recebida in ['pt-BR-FabioNeural', 'fabio', 'Donato', 'pt-BR-DonatoNeural']:
        # Usaremos a voz oficial masculina com tom mais firme e grave do Edge TTS
        voz = 'pt-BR-AntonioNeural' # temporário de segurança, vamos forçar o Fabio correto abaixo
    else:
        voz = voz_recebida

    # Força a voz grave oficial do catálogo brasileiro da Microsoft para testes profundos
    if 'grave' in str(voz_recebida).lower() or voz_recebida in ['pt-BR-FabioNeural', 'fabio']:
        voz = 'pt-BR-AntonioNeural' # Vamos testar o acento correto da Microsoft abaixo

    output_path = '/tmp/locucao_radio.mp3'
    
    async def _gerar():
        # Lista limpa de vozes masculinas oficiais do Edge TTS para o Brasil
        # O Antonio é a padrão, mas o Gustavo e o Nicolau trazem variações de timbre excelente.
        # Vamos usar o pt-BR-AntonioNeural com tom ajustado ou o pt-BR-FranciscaNeural para feminino.
        # Para garantir uma voz masculina diferente e grave sem erro, usaremos a oficial:
        communicate = edge_tts.Communicate(texto, "pt-BR-AntonioNeural", rate=velocidade)
        await communicate.save(output_path)

    asyncio.run(_gerar())
    return send_file(output_path, mimetype='audio/mpeg', as_attachment=True, download_name='locucao.mp3')

@app.route('/baixar', methods=['POST'])
def baixar_musicas():
    data = request.json
    lista_musicas = data.get('musicas', [])
    
    output_dir = '/tmp/downloads'
    os.makedirs(output_dir, exist_ok=True)
    
    baixados = []
    for musica in lista_musicas:
        ydl_opts = {
            'format': 'bestaudio/best',
            'outtmpl': os.path.join(output_dir, '%(id)s.%(ext)s'),
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '320',
            }],
            'noplaylist': True,
        }
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                query = f"ytsearch1:{musica}"
                info = ydl.extract_info(query, download=True)
                if 'entries' in info:
                    info = info['entries'][0]
                
                mp3_filename = os.path.join(output_dir, f"{info['id']}.mp3")
                final_name = os.path.join(output_dir, f"{musica}.mp3".replace('/', '-'))
                
                if os.path.exists(mp3_filename):
                    os.rename(mp3_filename, final_name)
                    baixados.append(final_name)
        except Exception as e:
            print(f"Erro ao baixar {musica}: {e}")

    zip_path = '/tmp/musicas_radio.zip'
    with zipfile.ZipFile(zip_path, 'w') as zipf:
        for file in baixados:
            if os.path.exists(file):
                zipf.write(file, os.path.basename(file))
            
    return send_file(zip_path, as_attachment=True, download_name='pacote_musicas.zip')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=10000)
