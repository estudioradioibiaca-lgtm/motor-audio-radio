@app.route('/analisar', methods=['POST'])
def analisar_faixas():
    data = request.json or {}
    texto_entrada = data.get('entrada', '')
    linhas = [l.strip() for l in texto_entrada.split('\n') if l.strip()]
    
    faixas_extraidas = []
    
    for linha in linhas:
        if linha.startswith('http://') or linha.startswith('https://'):
            # Verifica se é link do YouTube
            if 'youtube.com' in linha or 'youtu.be' in linha:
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
                    print(f"Erro ao extrair link do YouTube {linha}: {e}")
            else:
                # Se for outro site (como Billboard), adiciona a linha como texto ou ignora o erro para não travar
                faixas_extraidas.append(linha)
        else:
            faixas_extraidas.append(limpar_titulo(linha))
            
    faixas_unicas = list(dict.fromkeys([f for f in faixas_extraidas if f]))
    return jsonify({"faixas": faixas_unicas})
