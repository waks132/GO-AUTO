// Go Game Engine - Complete implementation of Go rules
// Supports 9x9, 13x13, 19x19 boards

export const EMPTY = 0;
export const BLACK = 1;
export const WHITE = 2;

export const STAR_POINTS = {
  9: [[2,2],[2,6],[4,4],[6,2],[6,6]],
  13: [[3,3],[3,9],[6,6],[9,3],[9,9],[3,6],[6,3],[6,9],[9,6]],
  19: [[3,3],[3,9],[3,15],[9,3],[9,9],[9,15],[15,3],[15,9],[15,15]],
};

export const COLUMNS = 'ABCDEFGHJKLMNOPQRST'; // I is skipped in Go notation

export function coordToNotation(row, col, size) {
  const letter = COLUMNS[col];
  const number = size - row;
  return `${letter}${number}`;
}

export function notationToCoord(notation, size) {
  if (!notation || notation.length < 2) return null;
  const letter = notation[0].toUpperCase();
  const number = parseInt(notation.slice(1), 10);
  const col = COLUMNS.indexOf(letter);
  if (col === -1 || isNaN(number)) return null;
  const row = size - number;
  if (row < 0 || row >= size || col < 0 || col >= size) return null;
  return { row, col };
}

export function oppositeColor(color) {
  return color === BLACK ? WHITE : BLACK;
}

export function colorName(color) {
  return color === BLACK ? 'Black' : 'White';
}

export class GoEngine {
  constructor(size = 19, komi = 6.5) {
    this.size = size;
    this.komi = komi;
    this.board = this.createEmptyBoard();
    this.currentPlayer = BLACK;
    this.moveHistory = [];
    this.capturedBlack = 0; // stones captured BY black (white stones removed)
    this.capturedWhite = 0; // stones captured BY white (black stones removed)
    this.previousBoardState = null;
    this.consecutivePasses = 0;
    this.gameOver = false;
    this.winner = null;
    this.moveNumber = 0;
    this.lastMove = null;
    this.territories = null;
  }

  createEmptyBoard() {
    return Array.from({ length: this.size }, () => 
      Array.from({ length: this.size }, () => EMPTY)
    );
  }

  clone() {
    const engine = new GoEngine(this.size, this.komi);
    engine.board = this.board.map(row => [...row]);
    engine.currentPlayer = this.currentPlayer;
    engine.moveHistory = [...this.moveHistory];
    engine.capturedBlack = this.capturedBlack;
    engine.capturedWhite = this.capturedWhite;
    engine.previousBoardState = this.previousBoardState;
    engine.consecutivePasses = this.consecutivePasses;
    engine.gameOver = this.gameOver;
    engine.winner = this.winner;
    engine.moveNumber = this.moveNumber;
    engine.lastMove = this.lastMove;
    return engine;
  }

  boardToString() {
    return this.board.map(row => row.join('')).join('|');
  }

  getNeighbors(row, col) {
    const neighbors = [];
    if (row > 0) neighbors.push({ row: row - 1, col });
    if (row < this.size - 1) neighbors.push({ row: row + 1, col });
    if (col > 0) neighbors.push({ row, col: col - 1 });
    if (col < this.size - 1) neighbors.push({ row, col: col + 1 });
    return neighbors;
  }

  getGroup(row, col) {
    const color = this.board[row][col];
    if (color === EMPTY) return { stones: [], liberties: new Set() };

    const visited = new Set();
    const stones = [];
    const liberties = new Set();
    const stack = [{ row, col }];

    while (stack.length > 0) {
      const { row: r, col: c } = stack.pop();
      const key = `${r},${c}`;
      if (visited.has(key)) continue;
      visited.add(key);

      if (this.board[r][c] === color) {
        stones.push({ row: r, col: c });
        for (const n of this.getNeighbors(r, c)) {
          const nKey = `${n.row},${n.col}`;
          if (!visited.has(nKey)) {
            if (this.board[n.row][n.col] === EMPTY) {
              liberties.add(nKey);
            } else if (this.board[n.row][n.col] === color) {
              stack.push(n);
            }
          }
        }
      }
    }

    return { stones, liberties };
  }

  removeGroup(stones) {
    for (const { row, col } of stones) {
      this.board[row][col] = EMPTY;
    }
    return stones.length;
  }

  isValidMove(row, col, color = this.currentPlayer) {
    if (this.gameOver) return false;
    if (row < 0 || row >= this.size || col < 0 || col >= this.size) return false;
    if (this.board[row][col] !== EMPTY) return false;

    // Try placing the stone
    const savedBoard = this.board.map(r => [...r]);
    this.board[row][col] = color;

    // Check captures first
    let captured = 0;
    const opponent = oppositeColor(color);
    for (const n of this.getNeighbors(row, col)) {
      if (this.board[n.row][n.col] === opponent) {
        const group = this.getGroup(n.row, n.col);
        if (group.liberties.size === 0) {
          captured += group.stones.length;
          this.removeGroup(group.stones);
        }
      }
    }

    // Check suicide
    const ownGroup = this.getGroup(row, col);
    if (ownGroup.liberties.size === 0 && captured === 0) {
      this.board = savedBoard;
      return false;
    }

    // Check ko
    const newBoardState = this.boardToString();
    if (newBoardState === this.previousBoardState) {
      this.board = savedBoard;
      return false;
    }

    // Restore board
    this.board = savedBoard;
    return true;
  }

  playMove(row, col) {
    if (!this.isValidMove(row, col, this.currentPlayer)) {
      return { success: false, error: 'Invalid move' };
    }

    const prevBoard = this.boardToString();
    this.board[row][col] = this.currentPlayer;

    // Process captures
    let capturedStones = [];
    const opponent = oppositeColor(this.currentPlayer);
    for (const n of this.getNeighbors(row, col)) {
      if (this.board[n.row][n.col] === opponent) {
        const group = this.getGroup(n.row, n.col);
        if (group.liberties.size === 0) {
          capturedStones.push(...group.stones);
          const count = this.removeGroup(group.stones);
          if (this.currentPlayer === BLACK) {
            this.capturedBlack += count;
          } else {
            this.capturedWhite += count;
          }
        }
      }
    }

    const notation = coordToNotation(row, col, this.size);
    this.moveNumber++;
    const move = {
      number: this.moveNumber,
      player: this.currentPlayer,
      row,
      col,
      notation,
      captured: capturedStones.length,
      type: 'move',
      timestamp: Date.now(),
    };

    this.moveHistory.push(move);
    this.previousBoardState = prevBoard;
    this.lastMove = { row, col };
    this.consecutivePasses = 0;
    this.currentPlayer = opponent;

    return { success: true, move, capturedStones };
  }

  pass() {
    if (this.gameOver) return { success: false, error: 'Game is over' };

    this.moveNumber++;
    const move = {
      number: this.moveNumber,
      player: this.currentPlayer,
      type: 'pass',
      notation: 'PASS',
      timestamp: Date.now(),
    };

    this.moveHistory.push(move);
    this.consecutivePasses++;
    this.currentPlayer = oppositeColor(this.currentPlayer);

    if (this.consecutivePasses >= 2) {
      this.endGame();
    }

    return { success: true, move };
  }

  resign() {
    if (this.gameOver) return { success: false, error: 'Game is over' };

    this.moveNumber++;
    const move = {
      number: this.moveNumber,
      player: this.currentPlayer,
      type: 'resign',
      notation: 'RESIGN',
      timestamp: Date.now(),
    };

    this.moveHistory.push(move);
    this.gameOver = true;
    this.winner = oppositeColor(this.currentPlayer);

    return { success: true, move };
  }

  endGame() {
    this.gameOver = true;
    const score = this.calculateScore();
    this.territories = score.territories;
    if (score.blackTotal > score.whiteTotal) {
      this.winner = BLACK;
    } else if (score.whiteTotal > score.blackTotal) {
      this.winner = WHITE;
    } else {
      this.winner = null; // draw
    }
    return score;
  }

  calculateScore() {
    // Chinese scoring (area scoring)
    const territories = this.board.map(row => row.map(() => EMPTY));
    const visited = new Set();

    let blackTerritory = 0;
    let whiteTerritory = 0;
    let blackStones = 0;
    let whiteStones = 0;

    // Count stones
    for (let r = 0; r < this.size; r++) {
      for (let c = 0; c < this.size; c++) {
        if (this.board[r][c] === BLACK) blackStones++;
        else if (this.board[r][c] === WHITE) whiteStones++;
      }
    }

    // Flood fill to find territories
    for (let r = 0; r < this.size; r++) {
      for (let c = 0; c < this.size; c++) {
        const key = `${r},${c}`;
        if (this.board[r][c] !== EMPTY || visited.has(key)) continue;

        const region = [];
        const borders = new Set();
        const stack = [{ row: r, col: c }];

        while (stack.length > 0) {
          const { row: cr, col: cc } = stack.pop();
          const ck = `${cr},${cc}`;
          if (visited.has(ck)) continue;
          visited.add(ck);

          if (this.board[cr][cc] === EMPTY) {
            region.push({ row: cr, col: cc });
            for (const n of this.getNeighbors(cr, cc)) {
              const nk = `${n.row},${n.col}`;
              if (!visited.has(nk)) {
                if (this.board[n.row][n.col] === EMPTY) {
                  stack.push(n);
                } else {
                  borders.add(this.board[n.row][n.col]);
                }
              }
            }
          }
        }

        // Assign territory
        if (borders.size === 1) {
          const owner = borders.values().next().value;
          for (const { row: tr, col: tc } of region) {
            territories[tr][tc] = owner;
            if (owner === BLACK) blackTerritory++;
            else whiteTerritory++;
          }
        }
      }
    }

    const blackTotal = blackStones + blackTerritory;
    const whiteTotal = whiteStones + whiteTerritory + this.komi;

    return {
      blackStones,
      whiteStones,
      blackTerritory,
      whiteTerritory,
      blackTotal,
      whiteTotal,
      komi: this.komi,
      territories,
    };
  }

  getValidMoves() {
    const moves = [];
    for (let r = 0; r < this.size; r++) {
      for (let c = 0; c < this.size; c++) {
        if (this.isValidMove(r, c)) {
          moves.push({ row: r, col: c, notation: coordToNotation(r, c, this.size) });
        }
      }
    }
    return moves;
  }

  getBoardStateText() {
    let text = `Board Size: ${this.size}x${this.size}\n`;
    text += `Move: ${this.moveNumber}\n`;
    text += `Current Player: ${colorName(this.currentPlayer)}\n`;
    text += `Captures - Black: ${this.capturedBlack}, White: ${this.capturedWhite}\n`;
    text += `Komi: ${this.komi}\n\n`;

    // Column headers
    text += '   ';
    for (let c = 0; c < this.size; c++) {
      text += ` ${COLUMNS[c]}`;
    }
    text += '\n';

    for (let r = 0; r < this.size; r++) {
      const num = (this.size - r).toString().padStart(2, ' ');
      text += `${num} `;
      for (let c = 0; c < this.size; c++) {
        const stone = this.board[r][c];
        if (stone === BLACK) text += ' X';
        else if (stone === WHITE) text += ' O';
        else text += ' .';
      }
      text += ` ${num}\n`;
    }

    text += '   ';
    for (let c = 0; c < this.size; c++) {
      text += ` ${COLUMNS[c]}`;
    }
    text += '\n';

    if (this.moveHistory.length > 0) {
      text += '\nRecent moves:\n';
      const recent = this.moveHistory.slice(-10);
      for (const m of recent) {
        text += `${m.number}. ${colorName(m.player)}: ${m.notation}`;
        if (m.captured > 0) text += ` (captured ${m.captured})`;
        text += '\n';
      }
    }

    return text;
  }

  getRandomValidMove() {
    const moves = this.getValidMoves();
    if (moves.length === 0) return null;
    
    // Filter out obviously bad moves (eyes) for random fallback
    const goodMoves = moves.filter(m => !this.isLikelyEye(m.row, m.col, this.currentPlayer));
    const pool = goodMoves.length > 0 ? goodMoves : moves;
    
    return pool[Math.floor(Math.random() * pool.length)];
  }

  isLikelyEye(row, col, color) {
    const neighbors = this.getNeighbors(row, col);
    if (neighbors.every(n => this.board[n.row][n.col] === color)) {
      // All neighbors are same color - likely an eye
      return true;
    }
    return false;
  }
}

export default GoEngine;
