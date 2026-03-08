import { useState, useCallback, useRef, useEffect } from 'react';
import { GoEngine, BLACK, colorName } from '../engine/GoEngine';
import { getAIMove, PROVIDER_TYPES, DEFAULT_ENDPOINTS, DEFAULT_MODELS } from '../ai/AIProvider';

const DEFAULT_PLAYER_CONFIG = (provider = PROVIDER_TYPES.RANDOM) => ({
  provider,
  endpoint: DEFAULT_ENDPOINTS[provider],
  apiKey: '',
  model: DEFAULT_MODELS[provider],
});

export function useGoGame() {
  const [engine, setEngine] = useState(() => new GoEngine(9, 6.5));
  const [boardState, setBoardState] = useState(() => engine.board.map(r => [...r]));
  const [gameStatus, setGameStatus] = useState('idle'); // idle, playing, paused, finished
  const [currentPlayer, setCurrentPlayer] = useState(BLACK);
  const [moveLog, setMoveLog] = useState([]);
  const [scores, setScores] = useState({ capturedBlack: 0, capturedWhite: 0 });
  const [lastMove, setLastMove] = useState(null);
  const [territories, setTerritories] = useState(null);
  const [thinkingPlayer, setThinkingPlayer] = useState(null);
  const [error, setError] = useState(null);
  const [moveDelay, setMoveDelay] = useState(1500);
  const [boardSize, setBoardSize] = useState(9);
  const [komi, setKomi] = useState(6.5);
  
  const [blackConfig, setBlackConfig] = useState(() => DEFAULT_PLAYER_CONFIG(PROVIDER_TYPES.RANDOM));
  const [whiteConfig, setWhiteConfig] = useState(() => DEFAULT_PLAYER_CONFIG(PROVIDER_TYPES.RANDOM));
  
  const engineRef = useRef(engine);
  const gameStatusRef = useRef(gameStatus);
  const abortRef = useRef(null);
  const moveDelayRef = useRef(moveDelay);
  const blackConfigRef = useRef(blackConfig);
  const whiteConfigRef = useRef(whiteConfig);
  
  useEffect(() => { engineRef.current = engine; }, [engine]);
  useEffect(() => { gameStatusRef.current = gameStatus; }, [gameStatus]);
  useEffect(() => { moveDelayRef.current = moveDelay; }, [moveDelay]);
  useEffect(() => { blackConfigRef.current = blackConfig; }, [blackConfig]);
  useEffect(() => { whiteConfigRef.current = whiteConfig; }, [whiteConfig]);

  const syncState = useCallback((eng) => {
    setBoardState(eng.board.map(r => [...r]));
    setCurrentPlayer(eng.currentPlayer);
    setLastMove(eng.lastMove);
    setScores({
      capturedBlack: eng.capturedBlack,
      capturedWhite: eng.capturedWhite,
    });
    if (eng.territories) {
      setTerritories(eng.territories);
    }
  }, []);

  const addLog = useCallback((entry) => {
    setMoveLog(prev => [...prev, {
      ...entry,
      id: Date.now() + Math.random(),
      timestamp: new Date().toLocaleTimeString(),
    }]);
  }, []);

  const newGame = useCallback((size, komiVal) => {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    
    const newSize = size || boardSize;
    const newKomi = komiVal !== undefined ? komiVal : komi;
    const eng = new GoEngine(newSize, newKomi);
    
    setEngine(eng);
    engineRef.current = eng;
    setBoardState(eng.board.map(r => [...r]));
    setCurrentPlayer(BLACK);
    setMoveLog([]);
    setScores({ capturedBlack: 0, capturedWhite: 0 });
    setLastMove(null);
    setTerritories(null);
    setThinkingPlayer(null);
    setError(null);
    setGameStatus('idle');
    gameStatusRef.current = 'idle';
    setBoardSize(newSize);
    setKomi(newKomi);
    
    addLog({ type: 'system', message: `New ${newSize}x${newSize} game started (Komi: ${newKomi})` });
  }, [boardSize, komi, addLog]);

  const playAITurn = useCallback(async () => {
    const eng = engineRef.current;
    if (eng.gameOver || gameStatusRef.current !== 'playing') return;
    
    const config = eng.currentPlayer === BLACK ? blackConfigRef.current : whiteConfigRef.current;
    const playerName = colorName(eng.currentPlayer);
    
    setThinkingPlayer(eng.currentPlayer);
    addLog({ type: 'thinking', message: `${playerName} is thinking...`, player: eng.currentPlayer });
    
    try {
      const controller = new AbortController();
      abortRef.current = controller;
      
      const aiResult = await getAIMove(eng, config, controller.signal);
      
      if (gameStatusRef.current !== 'playing') return;
      
      if (aiResult.type === 'pass') {
        const result = eng.pass();
        if (result.success) {
          addLog({
            type: 'move',
            message: `${playerName} passes${aiResult.fallback ? ' (fallback)' : ''}`,
            player: result.move.player,
            moveNumber: result.move.number,
          });
          
          if (eng.gameOver) {
            const score = eng.calculateScore();
            setTerritories(score.territories);
            setGameStatus('finished');
            gameStatusRef.current = 'finished';
            addLog({
              type: 'result',
              message: eng.winner 
                ? `Game Over! ${colorName(eng.winner)} wins! (B: ${score.blackTotal} - W: ${score.whiteTotal})`
                : `Game Over! Draw! (B: ${score.blackTotal} - W: ${score.whiteTotal})`,
            });
          }
        }
      } else if (aiResult.type === 'move') {
        const result = eng.playMove(aiResult.row, aiResult.col);
        if (result.success) {
          let msg = `${playerName}: ${result.move.notation}`;
          if (result.move.captured > 0) msg += ` (captures ${result.move.captured})`;
          if (aiResult.fallback) msg += ' [fallback]';
          
          addLog({
            type: 'move',
            message: msg,
            player: result.move.player,
            moveNumber: result.move.number,
            notation: result.move.notation,
          });
        }
      }
      
      setEngine(eng);
      syncState(eng);
      setThinkingPlayer(null);
      
      // Schedule next move
      if (!eng.gameOver && gameStatusRef.current === 'playing') {
        setTimeout(() => {
          if (gameStatusRef.current === 'playing') {
            playAITurn();
          }
        }, moveDelayRef.current);
      }
      
    } catch (error) {
      if (error.name === 'AbortError') return;
      setError(error.message);
      setThinkingPlayer(null);
      addLog({ type: 'error', message: `Error: ${error.message}` });
    }
  }, [addLog, syncState]);

  const startGame = useCallback(() => {
    if (gameStatus === 'idle' || gameStatus === 'finished') {
      const eng = new GoEngine(boardSize, komi);
      setEngine(eng);
      engineRef.current = eng;
      syncState(eng);
      setMoveLog([]);
      setTerritories(null);
      setError(null);
      
      addLog({ type: 'system', message: `Game started! ${boardSize}x${boardSize} board, Komi: ${komi}` });
      addLog({ type: 'system', message: `Black: ${blackConfig.provider} (${blackConfig.model})` });
      addLog({ type: 'system', message: `White: ${whiteConfig.provider} (${whiteConfig.model})` });
    }
    
    setGameStatus('playing');
    gameStatusRef.current = 'playing';
    
    setTimeout(() => playAITurn(), 500);
  }, [gameStatus, boardSize, komi, blackConfig, whiteConfig, addLog, syncState, playAITurn]);

  const pauseGame = useCallback(() => {
    setGameStatus('paused');
    gameStatusRef.current = 'paused';
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    setThinkingPlayer(null);
    addLog({ type: 'system', message: 'Game paused' });
  }, [addLog]);

  const resumeGame = useCallback(() => {
    setGameStatus('playing');
    gameStatusRef.current = 'playing';
    addLog({ type: 'system', message: 'Game resumed' });
    setTimeout(() => playAITurn(), 500);
  }, [addLog, playAITurn]);

  const stopGame = useCallback(() => {
    if (abortRef.current) {
      abortRef.current.abort();
      abortRef.current = null;
    }
    setGameStatus('finished');
    gameStatusRef.current = 'finished';
    setThinkingPlayer(null);
    
    const score = engineRef.current.calculateScore();
    setTerritories(score.territories);
    addLog({ type: 'system', message: 'Game stopped by user' });
    addLog({
      type: 'result',
      message: `Score - Black: ${score.blackTotal} | White: ${score.whiteTotal}`,
    });
  }, [addLog]);

  return {
    // State
    boardState,
    boardSize,
    komi,
    currentPlayer,
    gameStatus,
    moveLog,
    scores,
    lastMove,
    territories,
    thinkingPlayer,
    error,
    moveDelay,
    engine: engineRef.current,
    
    // Player configs
    blackConfig,
    whiteConfig,
    setBlackConfig,
    setWhiteConfig,
    
    // Actions
    newGame,
    startGame,
    pauseGame,
    resumeGame,
    stopGame,
    setMoveDelay,
    setBoardSize: (size) => { setBoardSize(size); },
    setKomi: (k) => { setKomi(k); },
    setError,
  };
}
