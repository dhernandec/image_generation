"""
Gestim Image Generator v3 - Backend API
Gemini Flash + Imagen 4 + Ideogram v3 (triple motor híbrido)
Batch generation: 1 image per style per thematic
CRUD for themes via web UI
"""

import os
import uuid
import json
import asyncio
import re
import time
from functools import wraps
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
from google import genai
from google.genai import types
from PIL import Image
import io
import httpx

from templates import (
    build_prompt, get_catalog, RESOLUCIONES, ESTILOS,
    load_tematicas, save_tematicas, BRAND,
    build_copy_prompt, parse_copys, TONOS,
)

# ─────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
IDEOGRAM_API_KEY = os.getenv("IDEOGRAM_API_KEY", "")
# Gemini Flash Image: LLM multimodal que ENTIENDE texto → renderiza español correctamente
MODEL_GEMINI = "gemini-3.1-flash-image-preview"
# Imagen 4 (difusión) genera texto bonito pero sin sentido semántico — Útil para estilos abstractos
MODEL_IMAGEN = "imagen-4.0-generate-001"
# Ideogram v3: Especialista en tipografía — el mejor texto en imágenes del mercado
MODEL_IDEOGRAM = "ideogram-v3"
TEXT_MODEL_ID = "gemini-2.5-flash"          # Texto/copys ($0.001/req)
GENERATED_DIR = Path("generated")
GENERATED_DIR.mkdir(exist_ok=True)
METADATA_FILE = GENERATED_DIR / "metadata.json"
USAGE_FILE = GENERATED_DIR / "usage_log.json"

# Cost tracking constants (USD per request)
MODEL_COSTS = {
    "gemini-3.1-flash-image-preview": 0.067,  # Gemini Flash Image (LLM, text-aware)
    "imagen-4.0-generate-001": 0.020,          # Imagen 4 Fast (difusión, NO text-aware)
    "ideogram-v3": 0.030,                      # Ideogram v3 Turbo (mejor texto del mercado)
    "gemini-2.5-flash": 0.001,                 # Text generation
}

# Ideogram aspect ratio mapping (nuestro formato → formato Ideogram)
IDEOGRAM_ASPECT_RATIOS = {
    "1:1": "1x1",
    "9:16": "9x16",
    "16:9": "16x9",
    "4:5": "4x5",
    "3:2": "3x2",
}

app = FastAPI(title="Gestim Image Generator", version="3.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/generated", StaticFiles(directory="generated"), name="generated")


# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────

def load_metadata() -> list[dict]:
    if METADATA_FILE.exists():
        return json.loads(METADATA_FILE.read_text(encoding="utf-8"))
    return []


def save_metadata(entries: list[dict]):
    METADATA_FILE.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")


_gemini_client = None


def get_gemini_client():
    global _gemini_client
    if _gemini_client is None:
        if not GEMINI_API_KEY:
            raise HTTPException(500, "GEMINI_API_KEY no configurada. Revisa tu archivo .env")
        _gemini_client = genai.Client(api_key=GEMINI_API_KEY)
    return _gemini_client


def resize_image(image_bytes: bytes, width: int, height: int) -> bytes:
    img = Image.open(io.BytesIO(image_bytes))
    # Solo redimensionar si difiere significativamente
    if abs(img.width - width) > 50 or abs(img.height - height) > 50:
        img = img.resize((width, height), Image.LANCZOS)
    output = io.BytesIO()
    # WebP: ~60-80% menor tamaño que PNG sin pérdida perceptible
    img.save(output, format="WEBP", quality=90, method=6)
    return output.getvalue()


def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r'[áàä]', 'a', text)
    text = re.sub(r'[éèë]', 'e', text)
    text = re.sub(r'[íìï]', 'i', text)
    text = re.sub(r'[óòö]', 'o', text)
    text = re.sub(r'[úùü]', 'u', text)
    text = re.sub(r'[ñ]', 'n', text)
    text = re.sub(r'[^a-z0-9]+', '_', text)
    return text.strip('_')


# ─────────────────────────────────────────────
# CACHE POR HASH DE PROMPT
# ─────────────────────────────────────────────

import hashlib

CACHE_DIR = GENERATED_DIR / "cache"
CACHE_DIR.mkdir(exist_ok=True)


def get_prompt_hash(prompt: str, aspect_ratio: str) -> str:
    """Genera hash único para un prompt + aspect ratio."""
    key = f"{prompt}|{aspect_ratio}"
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def check_cache(prompt_hash: str) -> bytes | None:
    """Busca imagen en caché por hash de prompt."""
    cache_path = CACHE_DIR / f"{prompt_hash}.webp"
    if cache_path.exists():
        return cache_path.read_bytes()
    return None


def save_to_cache(prompt_hash: str, image_bytes: bytes):
    """Guarda imagen en caché."""
    cache_path = CACHE_DIR / f"{prompt_hash}.webp"
    cache_path.write_bytes(image_bytes)


# ─────────────────────────────────────────────
# RETRY & COST TRACKING
# ─────────────────────────────────────────────

def with_retry(max_retries=3, base_delay=2):
    """Decorator para reintentar llamadas a la API con backoff exponencial."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    err = str(e)
                    is_rate_limit = "429" in err or "RESOURCE_EXHAUSTED" in err
                    if is_rate_limit and attempt < max_retries - 1:
                        delay = base_delay * (2 ** attempt)
                        print(f"⚠️  Rate limit, reintentando en {delay}s ({attempt+1}/{max_retries})")
                        time.sleep(delay)
                    elif attempt == max_retries - 1:
                        raise
                    else:
                        raise
        return wrapper
    return decorator


def log_api_usage(model: str, operation: str, estimated_cost: float):
    """Registra uso de API para tracking de costos."""
    try:
        log = json.loads(USAGE_FILE.read_text(encoding="utf-8")) if USAGE_FILE.exists() else []
        log.append({
            "timestamp": datetime.now().isoformat(),
            "model": model,
            "operation": operation,
            "estimated_cost_usd": round(estimated_cost, 4),
        })
        if len(log) > 5000:
            log = log[-5000:]
        USAGE_FILE.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass  # No fallar si el logging falla


# ─────────────────────────────────────────────
# MODELS
# ─────────────────────────────────────────────

class GenerateSingleRequest(BaseModel):
    tematica_id: str
    estilo: str
    resolucion: str = "1080x1080"
    preview: bool = False  # Si True, genera a mitad de resolución (más rápido/barato)
    force_model: str | None = None  # "gemini", "imagen" o null (automático según estilo)


class GenerateBatchRequest(BaseModel):
    tematica_id: str
    resolucion: str = "1080x1080"
    preview: bool = False
    max_concurrent: int = 3  # Máximo de imágenes generadas en paralelo
    force_model: str | None = None  # "gemini", "imagen" o null (automático según estilo)


class TematicaInput(BaseModel):
    nombre: str
    descripcion: str
    prompt: str


class ImageEntry(BaseModel):
    id: str
    filename: str
    url: str
    prompt_used: str
    tematica_id: str
    tematica_nombre: str
    estilo: str
    resolucion: str
    created_at: str


# ─────────────────────────────────────────────
# IMAGE GENERATION CORE
# ─────────────────────────────────────────────

@with_retry(max_retries=3, base_delay=2)
def generate_one_image(client, prompt: str, aspect_ratio: str, target_w: int, target_h: int, use_cache: bool = True, model_choice: str = "gemini") -> bytes:
    """Genera una imagen usando Gemini Flash, Imagen 4 o Ideogram v3."""
    # P3: Verificar caché antes de llamar a la API (hash incluye el modelo para no cruzar cachés)
    prompt_hash = get_prompt_hash(prompt, f"{aspect_ratio}_{model_choice}")
    
    # Determinar modelo real para logging
    model_map = {"gemini": MODEL_GEMINI, "imagen": MODEL_IMAGEN, "ideogram": MODEL_IDEOGRAM}
    actual_model = model_map.get(model_choice, MODEL_GEMINI)
    
    if use_cache:
        cached = check_cache(prompt_hash)
        if cached:
            log_api_usage(actual_model, "image_cache_hit", 0.0)
            return cached

    full_prompt = prompt + f"\n\nGenerate this image with a {aspect_ratio} aspect ratio."

    if model_choice == "ideogram":
        # ── IDEOGRAM v3 (REST API) ──
        if not IDEOGRAM_API_KEY:
            raise Exception("IDEOGRAM_API_KEY no configurada. Agrégala en .env")
        ideo_ar = IDEOGRAM_ASPECT_RATIOS.get(aspect_ratio, "ASPECT_1_1")
        resp = httpx.post(
            "https://api.ideogram.ai/v1/ideogram-v3/generate",
            headers={
                "Api-Key": IDEOGRAM_API_KEY,
                "Content-Type": "application/json",
            },
            json={
                "prompt": full_prompt,
                "aspect_ratio": ideo_ar,
                "rendering_speed": "TURBO",
            },
            timeout=120,
        )
        if resp.status_code != 200:
            raise Exception(f"Ideogram API error {resp.status_code}: {resp.text[:200]}")
        result_data = resp.json()
        image_url = result_data["data"][0]["url"]
        img_resp = httpx.get(image_url, timeout=60)
        if img_resp.status_code != 200:
            raise Exception("Error descargando imagen de Ideogram")
        image_data = img_resp.content

    elif model_choice == "imagen":
        # ── IMAGEN 4 (Google, difusión) ──
        response = client.models.generate_images(
            model=MODEL_IMAGEN,
            prompt=full_prompt,
            config=types.GenerateImagesConfig(
                number_of_images=1,
                aspect_ratio=aspect_ratio,
            ),
        )
        if not response.generated_images:
            raise Exception("La API no retornó imagen (Imagen 4)")
        image_data = response.generated_images[0].image.image_bytes

    else:
        # ── GEMINI FLASH IMAGE (LLM multimodal) ──
        response = client.models.generate_content(
            model=MODEL_GEMINI,
            contents=full_prompt,
            config=types.GenerateContentConfig(
                response_modalities=["TEXT", "IMAGE"],
            ),
        )
        image_data = None
        for part in response.candidates[0].content.parts:
            if part.inline_data and part.inline_data.mime_type.startswith("image/"):
                image_data = part.inline_data.data
                break
        if not image_data:
            raise Exception("La API no retornó imagen (Gemini Flash)")

    log_api_usage(actual_model, "image_generation", MODEL_COSTS.get(actual_model, 0.067))
    result = resize_image(image_data, target_w, target_h)

    # Guardar en caché para futuras solicitudes idénticas
    save_to_cache(prompt_hash, result)
    return result


@with_retry(max_retries=3, base_delay=1)
def generate_copys(client, tematica: dict) -> dict:
    """Genera 4 copys (uno por tono) usando Gemini texto."""
    try:
        copy_prompt = build_copy_prompt(
            tematica["nombre"],
            tematica["descripcion"],
            tematica["prompt"],
        )
        response = client.models.generate_content(
            model=TEXT_MODEL_ID,
            contents=copy_prompt,
            config=types.GenerateContentConfig(
                response_modalities=["TEXT"],
            ),
        )
        raw = response.text or ""
        log_api_usage(TEXT_MODEL_ID, "copy_generation", MODEL_COSTS.get(TEXT_MODEL_ID, 0.001))
        return parse_copys(raw)
    except Exception as e:
        return {"error": str(e)}


# ─────────────────────────────────────────────
# ROUTES: PAGES
# ─────────────────────────────────────────────

@app.get("/")
async def root():
    return FileResponse("static/index.html")


# ─────────────────────────────────────────────
# ROUTES: CATALOG
# ─────────────────────────────────────────────

@app.get("/api/catalog")
async def catalog():
    return get_catalog()


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "models": {
            "gemini": MODEL_GEMINI,
            "imagen": MODEL_IMAGEN,
            "ideogram": MODEL_IDEOGRAM,
        },
        "api_keys": {
            "gemini": bool(GEMINI_API_KEY),
            "ideogram": bool(IDEOGRAM_API_KEY),
        },
    }


# ─────────────────────────────────────────────
# ROUTES: TEMÁTICAS CRUD
# ─────────────────────────────────────────────

@app.get("/api/tematicas")
async def list_tematicas():
    return load_tematicas()


@app.post("/api/tematicas")
async def create_tematica(data: TematicaInput):
    tematicas = load_tematicas()
    new_id = slugify(data.nombre)

    if any(t["id"] == new_id for t in tematicas):
        raise HTTPException(400, f"Ya existe una temática con id '{new_id}'")

    tematica = {
        "id": new_id,
        "nombre": data.nombre,
        "descripcion": data.descripcion,
        "prompt": data.prompt,
    }
    tematicas.append(tematica)
    save_tematicas(tematicas)
    return tematica


@app.put("/api/tematicas/{tematica_id}")
async def update_tematica(tematica_id: str, data: TematicaInput):
    tematicas = load_tematicas()
    for i, t in enumerate(tematicas):
        if t["id"] == tematica_id:
            tematicas[i] = {**t, "nombre": data.nombre, "descripcion": data.descripcion, "prompt": data.prompt}
            save_tematicas(tematicas)
            return tematicas[i]
    raise HTTPException(404, "Temática no encontrada")


@app.delete("/api/tematicas/{tematica_id}")
async def delete_tematica(tematica_id: str):
    tematicas = load_tematicas()
    tematicas = [t for t in tematicas if t["id"] != tematica_id]
    save_tematicas(tematicas)
    return {"deleted": tematica_id}


# ─────────────────────────────────────────────
# ROUTES: GENERATION
# ─────────────────────────────────────────────

@app.post("/api/generate/single")
async def generate_single(req: GenerateSingleRequest):
    """Genera UNA imagen: temática × estilo."""
    tematicas = load_tematicas()
    tematica = next((t for t in tematicas if t["id"] == req.tematica_id), None)
    if not tematica:
        raise HTTPException(400, f"Temática '{req.tematica_id}' no existe")
    if req.estilo not in ESTILOS:
        raise HTTPException(400, f"Estilo '{req.estilo}' no existe")
    if req.resolucion not in RESOLUCIONES:
        raise HTTPException(400, f"Resolución '{req.resolucion}' no soportada")

    res_config = RESOLUCIONES[req.resolucion]
    target_w, target_h = map(int, req.resolucion.split("x"))

    # P2: Modo preview — genera a mitad de resolución
    if req.preview:
        target_w, target_h = target_w // 2, target_h // 2

    prompt = build_prompt(tematica["prompt"], req.estilo)
    client = get_gemini_client()
    
    # Determinar qué modelo usar
    model_choice = req.force_model if req.force_model in ["gemini", "imagen", "ideogram"] else ESTILOS[req.estilo].get("default_model", "gemini")

    try:
        image_bytes = generate_one_image(client, prompt, res_config["aspect_ratio"], target_w, target_h, use_cache=True, model_choice=model_choice)
    except Exception as e:
        raise HTTPException(500, f"Error: {str(e)}")

    # Generar copys para RRSS
    copys = generate_copys(client, tematica)

    # Guardar
    image_id = uuid.uuid4().hex[:12]
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{req.tematica_id}_{req.estilo}_{timestamp}_{image_id}.webp"
    filepath = GENERATED_DIR / filename
    filepath.write_bytes(image_bytes)

    entry = {
        "id": image_id,
        "filename": filename,
        "url": f"/generated/{filename}",
        "prompt_used": prompt,
        "tematica_id": req.tematica_id,
        "tematica_nombre": tematica["nombre"],
        "estilo": req.estilo,
        "resolucion": req.resolucion,
        "copys": copys,
        "created_at": datetime.now().isoformat(),
    }

    entries = load_metadata()
    entries.insert(0, entry)
    save_metadata(entries)

    return entry


@app.post("/api/generate/batch")
async def generate_batch(req: GenerateBatchRequest):
    """Genera UNA imagen por CADA estilo para la temática dada (en paralelo)."""
    tematicas = load_tematicas()
    tematica = next((t for t in tematicas if t["id"] == req.tematica_id), None)
    if not tematica:
        raise HTTPException(400, f"Temática '{req.tematica_id}' no existe")
    if req.resolucion not in RESOLUCIONES:
        raise HTTPException(400, f"Resolución '{req.resolucion}' no soportada")

    res_config = RESOLUCIONES[req.resolucion]
    target_w, target_h = map(int, req.resolucion.split("x"))
    client = get_gemini_client()

    # P2: Modo preview
    if req.preview:
        target_w, target_h = target_w // 2, target_h // 2

    # Generar copys UNA sola vez para la temática (no por cada estilo)
    copys = generate_copys(client, tematica)

    results = []
    errors = []
    entries = load_metadata()

    # P2: Generación paralela con semaphore para controlar concurrencia
    max_concurrent = max(1, min(req.max_concurrent, 5))  # Limitar entre 1-5
    semaphore = asyncio.Semaphore(max_concurrent)

    async def gen_estilo(estilo_key: str):
        async with semaphore:
            prompt = build_prompt(tematica["prompt"], estilo_key)
            model_choice = req.force_model if req.force_model in ["gemini", "imagen", "ideogram"] else ESTILOS[estilo_key].get("default_model", "gemini")
            try:
                image_bytes = await asyncio.to_thread(
                    generate_one_image, client, prompt,
                    res_config["aspect_ratio"], target_w, target_h, True, model_choice
                )

                image_id = uuid.uuid4().hex[:12]
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"{req.tematica_id}_{estilo_key}_{timestamp}_{image_id}.webp"
                filepath = GENERATED_DIR / filename
                filepath.write_bytes(image_bytes)

                entry = {
                    "id": image_id,
                    "filename": filename,
                    "url": f"/generated/{filename}",
                    "prompt_used": prompt,
                    "tematica_id": req.tematica_id,
                    "tematica_nombre": tematica["nombre"],
                    "estilo": estilo_key,
                    "resolucion": req.resolucion,
                    "copys": copys,
                    "created_at": datetime.now().isoformat(),
                }
                entries.insert(0, entry)
                results.append(entry)

            except Exception as e:
                errors.append({"estilo": estilo_key, "error": str(e)})

    # Ejecutar todas las generaciones en paralelo (limitado por semaphore)
    tasks = [gen_estilo(k) for k in ESTILOS]
    await asyncio.gather(*tasks)

    save_metadata(entries)
    return {"generated": results, "errors": errors, "total": len(results), "failed": len(errors)}


# ─────────────────────────────────────────────
# ROUTES: GALLERY
# ─────────────────────────────────────────────

@app.get("/api/gallery")
async def gallery(tematica: str | None = None, estilo: str | None = None, limit: int = 100):
    entries = load_metadata()
    if tematica:
        entries = [e for e in entries if e.get("tematica_id") == tematica]
    if estilo:
        entries = [e for e in entries if e["estilo"] == estilo]
    return entries[:limit]


@app.delete("/api/gallery/{image_id}")
async def delete_image(image_id: str):
    entries = load_metadata()
    target = next((e for e in entries if e["id"] == image_id), None)
    if not target:
        raise HTTPException(404, "Imagen no encontrada")

    filepath = GENERATED_DIR / target["filename"]
    if filepath.exists():
        filepath.unlink()

    entries = [e for e in entries if e["id"] != image_id]
    save_metadata(entries)
    return {"deleted": image_id}


# ─────────────────────────────────────────────
# ROUTES: USAGE & COST TRACKING
# ─────────────────────────────────────────────

@app.get("/api/usage")
async def get_usage(days: int = 30):
    """Consulta uso y costos estimados de API."""
    if not USAGE_FILE.exists():
        return {"entries": 0, "total_cost_usd": 0, "period_days": days, "breakdown": {}}
    log = json.loads(USAGE_FILE.read_text(encoding="utf-8"))
    cutoff = datetime.now() - timedelta(days=days)
    recent = [e for e in log if datetime.fromisoformat(e["timestamp"]) > cutoff]
    total = sum(e["estimated_cost_usd"] for e in recent)
    breakdown = {}
    for e in recent:
        model = e["model"]
        if model not in breakdown:
            breakdown[model] = {"count": 0, "cost_usd": 0}
        breakdown[model]["count"] += 1
        breakdown[model]["cost_usd"] = round(breakdown[model]["cost_usd"] + e["estimated_cost_usd"], 4)
    return {
        "entries": len(recent),
        "total_cost_usd": round(total, 4),
        "period_days": days,
        "breakdown": breakdown,
    }


# ─────────────────────────────────────────────
# REELS: VIDEO GENERATION (Kling 3.0 via fal.ai)
# ─────────────────────────────────────────────

import threading
import httpx

try:
    import fal_client
    FAL_AVAILABLE = True
except ImportError:
    FAL_AVAILABLE = False

FAL_KEY = os.getenv("FAL_KEY", "")
VIDEOS_DIR = Path("generated/videos")
VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
VIDEO_METADATA_FILE = GENERATED_DIR / "videos_metadata.json"

# In-memory job tracker
video_jobs: dict[str, dict] = {}

from templates import build_video_prompt, MOVIMIENTOS


def load_video_metadata() -> list[dict]:
    if VIDEO_METADATA_FILE.exists():
        return json.loads(VIDEO_METADATA_FILE.read_text(encoding="utf-8"))
    return []


def save_video_metadata(entries: list[dict]):
    VIDEO_METADATA_FILE.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")


class ReelRequest(BaseModel):
    tematica_id: str
    movimiento: str
    estilo: str | None = None
    prompt_style: str = "literal"  # "literal" or "abstracto"
    mode: str = "text"
    image_id: str | None = None
    duration: int = 4


def _run_video_generation(job_id: str, req: ReelRequest):
    """Background thread for video generation."""
    try:
        video_jobs[job_id]["status"] = "generating"

        tematicas = load_tematicas()
        tematica = next((t for t in tematicas if t["id"] == req.tematica_id), None)
        if not tematica:
            video_jobs[job_id] = {"status": "error", "error": "Temática no encontrada"}
            return

        prompt = build_video_prompt(tematica["prompt"], req.movimiento, req.estilo, req.prompt_style)
        duration = str(max(3, min(5, req.duration)))

        os.environ["FAL_KEY"] = FAL_KEY

        if req.mode == "image" and req.image_id:
            # Find the image in gallery
            entries = load_metadata()
            img_entry = next((e for e in entries if e["id"] == req.image_id), None)
            if not img_entry:
                video_jobs[job_id] = {"status": "error", "error": "Imagen no encontrada"}
                return

            # Read image and upload to fal
            img_path = GENERATED_DIR / img_entry["filename"]
            image_url = fal_client.upload_file(img_path)

            result = fal_client.subscribe(
                "fal-ai/kling-video/v3/pro/image-to-video",
                arguments={
                    "prompt": prompt,
                    "image_url": image_url,
                    "duration": duration,
                    "aspect_ratio": "9:16",
                    "negative_prompt": "blur, distort, low quality, watermark, logo, text, letters, words",
                    "cfg_scale": 0.5,
                    "generate_audio": False,
                },
            )
        else:
            result = fal_client.subscribe(
                "fal-ai/kling-video/v3/pro/text-to-video",
                arguments={
                    "prompt": prompt,
                    "duration": duration,
                    "aspect_ratio": "9:16",
                    "negative_prompt": "blur, distort, low quality, watermark, logo, text, letters, words",
                    "cfg_scale": 0.5,
                    "generate_audio": False,
                },
            )

        # Download the video
        video_url = result["video"]["url"]
        video_data = httpx.get(video_url).content

        video_id = uuid.uuid4().hex[:12]
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"reel_{req.tematica_id}_{req.movimiento}_{timestamp}_{video_id}.mp4"
        filepath = VIDEOS_DIR / filename
        filepath.write_bytes(video_data)

        entry = {
            "id": video_id,
            "filename": filename,
            "url": f"/generated/videos/{filename}",
            "prompt_used": prompt,
            "tematica_id": req.tematica_id,
            "tematica_nombre": tematica["nombre"],
            "movimiento": req.movimiento,
            "estilo": req.estilo,
            "prompt_style": req.prompt_style,
            "mode": req.mode,
            "duration": duration,
            "created_at": datetime.now().isoformat(),
        }

        entries = load_video_metadata()
        entries.insert(0, entry)
        save_video_metadata(entries)

        video_jobs[job_id] = {"status": "done", "entry": entry}

    except Exception as e:
        video_jobs[job_id] = {"status": "error", "error": str(e)}


@app.post("/api/reels/generate")
async def generate_reel(req: ReelRequest):
    """Inicia generación de reel en background."""
    if not FAL_AVAILABLE:
        raise HTTPException(500, "fal-client no instalado. Ejecuta: pip install fal-client")
    if not FAL_KEY:
        raise HTTPException(500, "FAL_KEY no configurada en .env")
    if req.movimiento not in MOVIMIENTOS:
        raise HTTPException(400, f"Movimiento '{req.movimiento}' no existe")
    if req.duration < 3 or req.duration > 5:
        raise HTTPException(400, "Duración debe ser entre 3 y 5 segundos")

    job_id = uuid.uuid4().hex[:12]
    video_jobs[job_id] = {"status": "queued"}

    thread = threading.Thread(target=_run_video_generation, args=(job_id, req))
    thread.start()

    return {"job_id": job_id, "status": "queued"}


@app.get("/api/reels/status/{job_id}")
async def reel_status(job_id: str):
    """Consulta estado de generación de reel."""
    job = video_jobs.get(job_id)
    if not job:
        raise HTTPException(404, "Job no encontrado")
    return job


@app.get("/api/reels/gallery")
async def reels_gallery(tematica: str | None = None, limit: int = 50):
    entries = load_video_metadata()
    if tematica:
        entries = [e for e in entries if e.get("tematica_id") == tematica]
    return entries[:limit]


@app.delete("/api/reels/{video_id}")
async def delete_reel(video_id: str):
    entries = load_video_metadata()
    target = next((e for e in entries if e["id"] == video_id), None)
    if not target:
        raise HTTPException(404, "Video no encontrado")

    filepath = VIDEOS_DIR / target["filename"]
    if filepath.exists():
        filepath.unlink()

    entries = [e for e in entries if e["id"] != video_id]
    save_video_metadata(entries)
    return {"deleted": video_id}


@app.get("/api/reels/health")
async def reels_health():
    return {
        "fal_available": FAL_AVAILABLE,
        "fal_key_set": bool(FAL_KEY),
        "provider": "Kling 3.0 Pro via fal.ai",
    }
