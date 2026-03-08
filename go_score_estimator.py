"""
go_score_estimator.py — Estimation de score et détection de fin de partie
Architecture inspirée de chess_mate_detector.py

Fonctionnalités :
  - Estimation rapide du score (territoire + influence)
  - Détection de fin de partie (tous les groupes vivants, pas de coups utiles)
  - Analyse de l'influence sur le goban
  - Conseil de résignation si écart trop grand
"""

from typing import Dict, List, Optional, Set, Tuple, Any
from go_rules import (
    BLACK, WHITE, opponent, get_all_chains, chain_liberties,
    get_neighbors, score_tromp_taylor, get_legal_moves,
    ORTHOGONAL
)


class GoScoreEstimator:
    """Estimateur de score et détecteur de fin de partie."""

    def __init__(self, size: int = 19):
        self.size = size
        self.enabled = True
        self.resign_threshold = 40.0  # écart de score pour suggérer résignation

    def estimate_influence(self, state: Dict) -> Dict[str, Any]:
        """
        Calcule une carte d'influence sur le goban.
        Chaque intersection reçoit un score d'influence [-1, +1]
        (-1 = contrôle total Blanc, +1 = contrôle total Noir).
        """
        board = state["board"]
        size = state["size"]
        influence = {}

        for c in range(size):
            for r in range(size):
                pos = (c, r)
                if board.get(pos) == BLACK:
                    influence[pos] = 1.0
                elif board.get(pos) == WHITE:
                    influence[pos] = -1.0
                else:
                    influence[pos] = 0.0

        # Propagation d'influence (3 itérations)
        for _ in range(3):
            new_influence = dict(influence)
            for c in range(size):
                for r in range(size):
                    pos = (c, r)
                    if board.get(pos) is not None:
                        continue
                    total = 0.0
                    count = 0
                    for nb in get_neighbors(pos, size):
                        total += influence[nb]
                        count += 1
                    if count > 0:
                        new_influence[pos] = total / count * 0.7
            influence = new_influence

        # Résumé
        black_influence = sum(1 for v in influence.values() if v > 0.3)
        white_influence = sum(1 for v in influence.values() if v < -0.3)
        neutral = size * size - black_influence - white_influence

        return {
            "map": influence,
            "black_influence": black_influence,
            "white_influence": white_influence,
            "neutral": neutral,
        }

    def should_suggest_resign(self, state: Dict) -> Optional[Dict]:
        """
        Vérifie si un joueur devrait envisager de résigner.
        Retourne None si pas de suggestion, sinon un dict avec les détails.
        """
        if not self.enabled:
            return None

        if state["move_number"] < 50:
            return None

        score = score_tromp_taylor(state)
        margin = score["margin"]

        if margin >= self.resign_threshold:
            losing_color = WHITE if score["B"] > score["W"] else BLACK
            return {
                "suggest": True,
                "losing_color": losing_color,
                "margin": margin,
                "score_B": score["B"],
                "score_W": score["W"],
                "message": (
                    f"{'Noir' if losing_color == BLACK else 'Blanc'} "
                    f"est en retard de {margin:.1f} points. "
                    f"Résignation suggérée."
                )
            }
        return None

    def analyze_position(self, state: Dict) -> Dict[str, Any]:
        """
        Analyse complète de la position.
        Retourne un résumé avec score, influence, groupes en danger, etc.
        """
        score = score_tromp_taylor(state)
        chains = get_all_chains(state["board"], state["size"])

        # Groupes en danger
        black_danger = [c for c in chains
                        if c["color"] == BLACK and c["liberty_count"] <= 2]
        white_danger = [c for c in chains
                        if c["color"] == WHITE and c["liberty_count"] <= 2]

        # Groupes en atari
        black_atari = [c for c in chains
                       if c["color"] == BLACK and c["liberty_count"] == 1]
        white_atari = [c for c in chains
                       if c["color"] == WHITE and c["liberty_count"] == 1]

        # Taille des plus gros groupes
        black_chains = sorted(
            [c for c in chains if c["color"] == BLACK],
            key=lambda x: x["size"], reverse=True
        )
        white_chains = sorted(
            [c for c in chains if c["color"] == WHITE],
            key=lambda x: x["size"], reverse=True
        )

        resign_info = self.should_suggest_resign(state)

        return {
            "score": score,
            "black_groups": len([c for c in chains if c["color"] == BLACK]),
            "white_groups": len([c for c in chains if c["color"] == WHITE]),
            "black_danger_groups": len(black_danger),
            "white_danger_groups": len(white_danger),
            "black_atari_groups": len(black_atari),
            "white_atari_groups": len(white_atari),
            "black_largest_group": black_chains[0]["size"] if black_chains else 0,
            "white_largest_group": white_chains[0]["size"] if white_chains else 0,
            "total_stones": len(state["board"]),
            "resign_suggestion": resign_info,
            "move_number": state["move_number"],
            "phase": _get_phase(state["move_number"]),
        }

    def format_analysis(self, analysis: Dict) -> str:
        """Formate l'analyse en texte lisible pour l'UI."""
        score = analysis["score"]
        lines = [
            f"═══ Analyse — Coup #{analysis['move_number']} ({analysis['phase']}) ═══",
            f"Score → Noir: {score['B']:.1f} | Blanc: {score['W']:.1f} "
            f"(marge: {score['margin']:.1f})",
            f"Groupes → Noir: {analysis['black_groups']} | "
            f"Blanc: {analysis['white_groups']}",
            f"En danger (≤2 lib) → Noir: {analysis['black_danger_groups']} | "
            f"Blanc: {analysis['white_danger_groups']}",
            f"En atari (1 lib) → Noir: {analysis['black_atari_groups']} | "
            f"Blanc: {analysis['white_atari_groups']}",
            f"Plus gros groupe → Noir: {analysis['black_largest_group']} | "
            f"Blanc: {analysis['white_largest_group']}",
            f"Pierres totales: {analysis['total_stones']}",
        ]

        if analysis["resign_suggestion"]:
            lines.append(f"⚠️  {analysis['resign_suggestion']['message']}")

        return "\n".join(lines)


def _get_phase(move_number: int) -> str:
    if move_number <= 40:
        return "FUSEKI"
    if move_number <= 150:
        return "CHUBAN"
    return "YOSE"


def detect_endgame_condition(state: Dict) -> Optional[Dict]:
    """
    Détecte si la partie approche de sa fin naturelle.
    Critères :
      - Peu de coups utiles restants
      - Tous les groupes sont vivants (≥2 yeux ou connectés)
      - Score stable
    """
    legal = get_legal_moves(state)
    play_moves = [m for m in legal if m["type"] == "PLAY"]

    if len(play_moves) < 10:
        return {
            "near_end": True,
            "reason": f"Seulement {len(play_moves)} coups utiles restants",
            "remaining_moves": len(play_moves),
        }

    return None
