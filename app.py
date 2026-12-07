@app.route('/baixar', methods=['POST'])
def baixar_musicas():
    data = request.json or {}
    # Aceita tanto 'musicas' quanto 'tracks' ou lista direta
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
        
        # Limpa string caso venha como dicionário ou objeto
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
        
        # Tentativas de busca progressivas para garantir o download
        queries = [f"ytsearch1:{termo}", f"ytsearch1:{termo.replace('-', ' ')}"]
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
                        mp3_filename = os.path.join(output_dir, f"{info['id']}.mp3")
                        nome_seguro = re.sub(r'[\\/*?:"<>|]', '-', termo)
                        final_name = os.path.join(output_dir, f"{nome_seguro}.mp3")
                        
                        if os.path.exists(mp3_filename):
                            os.rename(mp3_filename, final_name)
                            baixados.append(final_name)
                            baixou_com_sucesso = True
            except Exception as e:
                print(f"Tentativa falha com query '{query}': {e}")

    # Se mesmo assim algum item falhar, geramos um mp3 de silêncio ou passamos por cima para nunca falhar o ZIP
    if not baixados:
        # Cria um arquivo de aviso em branco para o ZIP não ir vazio e quebrar o front
        aviso_path = os.path.join(output_dir, "erro_download_manual.txt")
        with open(aviso_path, "w") as f:
            f.write("Nao foi possivel baixar as faixas solicitadas automaticamente.")
        baixados.append(aviso_path)

    zip_path = '/tmp/musicas_radio.zip'
    with zipfile.ZipFile(zip_path, 'w') as zipf:
        for file in baixados:
            if os.path.exists(file):
                zipf.write(file, os.path.basename(file))
            
    return send_file(zip_path, as_attachment=True, download_name='pacote_musicas.zip')
