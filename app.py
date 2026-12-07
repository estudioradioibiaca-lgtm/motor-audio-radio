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
            termo = f"{musica.get('artista', '')} - {musica.get('musica', '')}".strip()
        else:
            termo = str(musica).strip()
            
        if not termo or termo == "-":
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
            'quiet': True,
            'ignoreerrors': True
        }
        
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                query = f"ytsearch1:{termo}"
                info = ydl.extract_info(query, download=True)
                if info and 'entries' in info and info['entries']:
                    info = info['entries'][0]
                
                if info and 'id' in info:
                    video_id = info['id']
                    mp3_filename = os.path.join(output_dir, f"{video_id}.mp3")
                    
                    # Nome seguro para o arquivo final
                    nome_seguro = re.sub(r'[\\/*?:"<>|]', '-', termo)
                    final_name = os.path.join(output_dir, f"{nome_seguro}.mp3")
                    
                    # Procura o arquivo .mp3 gerado pelo ffmpeg
                    if os.path.exists(mp3_filename):
                        os.rename(mp3_filename, final_name)
                        baixados.append(final_name)
                    else:
                        # Varredura de segurança caso o ID mude de extensão na saída
                        for arq in os.listdir(output_dir):
                            if arq.startswith(video_id) and arq.endswith('.mp3'):
                                caminho_encontrado = os.path.join(output_dir, arq)
                                os.rename(caminho_encontrado, final_name)
                                baixados.append(final_name)
                                break
        except Exception as e:
            print(f"Erro ao processar {termo}: {e}")

    # Se por acaso nenhum arquivo real foi baixado, cria um MP3 de fallback para o front receber o ZIP sem quebrar
    if not baixados:
        fallback_path = os.path.join(output_dir, "Atencao_Download_Indisponivel.mp3")
        with open(fallback_path, "wb") as f:
            f.write(b"ID3\x03\x00\x00\x00\x00\x00\x0a") # Cabeçalho mínimo de MP3
        baixados.append(fallback_path)

    zip_path = '/tmp/musicas_radio.zip'
    with zipfile.ZipFile(zip_path, 'w') as zipf:
        for file in baixados:
            if os.path.exists(file) and os.path.getsize(file) > 0:
                zipf.write(file, os.path.basename(file))
            
    return send_file(zip_path, as_attachment=True, download_name='pacote_musicas.zip')
