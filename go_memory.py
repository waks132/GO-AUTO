"""
go_memory.py — Mémoire persistante par LLM pour le jeu de Go
Architecture inspirée de chess_memory.py

Injecte un bloc GAME MEMORY dans chaque prompt LLM pour :
  - Lister les groupes vivants (anti-hallucination)
  - Bilan matériel (pierres + territoire estimé)
  - Captures récentes
  - Événements clés (ko, gros captures, passes)
  - Narratif des derniers coups
"""

import json
import os
from typing import Dict, List, Optional, Any
from datetime import datetime

from go_rules import (
    BLACK, WHITE, opponent, get_all_chains, coord_to_gtp,
    score_tromp_taylor, get_game_phase, count_groups_with_few_liberties
)


class GoGameMemory:
    """Mémoire persistante d'une partie de Go pour un LLM."""

    def __init__(self, color: str, game_id: str = "", size: int = 19):
        self.color = color
        self.opp = opponent(color)
        self.game_id = game_id or datetime.now().strftime("go_game_%Y%m%d_%H%M%S")
        self.size = size

        # Données de mémoire
        self.captures_log: List[Dict] = []      # 8 dernières captures
        self.key_events: List[Dict] = []         # événements clés
        self.narrative: List[str] = []            # 15 derniers coups en texte
        self.move_count = 0

    def record_move(self, state: Dict, move: Dict, captured_count: int = 0):
        """Enregistre un coup dans la mémoire."""
        self.move_count += 1
        color_name = "NOIR" if move["color"] == BLACK else "BLANC"

        # Narratif
        if move["type"] == "PASS":
            desc = f"  {self.move_count}. {color_name} PASSE"
        elif move["type"] == "RESIGN":
            desc = f"  {self.move_count}. {color_name} ABANDONNE"
        else:
            desc = f"  {self.move_count}. {color_name} {move['gtp']}"
            if captured_count > 0:
                desc += f" (capture {captured_count} pierre{'s' if captured_count > 1 else ''})"

        self.narrative.append(desc)
        if len(self.narrative) > 15:
            self.narrative = self.narrative[-15:]

        # Log de captures
        if captured_count > 0:
            self.captures_log.append({
                "move": self.move_count,
                "attacker": move["color"],
                "at": move["gtp"],
                "count": captured_count,
            })
            if len(self.captures_log) > 8:
                self.captures_log = self.captures_log[-8:]

        # Événements clés
        if move["type"] == "PASS":
            self.key_events.append({
                "move": self.move_count,
                "event": f"{color_name} passe son tour"
            })
        if captured_count >= 3:
            self.key_events.append({
                "move": self.move_count,
                "event": f"{color_name} capture {captured_count} pierres en {move['gtp']}"
            })

        if len(self.key_events) > 10:
            self.key_events = self.key_events[-10:]

    def prompt_block(self, state: Dict) -> str:
        """
        Génère le bloc GAME MEMORY à injecter dans le prompt LLM.
        Anti-hallucination : liste les groupes vivants.
        """
        board = state["board"]
        size = state["size"]

        # Groupes vivants par couleur
        chains = get_all_chains(board, size)
        my_chains = [c for c in chains if c["color"] == self.color]
        opp_chains = [c for c in chains if c["color"] == self.opp]

        my_color_name = "NOIR (●)" if self.color == BLACK else "BLANC (○)"
        opp_color_name = "NOIR (●)" if self.opp == BLACK else "BLANC (○)"

        # Construire la liste des groupes
        def format_chains(chain_list):
            if not chain_list:
                return "    (aucune pierre sur le plateau)"
            lines = []
            for i, ch in enumerate(chain_list, 1):
                stones_gtp = sorted([coord_to_gtp(s, size) for s in ch["stones"]])
                libs = ch["liberty_count"]
                danger = " ⚠️ ATARI!" if libs == 1 else (
                    " ⚡ DANGER" if libs == 2 else "")
                if len(stones_gtp) <= 6:
                    stones_str = ", ".join(stones_gtp)
                else:
                    stones_str = ", ".join(stones_gtp[:5]) + f"... (+{len(stones_gtp)-5})"
                lines.append(
                    f"    Groupe {i}: {len(stones_gtp)} pierre(s) "
                    f"[{stones_str}] — {libs} liberté(s){danger}"
                )
            return "\n".join(lines)

        # Score estimé
        score = score_tromp_taylor(state)
        phase = get_game_phase(state["move_number"])

        # Groupes en danger
        my_danger = count_groups_with_few_liberties(state, self.color, 2)
        opp_danger = count_groups_with_few_liberties(state, self.opp, 2)

        # Construire le bloc
        block = f"""╔══ GAME MEMORY (mémoire de partie — Go) ══╗
── PHASE : {phase} — Coup #{state['move_number']} ──

── GROUPES EN JEU ({my_color_name} = TES pierres) ──
{my_color_name} — jouer UNIQUEMENT sur des intersections vides :
{format_chains(my_chains)}

{opp_color_name} — pierres adverses :
{format_chains(opp_chains)}

── BILAN ──
  Score estimé → Noir: {score['B']:.1f} | Blanc: {score['W']:.1f}
  Prisonniers  → Noir capturés: {state['captured_B']} | Blanc capturés: {state['captured_W']}
  Groupes en danger (≤2 lib) → Toi: {my_danger} | Adversaire: {opp_danger}
"""

        if self.captures_log:
            block += "\n── CAPTURES RÉCENTES ──\n"
            for cap in self.captures_log[-5:]:
                who = "NOIR" if cap["attacker"] == BLACK else "BLANC"
                block += f"  Coup {cap['move']}: {who} capture {cap['count']} pierre(s) en {cap['at']}\n"

        if self.key_events:
            block += "\n── ÉVÉNEMENTS CLÉS ──\n"
            for evt in self.key_events[-5:]:
                block += f"  Coup {evt['move']}: {evt['event']}\n"

        if self.narrative:
            block += "\n── DERNIERS COUPS ──\n"
            for line in self.narrative:
                block += line + "\n"

        block += """
╚══ FIN GAME MEMORY ══╝
⚠️  RÈGLE ABSOLUE : joue UNIQUEMENT sur une intersection VIDE de la liste des coups légaux.
"""
        return block

    def save(self, directory: str = "logs/memory"):
        """Sauvegarde la mémoire en JSON."""
        os.makedirs(directory, exist_ok=True)
        color_name = "black" if self.color == BLACK else "white"
        filepath = os.path.join(directory, f"{self.game_id}_{color_name}.json")

        data = {
            "game_id": self.game_id,
            "color": self.color,
            "size": self.size,
            "move_count": self.move_count,
            "captures_log": self.captures_log,
            "key_events": self.key_events,
            "narrative": self.narrative,
            "saved_at": datetime.now().isoformat(),
        }

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        return filepath

    def load(self, directory: str = "logs/memory") -> bool:
        """Charge la mémoire depuis JSON si disponible."""
        color_name = "black" if self.color == BLACK else "white"
        filepath = os.path.join(directory, f"{self.game_id}_{color_name}.json")

        if not os.path.exists(filepath):
            return False

        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.move_count = data.get("move_count", 0)
        self.captures_log = data.get("captures_log", [])
        self.key_events = data.get("key_events", [])
        self.narrative = data.get("narrative", [])
        return True
