"""
go_config.py — Configuration du programme de Go LLM
Paramètres centralisés pour tous les modules.
"""

import os

# ═══════════════════════════════════════════════════════════════════════════════
# CONFIGURATION LLM
# ═══════════════════════════════════════════════════════════════════════════════

# Endpoint LLM (compatible Ollama / LM Studio / OpenAI API)
LLM_ENDPOINTS = {
    "BLACK": os.environ.get("GO_LLM_BLACK_URL", "http://localhost:11434/api/generate"),
    "WHITE": os.environ.get("GO_LLM_WHITE_URL", "http://localhost:11434/api/generate"),
}

# Modèles par défaut
LLM_MODELS = {
    "BLACK": os.environ.get("GO_LLM_BLACK_MODEL", "mistral"),
    "WHITE": os.environ.get("GO_LLM_WHITE_MODEL", "mistral"),
}

# Type d'API : "ollama" | "openai" | "lmstudio"
LLM_API_TYPE = os.environ.get("GO_LLM_API_TYPE", "ollama")

# Paramètres de génération
LLM_TEMPERATURE = 0.7
LLM_MAX_TOKENS = 256
LLM_TIMEOUT = 30  # secondes

# ═══════════════════════════════════════════════════════════════════════════════
# CONFIGURATION PARTIE
# ═══════════════════════════════════════════════════════════════════════════════

DEFAULT_BOARD_SIZE = 9       # 9, 13 ou 19
DEFAULT_KOMI = 6.5           # compensation Blanc
MAX_MOVES = 500              # limite de coups (400 dans chess v3)
MAX_RETRIES = 3              # tentatives LLM avant fallback aléatoire

# ═══════════════════════════════════════════════════════════════════════════════
# CONFIGURATION PROFILS
# ═══════════════════════════════════════════════════════════════════════════════

DEFAULT_BLACK_PROFILE = "ZEN_PLAYER"
DEFAULT_WHITE_PROFILE = "MOYO"
ADAPTIVE_PROFILES = True     # changer de profil en cours de partie

# ═══════════════════════════════════════════════════════════════════════════════
# CONFIGURATION UI
# ═══════════════════════════════════════════════════════════════════════════════

UI_MOVE_DELAY_MS = 1500      # délai entre les coups (ms)
UI_BOARD_MARGIN = 40         # marge autour du goban (pixels)
UI_CELL_SIZE_9 = 50          # taille cellule pour 9×9
UI_CELL_SIZE_13 = 38         # taille cellule pour 13×13
UI_CELL_SIZE_19 = 28         # taille cellule pour 19×19

# Couleurs UI
UI_COLORS = {
    "board_bg": "#DCB35C",       # couleur bois du goban
    "board_line": "#2C2C2C",     # lignes du goban
    "star_point": "#2C2C2C",     # points étoiles
    "black_stone": "#1A1A1A",    # pierres noires
    "white_stone": "#F5F5F5",    # pierres blanches
    "black_outline": "#000000",
    "white_outline": "#888888",
    "last_move_marker": "#FF4444",  # marqueur dernier coup
    "territory_black": "#4444FF44", # territoire noir (semi-transparent)
    "territory_white": "#FF444444", # territoire blanc
    "bg_dark": "#1E1E2E",       # fond sombre
    "bg_panel": "#2A2A3C",      # fond panneaux
    "text_primary": "#E0E0E0",
    "text_secondary": "#A0A0B0",
    "accent": "#7C3AED",        # violet accent
    "accent_light": "#A78BFA",
    "success": "#10B981",
    "warning": "#F59E0B",
    "danger": "#EF4444",
}

# ═══════════════════════════════════════════════════════════════════════════════
# CONFIGURATION LOGS
# ═══════════════════════════════════════════════════════════════════════════════

LOG_DIRECTORY = "logs"
MEMORY_DIRECTORY = "logs/memory"
GAMES_DIRECTORY = "logs/games"
ENABLE_LOGGING = True

# ═══════════════════════════════════════════════════════════════════════════════
# CONFIGURATION SCORE ESTIMATOR
# ═══════════════════════════════════════════════════════════════════════════════

SCORE_ESTIMATOR_ENABLED = True
RESIGN_THRESHOLD = 40.0      # écart de score pour suggérer résignation

# ═══════════════════════════════════════════════════════════════════════════════
# CONFIGURATION COMMENTATEUR
# ═══════════════════════════════════════════════════════════════════════════════

COMMENTATOR_ENABLED = True
COMMENTATOR_LANGUAGE = "fr"  # "fr" | "en"
