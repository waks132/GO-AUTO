import React, { useMemo } from 'react';
import { BLACK, EMPTY, STAR_POINTS, COLUMNS } from '../engine/GoEngine';

const BOARD_PADDING = 40;
const CELL_SIZE = 32;

export default function GoBoard({ boardState, boardSize, lastMove, territories, thinkingPlayer, currentPlayer }) {
  const totalSize = CELL_SIZE * (boardSize - 1) + BOARD_PADDING * 2;
  const starPoints = STAR_POINTS[boardSize] || [];

  const gridLines = useMemo(() => {
    const lines = [];
    for (let i = 0; i < boardSize; i++) {
      const pos = BOARD_PADDING + i * CELL_SIZE;
      const start = BOARD_PADDING;
      const end = BOARD_PADDING + (boardSize - 1) * CELL_SIZE;
      // Horizontal
      lines.push(
        <line key={`h${i}`} x1={start} y1={pos} x2={end} y2={pos}
          stroke="#5C4033" strokeWidth={i === 0 || i === boardSize - 1 ? 1.5 : 0.8} />
      );
      // Vertical
      lines.push(
        <line key={`v${i}`} x1={pos} y1={start} x2={pos} y2={end}
          stroke="#5C4033" strokeWidth={i === 0 || i === boardSize - 1 ? 1.5 : 0.8} />
      );
    }
    return lines;
  }, [boardSize]);

  const labels = useMemo(() => {
    const els = [];
    for (let i = 0; i < boardSize; i++) {
      const x = BOARD_PADDING + i * CELL_SIZE;
      const y = BOARD_PADDING + i * CELL_SIZE;
      // Top column labels
      els.push(
        <text key={`ct${i}`} x={x} y={BOARD_PADDING - 18} textAnchor="middle"
          fill="#8B7355" fontSize="11" fontFamily="JetBrains Mono, monospace">{COLUMNS[i]}</text>
      );
      // Bottom column labels
      els.push(
        <text key={`cb${i}`} x={x} y={totalSize - BOARD_PADDING + 28} textAnchor="middle"
          fill="#8B7355" fontSize="11" fontFamily="JetBrains Mono, monospace">{COLUMNS[i]}</text>
      );
      // Left row labels
      els.push(
        <text key={`rl${i}`} x={BOARD_PADDING - 18} y={y + 4} textAnchor="middle"
          fill="#8B7355" fontSize="11" fontFamily="JetBrains Mono, monospace">{boardSize - i}</text>
      );
      // Right row labels
      els.push(
        <text key={`rr${i}`} x={totalSize - BOARD_PADDING + 18} y={y + 4} textAnchor="middle"
          fill="#8B7355" fontSize="11" fontFamily="JetBrains Mono, monospace">{boardSize - i}</text>
      );
    }
    return els;
  }, [boardSize, totalSize]);

  return (
    <div className="flex items-center justify-center">
      <svg
        width={totalSize}
        height={totalSize}
        viewBox={`0 0 ${totalSize} ${totalSize}`}
        className="drop-shadow-2xl"
        style={{ maxWidth: '100%', height: 'auto' }}
      >
        {/* Board background with wood texture gradient */}
        <defs>
          <radialGradient id="boardGrad" cx="50%" cy="50%" r="70%">
            <stop offset="0%" stopColor="#E8C872" />
            <stop offset="50%" stopColor="#DEB887" />
            <stop offset="100%" stopColor="#C4944A" />
          </radialGradient>
          <filter id="stoneShadow" x="-20%" y="-20%" width="140%" height="140%">
            <feDropShadow dx="1" dy="1" stdDeviation="1.5" floodOpacity="0.4" />
          </filter>
          <radialGradient id="blackStoneGrad" cx="35%" cy="35%" r="60%">
            <stop offset="0%" stopColor="#4a4a4a" />
            <stop offset="100%" stopColor="#0a0a0a" />
          </radialGradient>
          <radialGradient id="whiteStoneGrad" cx="35%" cy="35%" r="60%">
            <stop offset="0%" stopColor="#ffffff" />
            <stop offset="100%" stopColor="#d0d0d0" />
          </radialGradient>
          <filter id="territoryGlow">
            <feGaussianBlur stdDeviation="3" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {/* Board surface */}
        <rect x="0" y="0" width={totalSize} height={totalSize} rx="8" fill="url(#boardGrad)" />
        
        {/* Wood grain lines */}
        {Array.from({ length: 12 }, (_, i) => (
          <line key={`grain${i}`}
            x1={0} y1={i * (totalSize / 12) + Math.random() * 10}
            x2={totalSize} y2={i * (totalSize / 12) + Math.random() * 10 + 5}
            stroke="#C4944A" strokeWidth="0.3" opacity="0.3" />
        ))}

        {/* Grid lines */}
        {gridLines}

        {/* Star points (hoshi) */}
        {starPoints.map(([r, c]) => (
          <circle key={`star${r}${c}`}
            cx={BOARD_PADDING + c * CELL_SIZE}
            cy={BOARD_PADDING + r * CELL_SIZE}
            r={3} fill="#5C4033" />
        ))}

        {/* Labels */}
        {labels}

        {/* Territory markers */}
        {territories && boardState.map((row, r) =>
          row.map((cell, c) => {
            if (cell !== EMPTY || !territories[r] || territories[r][c] === EMPTY) return null;
            const tx = BOARD_PADDING + c * CELL_SIZE;
            const ty = BOARD_PADDING + r * CELL_SIZE;
            const tColor = territories[r][c] === BLACK ? '#1a1a1a' : '#f0f0f0';
            return (
              <rect key={`t${r}-${c}`}
                x={tx - 5} y={ty - 5} width={10} height={10}
                fill={tColor} opacity={0.35} rx={2} />
            );
          })
        )}

        {/* Stones */}
        {boardState.map((row, r) =>
          row.map((cell, c) => {
            if (cell === EMPTY) return null;
            const cx = BOARD_PADDING + c * CELL_SIZE;
            const cy = BOARD_PADDING + r * CELL_SIZE;
            const isLast = lastMove && lastMove.row === r && lastMove.col === c;
            const radius = CELL_SIZE * 0.44;

            return (
              <g key={`s${r}-${c}`} filter="url(#stoneShadow)">
                <circle
                  cx={cx} cy={cy} r={radius}
                  fill={cell === BLACK ? 'url(#blackStoneGrad)' : 'url(#whiteStoneGrad)'}
                  stroke={cell === BLACK ? '#000' : '#aaa'}
                  strokeWidth={0.5}
                  className="animate-stone-place"
                />
                {/* Shine highlight */}
                <circle
                  cx={cx - radius * 0.25} cy={cy - radius * 0.25}
                  r={radius * 0.2}
                  fill={cell === BLACK ? 'rgba(255,255,255,0.15)' : 'rgba(255,255,255,0.6)'}
                />
                {/* Last move marker */}
                {isLast && (
                  <circle cx={cx} cy={cy} r={4}
                    fill="none"
                    stroke={cell === BLACK ? '#e94560' : '#e94560'}
                    strokeWidth={2} />
                )}
              </g>
            );
          })
        )}

        {/* Thinking indicator */}
        {thinkingPlayer && (
          <g>
            <circle cx={totalSize / 2} cy={totalSize / 2} r={18}
              fill={thinkingPlayer === BLACK ? 'rgba(26,26,26,0.7)' : 'rgba(240,240,240,0.7)'}
              className="animate-pulse-slow" />
            <text x={totalSize / 2} y={totalSize / 2 + 1} textAnchor="middle"
              dominantBaseline="middle" fill={thinkingPlayer === BLACK ? '#fff' : '#000'}
              fontSize="10" fontFamily="JetBrains Mono">AI</text>
          </g>
        )}
      </svg>
    </div>
  );
}
