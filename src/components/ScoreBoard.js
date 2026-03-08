import React from 'react';
import { BLACK, WHITE, colorName } from '../engine/GoEngine';

export default function ScoreBoard({ scores, currentPlayer, komi, engine, gameStatus, thinkingPlayer }) {
  const moveNumber = engine?.moveNumber || 0;
  const gameOver = gameStatus === 'finished';
  
  let finalScore = null;
  if (gameOver && engine) {
    finalScore = engine.calculateScore();
  }

  return (
    <div className="card p-4">
      <h3 className="text-lg font-display font-bold text-gray-200 mb-3">Score</h3>
      
      <div className="grid grid-cols-2 gap-3">
        {/* Black */}
        <div className={`rounded-lg p-3 transition-all duration-300 ${
          currentPlayer === BLACK && !gameOver
            ? 'bg-gray-800 ring-2 ring-gray-500'
            : 'bg-bg-secondary'
        }`}>
          <div className="flex items-center gap-2 mb-2">
            <div className="w-4 h-4 rounded-full bg-stone-black shadow" />
            <span className="text-sm font-bold text-gray-300">Black</span>
            {thinkingPlayer === BLACK && (
              <span className="text-xs text-accent-gold animate-pulse ml-auto">thinking</span>
            )}
          </div>
          <div className="text-2xl font-bold text-gray-100 font-mono">
            {scores.capturedBlack}
          </div>
          <div className="text-xs text-gray-500">captures</div>
          {finalScore && (
            <div className="mt-2 pt-2 border-t border-gray-700">
              <div className="text-xs text-gray-400">
                Stones: {finalScore.blackStones}
              </div>
              <div className="text-xs text-gray-400">
                Territory: {finalScore.blackTerritory}
              </div>
              <div className="text-sm font-bold text-accent-gold mt-1">
                Total: {finalScore.blackTotal}
              </div>
            </div>
          )}
        </div>

        {/* White */}
        <div className={`rounded-lg p-3 transition-all duration-300 ${
          currentPlayer === WHITE && !gameOver
            ? 'bg-gray-800 ring-2 ring-gray-400'
            : 'bg-bg-secondary'
        }`}>
          <div className="flex items-center gap-2 mb-2">
            <div className="w-4 h-4 rounded-full bg-stone-white border border-gray-400 shadow" />
            <span className="text-sm font-bold text-gray-300">White</span>
            {thinkingPlayer === WHITE && (
              <span className="text-xs text-accent-gold animate-pulse ml-auto">thinking</span>
            )}
          </div>
          <div className="text-2xl font-bold text-gray-100 font-mono">
            {scores.capturedWhite}
          </div>
          <div className="text-xs text-gray-500">captures</div>
          {finalScore && (
            <div className="mt-2 pt-2 border-t border-gray-700">
              <div className="text-xs text-gray-400">
                Stones: {finalScore.whiteStones}
              </div>
              <div className="text-xs text-gray-400">
                Territory: {finalScore.whiteTerritory}
              </div>
              <div className="text-xs text-gray-400">
                Komi: +{komi}
              </div>
              <div className="text-sm font-bold text-accent-gold mt-1">
                Total: {finalScore.whiteTotal}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Game Info */}
      <div className="mt-3 flex justify-between items-center text-xs text-gray-500">
        <span>Move #{moveNumber}</span>
        <span>Komi: {komi}</span>
      </div>

      {/* Winner Banner */}
      {gameOver && engine?.winner && (
        <div className="mt-3 p-2 rounded-lg bg-accent-primary/20 border border-accent-primary/40 text-center animate-fade-in">
          <span className="text-sm font-bold text-accent-primary">
            {colorName(engine.winner)} Wins!
          </span>
        </div>
      )}
    </div>
  );
}
