import glob
import os
import re
import subprocess
import tempfile
import gradio as gr
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

fastapi_app = FastAPI()

fastapi_app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

def clean_vtt(vtt_text: str) -> str:
    text = re.sub(r"^WEBVTT[\s\S]*?\n\n", "", vtt_text)
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if not line or "-->" in line or line.isdigit():
            continue
        line = re.sub(r"<[^>]+>", "", line).strip()
        if line and (not lines or lines[-1] != line):
            lines.append(line)
    return re.sub(r"\s+", " ", " ".join(lines)).strip()

@fastapi_app.get("/subs")
def get_subs(url: str):
    if not url:
        return {"error": "Не передана ссылка на видео"}

    with tempfile.TemporaryDirectory() as tmpdir:
        out_tmpl = os.path.join(tmpdir, "sub.%(ext)s")
        cmd = [
            "yt-dlp",
            "--skip-download",
            "--write-subs",
            "--write-auto-subs",
            "--sub-langs", "ru,en,ru-RU,en-US",
            "--sub-format", "vtt",
            "--no-playlist",
            "--socket-timeout", "15",
            "-o", out_tmpl,
            url,
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45)

        vtt_files = glob.glob(os.path.join(tmpdir, "*.vtt"))
        if not vtt_files:
            err = (proc.stderr or proc.stdout or "").strip().splitlines()
            last_err = err[-1] if err else "Субтитры не найдены (возможно, у видео их нет или площадка ограничила доступ)."
            return {"error": last_err}

        vtt_files.sort(key=lambda f: (0 if ".ru" in os.path.basename(f).lower() else 1))
        chosen = vtt_files[0]

        with open(chosen, "r", encoding="utf-8", errors="ignore") as f:
            raw_vtt = f.read()

        clean_text = clean_vtt(raw_vtt)
        if not clean_text:
            return {"error": "Файл субтитров оказался пустым."}

        lang = "ru" if ".ru" in os.path.basename(chosen).lower() else "en/other"
        return {"text": clean_text, "lang": lang}

with gr.Blocks() as demo:
    gr.Markdown("### Video Subtitles API работает")

app = gr.mount_gradio_app(fastapi_app, demo, path="/")
