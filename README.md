# GO-AUTO

Autonomous Go (Weiqi/Baduk) game with AI vs AI play. Watch AI models compete against each other on a beautiful interactive board.

## Features

- **Complete Go Engine**: Full rules implementation including captures, ko rule, suicide prevention, territory scoring (Chinese rules)
- **Multiple Board Sizes**: 9x9, 13x13, 19x19
- **AI Providers**:
  - **OpenAI-compatible API** — Any OpenAI-compatible endpoint
  - **LM Studio** — Local models via localhost:1234
  - **Ollama** — Local models via localhost:11434
  - **Random** — Random valid moves for testing
- **Beautiful UI**: Dark theme, wooden board with gradients, stone shadows, animations
- **Game Controls**: Start/pause/resume/stop, adjustable move delay, komi settings
- **Live Game Log**: Real-time move history with timestamps
- **Score Tracking**: Captures, territory, and final scoring

## Getting Started

```bash
npm install
npm start
```

## AI Setup

### Ollama (Recommended for local play)
1. Install Ollama: https://ollama.ai
2. Pull a model: `ollama pull llama3`
3. Select "Ollama (Local)" in player config
4. Click "Fetch" to see available models

### LM Studio
1. Install LM Studio: https://lmstudio.ai
2. Load a model and start the local server
3. Select "LM Studio (Local)" in player config

### OpenAI API
1. Select "OpenAI Compatible API"
2. Enter your API endpoint and key
3. Choose a model (e.g., gpt-4)

## How It Works

Each AI player receives the current board state as a text representation and must respond with a valid Go coordinate (e.g., "D4", "Q16"). If the AI fails to produce a valid move after 3 retries, the engine falls back to a random valid move.
