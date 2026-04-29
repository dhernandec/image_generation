"""
Gestim Image Generator v2 - Prompt Template System
8 estilos visuales + temáticas dinámicas desde UI
Paleta corporativa Gestim integrada en cada estilo
"""

import json
from pathlib import Path

# ─────────────────────────────────────────────
# COLORES CORPORATIVOS GESTIM
# ─────────────────────────────────────────────

BRAND = {
    "primary": "#3565A0",
    "primary_dark": "#1A2B4A",
    "accent": "#4A7CC9",
    "light": "#E8EFF8",
    "white": "#FFFFFF",
}

BRAND_PROMPT_SUFFIX = (
    "IMPORTANT COLOR DIRECTIVE: Use a color palette inspired by these brand colors: "
    "primary royal blue (#3565A0), dark navy (#1A2B4A), bright blue accent (#4A7CC9), "
    "and light blue (#E8EFF8). These should be dominant throughout the composition. "
    "All text in the image MUST be in Chilean Spanish. "
    "Do NOT include any brand name, logo, or watermark. "
    "High quality image suitable for social media advertising."
)

NEGATIVE_SUFFIX = (
    "AVOID the following: blurry or misspelled text, distorted hands or fingers, "
    "watermarks, stock photo logos, low resolution artifacts, "
    "cluttered composition, inconsistent color palette, "
    "generic clipart style, oversaturated colors, amateur typography."
)

# ─────────────────────────────────────────────
# 10 ESTILOS VISUALES
# ─────────────────────────────────────────────

ESTILOS = {
    "minimalista": {
        "nombre": "Minimalista",
        "descripcion": "Clean, espacios blancos, tipografía",
        "icon": "◻",
        "modifier": (
            "Minimalist design. Clean white background, generous negative space. "
            "Simple geometric shapes, accent color royal blue (#3565A0). "
            "Modern sans-serif typography. Flat design, elegant composition."
        ),
        "lighting": "Even, flat studio lighting. No harsh shadows. Pure white environment with subtle ambient fill.",
        "default_model": "ideogram",  # Requiere precisión tipográfica
    },
    "corporativo": {
        "nombre": "Corporativo",
        "descripcion": "Profesional, confiable, sobrio",
        "icon": "◆",
        "modifier": (
            "Corporate professional style. Royal blue (#3565A0) primary, white backgrounds, "
            "dark navy (#1A2B4A) text. Structured layout, clean lines. "
            "Business-appropriate, polished, credible. Conveys reliability."
        ),
        "lighting": "Professional office lighting, subtle side fill light, clean and crisp. Neutral white balance.",
        "default_model": "ideogram",  # Publicidad clásica, requiere buen texto
    },
    "ilustrativo": {
        "nombre": "Ilustrativo",
        "descripcion": "Flat design, iconografía, amigable",
        "icon": "◉",
        "modifier": (
            "Flat illustration style. Friendly vector-like characters. "
            "Royal blue (#3565A0) and bright blue (#4A7CC9) with warm accents. "
            "Bold solid colors, playful shapes. Approachable and engaging."
        ),
        "lighting": "Bright, even cartoon lighting with no realistic shadows. Flat color fills, cheerful atmosphere.",
        "default_model": "gemini",  # Ilustraciones y vectores
    },
    "fotorrealista": {
        "nombre": "Fotorrealista",
        "descripcion": "Fotos premium, escenas reales",
        "icon": "◎",
        "modifier": (
            "Photorealistic premium photography. Natural lighting, shallow depth of field. "
            "Professional workspace setting. Blue tone color grading (#3565A0, #4A7CC9). "
            "High-end commercial feel. Clean, aspirational, magazine-quality."
        ),
        "lighting": "Golden hour warm sidelight, shallow depth of field with bokeh. Cinematic color grading.",
        "default_model": "gemini",  # Fotografía premium
    },
    "glassmorphism": {
        "nombre": "Glassmorphism",
        "descripcion": "Vidrio, gradientes, profundidad",
        "icon": "◇",
        "modifier": (
            "Glassmorphism design. Frosted glass cards with blur effects. "
            "Gradient from dark navy (#1A2B4A) to royal blue (#3565A0). "
            "Floating glass surfaces, soft shadows, light refraction. "
            "Bright blue (#4A7CC9) highlights. Layered depth, premium SaaS aesthetic."
        ),
        "lighting": "Neon ambient glow from behind glass surfaces. Backlit frosted glass, subtle rim lighting and light refraction.",
        "default_model": "gemini",  # Texturas y efectos visuales
    },
    "isometrico": {
        "nombre": "3D Isométrico",
        "descripcion": "Escenas 3D cartoon, isométricas",
        "icon": "◫",
        "modifier": (
            "Isometric 3D illustration. Cute detailed miniature scenes in isometric perspective. "
            "Clean 3D objects with soft shadows. "
            "Royal blue (#3565A0), bright blue (#4A7CC9), light blue (#E8EFF8) palette. "
            "Toy-like quality, claymation or low-poly 3D aesthetic."
        ),
        "lighting": "Soft top-down directional light at 45° angle. Gentle cartoon-style shadows. Clean, toy-like illumination.",
        "default_model": "gemini",  # Escenas 3D
    },
    "duotono": {
        "nombre": "Duotono",
        "descripcion": "2 colores contrastantes, alto impacto",
        "icon": "◐",
        "modifier": (
            "Duotone design with only two contrasting colors: dark navy (#1A2B4A) and bright blue (#4A7CC9). "
            "All imagery rendered in these two tones only, like a duotone print. "
            "High contrast, bold graphic impact, editorial poster aesthetic. "
            "Strong silhouettes and shapes. Dramatic, modern, and striking."
        ),
        "lighting": "High contrast single spotlight creating dramatic chiaroscuro. Deep shadows, strong silhouettes.",
        "default_model": "ideogram",  # Pósters con texto de impacto
    },
    "retro": {
        "nombre": "Retro / Vintage",
        "descripcion": "Texturas papel, tipografía clásica, nostalgia",
        "icon": "◈",
        "modifier": (
            "Retro vintage design. Aged paper textures, worn edges, classic serif typography. "
            "Muted color palette with royal blue (#3565A0) as a faded dominant tone and "
            "warm sepia undertones. Halftone dot patterns, old print imperfections. "
            "Mid-century advertising aesthetic. Nostalgic yet professional."
        ),
        "lighting": "Warm sepia-tinted lighting with faded edges. Soft tungsten warmth, aged film grain quality.",
        "default_model": "ideogram",  # Tipografía clásica publicitaria
    },
    "degradado": {
        "nombre": "Degradado",
        "descripcion": "Gradientes vibrantes, colores fluidos",
        "icon": "◕",
        "modifier": (
            "Vibrant gradient design. Smooth flowing color transitions as the main visual element. "
            "Primary gradient from royal blue (#3565A0) through bright blue (#4A7CC9) to light blue (#E8EFF8). "
            "Fluid organic shapes, abstract color blobs, modern mesh gradients. "
            "Bold, energetic, and contemporary. Social media native aesthetic."
        ),
        "lighting": "Self-luminous gradient glow. Colors emit their own light. Vibrant, energetic ambient radiance.",
        "default_model": "gemini",  # Fondos abstractos
    },
    "lineart": {
        "nombre": "Line Art",
        "descripcion": "Líneas finas, elegante y limpio",
        "icon": "◌",
        "modifier": (
            "Line art illustration style. Thin precise lines on white background, "
            "drawn in dark navy (#1A2B4A) with selective royal blue (#3565A0) color fills as accents. "
            "Technical drawing quality, architectural precision. "
            "Minimal color usage, maximum elegance. Clean, sophisticated, and refined."
        ),
        "lighting": "Clean, even white background illumination. No shadows, pure line work visibility.",
        "default_model": "gemini",  # Estilo visual técnico
    },
}

# ─────────────────────────────────────────────
# RESOLUCIONES
# ─────────────────────────────────────────────

RESOLUCIONES = {
    "1080x1080": {"aspect_ratio": "1:1", "label": "Cuadrado (Feed IG/FB)", "default": True},
    "1080x1920": {"aspect_ratio": "9:16", "label": "Vertical (Stories/Reels)"},
    "1920x1080": {"aspect_ratio": "16:9", "label": "Horizontal (YouTube/LinkedIn)"},
    "1080x1350": {"aspect_ratio": "4:5", "label": "Retrato (Feed IG óptimo)"},
    "1200x630":  {"aspect_ratio": "3:2", "label": "Landscape (Facebook link)"},
}

# ─────────────────────────────────────────────
# TEMÁTICAS (almacenadas en JSON)
# ─────────────────────────────────────────────

TEMATICAS_FILE = Path("tematicas.json")

DEFAULT_TEMATICAS = [
    {
        "id": "dolor_whatsapp",
        "nombre": "Dolor de WhatsApp",
        "descripcion": "El caos de gestionar clientes por chat",
        "prompt": (
            "Una escena que representa el caos de un contador chileno gestionando clientes por WhatsApp. "
            "Múltiples notificaciones acumulándose, documentos desordenados, mensajes sin respuesta, estrés digital. "
            "Texto destacado: '¿Todavía gestionas todo por WhatsApp?'"
        ),
    },
    {
        "id": "orden_control",
        "nombre": "Orden y Control",
        "descripcion": "La promesa: todo organizado",
        "prompt": (
            "Escena limpia y ordenada de gestión contable. Dashboard digital con documentos clasificados, "
            "flujos claros, check marks. Texto: 'Todo en un solo lugar'. Calma y eficiencia profesional."
        ),
    },
    {
        "id": "identidad_chilena",
        "nombre": "Identidad Chilena",
        "descripcion": "Gestim es chileno, para contadores chilenos",
        "prompt": (
            "Imagen que celebra la identidad chilena en contexto contable profesional. "
            "Referencias sutiles a Chile: cordillera, colores patrios. "
            "Texto: 'Hecho en Chile, para contadores chilenos'. Orgullo local con modernidad."
        ),
    },
    {
        "id": "funcionalidades",
        "nombre": "Funcionalidades",
        "descripcion": "Features de la plataforma",
        "prompt": (
            "Mockup elegante de dashboard contable: lista de clientes, documentos recientes, "
            "alertas de vencimiento, métricas clave. Texto: 'Tu escritorio contable digital'. Interfaz moderna y limpia."
        ),
    },
    {
        "id": "tips_contables",
        "nombre": "Tips Contables",
        "descripcion": "Contenido educativo",
        "prompt": (
            "Infografía visual sobre fechas clave del SII para contadores chilenos. "
            "Calendario con F29, declaración de renta, IVA. "
            "Texto: 'Fechas clave que no puedes olvidar'. Informativo y profesional."
        ),
    },
    {
        "id": "social_proof",
        "nombre": "Social Proof",
        "descripcion": "Métricas, testimonios, comunidad",
        "prompt": (
            "Hito de comunidad: contador numérico grande mostrando usuarios. "
            "Energía positiva, celebración. Texto: 'Contadores ya confían en nosotros'. Momentum."
        ),
    },
]


def load_tematicas() -> list[dict]:
    if TEMATICAS_FILE.exists():
        return json.loads(TEMATICAS_FILE.read_text(encoding="utf-8"))
    save_tematicas(DEFAULT_TEMATICAS)
    return DEFAULT_TEMATICAS


def save_tematicas(tematicas: list[dict]):
    TEMATICAS_FILE.write_text(json.dumps(tematicas, ensure_ascii=False, indent=2), encoding="utf-8")


def build_prompt(tematica_prompt: str, estilo_key: str) -> str:
    """Construye prompt con estructura SLC (Subject, Lighting, Composition) + negative prompts."""
    estilo = ESTILOS[estilo_key]
    lighting = estilo.get("lighting", "Professional lighting with soft shadows.")
    return (
        f"Generate a high-quality professional advertising image.\n\n"
        f"SUBJECT: {tematica_prompt}\n\n"
        f"VISUAL STYLE: {estilo['modifier']}\n\n"
        f"LIGHTING: {lighting}\n\n"
        f"COMPOSITION: Clear visual hierarchy with balanced layout. "
        f"Adequate negative space for text overlay in post-production. "
        f"Rule of thirds applied where appropriate.\n\n"
        f"QUALITY: Ultra-detailed, professional advertising quality, "
        f"sharp focus, rich textures, magazine-worthy output.\n\n"
        f"{BRAND_PROMPT_SUFFIX}\n\n"
        f"{NEGATIVE_SUFFIX}"
    )


# ─────────────────────────────────────────────
# TONOS PARA COPYS DE REDES SOCIALES
# ─────────────────────────────────────────────

TONOS = {
    "profesional": {
        "nombre": "Profesional",
        "icon": "💼",
        "instruccion": (
            "Tono profesional, serio y confiable. Lenguaje directo, sin jerga informal. "
            "Transmite autoridad y experiencia. Frases cortas y contundentes."
        ),
    },
    "cercano": {
        "nombre": "Cercano",
        "icon": "🤝",
        "instruccion": (
            "Tono cercano y coloquial chileno. Como un colega contador hablándole a otro. "
            "Usa expresiones chilenas naturales (ej: 'la pega', 'cachar', 'al tiro', 'la firme'). "
            "Relajado pero profesional, con humor sutil."
        ),
    },
    "provocador": {
        "nombre": "Provocador",
        "icon": "🔥",
        "instruccion": (
            "Tono provocador y directo. Empieza con una pregunta incómoda o una afirmación fuerte "
            "que toque el dolor del contador. Call to action claro y urgente al final. "
            "Genera incomodidad productiva. Sin rodeos."
        ),
    },
    "educativo": {
        "nombre": "Educativo",
        "icon": "📚",
        "instruccion": (
            "Tono educativo e informativo. Comparte un tip, dato o aprendizaje útil. "
            "Estructura clara: contexto breve, dato clave, conclusión práctica. "
            "Posiciona como referente de conocimiento contable."
        ),
    },
}


def build_copy_prompt(tematica_nombre: str, tematica_desc: str, tematica_prompt: str) -> str:
    """Construye el prompt para que Gemini genere 4 copys en distintos tonos."""
    tonos_block = "\n".join(
        f"- **{t['nombre']}**: {t['instruccion']}"
        for t in TONOS.values()
    )

    return (
        f"Eres un experto en marketing digital y copywriting para redes sociales en Chile. "
        f"Gestim es una plataforma SaaS chilena para contadores que organiza la gestión de clientes y documentos.\n\n"
        f"Se acaba de crear una imagen publicitaria con esta temática:\n"
        f"- Nombre: {tematica_nombre}\n"
        f"- Descripción: {tematica_desc}\n"
        f"- Concepto visual: {tematica_prompt}\n\n"
        f"Genera EXACTAMENTE 4 textos para publicar esta imagen en Instagram/Facebook/LinkedIn. "
        f"Cada texto debe ser de un tono diferente:\n{tonos_block}\n\n"
        f"REGLAS:\n"
        f"- Cada copy debe tener máximo 280 caracteres (sin contar hashtags)\n"
        f"- Incluir 3-5 hashtags relevantes al final de CADA copy\n"
        f"- Los hashtags deben incluir siempre #Gestim y #ContadoresChile\n"
        f"- NO usar emojis en exceso, máximo 2 por copy\n"
        f"- Escribir en español chileno natural\n"
        f"- Cada copy debe poder funcionar de forma independiente\n\n"
        f"FORMATO DE RESPUESTA (respeta este formato exacto, sin markdown extra):\n"
        f"---PROFESIONAL---\n[copy profesional aquí]\n"
        f"---CERCANO---\n[copy cercano aquí]\n"
        f"---PROVOCADOR---\n[copy provocador aquí]\n"
        f"---EDUCATIVO---\n[copy educativo aquí]\n"
    )


def parse_copys(raw_text: str) -> dict:
    """Parsea la respuesta de Gemini en un dict de copys por tono."""
    copys = {}
    markers = {
        "---PROFESIONAL---": "profesional",
        "---CERCANO---": "cercano",
        "---PROVOCADOR---": "provocador",
        "---EDUCATIVO---": "educativo",
    }

    for marker, key in markers.items():
        start = raw_text.find(marker)
        if start == -1:
            continue
        start += len(marker)
        # Find next marker or end
        next_start = len(raw_text)
        for other_marker in markers:
            if other_marker == marker:
                continue
            pos = raw_text.find(other_marker, start)
            if pos != -1 and pos < next_start:
                next_start = pos
        copys[key] = raw_text[start:next_start].strip()

    return copys


# ─────────────────────────────────────────────
# ESTILOS DE MOVIMIENTO PARA REELS
# ─────────────────────────────────────────────

MOVIMIENTOS = {
    "zoom_suave": {
        "nombre": "Zoom Suave",
        "descripcion": "Acercamiento lento y elegante",
        "icon": "🔍",
        "modifier": (
            "Very slow, smooth zoom-in towards the center of the composition. "
            "Gentle cinematic movement, no abrupt changes. Professional feel. "
            "Subtle depth-of-field shift as the camera approaches."
        ),
    },
    "paneo": {
        "nombre": "Paneo Lateral",
        "descripcion": "Movimiento horizontal suave",
        "icon": "↔",
        "modifier": (
            "Smooth horizontal pan from left to right across the scene. "
            "Steady, cinematic camera movement. Elements reveal progressively "
            "as the camera glides. Professional, polished motion."
        ),
    },
    "paralaje": {
        "nombre": "Paralaje",
        "descripcion": "Efecto de profundidad con capas",
        "icon": "🎭",
        "modifier": (
            "Parallax depth effect with foreground and background moving at different speeds. "
            "Creates a sense of 3D depth from a 2D composition. "
            "Subtle, elegant movement that adds dimension."
        ),
    },
    "flotante": {
        "nombre": "Flotante",
        "descripcion": "Elementos que flotan suavemente",
        "icon": "☁",
        "modifier": (
            "Elements gently floating and drifting in the scene. "
            "Soft, dreamy movement like objects suspended in air. "
            "Very subtle bobbing and rotating. Calming, professional aesthetic."
        ),
    },
    "revelado": {
        "nombre": "Revelado",
        "descripcion": "Elementos aparecen gradualmente",
        "icon": "✨",
        "modifier": (
            "Elements gradually reveal and appear in the scene with smooth fade-in transitions. "
            "Text and graphics emerge elegantly, one after another. "
            "Clean, professional reveal animation, building anticipation."
        ),
    },
}


def build_video_prompt(tematica_prompt: str, movimiento_key: str, estilo_key: str | None = None, prompt_style: str = "literal") -> str:
    """Construye prompt para generación de video.
    prompt_style: 'literal' (escena tal cual) o 'abstracto' (solo atmósfera, sin objetos con texto)
    """
    mov = MOVIMIENTOS[movimiento_key]
    # Strip text instructions from thematic prompt for video
    clean_prompt = tematica_prompt
    for marker in ["Texto destacado:", "Texto en español:", "Texto:"]:
        idx = clean_prompt.find(marker)
        if idx != -1:
            end = clean_prompt.find(".", idx)
            if end != -1:
                clean_prompt = clean_prompt[:idx] + clean_prompt[end+1:]
            else:
                clean_prompt = clean_prompt[:idx]

    style_block = ""
    if estilo_key and estilo_key in ESTILOS:
        style_block = f"Visual aesthetic: {ESTILOS[estilo_key]['modifier']}\n\n"

    # Abstract mode: transform to avoid any object that renders text
    abstract_block = ""
    if prompt_style == "abstracto":
        abstract_block = (
            "ABSTRACT MODE: Interpret the scene concept as pure atmosphere and emotion. "
            "Do NOT show any screens, phones, tablets, computers, monitors, documents, papers, "
            "books, calendars, notebooks, sticky notes, whiteboards, or ANY object that typically "
            "contains text or writing. Instead, represent the concept through: "
            "abstract shapes, light and shadow, color gradients, blurred motion, "
            "hands and gestures (without holding devices), facial expressions, "
            "atmospheric lighting, particle effects, smooth surfaces, and emotional mood. "
            "Think of it as a cinematic mood piece, not a literal depiction.\n\n"
        )

    return (
        f"Short 4-second cinematic reel for social media advertising. "
        f"Vertical 9:16 format. Smooth, professional motion.\n\n"
        f"{abstract_block}"
        f"Scene concept: {clean_prompt.strip()}\n\n"
        f"{style_block}"
        f"Motion style: {mov['modifier']}\n\n"
        f"Color palette: royal blue (#3565A0), dark navy (#1A2B4A), bright blue (#4A7CC9), "
        f"light blue (#E8EFF8). These colors must be dominant.\n"
        f"CRITICAL: Do NOT include ANY text, words, letters, numbers, titles, subtitles, "
        f"captions, or typography in the video. The video must be purely visual with NO text at all. "
        f"No brand logos, no watermarks, no overlays with words.\n"
        f"High quality cinematic footage, suitable for Instagram Reels or TikTok. "
        f"Text will be added separately in post-production."
    )


def get_catalog():
    return {
        "estilos": {
            k: {"nombre": v["nombre"], "descripcion": v["descripcion"], "icon": v["icon"]}
            for k, v in ESTILOS.items()
        },
        "resoluciones": RESOLUCIONES,
        "brand": BRAND,
        "tonos": {
            k: {"nombre": v["nombre"], "icon": v["icon"]}
            for k, v in TONOS.items()
        },
        "movimientos": {
            k: {"nombre": v["nombre"], "descripcion": v["descripcion"], "icon": v["icon"]}
            for k, v in MOVIMIENTOS.items()
        },
    }
