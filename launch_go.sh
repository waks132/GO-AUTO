#!/bin/bash
# ═══════════════════════════════════════════════════════════
#  launch_go.sh — Lanceur du jeu de Go LLM (Linux/macOS)
# ═══════════════════════════════════════════════════════════

echo ""
echo "  ╔═══════════════════════════════════════════╗"
echo "  ║   🎯 Go LLM — Jeu de Go avec IA          ║"
echo "  ║   Règles Tromp-Taylor                     ║"
echo "  ╚═══════════════════════════════════════════╝"
echo ""

cd "$(dirname "$0")"
python3 launch_go.py "$@"
