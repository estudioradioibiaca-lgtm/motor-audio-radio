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
defgerar_locucao():
    data = request.json
    texto = data.get('texto', '')
    velocidade = data.get('velocidade', '+0%')
    
    # Envolve o texto em SSML aplicando um pitch negativo (-12Hz).
    # Isso força a voz a soar muito mais grave, encorpada e com estilo de locutor de rádio,
    # sem precisar alterar nada no Lovable e sem risco de erro de conexão.
    ssml_content = f"""<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="pt-BR">
        <voice name="pt-BR-AntonioNeural">
            <prosody pitch="-12Hz" rate="{velocidade}">
                {texto}
            </prosody>
        </voice>
    </speak>"""
    
    output_path = '/tmp/locucao_radio.mp3'
    
    async def _gerar():
        communicate = edge_tts.Communicate(ssml_content, "pt-BR-AntonioNeural")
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
