"""
go_llm_agent.py — Agent LLM pour le jeu de Go (v3)
Architecture inspirée de chess_llm_agent.py

Fonctionnalités :
  - Injection mémoire (go_memory.py) en tête de prompt
  - Injection profil comportemental (go_behavioral_profiles.py)
  - max_retries = 3 avant fallback aléatoire
  - Parsing strict de la réponse LLM (MOVE=<GTP>)
  - Compatible Ollama / LM Studio / OpenAI API
"""

import json
import random
import re
import time
import logging
from typing import Dict, List, Optional, Any

from go_rules import (
    BLACK, WHITE, opponent, coord_to_gtp, gtp_to_coord,
    get_legal_moves, render_board_ascii, make_move,
    get_game_phase, score_tromp_taylor
)
from go_memory import GoGameMemory
from go_behavioral_profiles import BEHAVIORAL_PROFILES, get_profile
from go_config import (
    LLM_ENDPOINTS, LLM_MODELS, LLM_API_TYPE,
    LLM_TEMPERATURE, LLM_MAX_TOKENS, LLM_TIMEOUT,
    MAX_RETRIES
)

logger = logging.getLogger("go_llm_agent")


class GoLLMAgent:
    """Agent LLM pour jouer au Go avec injection mémoire et profil."""

    def __init__(self, color: str, profile_name: str = "ZEN_PLAYER",
                 game_id: str = "", size: int = 19):
        self.color = color
        self.color_key = "BLACK" if color == BLACK else "WHITE"
        self.profile_name = profile_name
        self.profile = get_profile(profile_name)
        self.size = size
        self.game_id = game_id

        # Mémoire persistante
        self.memory = GoGameMemory(color, game_id, size)

        # Stats
        self.total_calls = 0
        self.invalid_moves = 0
        self.fallbacks = 0

        # Endpoint LLM
        self.endpoint = LLM_ENDPOINTS.get(self.color_key, LLM_ENDPOINTS["BLACK"])
        self.model = LLM_MODELS.get(self.color_key, LLM_MODELS["BLACK"])

    def set_profile(self, profile_name: str):
        """Change le profil comportemental."""
        self.profile_name = profile_name
        self.profile = get_profile(profile_name)

    def choose_move(self, state: Dict) -> Dict:
        """
        Choisit un coup en interrogeant le LLM.
        Retries jusqu'à max_retries, puis fallback aléatoire.
        """
        legal_moves = get_legal_moves(state)
        play_moves = [m for m in legal_moves if m["type"] == "PLAY"]

        if not play_moves:
            return make_move("PASS", self.color, size=self.size)

        # Construire le prompt
        prompt = self._build_prompt(state, legal_moves)

        # Essayer le LLM
        for attempt in range(1, MAX_RETRIES + 1):
            self.total_calls += 1
            try:
                raw_response = self._call_llm(prompt)
                move = self._parse_response(raw_response, state, legal_moves)
                if move:
                    logger.info(
                        f"[{self.color_key}] LLM → {move['gtp']} "
                        f"(tentative {attempt})"
                    )
                    return move
                else:
                    self.invalid_moves += 1
                    logger.warning(
                        f"[{self.color_key}] Réponse invalide (tentative {attempt}): "
                        f"{raw_response[:100]}"
                    )
            except Exception as e:
                self.invalid_moves += 1
                logger.error(
                    f"[{self.color_key}] Erreur LLM (tentative {attempt}): {e}"
                )

        # Fallback : coup aléatoire
        self.fallbacks += 1
        fallback = random.choice(play_moves)
        logger.warning(
            f"[{self.color_key}] FALLBACK aléatoire → {fallback['gtp']}"
        )
        fallback["reasoning"] = "[FALLBACK] Coup aléatoire après échec LLM"
        return fallback

    def _build_prompt(self, state: Dict, legal_moves: List[Dict]) -> str:
        """Construit le prompt complet avec mémoire + profil + état."""
        board_ascii = render_board_ascii(
            state["board"], state["size"],
            last_move=state["move_history"][-1]["coord"]
            if state["move_history"] and state["move_history"][-1]["type"] == "PLAY"
            else None
        )

        score_est = score_tromp_taylor(state)
        phase = get_game_phase(state["move_number"])
        color_name = "Noir (●)" if self.color == BLACK else "Blanc (○)"

        # Bloc mémoire (anti-hallucination)
        memory_block = self.memory.prompt_block(state)

        # Liste des coups légaux (limiter à 40 pour économiser les tokens)
        legal_gtps = [m["gtp"] for m in legal_moves if m["type"] == "PLAY"]
        if len(legal_gtps) > 40:
            # Montrer un échantillon + indiquer le total
            sample = random.sample(legal_gtps, 35)
            legal_str = ", ".join(sorted(sample)) + f"... ({len(legal_gtps)} coups au total)"
        else:
            legal_str = ", ".join(sorted(legal_gtps))
        legal_str += ", PASS"

        prompt = f"""{self.profile['system_inject']}

{memory_block}

═══════════════════════════════════════
ÉTAT DU JEU — Coup #{state['move_number'] + 1} | Phase: {phase}
═══════════════════════════════════════
Tu joues : {color_name}
Komi      : {state['komi']}
Score estimé → Noir: {score_est['B']:.1f} | Blanc: {score_est['W']:.1f}
Prisonniers → Noir capturés: {state['captured_B']} | Blanc capturés: {state['captured_W']}

GOBAN :
{board_ascii}

COUPS LÉGAUX ({len(legal_moves)}) :
{legal_str}

INSTRUCTION STRICTE :
1. Analyse la position selon ton style {self.profile['name']}
2. Identifie le coup optimal pour TON style
3. Réponds UNIQUEMENT avec le format : MOVE=<GTP>
   Exemples valides : MOVE=Q16  |  MOVE=D4  |  MOVE=PASS
4. Le coup DOIT être dans la liste des coups légaux ci-dessus
5. Tu PEUX (optionnel) ajouter une ligne : REASON=<explication courte>

⚠️  RÈGLE ABSOLUE : ne jamais jouer une intersection déjà occupée.

RÉPONSE :
"""
        return prompt

    def _call_llm(self, prompt: str) -> str:
        """Appelle le LLM et retourne la réponse brute."""
        try:
            import urllib.request
            import urllib.error

            if LLM_API_TYPE == "ollama":
                payload = {
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": LLM_TEMPERATURE,
                        "num_predict": LLM_MAX_TOKENS,
                    }
                }
                data = json.dumps(payload).encode("utf-8")
                req = urllib.request.Request(
                    self.endpoint,
                    data=data,
                    headers={"Content-Type": "application/json"},
                    method="POST"
                )
                with urllib.request.urlopen(req, timeout=LLM_TIMEOUT) as resp:
                    result = json.loads(resp.read().decode("utf-8"))
                    return result.get("response", "")

            elif LLM_API_TYPE in ("openai", "lmstudio"):
                payload = {
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": self.profile["system_inject"]},
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": LLM_TEMPERATURE,
                    "max_tokens": LLM_MAX_TOKENS,
                }
                data = json.dumps(payload).encode("utf-8")
                req = urllib.request.Request(
                    self.endpoint,
                    data=data,
                    headers={"Content-Type": "application/json"},
                    method="POST"
                )
                with urllib.request.urlopen(req, timeout=LLM_TIMEOUT) as resp:
                    result = json.loads(resp.read().decode("utf-8"))
                    return result["choices"][0]["message"]["content"]

            else:
                raise ValueError(f"Type d'API inconnu: {LLM_API_TYPE}")

        except Exception as e:
            logger.error(f"Erreur appel LLM: {e}")
            raise

    def _parse_response(self, raw: str, state: Dict,
                        legal_moves: List[Dict]) -> Optional[Dict]:
        """
        Parse la réponse LLM pour extraire le coup.
        Cherche le pattern MOVE=<GTP>.
        """
        if not raw:
            return None

        legal_gtps = {m["gtp"] for m in legal_moves}

        # Pattern principal : MOVE=<GTP>
        match = re.search(r'MOVE\s*=\s*([A-T]\d{1,2}|PASS|RESIGN)',
                          raw, re.IGNORECASE)
        if match:
            gtp = match.group(1).upper()
            if gtp in legal_gtps:
                return self._gtp_to_move(gtp, raw)
            if gtp == "PASS":
                return make_move("PASS", self.color, size=self.size)
            if gtp == "RESIGN":
                return make_move("RESIGN", self.color, size=self.size)

        # Fallback : chercher une coordonnée GTP isolée
        for token in raw.split():
            token_clean = token.strip(".,;:!?()[]{}\"'").upper()
            if token_clean in legal_gtps:
                return self._gtp_to_move(token_clean, raw)

        # Fallback : chercher PASS
        if "PASS" in raw.upper():
            return make_move("PASS", self.color, size=self.size)

        return None

    def _gtp_to_move(self, gtp: str, raw: str) -> Dict:
        """Convertit une coordonnée GTP en objet Move."""
        coord = gtp_to_coord(gtp, self.size)

        # Extraire le reasoning si présent
        reasoning = ""
        reason_match = re.search(r'REASON\s*=\s*(.+)', raw, re.IGNORECASE)
        if reason_match:
            reasoning = reason_match.group(1).strip()

        return make_move("PLAY", self.color, coord, self.size, reasoning)

    def get_stats(self) -> Dict:
        """Retourne les statistiques de l'agent."""
        return {
            "color": self.color,
            "profile": self.profile_name,
            "total_calls": self.total_calls,
            "invalid_moves": self.invalid_moves,
            "fallbacks": self.fallbacks,
            "invalid_rate": (
                f"{self.invalid_moves / self.total_calls * 100:.1f}%"
                if self.total_calls > 0 else "N/A"
            ),
        }


class GoRandomAgent:
    """Agent aléatoire pour tests (pas de LLM nécessaire)."""

    def __init__(self, color: str, size: int = 19):
        self.color = color
        self.size = size
        self.memory = GoGameMemory(color, "random_game", size)

    def choose_move(self, state: Dict) -> Dict:
        """Choisit un coup aléatoire parmi les coups légaux."""
        legal = get_legal_moves(state)
        play_moves = [m for m in legal if m["type"] == "PLAY"]

        if not play_moves or random.random() < 0.02:
            return make_move("PASS", self.color, size=self.size)

        # Préférer les coins et côtés en ouverture
        if state["move_number"] < 20:
            corner_moves = [
                m for m in play_moves
                if _is_corner_area(m["coord"], self.size)
            ]
            if corner_moves:
                return random.choice(corner_moves)

        return random.choice(play_moves)

    def set_profile(self, name: str):
        pass

    def get_stats(self) -> Dict:
        return {"color": self.color, "profile": "RANDOM", "total_calls": 0}


class GoHeuristicAgent:
    """
    Agent heuristique simple (pas de LLM).
    Utilise des heuristiques basiques pour jouer.
    """

    def __init__(self, color: str, size: int = 19):
        self.color = color
        self.size = size
        self.memory = GoGameMemory(color, "heuristic_game", size)

    def choose_move(self, state: Dict) -> Dict:
        """Choisit un coup basé sur des heuristiques simples."""
        legal = get_legal_moves(state)
        play_moves = [m for m in legal if m["type"] == "PLAY"]

        if not play_moves:
            return make_move("PASS", self.color, size=self.size)

        scored_moves = []
        for move in play_moves:
            score = self._evaluate_move(state, move)
            scored_moves.append((score, move))

        scored_moves.sort(key=lambda x: x[0], reverse=True)

        # Ajouter un peu de randomisation parmi les meilleurs coups
        top_n = min(5, len(scored_moves))
        best = scored_moves[:top_n]
        weights = [s for s, _ in best]
        total = sum(weights) or 1
        weights = [w / total for w in weights]

        r = random.random()
        cumulative = 0
        for w, (_, move) in zip(weights, best):
            cumulative += w
            if r <= cumulative:
                return move

        return best[0][1]

    def _evaluate_move(self, state: Dict, move: Dict) -> float:
        """Évalue un coup avec des heuristiques simples."""
        score = 0.0
        coord = move["coord"]
        size = state["size"]
        board = state["board"]

        # Préférer les coins en ouverture
        if state["move_number"] < 30:
            if _is_corner_area(coord, size):
                score += 15
            elif _is_side_area(coord, size):
                score += 8
            elif _is_center(coord, size):
                score += 3

        # Éviter la première et dernière ligne (sauf en yose)
        if state["move_number"] < 100:
            c, r = coord
            if c == 0 or c == size - 1 or r == 0 or r == size - 1:
                score -= 10

        # Préférer les points proches des pierres existantes
        from go_rules import get_neighbors
        for nb in get_neighbors(coord, size):
            if board.get(nb) == self.color:
                score += 3  # connexion
            elif board.get(nb) == opponent(self.color):
                score += 2  # contact/attaque

        # Préférer les points étoiles en ouverture
        from go_rules import STAR_POINTS
        if coord in STAR_POINTS.get(size, []) and state["move_number"] < 20:
            score += 10

        # Bonus pour capturer
        sim_board = dict(board)
        sim_board[coord] = self.color
        from go_rules import capture_dead_chains
        captured = capture_dead_chains(sim_board, coord, self.color, size)
        score += len(captured) * 20

        return score

    def set_profile(self, name: str):
        pass

    def get_stats(self) -> Dict:
        return {"color": self.color, "profile": "HEURISTIC", "total_calls": 0}


def _is_corner_area(coord, size):
    """Vérifie si une coordonnée est dans la zone de coin."""
    c, r = coord
    margin = min(5, size // 3)
    return ((c < margin and r < margin) or
            (c < margin and r >= size - margin) or
            (c >= size - margin and r < margin) or
            (c >= size - margin and r >= size - margin))


def _is_side_area(coord, size):
    """Vérifie si une coordonnée est sur un côté."""
    c, r = coord
    margin = min(5, size // 3)
    return (c < margin or c >= size - margin or
            r < margin or r >= size - margin)


def _is_center(coord, size):
    """Vérifie si une coordonnée est au centre."""
    c, r = coord
    center = size // 2
    return abs(c - center) <= 2 and abs(r - center) <= 2
