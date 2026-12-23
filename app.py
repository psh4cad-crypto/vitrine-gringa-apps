import os, asyncio, tempfile, urllib.parse, urllib.request
from datetime import datetime
import streamlit as st
import edge_tts
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from moviepy import ImageClip, VideoFileClip, AudioFileClip, concatenate_videoclips, CompositeVideoClip, clips_array
from google import genai

st.set_page_config(page_title="Studio Afiliados Pro", layout="wide")
st.title("Studio Afiliados Pro — Gerador de Vídeos (Brasil & Gringa)")

os.makedirs("videos_prontos", exist_ok=True)
os.makedirs("imagens_ia", exist_ok=True)

with st.sidebar:
    st.header("Configurações")
    api_key = st.text_input("Chave API Gemini (AIza...)", value=os.environ.get("GEMINI_API_KEY", ""), type="password")
    mercado = st.selectbox("Mercado / Idioma", ["Brasil (Português)", "Gringa (Inglês EUA)"])
    if "Brasil" in mercado:
        voz = st.selectbox("Voz Neural", ["pt-BR-AntonioNeural", "pt-BR-FranciscaNeural"])
    else:
        voz = st.selectbox("Voz Neural", ["en-US-AndrewNeural", "en-US-AriaNeural"])
    resolucao = st.selectbox("Qualidade do Vídeo", ["720x1280 (HD - Mais Rápido)", "1080x1920 (Full HD)"])
    largura, altura = (720, 1280) if "720" in resolucao else (1080, 1920)
    layout_video = st.selectbox("Layout Visual", ["Tela Cheia (Alternando Mídias)", "Tela Dividida (Influencer em Cima + Produto em Baixo)"])

col1, col2 = st.columns(2)

with col1:
    produto = st.text_input("Nome do Produto")
    beneficios = st.text_area("Link ou Benefícios Principais")
    publico = st.text_input("Público-Alvo")

    if st.button("Gerar Roteiro de Vendas"):
        if not api_key:
            st.error("Cole sua chave API Gemini (AIza...) na barra lateral.")
        elif not produto:
            st.warning("Informe o nome do produto.")
        else:
            with st.spinner("Criando roteiro persuasivo..."):
                client = genai.Client(api_key=api_key)
                idioma_txt = "Português do Brasil" if "Brasil" in mercado else "Inglês nativo dos EUA"
                prompt = f"""Crie um roteiro curto de vendas (30 a 40 segundos) em {idioma_txt} para Reels/TikTok/Shorts.
Produto: {produto}
Benefícios/Info: {beneficios}
Público: {publico}
Estrutura: Gancho forte (3s), Problema, Solução/Benefícios e CTA final.
IMPORTANTE: Retorne APENAS as frases faladas, uma frase curta por linha (máximo 10 palavras por linha), sem marcações como 'Gancho:', sem asteriscos e sem emojis."""
                resp = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
                st.session_state["roteiro"] = resp.text.strip()

    st.subheader("1. Mídias do Produto")
    midias_prod = st.file_uploader("Fotos (.jpg, .png) ou Vídeos (.mp4) do Produto", type=["jpg", "jpeg", "png", "mp4"], accept_multiple_files=True, key="prod")

    if st.button("Gerar Imagens do Produto/Cena com IA Grátis"):
        if not produto:
            st.warning("Preencha o Nome do Produto primeiro.")
        else:
            with st.spinner("Gerando 3 imagens realistas gratuitamente..."):
                prompts_ia = [
                    f"commercial product photography of {produto}, studio lighting, high resolution, vertical 9:16",
                    f"person happily using {produto} in modern lifestyle setting, natural lighting, realistic photo",
                    f"close up detail shot of {produto}, sleek aesthetic, advertising style, 4k"
                ]
                geradas = []
                for idx, p_ia in enumerate(prompts_ia):
                    url = f"https://pollinations.ai{urllib.parse.quote(p_ia)}?width=720&height=1280&nologo=true&seed={idx+10}"
                    caminho_img = os.path.join("imagens_ia", f"ia_{idx}.jpg")
                    urllib.request.urlretrieve(url, caminho_img)
                    geradas.append(caminho_img)
                st.session_state["imagens_ia_prontas"] = geradas
                st.success("3 imagens geradas e prontas para uso!")

    if "imagens_ia_prontas" in st.session_state:
        cols_prev = st.columns(3)
        for idx, img_p in enumerate(st.session_state["imagens_ia_prontas"]):
            if os.path.exists(img_p):
                cols_prev[idx].image(img_p, use_container_width=True)

with col2:
    roteiro = st.text_area("Roteiro (1 frase curta por linha para legenda)", value=st.session_state.get("roteiro", ""), height=220)
    st.subheader("2. Mídias do Influencer / Você (Opcional)")
    midias_inf = st.file_uploader("Sua Foto/Vídeo ou Avatar Influencer (.jpg, .png, .mp4)", type=["jpg", "jpeg", "png", "mp4"], accept_multiple_files=True, key="inf")

def criar_legenda_img(texto, w, h):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    tam_fonte = 38 if w == 720 else 56
    try:
        font = ImageFont.truetype("arialbd.ttf", tam_fonte)
    except:
        font = ImageFont.load_default()
    palavras = texto.split()
    linhas, atual = [], ""
    for p in palavras:
        teste = f"{atual} {p}".strip()
        if len(teste) <= 24:
            atual = teste
        else:
            linhas.append(atual)
            atual = p
    if atual:
        linhas.append(atual)
    bloco = "\n".join(linhas)
    bbox = draw.multiline_textbbox((0, 0), bloco, font=font, align="center")
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pos_y = 0.50 if "Dividida" in layout_video else 0.74
    x, y = (w - tw) // 2, int(h * pos_y) - th // 2
    pad_x, pad_y = (18, 12) if w == 720 else (28, 18)
    draw.rounded_rectangle([x - pad_x, y - pad_y, x + tw + pad_x, y + th + pad_y], radius=16, fill=(0, 0, 0, 210))
    draw.multiline_text((x, y), bloco, font=font, fill=(255, 255, 255, 255), align="center")
    return np.array(img)

def preparar_clipe(caminho_ou_arquivo, idx, tmp_dir, w, h, duracao):
    if isinstance(caminho_ou_arquivo, str):
        m_path = caminho_ou_arquivo
        ext = m_path.split(".")[-1].lower()
    else:
        ext = caminho_ou_arquivo.name.split(".")[-1].lower()
        m_path = os.path.join(tmp_dir, f"m_{idx}_{caminho_ou_arquivo.name}")
        with open(m_path, "wb") as f:
            f.write(caminho_ou_arquivo.getvalue())
    if ext == "mp4":
        base = VideoFileClip(m_path).without_audio().resized((w, h))
        return base.with_duration(duracao) if base.duration < duracao else base.subclipped(0, duracao)
    else:
        base = ImageClip(m_path).resized((w, h)).with_duration(duracao)
        return base.resized(lambda t: 1 + 0.04 * (t / duracao))

def criar_fundo_gradiente(idx, w, h):
    cores = [((15, 23, 42), (88, 28, 135)), ((17, 24, 39), (6, 95, 70)), ((30, 27, 75), (157, 23, 77))]
    c1, c2 = cores[idx % len(cores)]
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    for y in range(h):
        r = y / h
        arr[y, :] = [int(c1[i] * (1 - r) + c2[i] * r) for i in range(3)]
    return arr

async def gerar_audio(texto, voz_escolhida, caminho_saida):
    com = edge_tts.Communicate(texto, voz_escolhida)
    await com.save(caminho_saida)

if st.button("Renderizar Vídeo Final (.mp4)", type="primary"):
    linhas_roteiro = [l.strip() for l in roteiro.splitlines() if l.strip()]
    if not linhas_roteiro:
        st.warning("Escreva ou gere um roteiro antes de renderizar.")
    else:
        with st.spinner(f"Renderizando vídeo {largura}x{altura}..."):
            tmp = tempfile.mkdtemp()
            audio_path = os.path.join(tmp, "narracao.mp3")
            asyncio.run(gerar_audio(" ".join(linhas_roteiro), voz, audio_path))
            audio_clip = AudioFileClip(audio_path)
            duracao_cena = audio_clip.duration / len(linhas_roteiro)

            lista_prod = list(midias_prod) if midias_prod else st.session_state.get("imagens_ia_prontas", [])
            lista_inf = list(midias_inf) if midias_inf else []

            cenas = []
            for i, frase in enumerate(linhas_roteiro):
                if "Dividida" in layout_video and (lista_inf or lista_prod):
                    meia_alt = altura // 2
                    clipe_top = preparar_clipe(lista_inf[i % len(lista_inf)], i, tmp, largura, meia_alt, duracao_cena) if lista_inf else ImageClip(criar_fundo_gradiente(i, largura, meia_alt)).with_duration(duracao_cena)
                    clipe_bot = preparar_clipe(lista_prod[i % len(lista_prod)], i+100, tmp, largura, meia_alt, duracao_cena) if lista_prod else ImageClip(criar_fundo_gradiente(i+1, largura, meia_alt)).with_duration(duracao_cena)
                    base = clips_array([[clipe_top], [clipe_bot]])
                else:
                    todas = lista_inf + lista_prod
                    if todas:
                        base = preparar_clipe(todas[i % len(todas)], i, tmp, largura, altura, duracao_cena)
                    else:
                        base = ImageClip(criar_fundo_gradiente(i, largura, altura)).with_duration(duracao_cena)

                leg = ImageClip(criar_legenda_img(frase, largura, altura)).with_duration(duracao_cena)
                cenas.append(CompositeVideoClip([base, leg], size=(largura, altura)))

            video_final = concatenate_videoclips(cenas, method="compose").with_audio(audio_clip)
            nome_limpo = "".join(c for c in (produto or "video") if c.isalnum() or c in (" ", "_")).strip().replace(" ", "_")
            saida_mp4 = os.path.join("videos_prontos", f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{nome_limpo}.mp4")
            video_final.write_videofile(saida_mp4, fps=24, codec="libx264", audio_codec="aac", logger=None)
            st.success("Vídeo renderizado com sucesso!")
            st.video(saida_mp4)
            with open(saida_mp4, "rb") as vf:
                st.download_button("Baixar Vídeo (.mp4)", vf, file_name=os.path.basename(saida_mp4), mime="video/mp4")
