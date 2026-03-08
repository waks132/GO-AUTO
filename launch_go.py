#!/usr/bin/env python3
"""
launch_go.py — Point d'entrée du programme de Go LLM
Usage :
  python launch_go.py              → Lance l'interface graphique
  python launch_go.py --cli        → Lance une partie en mode CLI
  python launch_go.py --test       → Lance les tests unitaires
  python launch_go.py --headless   → Partie automatique sans UI (logs uniquement)
"""

import sys
import os
import argparse
import logging
from datetime import datetime

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ]
)
logger = logging.getLogger("go_launcher")


def run_tests():
    """Lance les tests unitaires du moteur de règles."""
    print("\n" + "=" * 60)
    print("  GO LLM — Tests unitaires")
    print("=" * 60 + "\n")

    from go_rules import _run_tests
    success = _run_tests()

    print()
    if success:
        print("✅ Tous les tests sont passés !")
    else:
        print("❌ Certains tests ont échoué.")
    return success


def run_cli():
    """Lance une partie en mode CLI (texte)."""
    from go_rules import (
        initial_state, play_move, is_game_over, score_tromp_taylor,
        render_board_ascii, get_legal_moves, make_move, coord_to_gtp,
        gtp_to_coord, BLACK, WHITE, get_game_phase, IllegalMoveError
    )
    from go_llm_agent import GoHeuristicAgent
    from go_commentator import GoCommentator
    from go_memory import GoGameMemory
    from go_config import DEFAULT_BOARD_SIZE, DEFAULT_KOMI, MAX_MOVES

    print("\n" + "=" * 60)
    print("  🎯 GO LLM — Mode CLI")
    print("=" * 60)

    # Configuration
    size = DEFAULT_BOARD_SIZE
    komi = DEFAULT_KOMI
    game_id = datetime.now().strftime("go_cli_%Y%m%d_%H%M%S")

    state = initial_state(size, komi)
    commentator = GoCommentator()

    # Agents heuristiques pour la démo CLI
    black_agent = GoHeuristicAgent(BLACK, size)
    white_agent = GoHeuristicAgent(WHITE, size)
    black_memory = GoGameMemory(BLACK, game_id, size)
    white_memory = GoGameMemory(WHITE, game_id, size)

    print(f"\nPartie {game_id} — {size}×{size}, komi={komi}")
    print(f"Noir: Heuristique | Blanc: Heuristique")
    print("=" * 60)

    for move_num in range(1, MAX_MOVES + 1):
        if is_game_over(state):
            break

        color = state["turn"]
        agent = black_agent if color == BLACK else white_agent
        color_name = "Noir" if color == BLACK else "Blanc"

        # Choisir le coup
        move = agent.choose_move(state)

        # Appliquer
        try:
            cap_before_b = state["captured_B"]
            cap_before_w = state["captured_W"]

            from go_rules import clone_state
            state_before = clone_state(state)
            state = play_move(state, move)

            captured = 0
            if color == BLACK:
                captured = state["captured_W"] - cap_before_w
            else:
                captured = state["captured_B"] - cap_before_b

            black_memory.record_move(state, move, captured)
            white_memory.record_move(state, move, captured)

            # Affichage
            cap_str = f" (capture {captured})" if captured else ""
            print(f"\n  Coup {move_num}: {color_name} → {move['gtp']}{cap_str}")

            # Afficher le goban tous les 10 coups ou en fin
            if move_num % 10 == 0 or move_num <= 5:
                last_coord = move["coord"] if move["type"] == "PLAY" else None
                print(render_board_ascii(state["board"], size, last_coord))
                score = score_tromp_taylor(state)
                print(f"  Score: N={score['B']:.1f} B={score['W']:.1f} "
                      f"({get_game_phase(state['move_number'])})")

            if move["type"] == "RESIGN":
                break

        except IllegalMoveError as e:
            print(f"  ⚠️ Coup illégal: {e}")
            continue

    # Résultat final
    print("\n" + "=" * 60)
    print("  FIN DE PARTIE")
    print("=" * 60)
    print(render_board_ascii(state["board"], size))

    score = score_tromp_taylor(state)
    print(f"\n  Score final:")
    print(f"    Noir:  {score['B']:.1f} (pierres: {score['black_stones']}, "
          f"territoire: {score['black_territory']})")
    print(f"    Blanc: {score['W']:.1f} (pierres: {score['white_stones']}, "
          f"territoire: {score['white_territory']})")
    print(f"    Gagnant: {'Noir' if score['winner'] == BLACK else 'Blanc'} "
          f"(+{score['margin']:.1f})")
    print(f"    Coups joués: {state['move_number']}")
    print("=" * 60)


def run_headless():
    """Lance une partie automatique sans interface graphique."""
    from go_rules import (
        initial_state, play_move, is_game_over, score_tromp_taylor,
        BLACK, WHITE, clone_state, IllegalMoveError
    )
    from go_llm_agent import GoHeuristicAgent
    from go_memory import GoGameMemory
    from go_config import DEFAULT_BOARD_SIZE, DEFAULT_KOMI, MAX_MOVES

    size = DEFAULT_BOARD_SIZE
    komi = DEFAULT_KOMI
    game_id = datetime.now().strftime("go_headless_%Y%m%d_%H%M%S")

    state = initial_state(size, komi)
    black_agent = GoHeuristicAgent(BLACK, size)
    white_agent = GoHeuristicAgent(WHITE, size)

    logger.info(f"Partie headless {game_id} — {size}×{size}")

    for move_num in range(1, MAX_MOVES + 1):
        if is_game_over(state):
            break

        color = state["turn"]
        agent = black_agent if color == BLACK else white_agent
        move = agent.choose_move(state)

        try:
            state = play_move(state, move)
            if move_num % 50 == 0:
                score = score_tromp_taylor(state)
                logger.info(
                    f"Coup {move_num}: N={score['B']:.1f} B={score['W']:.1f}")
        except IllegalMoveError:
            continue

    score = score_tromp_taylor(state)
    logger.info(
        f"Fin — N={score['B']:.1f} B={score['W']:.1f} — "
        f"{'Noir' if score['winner'] == BLACK else 'Blanc'} gagne "
        f"(+{score['margin']:.1f})")
    return score


def run_gui():
    """Lance l'interface graphique Tkinter."""
    try:
        from go_prod_interface import launch_interface
        launch_interface()
    except ImportError as e:
        logger.error(f"Erreur import interface: {e}")
        logger.info("Tkinter n'est peut-être pas disponible. "
                     "Utilisez --cli pour le mode texte.")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Erreur lancement interface: {e}")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="🎯 Go LLM — Jeu de Go avec Intelligence Artificielle"
    )
    parser.add_argument("--cli", action="store_true",
                        help="Mode CLI (texte)")
    parser.add_argument("--test", action="store_true",
                        help="Lancer les tests unitaires")
    parser.add_argument("--headless", action="store_true",
                        help="Partie automatique sans UI")
    parser.add_argument("--size", type=int, default=None,
                        help="Taille du plateau (9, 13, 19)")
    parser.add_argument("--komi", type=float, default=None,
                        help="Valeur du komi")

    args = parser.parse_args()

    # Appliquer les overrides
    if args.size:
        import go_config
        go_config.DEFAULT_BOARD_SIZE = args.size
    if args.komi:
        import go_config
        go_config.DEFAULT_KOMI = args.komi

    # Créer les répertoires
    os.makedirs("logs/memory", exist_ok=True)
    os.makedirs("logs/games", exist_ok=True)

    if args.test:
        success = run_tests()
        sys.exit(0 if success else 1)
    elif args.cli:
        run_cli()
    elif args.headless:
        run_headless()
    else:
        run_gui()


if __name__ == "__main__":
    main()
