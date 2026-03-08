"""
go_commentator.py — Commentateur de parties de Go
Architecture inspirée de chess_commentator.py

Génère des commentaires en français sur les coups joués,
les captures, les situations tactiques et le score.
"""

import random
from typing import Dict, List, Optional, Any

from go_rules import (
    BLACK, WHITE, opponent, coord_to_gtp, get_all_chains,
    get_groups_in_atari, score_tromp_taylor, get_game_phase,
    count_groups_with_few_liberties
)


class GoCommentator:
    """Commentateur automatique de parties de Go."""

    def __init__(self, language: str = "fr"):
        self.language = language
        self.comments: List[str] = []
        self.last_score_b = 0.0
        self.last_score_w = 0.0

    def comment_move(self, state_before: Dict, state_after: Dict,
                     move: Dict, captured_count: int = 0,
                     profile_name: str = "") -> str:
        """Génère un commentaire pour un coup joué."""
        comments = []
        color = move["color"]
        color_name = "Noir" if color == BLACK else "Blanc"
        move_num = state_after["move_number"]

        # Commentaire de base
        if move["type"] == "PASS":
            comments.append(f"💤 {color_name} passe son tour.")
            if state_after["consecutive_passes"] == 1:
                comments.append("L'adversaire peut aussi passer pour terminer la partie.")
        elif move["type"] == "RESIGN":
            comments.append(f"🏳️ {color_name} abandonne la partie !")
        else:
            base = f"▶ Coup {move_num}: {color_name} joue {move['gtp']}"
            if profile_name:
                base += f" [{profile_name}]"
            comments.append(base)

        # Captures
        if captured_count > 0:
            if captured_count >= 5:
                comments.append(
                    f"💥 CAPTURE MASSIVE ! {color_name} capture "
                    f"{captured_count} pierres !"
                )
            elif captured_count >= 3:
                comments.append(
                    f"⚔️ Belle capture ! {captured_count} pierres prises."
                )
            else:
                comments.append(
                    f"🔸 {color_name} capture {captured_count} "
                    f"pierre{'s' if captured_count > 1 else ''}."
                )

        # Atari
        opp_color = opponent(color)
        atari_groups = get_groups_in_atari(state_after, opp_color)
        if atari_groups:
            total_stones = sum(g["size"] for g in atari_groups)
            comments.append(
                f"⚡ ATARI ! {len(atari_groups)} groupe(s) adverse(s) "
                f"en atari ({total_stones} pierres menacées)"
            )

        # Groupes en danger pour le joueur actuel
        own_danger = count_groups_with_few_liberties(state_after, color, 2)
        if own_danger > 0:
            comments.append(
                f"⚠️ Attention : {color_name} a {own_danger} groupe(s) "
                f"avec ≤2 libertés"
            )

        # Score périodique (tous les 10 coups)
        if move_num % 10 == 0 and move["type"] == "PLAY":
            score = score_tromp_taylor(state_after)
            diff_b = score["B"] - self.last_score_b
            diff_w = score["W"] - self.last_score_w
            self.last_score_b = score["B"]
            self.last_score_w = score["W"]

            leader = "Noir" if score["B"] > score["W"] else "Blanc"
            comments.append(
                f"📊 Score au coup {move_num}: "
                f"Noir {score['B']:.1f} — Blanc {score['W']:.1f} "
                f"({leader} mène de {score['margin']:.1f} pts)"
            )

        # Commentaires de phase
        if move_num == 1:
            comments.append("🎯 La partie commence ! Noir ouvre le jeu.")
        elif move_num == 41:
            comments.append("📐 Entrée dans le CHUBAN (milieu de partie).")
        elif move_num == 151:
            comments.append("🧮 Entrée dans le YOSE (fin de partie).")

        # Commentaires tactiques aléatoires
        if move["type"] == "PLAY" and random.random() < 0.15:
            tactical = self._tactical_comment(state_after, move)
            if tactical:
                comments.append(tactical)

        # Reasoning du LLM
        if move.get("reasoning") and "[FALLBACK]" not in move.get("reasoning", ""):
            comments.append(f"💭 {move['reasoning']}")

        comment = "\n".join(comments)
        self.comments.append(comment)
        return comment

    def comment_end(self, state: Dict) -> str:
        """Génère le commentaire de fin de partie."""
        from go_rules import is_resigned

        winner = is_resigned(state)
        if winner:
            loser = opponent(winner)
            loser_name = "Noir" if loser == BLACK else "Blanc"
            winner_name = "Noir" if winner == BLACK else "Blanc"
            comment = (
                f"🏆 FIN DE PARTIE — {loser_name} abandonne !\n"
                f"   {winner_name} remporte la victoire par résignation."
            )
        else:
            score = score_tromp_taylor(state)
            winner_name = "Noir" if score["winner"] == BLACK else "Blanc"
            comment = (
                f"🏆 FIN DE PARTIE — Deux passes consécutives\n"
                f"   Score final: Noir {score['B']:.1f} — Blanc {score['W']:.1f}\n"
                f"   (Territoire: N={score['black_territory']} W={score['white_territory']})\n"
                f"   (Pierres: N={score['black_stones']} W={score['white_stones']})\n"
                f"   🥇 {winner_name} gagne de {score['margin']:.1f} points !"
            )

        self.comments.append(comment)
        return comment

    def _tactical_comment(self, state: Dict, move: Dict) -> Optional[str]:
        """Génère un commentaire tactique contextuel."""
        phase = get_game_phase(state["move_number"])
        color_name = "Noir" if move["color"] == BLACK else "Blanc"

        fuseki_comments = [
            f"🏯 {color_name} établit sa présence dans le coin.",
            f"🌊 {color_name} développe son influence sur le côté.",
            f"⛩️ Approche classique de {color_name}.",
            f"🎋 {color_name} pose les fondations de son territoire.",
        ]

        chuban_comments = [
            f"⚔️ {color_name} engage le combat au centre.",
            f"🔥 La tension monte sur le goban !",
            f"🌀 {color_name} cherche à couper les formations adverses.",
            f"🛡️ {color_name} renforce ses positions.",
            f"🗡️ Invasion audacieuse de {color_name} !",
        ]

        yose_comments = [
            f"🧮 {color_name} grappille les derniers points.",
            f"📏 Chaque intersection compte maintenant.",
            f"🔒 {color_name} ferme ses frontières.",
            f"⏳ La fin approche...",
        ]

        if "FUSEKI" in phase:
            return random.choice(fuseki_comments)
        elif "CHUBAN" in phase:
            return random.choice(chuban_comments)
        else:
            return random.choice(yose_comments)

    def get_all_comments(self) -> List[str]:
        """Retourne tous les commentaires de la partie."""
        return list(self.comments)

    def clear(self):
        """Réinitialise les commentaires."""
        self.comments.clear()
        self.last_score_b = 0.0
        self.last_score_w = 0.0
