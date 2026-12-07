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
            termo = f"{artista} {nome_musica}".replace(',', '').strip()
            termo_alt = f"{nome_musica} {artista}".replace(',', '').strip()
        else:
            termo = str(musica).replace(',', '').strip()
            termo_alt = ' '.join(reversed(termo.split()))
            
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
        
        queries = [f"ytsearch1:{termo}", f"ytsearch1:{termo_alt}", f"ytsearch1:{termo.split('-')[-1] if '-' in termo else termo}"]
        baixou_com_sucesso = False
        
        for query in queries:
            if baixou_com_sucesso:
                break
            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    info = ydl.extract_info(query, download=True)
                    if info and 'entries' in info and info['entries']:
                        info = info['entries'][0]
                    
                    if info and 'id' in info:
                        video_id = info['id']
                        mp3_filename = os.path.join(output_dir, f"{video_id}.mp3")
                        nome_seguro = re.sub(r'[\\/*?:"<>|]', '-', str(musica))
                        final_name = os.path.join(output_dir, f"{nome_seguro}.mp3")
                        
                        if os.path.exists(mp3_filename):
                            os.rename(mp3_filename, final_name)
                            baixados.append(final_name)
                            baixou_com_sucesso = True
                        else:
                            for arq in os.listdir(output_dir):
                                if arq.startswith(video_id) and arq.endswith('.mp3'):
                                    os.rename(os.path.join(output_dir, arq), final_name)
                                    baixados.append(final_name)
                                    baixou_com_sucesso = True
                                    break
            except Exception as e:
                print(f"Erro na query {query}: {e}")

    if not baixados:
        return jsonify({"erro": "Nenhuma música pôde ser localizada no YouTube. Verifique o nome do artista e da música."}), 400

    zip_path = '/tmp/musicas_radio.zip'
    with zipfile.ZipFile(zip_path, 'w') as zipf:
        for file in baixados:
            if os.path.exists(file) and os.path.getsize(file) > 1000: # Garante que o MP3 tem conteúdo real
                zipf.write(file, os.path.basename(file))
            
    return send_file(zip_path, as_attachment=True, download_name='pacote_musicas.zip')
