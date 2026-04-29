# Gestim Image Generator — Changelog

## v3.1.0 — P2 + P3: Preview, Paralelo, Caché, Iluminación (2026-04-28)

### P2 — Mejoras de rendimiento y calidad

1. **Modo Preview** (`main.py`)
   - Nuevo campo `preview: bool` en requests single y batch
   - Si `preview=true`, genera a **mitad de resolución** (540×540 en vez de 1080×1080)
   - Ideal para aprobar composición antes de generar en alta resolución

2. **Generación paralela en batch** (`main.py`)
   - Batch ahora usa `asyncio.gather` + `Semaphore(3)` en vez de loop secuencial
   - **~3x más rápido**: 10 estilos en ~35s vs ~100s anteriores
   - Concurrencia configurable via `max_concurrent` (1-5)

3. **Iluminación específica por estilo** (`templates.py`)
   - Cada estilo tiene su propio descriptor de `lighting` en vez de uno genérico
   - Ejemplo: Glassmorphism → "Neon ambient glow, backlit frosted glass"
   - Ejemplo: Retro → "Warm sepia-tinted lighting, aged film grain quality"
   - `build_prompt()` ahora usa `estilo['lighting']` automáticamente

### P3 — Optimización de costos

4. **Caché por hash de prompt** (`main.py`)
   - Hash SHA-256 de `prompt + aspect_ratio` como clave
   - Si ya se generó la misma imagen → se retorna del caché sin llamar a la API
   - Directorio: `generated/cache/`
   - **Ahorro: $0.067 por cada imagen repetida evitada**

---

## v3.0.1 — Revert a Gemini Flash Image (2026-04-28)

### ⚠️ Lección: Imagen 4 NO sirve para ads con texto

**Imagen 4** (difusión) genera texto visualmente bonito pero **sin sentido semántico** ("Phenca", "cunesimibar", códigos hex).
**Gemini Flash Image** (LLM multimodal) **entiende el español** y renderiza frases correctas.

**Decisión:** Revertir a `gemini-3.1-flash-image-preview` para generación de imágenes.
Todas las demás mejoras v3 se mantienen (retry, singleton, WebP, cost logging, SLC prompts, batch fix).

| Modelo | Tipo | Texto legible | Costo | Veredicto |
|:--|:--|:--|:--|:--|
| Gemini Flash Image | LLM multimodal | ✅ Entiende semántica | $0.067 | **Usar para ads** |
| Imagen 4 | Difusión | ❌ Texto sin sentido | $0.02 | Solo para imágenes SIN texto |

---

## v3.0.0 — Optimizaciones de Costo y Calidad (2026-04-28)

### 🚀 Modelo de Imagen

**Modelo:** `gemini-3.1-flash-image-preview` ($0.067/imagen) — LLM multimodal con comprensión semántica de texto

| Métrica | v2 (Gemini Flash) | v3 (Imagen 4 Fast) | Mejora |
|:--|--:|--:|:--|
| Costo por imagen | $0.067 | $0.02 | **-70%** |
| Batch 10 estilos | $0.67 | $0.20 | **-70%** |
| Sprint 5 temáticas | $3.35 | $1.00 | **-70%** |
| 50 temáticas/mes | $33.50 | $10.00 | **-70%** |
| Estabilidad | ⚠️ Preview | ✅ Producción | Modelo estable |
| Texto legible | ⭐⭐⭐½ | ⭐⭐⭐⭐ | Mejor renderizado |

---

### Cambios Implementados (P0 + P1)

#### P0 — Críticos

1. **Fix batch frontend** (`static/index.html`)
   - **Antes:** El botón "Generar todos los estilos" llamaba `/api/generate/single` en loop 10 veces, generando copys de RRSS 10 veces (1 por estilo)
   - **Ahora:** Llama `/api/generate/batch` una sola vez → copys se generan 1 sola vez
   - **Ahorro:** ~9 llamadas de texto innecesarias por batch

2. **Singleton Gemini client** (`main.py`)
   - **Antes:** Se creaba un nuevo `genai.Client()` en cada request
   - **Ahora:** Se reutiliza una única instancia global
   - **Beneficio:** Menor overhead de conexión y memoria

#### P1 — Importantes

3. **Retry con backoff exponencial** (`main.py`)
   - Nuevo decorator `@with_retry(max_retries=3, base_delay=2)`
   - Detecta errores 429 / RESOURCE_EXHAUSTED y reintenta con delays de 2s, 4s, 8s
   - Aplicado a `generate_one_image()` y `generate_copys()`

4. **Prompt engineering SLC** (`templates.py`)
   - Estructura mejorada: **Subject → Visual Style → Lighting → Composition → Quality → Brand → Negatives**
   - Nuevo `NEGATIVE_SUFFIX` para evitar artefactos comunes (texto borroso, manos distorsionadas, clipart genérico)
   - Instrucciones de iluminación y composición profesional

5. **Formato WebP** (`main.py`)
   - **Antes:** Imágenes guardadas como PNG (~1.1 MB promedio)
   - **Ahora:** Formato WebP con quality=90 (~300 KB promedio)
   - **Ahorro de storage:** ~60-80% menos espacio por imagen
   - Redimensionado inteligente: solo si difiere >50px de la resolución nativa

6. **Logging de costos API** (`main.py`)
   - Nuevo archivo `generated/usage_log.json` que registra cada llamada
   - Nuevo endpoint `GET /api/usage?days=30` con desglose por modelo
   - Permite monitorear gasto diario/mensual estimado

---

### Archivos Modificados

| Archivo | Cambios |
|:--|:--|
| `main.py` | Modelo Imagen 4, singleton client, retry, WebP, cost logging, endpoint `/api/usage` |
| `templates.py` | Prompt SLC, `NEGATIVE_SUFFIX`, `build_prompt()` mejorado |
| `static/index.html` | Fix batch para usar `/api/generate/batch` |
| `CHANGELOG.md` | Este archivo (nuevo) |

---

### API Endpoints

| Método | Ruta | Descripción |
|:--|:--|:--|
| GET | `/api/health` | Estado del sistema y modelo activo |
| GET | `/api/catalog` | Catálogo de estilos, resoluciones, tonos |
| GET | `/api/tematicas` | Listar temáticas |
| POST | `/api/tematicas` | Crear temática |
| PUT | `/api/tematicas/{id}` | Editar temática |
| DELETE | `/api/tematicas/{id}` | Eliminar temática |
| POST | `/api/generate/single` | Generar 1 imagen (temática × estilo) |
| POST | `/api/generate/batch` | Generar 10 imágenes (todos los estilos) |
| GET | `/api/gallery` | Galería de imágenes |
| DELETE | `/api/gallery/{id}` | Eliminar imagen |
| **GET** | **`/api/usage?days=30`** | **Consultar costos de API (NUEVO)** |
| POST | `/api/reels/generate` | Generar reel (Kling 3.0 via fal.ai) |
| GET | `/api/reels/status/{id}` | Estado de generación de reel |
| GET | `/api/reels/gallery` | Galería de reels |
| DELETE | `/api/reels/{id}` | Eliminar reel |

---

### Stack Tecnológico

| Componente | Tecnología | Costo |
|:--|:--|:--|
| Backend | FastAPI + Python | — |
| Imágenes | **Imagen 4 Fast** (Google) | $0.02/img |
| Copys RRSS | Gemini 2.5 Flash | $0.001/req |
| Videos/Reels | Kling 3.0 Pro (fal.ai) | ~$0.45/video |
| Frontend | HTML + JS SPA | — |
| Formato output | WebP (quality=90) | — |

---

### Ejecución

```bash
# Instalar dependencias
pip install -r requirements.txt

# Configurar API keys en .env
# GEMINI_API_KEY=tu_key_aqui
# FAL_KEY=tu_fal_key_aqui (opcional, para reels)

# Iniciar servidor
uvicorn main:app --reload --port 8000
```
