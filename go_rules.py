"""
go_rules.py — Moteur de règles du jeu de Go (Tromp-Taylor)
Architecture inspirée de chess_rules.py

Implémente :
  - Représentation du goban (9×9, 13×13, 19×19)
  - Libertés, chaînes, captures
  - Règle de suicide (interdit sauf si capture)
  - Super-Ko (Tromp-Taylor)
  - Calcul du score (Area Scoring)
  - Générateur de coups légaux
  - Notation GTP
"""

from copy import deepcopy
from typing import Dict, List, Optional, Set, Tuple, Any
import json

# ═══════════════════════════════════════════════════════════════════════════════
# CONSTANTES
# ═══════════════════════════════════════════════════════════════════════════════

ORTHOGONAL = [(0, 1), (0, -1), (1, 0), (-1, 0)]
GTP_COLS = "ABCDEFGHJKLMNOPQRST"  # 19 lettres, sans I

EMPTY = None
BLACK = "B"
WHITE = "W"

# Points étoiles (hoshi) par taille de plateau
STAR_POINTS = {
    9:  [(2,2),(6,2),(2,6),(6,6),(4,4)],
    13: [(3,3),(9,3),(3,9),(9,9),(6,6),(3,6),(9,6),(6,3),(6,9)],
    19: [(3,3),(9,3),(15,3),(3,9),(9,9),(15,9),(3,15),(9,15),(15,15)],
}

# Valeur des pièces pour estimation rapide (Go n'a qu'un type de pierre)
STONE_VALUE = 1


# ═══════════════════════════════════════════════════════════════════════════════
# NOTATION GTP
# ═══════════════════════════════════════════════════════════════════════════════

def coord_to_gtp(coord: Tuple[int, int], size: int = 19) -> str:
    """Convertit (col, row) en notation GTP. Ex: (3, 3) → 'D4'."""
    if coord is None:
        return "PASS"
    col, row = coord
    return f"{GTP_COLS[col]}{row + 1}"


def gtp_to_coord(gtp: str, size: int = 19) -> Optional[Tuple[int, int]]:
    """Convertit notation GTP en (col, row). Ex: 'D4' → (3, 3)."""
    gtp = gtp.strip().upper()
    if gtp in ("PASS", "RESIGN"):
        return None
    col_char = gtp[0]
    row_num = int(gtp[1:])
    col = GTP_COLS.index(col_char)
    row = row_num - 1
    return (col, row)


def opponent(color: str) -> str:
    """Retourne la couleur adverse."""
    return WHITE if color == BLACK else BLACK


# ═══════════════════════════════════════════════════════════════════════════════
# ÉTAT DU JEU
# ═══════════════════════════════════════════════════════════════════════════════

def initial_state(size: int = 19, komi: float = 6.5) -> Dict[str, Any]:
    """Crée l'état initial d'une partie de Go."""
    return {
        "board": {},           # (col, row) → "B" | "W"
        "turn": BLACK,         # Noir joue en premier
        "move_history": [],
        "position_history": [frozenset()],  # position initiale vide
        "captured_B": 0,       # pierres noires capturées par Blanc
        "captured_W": 0,       # pierres blanches capturées par Noir
        "consecutive_passes": 0,
        "komi": komi,
        "size": size,
        "move_number": 0,
    }


def clone_state(state: Dict) -> Dict:
    """Clone profond de l'état du jeu."""
    return {
        "board": dict(state["board"]),
        "turn": state["turn"],
        "move_history": list(state["move_history"]),
        "position_history": list(state["position_history"]),
        "captured_B": state["captured_B"],
        "captured_W": state["captured_W"],
        "consecutive_passes": state["consecutive_passes"],
        "komi": state["komi"],
        "size": state["size"],
        "move_number": state["move_number"],
    }


# ═══════════════════════════════════════════════════════════════════════════════
# LIBERTÉS ET CHAÎNES
# ═══════════════════════════════════════════════════════════════════════════════

def get_neighbors(pos: Tuple[int, int], size: int) -> List[Tuple[int, int]]:
    """Retourne les voisins orthogonaux valides d'une position."""
    result = []
    for dc, dr in ORTHOGONAL:
        nc, nr = pos[0] + dc, pos[1] + dr
        if 0 <= nc < size and 0 <= nr < size:
            result.append((nc, nr))
    return result


def get_chain(pos: Tuple[int, int], board: Dict) -> Set[Tuple[int, int]]:
    """BFS pour trouver toutes les pierres connectées de même couleur."""
    color = board.get(pos)
    if color is None:
        return set()
    visited = set()
    stack = [pos]
    while stack:
        cur = stack.pop()
        if cur in visited:
            continue
        visited.add(cur)
        for dc, dr in ORTHOGONAL:
            nb = (cur[0] + dc, cur[1] + dr)
            if board.get(nb) == color and nb not in visited:
                stack.append(nb)
    return visited


def chain_liberties(chain: Set[Tuple[int, int]], board: Dict,
                    size: int) -> Set[Tuple[int, int]]:
    """Toutes les libertés d'une chaîne."""
    libs = set()
    for stone in chain:
        for dc, dr in ORTHOGONAL:
            nb = (stone[0] + dc, stone[1] + dr)
            if 0 <= nb[0] < size and 0 <= nb[1] < size and board.get(nb) is None:
                libs.add(nb)
    return libs


def count_liberties(pos: Tuple[int, int], board: Dict, size: int) -> int:
    """Nombre de libertés de la chaîne contenant la pierre à pos."""
    chain = get_chain(pos, board)
    if not chain:
        return 0
    return len(chain_liberties(chain, board, size))


# ═══════════════════════════════════════════════════════════════════════════════
# CAPTURES
# ═══════════════════════════════════════════════════════════════════════════════

def capture_dead_chains(board: Dict, played_at: Tuple[int, int],
                        attacker: str, size: int) -> List[Tuple[int, int]]:
    """
    Après avoir posé une pierre, retirer toutes les chaînes adverses
    qui n'ont plus de liberté.
    Retourne la liste des intersections libérées (prisonniers).
    """
    defender = opponent(attacker)
    captured = []
    checked_chains = set()

    for dc, dr in ORTHOGONAL:
        nb = (played_at[0] + dc, played_at[1] + dr)
        if board.get(nb) == defender and nb not in checked_chains:
            chain = get_chain(nb, board)
            checked_chains |= chain
            if not chain_liberties(chain, board, size):
                for stone in chain:
                    del board[stone]
                    captured.append(stone)
    return captured


# ═══════════════════════════════════════════════════════════════════════════════
# RÈGLE KO (SUPER-KO TROMP-TAYLOR)
# ═══════════════════════════════════════════════════════════════════════════════

def board_snapshot(board: Dict) -> frozenset:
    """Crée un snapshot immuable du plateau pour comparaison Ko."""
    return frozenset(board.items())


def is_ko_violation(board_after: Dict, history: List[frozenset]) -> bool:
    """Super-Ko : interdiction de reproduire TOUTE position antérieure."""
    snapshot = board_snapshot(board_after)
    return snapshot in history


# ═══════════════════════════════════════════════════════════════════════════════
# JOUER UN COUP
# ═══════════════════════════════════════════════════════════════════════════════

class IllegalMoveError(Exception):
    """Exception levée pour un coup illégal."""
    pass


def play_move(state: Dict, move: Dict) -> Dict:
    """
    Applique un coup à l'état du jeu.
    move = {"type": "PLAY"|"PASS"|"RESIGN", "color": "B"|"W",
            "coord": (col,row)|None, "gtp": str}
    Retourne le nouvel état.
    """
    if move["type"] == "RESIGN":
        new_state = clone_state(state)
        new_state["move_history"].append(move)
        return new_state

    if move["type"] == "PASS":
        return _apply_pass(state, move)

    return _apply_play(state, move)


def _apply_pass(state: Dict, move: Dict) -> Dict:
    """Applique un PASS."""
    new_state = clone_state(state)
    new_state["consecutive_passes"] += 1
    new_state["turn"] = opponent(move["color"])
    new_state["move_history"].append(move)
    new_state["move_number"] += 1
    new_state["position_history"].append(board_snapshot(state["board"]))
    return new_state


def _apply_play(state: Dict, move: Dict) -> Dict:
    """Applique un coup PLAY avec toutes les vérifications."""
    pos = move["coord"]
    color = move["color"]
    size = state["size"]
    board = dict(state["board"])

    # Règle 0 : intersection vide
    if board.get(pos) is not None:
        raise IllegalMoveError(f"OCCUPIED: {move['gtp']} déjà occupée")

    # Placer la pierre
    board[pos] = color

    # Capturer les chaînes adverses sans liberté
    captured = capture_dead_chains(board, pos, color, size)

    # Règle de Suicide : interdit sauf si capture
    own_chain = get_chain(pos, board)
    if not chain_liberties(own_chain, board, size):
        if not captured:
            raise IllegalMoveError(f"SUICIDE: {move['gtp']} suicide illégal")

    # Règle Ko (Super-Ko Tromp-Taylor)
    new_snapshot = board_snapshot(board)
    if new_snapshot in state["position_history"]:
        raise IllegalMoveError(f"KO: {move['gtp']} viole la règle Super-Ko")

    # Mettre à jour l'état
    new_state = clone_state(state)
    new_state["board"] = board
    new_state["turn"] = opponent(color)
    new_state["consecutive_passes"] = 0
    new_state["position_history"].append(new_snapshot)
    new_state["move_history"].append(move)
    new_state["move_number"] += 1

    cap_key = f"captured_{opponent(color)}"
    new_state[cap_key] += len(captured)

    return new_state


# ═══════════════════════════════════════════════════════════════════════════════
# FIN DE PARTIE ET SCORE
# ═══════════════════════════════════════════════════════════════════════════════

def is_game_over(state: Dict) -> bool:
    """La partie se termine après deux passes consécutives."""
    return state["consecutive_passes"] >= 2


def is_resigned(state: Dict) -> Optional[str]:
    """Retourne la couleur du gagnant si résignation, None sinon."""
    if state["move_history"] and state["move_history"][-1]["type"] == "RESIGN":
        return opponent(state["move_history"][-1]["color"])
    return None


def score_tromp_taylor(state: Dict) -> Dict[str, Any]:
    """
    Calcul du score — Règle Tromp-Taylor (Area Scoring).
    Score = pierres sur le plateau + intersections vides entourées uniquement
    par ce joueur.
    """
    board = state["board"]
    size = state["size"]

    black_stones = {p for p, col in board.items() if col == BLACK}
    white_stones = {p for p, col in board.items() if col == WHITE}
    all_positions = {(c, r) for c in range(size) for r in range(size)}
    empty_points = all_positions - black_stones - white_stones

    black_territory = set()
    white_territory = set()
    neutral = set()
    visited_empty = set()

    for pos in empty_points:
        if pos in visited_empty:
            continue
        region, borders = _flood_fill_territory(pos, board, size)
        visited_empty |= region
        if borders == {BLACK}:
            black_territory |= region
        elif borders == {WHITE}:
            white_territory |= region
        else:
            neutral |= region

    score_b = len(black_stones) + len(black_territory)
    score_w = len(white_stones) + len(white_territory) + state["komi"]

    if score_b > score_w:
        winner = BLACK
    elif score_w > score_b:
        winner = WHITE
    else:
        winner = "TIE"

    return {
        "B": score_b,
        "W": score_w,
        "winner": winner,
        "margin": abs(score_b - score_w),
        "black_territory": len(black_territory),
        "white_territory": len(white_territory),
        "black_stones": len(black_stones),
        "white_stones": len(white_stones),
        "neutral": len(neutral),
    }


def _flood_fill_territory(start: Tuple[int, int], board: Dict,
                           size: int) -> Tuple[Set, Set[str]]:
    """Retourne (région vide, couleurs bordantes)."""
    region = set()
    borders = set()
    stack = [start]
    visited = set()

    while stack:
        cur = stack.pop()
        if cur in visited:
            continue
        visited.add(cur)

        if board.get(cur) is None:
            region.add(cur)
            for dc, dr in ORTHOGONAL:
                nb = (cur[0] + dc, cur[1] + dr)
                if 0 <= nb[0] < size and 0 <= nb[1] < size:
                    stack.append(nb)
        else:
            borders.add(board[cur])

    return region, borders


# ═══════════════════════════════════════════════════════════════════════════════
# COUPS LÉGAUX
# ═══════════════════════════════════════════════════════════════════════════════

def make_move(move_type: str, color: str,
              coord: Optional[Tuple[int, int]] = None,
              size: int = 19, reasoning: str = "") -> Dict:
    """Crée un objet Move."""
    gtp = "PASS" if move_type == "PASS" else (
        "RESIGN" if move_type == "RESIGN" else coord_to_gtp(coord, size)
    )
    return {
        "type": move_type,
        "color": color,
        "coord": coord,
        "gtp": gtp,
        "reasoning": reasoning,
    }


def get_legal_moves(state: Dict) -> List[Dict]:
    """
    Retourne tous les coups légaux pour le joueur actif.
    Inclut toujours PASS comme coup légal.
    """
    legal = []
    color = state["turn"]
    size = state["size"]
    board = state["board"]

    for c in range(size):
        for r in range(size):
            pos = (c, r)
            if board.get(pos) is not None:
                continue

            # Simuler le coup
            sim_board = dict(board)
            sim_board[pos] = color
            captured = capture_dead_chains(sim_board, pos, color, size)

            # Vérif suicide
            own_chain = get_chain(pos, sim_board)
            if not chain_liberties(own_chain, sim_board, size) and not captured:
                continue

            # Vérif Super-Ko
            if is_ko_violation(sim_board, state["position_history"]):
                continue

            legal.append(make_move("PLAY", color, pos, size))

    # PASS est toujours légal
    legal.append(make_move("PASS", color, size=size))
    return legal


# ═══════════════════════════════════════════════════════════════════════════════
# RENDU ASCII DU GOBAN
# ═══════════════════════════════════════════════════════════════════════════════

def render_board_ascii(board: Dict, size: int,
                       last_move: Optional[Tuple[int, int]] = None) -> str:
    """Rendu ASCII du goban avec coordonnées GTP."""
    lines = []
    header = "   " + " ".join(GTP_COLS[:size])
    lines.append(header)

    stars = set(STAR_POINTS.get(size, []))

    for r in range(size - 1, -1, -1):
        row_str = f"{r + 1:2d} "
        cells = []
        for c in range(size):
            pos = (c, r)
            stone = board.get(pos)
            if stone == BLACK:
                ch = "●"
            elif stone == WHITE:
                ch = "○"
            elif pos in stars:
                ch = "+"
            else:
                ch = "."

            if last_move and pos == last_move:
                ch = f"[{ch}]"
                cells.append(ch)
            else:
                cells.append(ch)

        row_str += " ".join(cells)
        row_str += f" {r + 1:2d}"
        lines.append(row_str)

    lines.append(header)
    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════════════════════════
# UTILITAIRES
# ═══════════════════════════════════════════════════════════════════════════════

def get_all_chains(board: Dict, size: int) -> List[Dict]:
    """Retourne toutes les chaînes sur le plateau avec leurs propriétés."""
    visited = set()
    chains = []

    for pos, color in board.items():
        if pos in visited:
            continue
        chain = get_chain(pos, board)
        visited |= chain
        libs = chain_liberties(chain, board, size)
        chains.append({
            "color": color,
            "stones": chain,
            "liberties": libs,
            "liberty_count": len(libs),
            "size": len(chain),
        })

    return chains


def get_groups_in_atari(state: Dict, color: str) -> List[Dict]:
    """Retourne les groupes d'une couleur qui sont en atari (1 liberté)."""
    chains = get_all_chains(state["board"], state["size"])
    return [c for c in chains if c["color"] == color and c["liberty_count"] == 1]


def count_groups_with_few_liberties(state: Dict, color: str,
                                     max_libs: int = 2) -> int:
    """Compte les groupes avec peu de libertés."""
    chains = get_all_chains(state["board"], state["size"])
    return sum(1 for c in chains
               if c["color"] == color and c["liberty_count"] <= max_libs)


def estimate_score_fast(state: Dict) -> Dict[str, float]:
    """Estimation rapide du score (pierres + territoire approximatif)."""
    return score_tromp_taylor(state)


def get_game_phase(move_number: int) -> str:
    """Détermine la phase de la partie."""
    if move_number <= 40:
        return "FUSEKI (ouverture)"
    if move_number <= 150:
        return "CHUBAN (milieu)"
    return "YOSE (fin de partie)"


def state_to_json(state: Dict) -> str:
    """Sérialise l'état du jeu en JSON (pour sauvegarde)."""
    serializable = clone_state(state)
    serializable["board"] = {f"{k[0]},{k[1]}": v
                              for k, v in state["board"].items()}
    serializable["position_history"] = [
        list(ps) for ps in state["position_history"]
    ]
    return json.dumps(serializable, indent=2, ensure_ascii=False)


def state_from_json(json_str: str) -> Dict:
    """Désérialise l'état du jeu depuis JSON."""
    data = json.loads(json_str)
    data["board"] = {
        tuple(int(x) for x in k.split(",")): v
        for k, v in data["board"].items()
    }
    data["position_history"] = [
        frozenset(tuple(x) if isinstance(x, list) else x
                  for x in ps)
        for ps in data["position_history"]
    ]
    return data


# ═══════════════════════════════════════════════════════════════════════════════
# TESTS UNITAIRES
# ═══════════════════════════════════════════════════════════════════════════════

def _run_tests():
    """Tests unitaires du moteur de règles."""
    print("=" * 60)
    print("  GO RULES ENGINE — Tests unitaires")
    print("=" * 60)

    passed = 0
    failed = 0

    def check(name, condition):
        nonlocal passed, failed
        if condition:
            print(f"  ✓ {name}")
            passed += 1
        else:
            print(f"  ✗ {name}")
            failed += 1

    # Test 1: État initial
    s = initial_state(9, 6.5)
    check("État initial — plateau vide", len(s["board"]) == 0)
    check("État initial — Noir commence", s["turn"] == BLACK)
    check("État initial — komi 6.5", s["komi"] == 6.5)

    # Test 2: Notation GTP
    check("GTP coord_to_gtp (0,0) → A1", coord_to_gtp((0, 0)) == "A1")
    check("GTP coord_to_gtp (3,3) → D4", coord_to_gtp((3, 3)) == "D4")
    check("GTP gtp_to_coord D4 → (3,3)", gtp_to_coord("D4") == (3, 3))
    check("GTP gtp_to_coord Q16 → (15,15)", gtp_to_coord("Q16") == (15, 15))
    check("GTP sans I: J1 → col 8", gtp_to_coord("J1") == (8, 0))

    # Test 3: Poser une pierre
    m = make_move("PLAY", BLACK, (4, 4), 9)
    s2 = play_move(s, m)
    check("Pose pierre — pierre sur le plateau", s2["board"].get((4, 4)) == BLACK)
    check("Pose pierre — tour change", s2["turn"] == WHITE)
    check("Pose pierre — move_number incrémenté", s2["move_number"] == 1)

    # Test 4: Capture simple
    s3 = initial_state(9, 6.5)
    # Entourer une pierre blanche
    s3 = play_move(s3, make_move("PLAY", BLACK, (1, 0), 9))  # B
    s3 = play_move(s3, make_move("PLAY", WHITE, (0, 0), 9))  # W en coin
    s3 = play_move(s3, make_move("PLAY", BLACK, (0, 1), 9))  # B capture
    check("Capture — pierre blanche retirée",
          s3["board"].get((0, 0)) is None)
    check("Capture — compteur prisonniers",
          s3["captured_W"] == 1)

    # Test 5: Suicide interdit
    s4 = initial_state(9, 6.5)
    s4["board"][(1, 0)] = BLACK
    s4["board"][(0, 1)] = BLACK
    s4["turn"] = WHITE
    try:
        play_move(s4, make_move("PLAY", WHITE, (0, 0), 9))
        check("Suicide interdit — exception levée", False)
    except IllegalMoveError:
        check("Suicide interdit — exception levée", True)

    # Test 6: PASS
    s5 = initial_state(9, 6.5)
    s5 = play_move(s5, make_move("PASS", BLACK, size=9))
    check("PASS — consecutive_passes = 1", s5["consecutive_passes"] == 1)
    s5 = play_move(s5, make_move("PASS", WHITE, size=9))
    check("PASS — consecutive_passes = 2", s5["consecutive_passes"] == 2)
    check("Fin de partie après 2 passes", is_game_over(s5))

    # Test 7: Coups légaux
    s6 = initial_state(9, 6.5)
    legal = get_legal_moves(s6)
    check("Coups légaux — 81 + PASS = 82", len(legal) == 82)

    # Test 8: Score sur plateau vide
    s7 = initial_state(9, 6.5)
    s7["consecutive_passes"] = 2
    score = score_tromp_taylor(s7)
    check("Score vide — Blanc gagne (komi)", score["winner"] == WHITE)
    check("Score vide — B=0, W=6.5", score["B"] == 0 and score["W"] == 6.5)

    # Test 9: Rendu ASCII
    s8 = initial_state(9, 6.5)
    s8["board"][(4, 4)] = BLACK
    s8["board"][(3, 3)] = WHITE
    ascii_board = render_board_ascii(s8["board"], 9)
    check("Rendu ASCII — contient ●", "●" in ascii_board)
    check("Rendu ASCII — contient ○", "○" in ascii_board)

    # Test 10: Chaînes
    s9 = initial_state(9, 6.5)
    s9["board"][(4, 4)] = BLACK
    s9["board"][(4, 5)] = BLACK
    s9["board"][(4, 6)] = BLACK
    chain = get_chain((4, 4), s9["board"])
    check("Chaîne — 3 pierres connectées", len(chain) == 3)
    libs = chain_liberties(chain, s9["board"], 9)
    check("Chaîne — 8 libertés", len(libs) == 8)

    print("=" * 60)
    print(f"  Résultat : {passed} passés, {failed} échoués")
    print("=" * 60)
    return failed == 0


if __name__ == "__main__":
    _run_tests()
