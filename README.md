# Gestim Image Generator 🖼️

Servicio local para generar imágenes publicitarias para las redes sociales de Gestim, usando **Nano Banana 2** (Gemini 3.1 Flash Image) de Google.

## Características

- **6 temáticas** predefinidas para Gestim (dolor WhatsApp, orden, identidad chilena, funcionalidades, tips, social proof)
- **4 estilos visuales** (minimalista, futurista, corporativo, ilustrativo)
- **3 variantes** de prompt por cada combinación temática × estilo
- **5 resoluciones** preconfiguradas (1080×1080 por defecto, + stories, landscape, etc.)
- **Texto personalizado** opcional para prompts custom
- **Galería local** con filtros, descarga y eliminación
- Sin publicación automática — tú decides qué y cuándo publicar

## Setup rápido

```bash
# 1. Clonar o copiar el proyecto
cd gestim-imagegen

# 2. Crear entorno virtual
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Configurar API key
cp .env.example .env
# Editar .env y pegar tu GEMINI_API_KEY
# Obtén una en: https://aistudio.google.com/apikey

# 5. Ejecutar
uvicorn main:app --reload --port 8000
```

Abre **http://localhost:8000** en tu navegador.

## Estructura del proyecto

```
gestim-imagegen/
├── main.py           # Backend FastAPI
├── templates.py      # Sistema de prompt templates
├── static/
│   └── index.html    # Frontend (single file)
├── generated/        # Imágenes generadas (auto-creado)
│   └── metadata.json # Registro de imágenes
├── requirements.txt
├── .env.example
└── README.md
```

## API Endpoints

| Método | Ruta | Descripción |
|--------|------|-------------|
| `GET` | `/` | Frontend |
| `GET` | `/api/catalog` | Temáticas, estilos y resoluciones |
| `POST` | `/api/generate` | Generar imagen |
| `GET` | `/api/gallery` | Listar imágenes (filtros opcionales) |
| `DELETE` | `/api/gallery/{id}` | Eliminar imagen |
| `GET` | `/api/health` | Estado del servicio |

## Modelo

Usa **Nano Banana 2** (`gemini-3.1-flash-image-preview`), el modelo de generación de imágenes más reciente de Google. Ofrece renderizado de texto preciso, generación rápida, y soporte multi-resolución.

## Costos estimados

El pricing de Nano Banana 2 vía Google AI Studio depende de la resolución. Consulta [ai.google.dev/pricing](https://ai.google.dev/pricing) para tarifas actualizadas. Para volumen bajo (< 50 imágenes/día), el costo es muy bajo.
