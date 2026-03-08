import React, { useEffect, useRef } from 'react';
import { BLACK } from '../engine/GoEngine';

const LOG_COLORS = {
  system: 'text-accent-gold',
  move: 'text-gray-300',
  thinking: 'text-gray-500',
  error: 'text-accent-primary',
  result: 'text-accent-green',
};

export default function GameLog({ moveLog }) {
  const scrollRef = useRef(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [moveLog]);

  return (
    <div className="card p-4 flex flex-col" style={{ maxHeight: '400px' }}>
      <h3 className="text-lg font-display font-bold text-gray-200 mb-3">Game Log</h3>
      
      <div
        ref={scrollRef}
        className="flex-1 overflow-y-auto space-y-1 font-mono text-xs"
        style={{ minHeight: '200px' }}
      >
        {moveLog.length === 0 && (
          <div className="text-gray-600 text-center py-8">
            Configure AI players and start a game
          </div>
        )}
        
        {moveLog.map((entry) => {
          // Skip "thinking" entries to reduce noise
          if (entry.type === 'thinking') return null;
          
          const colorClass = LOG_COLORS[entry.type] || 'text-gray-400';
          
          return (
            <div key={entry.id} className={`${colorClass} animate-slide-up flex gap-2`}>
              <span className="text-gray-600 shrink-0">{entry.timestamp}</span>
              {entry.type === 'move' && entry.player && (
                <span className="shrink-0">
                  {entry.player === BLACK ? (
                    <span className="inline-block w-3 h-3 rounded-full bg-stone-black border border-gray-600 align-middle" />
                  ) : (
                    <span className="inline-block w-3 h-3 rounded-full bg-stone-white border border-gray-400 align-middle" />
                  )}
                </span>
              )}
              <span>{entry.message}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
