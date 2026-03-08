import React, { useState } from 'react';
import Header from './components/Header';
import GoBoard from './components/GoBoard';
import PlayerConfig from './components/PlayerConfig';
import GameControls from './components/GameControls';
import ScoreBoard from './components/ScoreBoard';
import GameLog from './components/GameLog';
import { useGoGame } from './hooks/useGoGame';
import { BLACK, WHITE } from './engine/GoEngine';

function App() {
  const game = useGoGame();
  const [showSettings, setShowSettings] = useState(true);

  const isConfigurable = game.gameStatus === 'idle' || game.gameStatus === 'finished';

  return (
    <div className="min-h-screen bg-bg-primary text-gray-100">
      <Header />
      
      <main className="max-w-7xl mx-auto px-4 py-6">
        {/* Error Banner */}
        {game.error && (
          <div className="mb-4 p-3 rounded-lg bg-accent-primary/20 border border-accent-primary/40 
                          flex items-center justify-between animate-fade-in">
            <span className="text-sm text-accent-primary">{game.error}</span>
            <button
              onClick={() => game.setError(null)}
              className="text-accent-primary hover:text-white text-lg leading-none px-2"
            >
              x
            </button>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Left Panel - Player Config & Controls */}
          <div className="lg:col-span-3 space-y-4 order-2 lg:order-1">
            {/* Toggle Settings on Mobile */}
            <button
              onClick={() => setShowSettings(!showSettings)}
              className="lg:hidden w-full btn-outline text-sm"
            >
              {showSettings ? 'Hide Settings' : 'Show Settings'}
            </button>

            <div className={`space-y-4 ${showSettings ? '' : 'hidden lg:block'}`}>
              <PlayerConfig
                color={BLACK}
                config={game.blackConfig}
                setConfig={game.setBlackConfig}
                disabled={!isConfigurable}
              />
              <PlayerConfig
                color={WHITE}
                config={game.whiteConfig}
                setConfig={game.setWhiteConfig}
                disabled={!isConfigurable}
              />
            </div>
          </div>

          {/* Center - Board */}
          <div className="lg:col-span-6 order-1 lg:order-2">
            <div className="flex flex-col items-center gap-4">
              <GoBoard
                boardState={game.boardState}
                boardSize={game.boardSize}
                lastMove={game.lastMove}
                territories={game.territories}
                thinkingPlayer={game.thinkingPlayer}
                currentPlayer={game.currentPlayer}
              />
              
              {/* Quick Status under board */}
              <div className="flex items-center gap-4 text-sm">
                <div className="flex items-center gap-2">
                  <div className="w-3 h-3 rounded-full bg-stone-black shadow" />
                  <span className="text-gray-400">
                    Captured: <span className="text-gray-200 font-bold">{game.scores.capturedBlack}</span>
                  </span>
                </div>
                <div className="text-gray-700">|</div>
                <div className="flex items-center gap-2">
                  <div className="w-3 h-3 rounded-full bg-stone-white border border-gray-400 shadow" />
                  <span className="text-gray-400">
                    Captured: <span className="text-gray-200 font-bold">{game.scores.capturedWhite}</span>
                  </span>
                </div>
                <div className="text-gray-700">|</div>
                <span className="text-gray-500">
                  Move #{game.engine?.moveNumber || 0}
                </span>
              </div>
            </div>
          </div>

          {/* Right Panel - Controls, Score, Log */}
          <div className="lg:col-span-3 space-y-4 order-3">
            <GameControls
              gameStatus={game.gameStatus}
              onStart={game.startGame}
              onPause={game.pauseGame}
              onResume={game.resumeGame}
              onStop={game.stopGame}
              onNewGame={game.newGame}
              moveDelay={game.moveDelay}
              onMoveDelayChange={game.setMoveDelay}
              boardSize={game.boardSize}
              onBoardSizeChange={game.setBoardSize}
              komi={game.komi}
              onKomiChange={game.setKomi}
              thinkingPlayer={game.thinkingPlayer}
            />
            
            <ScoreBoard
              scores={game.scores}
              currentPlayer={game.currentPlayer}
              komi={game.komi}
              engine={game.engine}
              gameStatus={game.gameStatus}
              thinkingPlayer={game.thinkingPlayer}
            />
            
            <GameLog moveLog={game.moveLog} />
          </div>
        </div>

        {/* Footer Info */}
        <footer className="mt-8 pt-4 border-t border-gray-800 text-center text-xs text-gray-600">
          <p>GO-AUTO — Autonomous Go Game with AI Players</p>
          <p className="mt-1">
            Supports OpenAI-compatible APIs, LM Studio (localhost:1234), and Ollama (localhost:11434)
          </p>
        </footer>
      </main>
    </div>
  );
}

export default App;
