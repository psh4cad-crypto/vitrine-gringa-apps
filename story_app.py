import os, json, asyncio, tempfile, urllib.parse, urllib.request
from datetime import datetime
import streamlit as st
import edge_tts
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from moviepy import ImageClip, AudioFileClip, concatenate_videoclips, CompositeVideoClip
from google import genai

st.set_page_config(page_title="MagicStory Studio — YouTube", layout="wide")
st.title("MagicStory Studio — Fábrica de Histórias & Storyboard (YouTube 16:9)")

os.makedirs("videos_youtube", exist_ok=True)
os.makedirs("cenas_storyboard", exist_ok=True)

def chamar_ia(provedor, chave_gemini, chave_or, modelo_or, prompt_texto):
    if provedor == "Google Gemini":
        client = genai.Client(api_key=chave_gemini)
        resp = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt_texto)
        return resp.text.strip()
    else:
        url = "https://openrouter.ai"
        headers = {
            "Authorization": f"Bearer {chave_or}",
            "Content-Type": "application/json"
        }
        payload = json.dumps({
            "model": modelo_or,
            "messages": [{"role": "user", "content": prompt_texto}]
        }).encode("utf-8")
        req = urllib.request.Request(url, data=payload, headers=headers)
        with urllib.request.urlopen(req) as res:
            data = json.loads(res.read().decode("utf-8"))
            return data["choices"][0]["message"]["content"].strip()

with st.sidebar:
    st.header("1. Motor de Inteligência (Roteiro)")
    provedor = st.selectbox("Provedor de IA", ["Google Gemini", "OpenRouter (Gratuito / Créditos)"])
    api_gemini = st.text_input("Chave Gemini (AIza...)", value=os.environ.get("GEMINI_API_KEY", ""), type="password")
    api_or = st.text_input("Chave OpenRouter (sk-or-...)", value=os.environ.get("OPENROUTER_API_KEY", ""), type="password")
    modelo_or = st.selectbox("Modelo OpenRouter", [
        "z-ai/glm-5.3:free",
        "nvidia/nemotron-3-ultra-550b-a55b:free",
        "google/gemma-3-27b-it:free",
        "openai/gpt-4o-mini"
    ])

    st.header("2. Estilo & Narração")
    idioma = st.selectbox("Idioma do Canal", ["Português (Brasil)", "Inglês (Gringa - EUA)"])
    voz = st.selectbox("Narrador", ["pt-BR-AntonioNeural", "pt-BR-FranciscaNeural"] if "Brasil" in idioma else ["en-US-AndrewNeural", "en-US-AriaNeural"])
    estilo_visual = st.selectbox("Estilo do Storyboard (Consistência)", [
        "3D Pixar Disney animation style, vibrant lighting, expressive characters, 8k",
        "Dark cinematic thriller movie still, dramatic shadows, moody lighting, photorealistic, 8k",
        "Japanese anime style, Studio Ghibli inspired, detailed background, cinematic lighting",
        "Realistic historical documentary illustration, dramatic oil painting texture, 4k"
    ])
    resolucao = st.selectbox("Resolução YouTube (16:9)", ["1280x720 (HD - Rápido)", "1920x1080 (Full HD)"])
    largura, altura = (1280, 720) if "720" in resolucao else (1920, 1080)
    usar_legenda = st.checkbox("Incluir legendas no vídeo", value=True)

st.subheader("Etapa 1: Ideia da História e Personagens Fixos")
c1, c2 = st.columns([2, 1])
with c1:
    tema = st.text_area("Ideia, Tema ou Enredo da História", placeholder="Ex: Um faroleiro solitário em uma ilha remota encontra um diário que prevê o que vai acontecer no dia seguinte...")
with c2:
    personagens = st.text_area("Descrição Fixa dos Personagens (para manter consistência)", placeholder="Ex: Arthur, homem de 50 anos, barba grisalha, casaco amarelo de chuva, olhos cansados.")
    qtd_cenas = st.slider("Quantidade de Cenas no Storyboard (1 cena ≈ 12 a 15 seg)", min_value=4, max_value=40, value=8)

if st.button("Gerar Roteiro Dividido em Storyboard"):
    if not tema:
        st.warning("Descreva a ideia da história primeiro.")
    elif provedor == "Google Gemini" and not api_gemini:
        st.error("Cole sua chave Gemini na barra lateral ou mude para OpenRouter.")
    elif provedor != "Google Gemini" and not api_or:
        st.error("Cole sua chave OpenRouter (sk-or-...) na barra lateral.")
    else:
        with st.spinner("Criando história e planejando cada cena do storyboard..."):
            lang_str = "Português do Brasil" if "Brasil" in idioma else "Inglês nativo dos EUA"
            prompt_sb = f"""Crie uma história envolvente dividida em EXATAMENTE {qtd_cenas} cenas para um vídeo de YouTube.
Tema: {tema}
Personagens fixos (mantenha a aparência idêntica em todos os prompts visuais): {personagens}
Idioma da narração: {lang_str}.

Retorne APENAS um JSON válido (sem blocos markdown ```json) neste formato exato:
[
  {{
    "cena": 1,
    "narracao": "Texto da narração desta cena (cerca de 25 a 35 palavras envolventes).",
    "prompt_imagem": "Descrição detalhada em INGLÊS da cena visual incluindo sempre a descrição física dos personagens presentes e a ação, sem texto na imagem."
  }}
]"""
            try:
                raw = chamar_ia(provedor, api_gemini, api_or, modelo_or, prompt_sb)
                raw = raw.replace("```json", "").replace("```", "").strip()
                cenas_dados = json.loads(raw)
                st.session_state["storyboard"] = cenas_dados
                st.success(f"Storyboard criado com {len(cenas_dados)} cenas!")
            except Exception as e:
                st.error(f"Erro ao gerar storyboard: {e}")

if "storyboard" in st.session_state:
    st.subheader("Etapa 2: Storyboard Visual (Edite textos ou gere as imagens das cenas)")
    if st.button("Gerar Todas as Imagens do Storyboard Gratuitamente"):
        prog = st.progress(0)
        total = len(st.session_state["storyboard"])
        for idx, item in enumerate(st.session_state["storyboard"]):
            prompt_completo = f"{item['prompt_imagem']}, {estilo_visual}"
            url = f"https://pollinations.ai{urllib.parse.quote(prompt_completo)}?width={largura}&height={altura}&nologo=true&seed={idx+42}"
            img_path = os.path.join("cenas_storyboard", f"cena_{idx+1}.jpg")
            urllib.request.urlretrieve(url, img_path)
            item["imagem"] = img_path
            prog.progress((idx + 1) / total)
        st.success("Todas as cenas visuais foram geradas!")

    for idx, item in enumerate(st.session_state["storyboard"]):
        with st.expander(f"Cena {idx+1}", expanded=True):
            col_txt, col_img = st.columns([2, 1])
            with col_txt:
                item["narracao"] = st.text_area(f"Narração Cena {idx+1}", value=item["narracao"], key=f"narr_{idx}", height=90)
                item["prompt_imagem"] = st.text_input(f"Prompt Visual (Inglês) Cena {idx+1}", value=item["prompt_imagem"], key=f"prm_{idx}")
                upload_sub = st.file_uploader(f"Substituir imagem da Cena {idx+1} (Opcional)", type=["jpg", "png"], key=f"up_{idx}")
                if upload_sub:
                    custom_p = os.path.join("cenas_storyboard", f"custom_cena_{idx+1}.jpg")
                    with open(custom_p, "wb") as f:
                        f.write(upload_sub.getvalue())
                    item["imagem"] = custom_p
            with col_img:
                if "imagem" in item and os.path.exists(item["imagem"]):
                    st.image(item["imagem"], use_container_width=True)
                if st.button(f"Regenerar Imagem Cena {idx+1}", key=f"regen_{idx}"):
                    prompt_completo = f"{item['prompt_imagem']}, {estilo_visual}"
                    url = f"https://pollinations.ai{urllib.parse.quote(prompt_completo)}?width={largura}&height={altura}&nologo=true&seed={np.random.randint(100,9999)}"
                    img_path = os.path.join("cenas_storyboard", f"cena_{idx+1}.jpg")
                    urllib.request.urlretrieve(url, img_path)
                    item["imagem"] = img_path
                    st.rerun()

def criar_legenda_yt(texto, w, h):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    tam_fonte = 32 if w == 1280 else 46
    try:
        font = ImageFont.truetype("arialbd.ttf", tam_fonte)
    except:
        font = ImageFont.load_default()
    palavras = texto.split()
    linhas, atual = [], ""
    for p in palavras:
        teste = f"{atual} {p}".strip()
        if len(teste) <= 55:
            atual = teste
        else:
            linhas.append(atual)
            atual = p
    if atual:
        linhas.append(atual)
    bloco = "\n".join(linhas[-2:])
    bbox = draw.multiline_textbbox((0, 0), bloco, font=font, align="center")
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x, y = (w - tw) // 2, int(h * 0.86) - th // 2
    draw.rounded_rectangle([x - 20, y - 10, x + tw + 20, y + th + 10], radius=12, fill=(0, 0, 0, 185))
    draw.multiline_text((x, y), bloco, font=font, fill=(255, 255, 255, 255), align="center")
    return np.array(img)

async def gerar_audio_cena(texto, voz_escolhida, caminho_saida):
    com = edge_tts.Communicate(texto, voz_escolhida)
    await com.save(caminho_saida)

if "storyboard" in st.session_state and st.button("Renderizar Vídeo Completo do YouTube (.mp4)", type="primary"):
    cenas_ok = [c for c in st.session_state["storyboard"] if "imagem" in c and os.path.exists(c["imagem"])]
    if len(cenas_ok) < len(st.session_state["storyboard"]):
        st.warning("Gere ou envie as imagens de todas as cenas antes de renderizar.")
    else:
        with st.spinner("Renderizando narração e vídeo horizontal 16:9... Vídeos longos podem levar alguns minutos."):
            tmp = tempfile.mkdtemp()
            clipes_finais = []
            for idx, item in enumerate(cenas_ok):
                aud_p = os.path.join(tmp, f"aud_{idx}.mp3")
                asyncio.run(gerar_audio_cena(item["narracao"], voz, aud_p))
                aud_clip = AudioFileClip(aud_p)
                dur = aud_clip.duration + 0.3

                img_clip = ImageClip(item["imagem"]).resized((largura, altura)).with_duration(dur)
                img_clip = img_clip.resized(lambda t: 1 + 0.04 * (t / dur))

                if usar_legenda:
                    leg_clip = ImageClip(criar_legenda_yt(item["narracao"], largura, altura)).with_duration(dur)
                    cena_comp = CompositeVideoClip([img_clip, leg_clip], size=(largura, altura)).with_audio(aud_clip)
                else:
                    cena_comp = img_clip.with_audio(aud_clip)

                clipes_finais.append(cena_comp)

            video_yt = concatenate_videoclips(clipes_finais, method="compose")
            saida = os.path.join("videos_youtube", f"historia_{datetime.now().strftime('%Y%m%d_%H%M%S')}.mp4")
            video_yt.write_videofile(saida, fps=24, codec="libx264", audio_codec="aac", logger=None)
            st.success("História renderizada e pronta para publicar no YouTube!")
            st.video(saida)
            with open(saida, "rb") as vf:
                st.download_button("Baixar Vídeo YouTube (.mp4)", vf, file_name=os.path.basename(saida), mime="video/mp4")
