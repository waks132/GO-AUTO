import React from 'react';

export default function GameControls({
  gameStatus,
  onStart,
  onPause,
  onResume,
  onStop,
  onNewGame,
  moveDelay,
  onMoveDelayChange,
  boardSize,
  onBoardSizeChange,
  komi,
  onKomiChange,
  thinkingPlayer,
}) {
  const isIdle = gameStatus === 'idle';
  const isPlaying = gameStatus === 'playing';
  const isPaused = gameStatus === 'paused';
  const isFinished = gameStatus === 'finished';
  const canChangeSettings = isIdle || isFinished;

  return (
    <div className="card p-4">
      <h3 className="text-lg font-display font-bold text-gray-200 mb-4">Game Controls</h3>

      {/* Board Settings */}
      <div className="grid grid-cols-2 gap-3 mb-4">
        <div>
          <label className="label-text">Board Size</label>
          <select
            className="select-field text-sm"
            value={boardSize}
            onChange={(e) => onBoardSizeChange(parseInt(e.target.value))}
            disabled={!canChangeSettings}
          >
            <option value={9}>9 x 9</option>
            <option value={13}>13 x 13</option>
            <option value={19}>19 x 19</option>
          </select>
        </div>
        <div>
          <label className="label-text">Komi</label>
          <select
            className="select-field text-sm"
            value={komi}
            onChange={(e) => onKomiChange(parseFloat(e.target.value))}
            disabled={!canChangeSettings}
          >
            <option value={0.5}>0.5</option>
            <option value={5.5}>5.5</option>
            <option value={6.5}>6.5</option>
            <option value={7.5}>7.5</option>
          </select>
        </div>
      </div>

      {/* Move Delay */}
      <div className="mb-4">
        <label className="label-text">
          Move Delay: {(moveDelay / 1000).toFixed(1)}s
        </label>
        <input
          type="range"
          min={200}
          max={5000}
          step={100}
          value={moveDelay}
          onChange={(e) => onMoveDelayChange(parseInt(e.target.value))}
          className="w-full h-2 bg-bg-secondary rounded-lg appearance-none cursor-pointer
                     accent-accent-gold"
        />
        <div className="flex justify-between text-xs text-gray-600 mt-1">
          <span>Fast</span>
          <span>Slow</span>
        </div>
      </div>

      {/* Action Buttons */}
      <div className="flex flex-wrap gap-2">
        {(isIdle || isFinished) && (
          <button onClick={onStart} className="btn-primary flex-1">
            Start Game
          </button>
        )}
        
        {isPlaying && (
          <>
            <button onClick={onPause} className="btn-secondary flex-1">
              Pause
            </button>
            <button onClick={onStop} className="btn-outline flex-1">
              Stop
            </button>
          </>
        )}
        
        {isPaused && (
          <>
            <button onClick={onResume} className="btn-primary flex-1">
              Resume
            </button>
            <button onClick={onStop} className="btn-outline flex-1">
              Stop
            </button>
          </>
        )}
        
        {!isIdle && (
          <button onClick={() => onNewGame(boardSize, komi)} className="btn-outline flex-1">
            New Game
          </button>
        )}
      </div>

      {/* Status Indicator */}
      <div className="mt-4 flex items-center gap-2">
        <div className={`w-2.5 h-2.5 rounded-full ${
          isPlaying ? 'bg-accent-green animate-pulse' :
          isPaused ? 'bg-yellow-500' :
          isFinished ? 'bg-accent-primary' :
          'bg-gray-600'
        }`} />
        <span className="text-sm text-gray-400">
          {isIdle && 'Ready to start'}
          {isPlaying && (thinkingPlayer ? 'AI thinking...' : 'Playing')}
          {isPaused && 'Paused'}
          {isFinished && 'Game Over'}
        </span>
      </div>
    </div>
  );
}
