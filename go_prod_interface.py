"""
go_prod_interface.py — Interface graphique Tkinter pour le jeu de Go LLM
Architecture inspirée de chess_prod_interface.py

Fonctionnalités :
  - Goban graphique avec pierres, points étoiles, dernier coup
  - Panneaux : contrôles, score, commentaires, logs, profils
  - Mode LLM vs LLM, Humain vs LLM, Humain vs Humain, Heuristique
  - Sélection de profils comportementaux
  - Intégration mémoire + commentateur + score estimator
  - Sauvegarde/chargement de parties
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
import threading
import time
import json
import os
import logging
import random
from datetime import datetime
from typing import Dict, Optional, List

from go_rules import (
    BLACK, WHITE, opponent, initial_state, play_move, is_game_over,
    is_resigned, score_tromp_taylor, get_legal_moves, make_move,
    render_board_ascii, coord_to_gtp, gtp_to_coord, get_game_phase,
    IllegalMoveError, STAR_POINTS, GTP_COLS, clone_state,
    get_all_chains, state_to_json
)
from go_memory import GoGameMemory
from go_behavioral_profiles import (
    BEHAVIORAL_PROFILES, get_profile, get_all_profile_names,
    get_profile_display_name
)
from go_score_estimator import GoScoreEstimator
from go_commentator import GoCommentator
from go_llm_agent import GoLLMAgent, GoRandomAgent, GoHeuristicAgent
from go_config import (
    DEFAULT_BOARD_SIZE, DEFAULT_KOMI, MAX_MOVES,
    UI_MOVE_DELAY_MS, UI_BOARD_MARGIN, UI_COLORS,
    UI_CELL_SIZE_9, UI_CELL_SIZE_13, UI_CELL_SIZE_19,
    DEFAULT_BLACK_PROFILE, DEFAULT_WHITE_PROFILE,
    SCORE_ESTIMATOR_ENABLED, LOG_DIRECTORY, GAMES_DIRECTORY,
    MEMORY_DIRECTORY
)

logger = logging.getLogger("go_interface")


class GoProdInterface:
    """Interface graphique principale du jeu de Go."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("🎯 Go LLM — Jeu de Go avec Intelligence Artificielle")
        self.root.configure(bg=UI_COLORS["bg_dark"])

        # État du jeu
        self.state: Optional[Dict] = None
        self.game_running = False
        self.game_paused = False
        self.game_thread: Optional[threading.Thread] = None

        # Modules
        self.commentator = GoCommentator()
        self.score_estimator = GoScoreEstimator()
        self.black_memory: Optional[GoGameMemory] = None
        self.white_memory: Optional[GoGameMemory] = None
        self.black_agent = None
        self.white_agent = None

        # Variables UI
        self.board_size_var = tk.StringVar(value=str(DEFAULT_BOARD_SIZE))
        self.komi_var = tk.StringVar(value=str(DEFAULT_KOMI))
        self.max_moves_var = tk.StringVar(value=str(MAX_MOVES))
        self.delay_var = tk.StringVar(value=str(UI_MOVE_DELAY_MS))
        self.black_profile_var = tk.StringVar(value=DEFAULT_BLACK_PROFILE)
        self.white_profile_var = tk.StringVar(value=DEFAULT_WHITE_PROFILE)
        self.black_type_var = tk.StringVar(value="heuristic")
        self.white_type_var = tk.StringVar(value="heuristic")
        self.score_estimator_var = tk.BooleanVar(value=SCORE_ESTIMATOR_ENABLED)
        self.show_territory_var = tk.BooleanVar(value=False)
        self.show_influence_var = tk.BooleanVar(value=False)

        # Goban
        self.cell_size = UI_CELL_SIZE_9
        self.margin = UI_BOARD_MARGIN
        self.last_move_coord = None
        self.human_move_event = threading.Event()
        self.human_move_choice = None

        # Construire l'interface
        self._build_ui()
        self._log("[SYS] Interface Go LLM initialisée.")
        self._log("[SYS] Sélectionnez les paramètres et cliquez sur 'Démarrer'.")

    # ═══════════════════════════════════════════════════════════════════════════
    # CONSTRUCTION DE L'UI
    # ═══════════════════════════════════════════════════════════════════════════

    def _build_ui(self):
        """Construit l'interface complète."""
        # Frame principal
        self.main_frame = tk.Frame(self.root, bg=UI_COLORS["bg_dark"])
        self.main_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        # ── Barre du haut : contrôles ──
        self._build_top_bar()

        # ── Zone centrale : goban + panneaux ──
        self.center_frame = tk.Frame(self.main_frame, bg=UI_COLORS["bg_dark"])
        self.center_frame.pack(fill=tk.BOTH, expand=True)

        # Panneau gauche : infos joueurs
        self._build_left_panel()

        # Centre : goban
        self._build_goban()

        # Panneau droit : commentaires + score
        self._build_right_panel()

        # ── Barre du bas : logs ──
        self._build_bottom_bar()

    def _build_top_bar(self):
        """Barre de contrôles en haut."""
        bar = tk.Frame(self.main_frame, bg=UI_COLORS["bg_panel"],
                       relief=tk.RAISED, bd=1)
        bar.pack(fill=tk.X, pady=(0, 5))

        # Taille du plateau
        tk.Label(bar, text="Taille:", bg=UI_COLORS["bg_panel"],
                 fg=UI_COLORS["text_primary"], font=("Consolas", 9)
                 ).pack(side=tk.LEFT, padx=(10, 2))
        size_combo = ttk.Combobox(bar, textvariable=self.board_size_var,
                                   values=["9", "13", "19"], width=3,
                                   state="readonly")
        size_combo.pack(side=tk.LEFT, padx=2)
        size_combo.bind("<<ComboboxSelected>>", self._on_size_change)

        # Komi
        tk.Label(bar, text="Komi:", bg=UI_COLORS["bg_panel"],
                 fg=UI_COLORS["text_primary"], font=("Consolas", 9)
                 ).pack(side=tk.LEFT, padx=(10, 2))
        tk.Entry(bar, textvariable=self.komi_var, width=5,
                 font=("Consolas", 9)).pack(side=tk.LEFT, padx=2)

        # Max coups
        tk.Label(bar, text="Max coups:", bg=UI_COLORS["bg_panel"],
                 fg=UI_COLORS["text_primary"], font=("Consolas", 9)
                 ).pack(side=tk.LEFT, padx=(10, 2))
        tk.Entry(bar, textvariable=self.max_moves_var, width=5,
                 font=("Consolas", 9)).pack(side=tk.LEFT, padx=2)

        # Délai
        tk.Label(bar, text="Délai (ms):", bg=UI_COLORS["bg_panel"],
                 fg=UI_COLORS["text_primary"], font=("Consolas", 9)
                 ).pack(side=tk.LEFT, padx=(10, 2))
        tk.Entry(bar, textvariable=self.delay_var, width=5,
                 font=("Consolas", 9)).pack(side=tk.LEFT, padx=2)

        # Séparateur
        ttk.Separator(bar, orient=tk.VERTICAL).pack(
            side=tk.LEFT, fill=tk.Y, padx=10, pady=3)

        # Boutons
        self.btn_start = tk.Button(
            bar, text="▶ Démarrer", command=self._start_game,
            bg=UI_COLORS["success"], fg="white",
            font=("Consolas", 9, "bold"), relief=tk.FLAT, padx=10
        )
        self.btn_start.pack(side=tk.LEFT, padx=3)

        self.btn_pause = tk.Button(
            bar, text="⏸ Pause", command=self._toggle_pause,
            bg=UI_COLORS["warning"], fg="white",
            font=("Consolas", 9, "bold"), relief=tk.FLAT, padx=10,
            state=tk.DISABLED
        )
        self.btn_pause.pack(side=tk.LEFT, padx=3)

        self.btn_stop = tk.Button(
            bar, text="⏹ Stop", command=self._stop_game,
            bg=UI_COLORS["danger"], fg="white",
            font=("Consolas", 9, "bold"), relief=tk.FLAT, padx=10,
            state=tk.DISABLED
        )
        self.btn_stop.pack(side=tk.LEFT, padx=3)

        # Options
        tk.Checkbutton(
            bar, text="Score Estimator", variable=self.score_estimator_var,
            bg=UI_COLORS["bg_panel"], fg=UI_COLORS["text_primary"],
            selectcolor=UI_COLORS["bg_dark"], font=("Consolas", 8)
        ).pack(side=tk.RIGHT, padx=5)

        tk.Checkbutton(
            bar, text="Territoire", variable=self.show_territory_var,
            bg=UI_COLORS["bg_panel"], fg=UI_COLORS["text_primary"],
            selectcolor=UI_COLORS["bg_dark"], font=("Consolas", 8),
            command=self._redraw_board
        ).pack(side=tk.RIGHT, padx=5)

    def _build_left_panel(self):
        """Panneau gauche : configuration des joueurs."""
        panel = tk.Frame(self.center_frame, bg=UI_COLORS["bg_panel"],
                         width=220, relief=tk.RAISED, bd=1)
        panel.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 5))
        panel.pack_propagate(False)

        # Titre
        tk.Label(panel, text="⚙ JOUEURS", bg=UI_COLORS["bg_panel"],
                 fg=UI_COLORS["accent_light"], font=("Consolas", 11, "bold")
                 ).pack(pady=(10, 5))

        # ── Noir ──
        black_frame = tk.LabelFrame(
            panel, text=" ● NOIR ", bg=UI_COLORS["bg_panel"],
            fg=UI_COLORS["text_primary"], font=("Consolas", 10, "bold"),
            relief=tk.GROOVE, bd=1
        )
        black_frame.pack(fill=tk.X, padx=5, pady=5)

        tk.Label(black_frame, text="Type:", bg=UI_COLORS["bg_panel"],
                 fg=UI_COLORS["text_secondary"], font=("Consolas", 8)
                 ).pack(anchor=tk.W, padx=5)
        ttk.Combobox(
            black_frame, textvariable=self.black_type_var,
            values=["llm", "heuristic", "random", "human"],
            width=12, state="readonly"
        ).pack(padx=5, pady=2)

        tk.Label(black_frame, text="Profil:", bg=UI_COLORS["bg_panel"],
                 fg=UI_COLORS["text_secondary"], font=("Consolas", 8)
                 ).pack(anchor=tk.W, padx=5)
        ttk.Combobox(
            black_frame, textvariable=self.black_profile_var,
            values=get_all_profile_names(), width=16, state="readonly"
        ).pack(padx=5, pady=(2, 5))

        # ── Blanc ──
        white_frame = tk.LabelFrame(
            panel, text=" ○ BLANC ", bg=UI_COLORS["bg_panel"],
            fg=UI_COLORS["text_primary"], font=("Consolas", 10, "bold"),
            relief=tk.GROOVE, bd=1
        )
        white_frame.pack(fill=tk.X, padx=5, pady=5)

        tk.Label(white_frame, text="Type:", bg=UI_COLORS["bg_panel"],
                 fg=UI_COLORS["text_secondary"], font=("Consolas", 8)
                 ).pack(anchor=tk.W, padx=5)
        ttk.Combobox(
            white_frame, textvariable=self.white_type_var,
            values=["llm", "heuristic", "random", "human"],
            width=12, state="readonly"
        ).pack(padx=5, pady=2)

        tk.Label(white_frame, text="Profil:", bg=UI_COLORS["bg_panel"],
                 fg=UI_COLORS["text_secondary"], font=("Consolas", 8)
                 ).pack(anchor=tk.W, padx=5)
        ttk.Combobox(
            white_frame, textvariable=self.white_profile_var,
            values=get_all_profile_names(), width=16, state="readonly"
        ).pack(padx=5, pady=(2, 5))

        # ── Info profils ──
        self.profile_info_text = tk.Text(
            panel, bg=UI_COLORS["bg_dark"], fg=UI_COLORS["text_secondary"],
            font=("Consolas", 8), height=8, wrap=tk.WORD, relief=tk.FLAT
        )
        self.profile_info_text.pack(fill=tk.X, padx=5, pady=5)
        self._update_profile_info()

        # Bouton info
        tk.Button(
            panel, text="Infos profils", command=self._update_profile_info,
            bg=UI_COLORS["accent"], fg="white", font=("Consolas", 8),
            relief=tk.FLAT
        ).pack(padx=5, pady=2)

        # ── Stats ──
        self.stats_label = tk.Label(
            panel, text="", bg=UI_COLORS["bg_panel"],
            fg=UI_COLORS["text_secondary"], font=("Consolas", 8),
            justify=tk.LEFT, anchor=tk.W
        )
        self.stats_label.pack(fill=tk.X, padx=5, pady=10)

    def _build_goban(self):
        """Construit le canvas du goban."""
        size = int(self.board_size_var.get())
        self._update_cell_size(size)

        canvas_size = (size - 1) * self.cell_size + 2 * self.margin
        self.canvas = tk.Canvas(
            self.center_frame, width=canvas_size, height=canvas_size,
            bg=UI_COLORS["board_bg"], highlightthickness=0
        )
        self.canvas.pack(side=tk.LEFT, padx=5, pady=5)
        self.canvas.bind("<Button-1>", self._on_canvas_click)

        self._draw_empty_board(size)

    def _build_right_panel(self):
        """Panneau droit : commentaires + analyse."""
        panel = tk.Frame(self.center_frame, bg=UI_COLORS["bg_panel"],
                         width=280, relief=tk.RAISED, bd=1)
        panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(5, 0))
        panel.pack_propagate(False)

        # ── Score ──
        score_frame = tk.LabelFrame(
            panel, text=" 📊 SCORE ", bg=UI_COLORS["bg_panel"],
            fg=UI_COLORS["accent_light"], font=("Consolas", 10, "bold"),
            relief=tk.GROOVE, bd=1
        )
        score_frame.pack(fill=tk.X, padx=5, pady=5)

        self.score_label = tk.Label(
            score_frame, text="Noir: 0.0  |  Blanc: 6.5\nEn attente...",
            bg=UI_COLORS["bg_panel"], fg=UI_COLORS["text_primary"],
            font=("Consolas", 10), justify=tk.CENTER
        )
        self.score_label.pack(pady=5)

        # ── Analyse ──
        analysis_frame = tk.LabelFrame(
            panel, text=" 🔍 ANALYSE ", bg=UI_COLORS["bg_panel"],
            fg=UI_COLORS["accent_light"], font=("Consolas", 10, "bold"),
            relief=tk.GROOVE, bd=1
        )
        analysis_frame.pack(fill=tk.X, padx=5, pady=5)

        self.analysis_text = tk.Text(
            analysis_frame, bg=UI_COLORS["bg_dark"],
            fg=UI_COLORS["text_secondary"], font=("Consolas", 8),
            height=6, wrap=tk.WORD, relief=tk.FLAT
        )
        self.analysis_text.pack(fill=tk.X, padx=3, pady=3)

        # ── Commentaires ──
        comment_frame = tk.LabelFrame(
            panel, text=" 💬 COMMENTAIRES ", bg=UI_COLORS["bg_panel"],
            fg=UI_COLORS["accent_light"], font=("Consolas", 10, "bold"),
            relief=tk.GROOVE, bd=1
        )
        comment_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        self.comment_text = scrolledtext.ScrolledText(
            comment_frame, bg=UI_COLORS["bg_dark"],
            fg=UI_COLORS["text_primary"], font=("Consolas", 9),
            wrap=tk.WORD, relief=tk.FLAT
        )
        self.comment_text.pack(fill=tk.BOTH, expand=True, padx=3, pady=3)

    def _build_bottom_bar(self):
        """Barre de logs en bas."""
        log_frame = tk.LabelFrame(
            self.main_frame, text=" 📋 LOGS ", bg=UI_COLORS["bg_panel"],
            fg=UI_COLORS["accent_light"], font=("Consolas", 9, "bold"),
            relief=tk.GROOVE, bd=1
        )
        log_frame.pack(fill=tk.X, pady=(5, 0))

        self.log_text = scrolledtext.ScrolledText(
            log_frame, bg=UI_COLORS["bg_dark"], fg=UI_COLORS["text_secondary"],
            font=("Consolas", 8), height=5, wrap=tk.WORD, relief=tk.FLAT
        )
        self.log_text.pack(fill=tk.X, padx=3, pady=3)

    # ═══════════════════════════════════════════════════════════════════════════
    # DESSIN DU GOBAN
    # ═══════════════════════════════════════════════════════════════════════════

    def _update_cell_size(self, size: int):
        """Met à jour la taille des cellules selon la taille du plateau."""
        if size == 9:
            self.cell_size = UI_CELL_SIZE_9
        elif size == 13:
            self.cell_size = UI_CELL_SIZE_13
        else:
            self.cell_size = UI_CELL_SIZE_19

    def _board_coord_to_pixel(self, col: int, row: int) -> tuple:
        """Convertit coordonnées plateau en pixels canvas."""
        x = self.margin + col * self.cell_size
        y = self.margin + (int(self.board_size_var.get()) - 1 - row) * self.cell_size
        return x, y

    def _pixel_to_board_coord(self, px: int, py: int) -> Optional[tuple]:
        """Convertit pixels canvas en coordonnées plateau."""
        size = int(self.board_size_var.get())
        col = round((px - self.margin) / self.cell_size)
        row = size - 1 - round((py - self.margin) / self.cell_size)
        if 0 <= col < size and 0 <= row < size:
            return (col, row)
        return None

    def _draw_empty_board(self, size: int):
        """Dessine un goban vide."""
        self.canvas.delete("all")
        cs = self.cell_size
        m = self.margin

        # Fond bois
        canvas_size = (size - 1) * cs + 2 * m
        self.canvas.configure(width=canvas_size, height=canvas_size)

        # Lignes
        for i in range(size):
            x = m + i * cs
            y0 = m
            y1 = m + (size - 1) * cs
            self.canvas.create_line(x, y0, x, y1,
                                     fill=UI_COLORS["board_line"], width=1)
            self.canvas.create_line(y0, x, y1, x,
                                     fill=UI_COLORS["board_line"], width=1)

        # Coordonnées
        for i in range(size):
            x = m + i * cs
            # Haut
            self.canvas.create_text(x, m - 18, text=GTP_COLS[i],
                                     fill=UI_COLORS["board_line"],
                                     font=("Consolas", 8))
            # Bas
            self.canvas.create_text(x, m + (size - 1) * cs + 18,
                                     text=GTP_COLS[i],
                                     fill=UI_COLORS["board_line"],
                                     font=("Consolas", 8))
            # Gauche
            self.canvas.create_text(m - 20, m + (size - 1 - i) * cs,
                                     text=str(i + 1),
                                     fill=UI_COLORS["board_line"],
                                     font=("Consolas", 8))
            # Droite
            self.canvas.create_text(m + (size - 1) * cs + 20,
                                     m + (size - 1 - i) * cs,
                                     text=str(i + 1),
                                     fill=UI_COLORS["board_line"],
                                     font=("Consolas", 8))

        # Points étoiles (hoshi)
        stars = STAR_POINTS.get(size, [])
        for sc, sr in stars:
            x, y = self._board_coord_to_pixel(sc, sr)
            r = 3 if size >= 13 else 4
            self.canvas.create_oval(x - r, y - r, x + r, y + r,
                                     fill=UI_COLORS["star_point"],
                                     outline=UI_COLORS["star_point"])

    def _redraw_board(self, event=None):
        """Redessine le goban complet avec les pierres."""
        if self.state is None:
            return

        size = int(self.board_size_var.get())
        self._draw_empty_board(size)

        board = self.state["board"]
        cs = self.cell_size

        # Territoire (optionnel)
        if self.show_territory_var.get():
            self._draw_territory()

        # Pierres
        stone_radius = cs * 0.42
        for pos, color in board.items():
            x, y = self._board_coord_to_pixel(pos[0], pos[1])

            if color == BLACK:
                fill = UI_COLORS["black_stone"]
                outline = UI_COLORS["black_outline"]
            else:
                fill = UI_COLORS["white_stone"]
                outline = UI_COLORS["white_outline"]

            self.canvas.create_oval(
                x - stone_radius, y - stone_radius,
                x + stone_radius, y + stone_radius,
                fill=fill, outline=outline, width=1.5
            )

        # Marqueur dernier coup
        if self.last_move_coord:
            x, y = self._board_coord_to_pixel(
                self.last_move_coord[0], self.last_move_coord[1]
            )
            r = stone_radius * 0.35
            marker_color = UI_COLORS["last_move_marker"]
            # Couleur du marqueur inversée pour visibilité
            stone_at = board.get(self.last_move_coord)
            if stone_at == BLACK:
                marker_color = "#FFFFFF"
            elif stone_at == WHITE:
                marker_color = "#FF0000"
            self.canvas.create_oval(
                x - r, y - r, x + r, y + r,
                fill=marker_color, outline=marker_color
            )

    def _draw_territory(self):
        """Dessine les territoires estimés."""
        if self.state is None:
            return

        score = score_tromp_taylor(self.state)
        board = self.state["board"]
        size = self.state["size"]
        cs = self.cell_size

        # Recalculer les territoires
        from go_rules import _flood_fill_territory
        all_positions = {(c, r) for c in range(size) for r in range(size)}
        black_stones = {p for p, col in board.items() if col == BLACK}
        white_stones = {p for p, col in board.items() if col == WHITE}
        empty_points = all_positions - black_stones - white_stones

        visited = set()
        for pos in empty_points:
            if pos in visited:
                continue
            region, borders = _flood_fill_territory(pos, board, size)
            visited |= region

            if borders == {BLACK}:
                color = "#4444FF"
                stipple = "gray25"
            elif borders == {WHITE}:
                color = "#FF4444"
                stipple = "gray25"
            else:
                continue

            for rp in region:
                x, y = self._board_coord_to_pixel(rp[0], rp[1])
                r = cs * 0.2
                self.canvas.create_rectangle(
                    x - r, y - r, x + r, y + r,
                    fill=color, outline="", stipple=stipple
                )

    # ═══════════════════════════════════════════════════════════════════════════
    # GESTION DE LA PARTIE
    # ═══════════════════════════════════════════════════════════════════════════

    def _start_game(self):
        """Démarre une nouvelle partie."""
        if self.game_running:
            return

        size = int(self.board_size_var.get())
        komi = float(self.komi_var.get())
        game_id = datetime.now().strftime("go_game_%Y%m%d_%H%M%S")

        # Initialiser l'état
        self.state = initial_state(size, komi)
        self.last_move_coord = None

        # Créer les agents
        self.black_agent = self._create_agent(
            BLACK, self.black_type_var.get(),
            self.black_profile_var.get(), game_id, size
        )
        self.white_agent = self._create_agent(
            WHITE, self.white_type_var.get(),
            self.white_profile_var.get(), game_id, size
        )

        # Mémoires
        self.black_memory = self.black_agent.memory
        self.white_memory = self.white_agent.memory

        # Réinitialiser
        self.commentator.clear()
        self.comment_text.delete("1.0", tk.END)
        self.analysis_text.delete("1.0", tk.END)

        # UI
        self._update_cell_size(size)
        self._draw_empty_board(size)
        self._update_score_display()

        self.game_running = True
        self.game_paused = False
        self.btn_start.configure(state=tk.DISABLED)
        self.btn_pause.configure(state=tk.NORMAL)
        self.btn_stop.configure(state=tk.NORMAL)

        self._log(f"[SYS] Nouvelle partie {game_id} — {size}×{size}, komi={komi}")
        self._log(f"[SYS] Noir: {self.black_type_var.get()} "
                  f"({self.black_profile_var.get()})")
        self._log(f"[SYS] Blanc: {self.white_type_var.get()} "
                  f"({self.white_profile_var.get()})")

        # Lancer la boucle de jeu dans un thread
        self.game_thread = threading.Thread(target=self._game_loop, daemon=True)
        self.game_thread.start()

    def _create_agent(self, color: str, agent_type: str,
                      profile_name: str, game_id: str, size: int):
        """Crée un agent selon le type choisi."""
        if agent_type == "llm":
            agent = GoLLMAgent(color, profile_name, game_id, size)
            return agent
        elif agent_type == "heuristic":
            agent = GoHeuristicAgent(color, size)
            agent.memory = GoGameMemory(color, game_id, size)
            return agent
        elif agent_type == "random":
            agent = GoRandomAgent(color, size)
            agent.memory = GoGameMemory(color, game_id, size)
            return agent
        else:  # human
            agent = HumanAgent(color, size, self)
            agent.memory = GoGameMemory(color, game_id, size)
            return agent

    def _game_loop(self):
        """Boucle principale de la partie (exécutée dans un thread)."""
        max_moves = int(self.max_moves_var.get())

        try:
            for move_number in range(1, max_moves + 1):
                if not self.game_running:
                    break

                # Pause
                while self.game_paused and self.game_running:
                    time.sleep(0.1)

                if not self.game_running:
                    break

                # Fin de partie ?
                if is_game_over(self.state):
                    self._end_game()
                    return

                color = self.state["turn"]
                agent = self.black_agent if color == BLACK else self.white_agent
                state_before = clone_state(self.state)

                # Choisir le coup
                self._log(f"[{'B' if color == BLACK else 'W'}] "
                          f"Réflexion... (coup {move_number})")

                move = agent.choose_move(self.state)

                # Appliquer le coup
                try:
                    captured_before_b = self.state["captured_B"]
                    captured_before_w = self.state["captured_W"]

                    self.state = play_move(self.state, move)

                    # Compter les captures
                    captured_count = 0
                    if color == BLACK:
                        captured_count = self.state["captured_W"] - captured_before_w
                    else:
                        captured_count = self.state["captured_B"] - captured_before_b

                    # Mettre à jour la mémoire
                    self.black_memory.record_move(
                        self.state, move, captured_count)
                    self.white_memory.record_move(
                        self.state, move, captured_count)

                    # Dernier coup
                    if move["type"] == "PLAY":
                        self.last_move_coord = move["coord"]
                    else:
                        self.last_move_coord = None

                    # Commentaire
                    profile_name = ""
                    if hasattr(agent, 'profile_name'):
                        profile_name = agent.profile_name
                    elif hasattr(agent, 'profile'):
                        profile_name = agent.profile.get("name", "")
                    comment = self.commentator.comment_move(
                        state_before, self.state, move,
                        captured_count, profile_name
                    )

                    # Mettre à jour l'UI (thread-safe)
                    self.root.after(0, self._update_ui_after_move,
                                    move, comment)

                    # Log
                    self._log(
                        f"[{'B' if color == BLACK else 'W'}] "
                        f"Coup {move_number}: {move['gtp']}"
                        f"{f' (capture {captured_count})' if captured_count else ''}"
                    )

                    # Résignation
                    if move["type"] == "RESIGN":
                        self._end_game()
                        return

                    # Analyse score
                    if self.score_estimator_var.get() and move_number % 5 == 0:
                        analysis = self.score_estimator.analyze_position(
                            self.state)
                        self.root.after(0, self._update_analysis, analysis)

                except IllegalMoveError as e:
                    self._log(f"[ERR] Coup illégal: {e}")
                    continue

                # Délai entre les coups
                delay = int(self.delay_var.get()) / 1000.0
                time.sleep(delay)

            # Limite de coups atteinte
            if self.game_running:
                self._log(f"[SYS] Limite de {max_moves} coups atteinte.")
                self._end_game()

        except Exception as e:
            self._log(f"[ERR] Erreur dans la boucle de jeu: {e}")
            logger.exception("Erreur game loop")
            self.root.after(0, self._reset_buttons)

    def _end_game(self):
        """Termine la partie et affiche les résultats."""
        self.game_running = False

        comment = self.commentator.comment_end(self.state)
        self.root.after(0, self._add_comment, comment)

        # Score final
        winner = is_resigned(self.state)
        if winner:
            winner_name = "Noir" if winner == BLACK else "Blanc"
            self._log(f"[SYS] Fin de partie — {winner_name} gagne par résignation")
        else:
            score = score_tromp_taylor(self.state)
            self._log(
                f"[SYS] Fin de partie — Score: N={score['B']:.1f} "
                f"B={score['W']:.1f} — "
                f"{'Noir' if score['winner'] == BLACK else 'Blanc'} gagne"
            )

        # Sauvegarder
        self._save_game()

        # Stats agents
        for agent, name in [(self.black_agent, "Noir"),
                            (self.white_agent, "Blanc")]:
            stats = agent.get_stats()
            self._log(f"[STATS] {name}: {stats}")

        # Sauvegarder les mémoires
        try:
            self.black_memory.save()
            self.white_memory.save()
            self._log("[MEM] Mémoires sauvegardées.")
        except Exception as e:
            self._log(f"[MEM] Erreur sauvegarde mémoire: {e}")

        self.root.after(0, self._reset_buttons)
        self.root.after(0, self._update_score_display)
        self.root.after(0, self._redraw_board)

    def _save_game(self):
        """Sauvegarde la partie en JSON."""
        try:
            os.makedirs(GAMES_DIRECTORY, exist_ok=True)
            filename = datetime.now().strftime("go_game_%Y%m%d_%H%M%S.json")
            filepath = os.path.join(GAMES_DIRECTORY, filename)

            game_data = {
                "state": state_to_json(self.state),
                "moves": [
                    {"type": m["type"], "color": m["color"], "gtp": m["gtp"]}
                    for m in self.state["move_history"]
                ],
                "score": score_tromp_taylor(self.state),
                "comments": self.commentator.get_all_comments(),
                "saved_at": datetime.now().isoformat(),
            }

            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(game_data, f, indent=2, ensure_ascii=False,
                          default=str)

            self._log(f"[SYS] Partie sauvegardée: {filepath}")
        except Exception as e:
            self._log(f"[ERR] Erreur sauvegarde: {e}")

    def _toggle_pause(self):
        """Met en pause / reprend la partie."""
        self.game_paused = not self.game_paused
        if self.game_paused:
            self.btn_pause.configure(text="▶ Reprendre")
            self._log("[SYS] Partie en pause.")
        else:
            self.btn_pause.configure(text="⏸ Pause")
            self._log("[SYS] Partie reprise.")

    def _stop_game(self):
        """Arrête la partie."""
        self.game_running = False
        self.game_paused = False
        self._log("[SYS] Partie arrêtée par l'utilisateur.")
        self._reset_buttons()

    def _reset_buttons(self):
        """Réinitialise les boutons."""
        self.btn_start.configure(state=tk.NORMAL)
        self.btn_pause.configure(state=tk.DISABLED, text="⏸ Pause")
        self.btn_stop.configure(state=tk.DISABLED)

    # ═══════════════════════════════════════════════════════════════════════════
    # MISES À JOUR UI
    # ═══════════════════════════════════════════════════════════════════════════

    def _update_ui_after_move(self, move: Dict, comment: str):
        """Met à jour l'UI après un coup (appelé depuis le thread principal)."""
        self._redraw_board()
        self._update_score_display()
        self._add_comment(comment)
        self._update_stats()

    def _update_score_display(self):
        """Met à jour l'affichage du score."""
        if self.state is None:
            return

        score = score_tromp_taylor(self.state)
        turn = "● Noir" if self.state["turn"] == BLACK else "○ Blanc"
        phase = get_game_phase(self.state["move_number"])

        text = (
            f"Noir: {score['B']:.1f}  |  Blanc: {score['W']:.1f}\n"
            f"Marge: {score['margin']:.1f} pts — {phase}\n"
            f"Tour: {turn} — Coup #{self.state['move_number'] + 1}\n"
            f"Prisonniers: N={self.state['captured_B']} W={self.state['captured_W']}"
        )
        self.score_label.configure(text=text)

    def _update_analysis(self, analysis: Dict):
        """Met à jour le panneau d'analyse."""
        self.analysis_text.delete("1.0", tk.END)
        text = self.score_estimator.format_analysis(analysis)
        self.analysis_text.insert("1.0", text)

    def _update_stats(self):
        """Met à jour les statistiques des agents."""
        if self.black_agent is None:
            return

        b_stats = self.black_agent.get_stats()
        w_stats = self.white_agent.get_stats()

        text = (
            f"── Noir ──\n"
            f"  Profil: {b_stats.get('profile', 'N/A')}\n"
            f"  Appels: {b_stats.get('total_calls', 0)}\n"
            f"  Invalides: {b_stats.get('invalid_moves', 0)}\n"
            f"  Fallbacks: {b_stats.get('fallbacks', 0)}\n"
            f"\n── Blanc ──\n"
            f"  Profil: {w_stats.get('profile', 'N/A')}\n"
            f"  Appels: {w_stats.get('total_calls', 0)}\n"
            f"  Invalides: {w_stats.get('invalid_moves', 0)}\n"
            f"  Fallbacks: {w_stats.get('fallbacks', 0)}"
        )
        self.stats_label.configure(text=text)

    def _update_profile_info(self):
        """Met à jour les infos des profils sélectionnés."""
        self.profile_info_text.delete("1.0", tk.END)

        bp = self.black_profile_var.get()
        wp = self.white_profile_var.get()

        b_profile = get_profile(bp)
        w_profile = get_profile(wp)

        text = (
            f"● NOIR: {b_profile['name']}\n"
            f"  Style: {b_profile['style']}\n"
            f"  {b_profile.get('description', '')}\n\n"
            f"○ BLANC: {w_profile['name']}\n"
            f"  Style: {w_profile['style']}\n"
            f"  {w_profile.get('description', '')}"
        )
        self.profile_info_text.insert("1.0", text)

    def _add_comment(self, comment: str):
        """Ajoute un commentaire au panneau."""
        self.comment_text.insert(tk.END, comment + "\n\n")
        self.comment_text.see(tk.END)

    def _log(self, message: str):
        """Ajoute un message au log."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.root.after(0, self._log_safe, f"[{timestamp}] {message}")

    def _log_safe(self, message: str):
        """Ajoute un message au log (thread-safe)."""
        self.log_text.insert(tk.END, message + "\n")
        self.log_text.see(tk.END)

    # ═══════════════════════════════════════════════════════════════════════════
    # INTERACTION HUMAINE
    # ═══════════════════════════════════════════════════════════════════════════

    def _on_canvas_click(self, event):
        """Gère le clic sur le goban (pour joueur humain)."""
        coord = self._pixel_to_board_coord(event.x, event.y)
        if coord is None:
            return

        if self.human_move_event.is_set():
            return

        self.human_move_choice = coord
        self.human_move_event.set()

    def _on_size_change(self, event=None):
        """Gère le changement de taille du plateau."""
        size = int(self.board_size_var.get())
        self._update_cell_size(size)
        canvas_size = (size - 1) * self.cell_size + 2 * self.margin
        self.canvas.configure(width=canvas_size, height=canvas_size)
        self._draw_empty_board(size)

    def wait_for_human_move(self) -> Optional[tuple]:
        """Attend un clic humain sur le goban."""
        self.human_move_event.clear()
        self.human_move_choice = None
        self._log("[SYS] En attente du coup humain... (cliquez sur le goban)")

        while not self.human_move_event.is_set():
            if not self.game_running:
                return None
            time.sleep(0.05)

        return self.human_move_choice


class HumanAgent:
    """Agent humain — attend un clic sur le goban."""

    def __init__(self, color: str, size: int, interface: GoProdInterface):
        self.color = color
        self.size = size
        self.interface = interface
        self.memory = GoGameMemory(color, "human_game", size)

    def choose_move(self, state: Dict) -> Dict:
        """Attend le coup du joueur humain."""
        coord = self.interface.wait_for_human_move()

        if coord is None:
            return make_move("PASS", self.color, size=self.size)

        # Vérifier que le coup est légal
        legal = get_legal_moves(state)
        legal_coords = {m["coord"] for m in legal if m["type"] == "PLAY"}

        if coord in legal_coords:
            return make_move("PLAY", self.color, coord, self.size)
        else:
            self.interface._log(f"[SYS] Coup illégal en {coord_to_gtp(coord, self.size)}, réessayez.")
            return self.choose_move(state)

    def set_profile(self, name: str):
        pass

    def get_stats(self) -> Dict:
        return {"color": self.color, "profile": "HUMAN", "total_calls": 0}


def launch_interface():
    """Lance l'interface graphique."""
    root = tk.Tk()
    root.geometry("1100x750")
    root.minsize(900, 600)

    # Style ttk
    style = ttk.Style()
    style.theme_use("clam")

    app = GoProdInterface(root)
    root.mainloop()


if __name__ == "__main__":
    launch_interface()
