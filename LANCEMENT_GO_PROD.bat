@echo off
REM ═══════════════════════════════════════════════════════════
REM  LANCEMENT_GO_PROD.bat — Lanceur du jeu de Go LLM
REM  Double-cliquez pour démarrer l'interface graphique
REM ═══════════════════════════════════════════════════════════

echo.
echo  ╔═══════════════════════════════════════════╗
echo  ║   🎯 Go LLM — Jeu de Go avec IA          ║
echo  ║   Règles Tromp-Taylor                     ║
echo  ╚═══════════════════════════════════════════╝
echo.

cd /d "%~dp0"
python launch_go.py %*

if errorlevel 1 (
    echo.
    echo  ⚠️  Erreur lors du lancement.
    echo  Vérifiez que Python 3.8+ est installé.
    pause
)
