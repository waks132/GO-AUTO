// AI Provider - Unified interface for OpenAI API, LM Studio, and Ollama
import { notationToCoord, colorName, COLUMNS } from '../engine/GoEngine';

export const PROVIDER_TYPES = {
  OPENAI: 'openai',
  LM_STUDIO: 'lmstudio',
  OLLAMA: 'ollama',
  RANDOM: 'random',
};

export const DEFAULT_ENDPOINTS = {
  [PROVIDER_TYPES.OPENAI]: 'https://api.openai.com/v1',
  [PROVIDER_TYPES.LM_STUDIO]: 'http://localhost:1234/v1',
  [PROVIDER_TYPES.OLLAMA]: 'http://localhost:11434',
  [PROVIDER_TYPES.RANDOM]: '',
};

export const DEFAULT_MODELS = {
  [PROVIDER_TYPES.OPENAI]: 'gpt-4',
  [PROVIDER_TYPES.LM_STUDIO]: 'default',
  [PROVIDER_TYPES.OLLAMA]: 'llama3',
  [PROVIDER_TYPES.RANDOM]: 'random',
};

function buildGoPrompt(engine, color) {
  const boardText = engine.getBoardStateText();
  const validMoves = engine.getValidMoves();
  const validNotations = validMoves.slice(0, 50).map(m => m.notation).join(', ');
  
  return `You are an expert Go (Weiqi/Baduk) player. You are playing as ${colorName(color)}.

Current board state:
${boardText}

Valid moves available (sample): ${validNotations}${validMoves.length > 50 ? ` ... and ${validMoves.length - 50} more` : ''}

Instructions:
- Analyze the board position carefully
- Consider territory, influence, captures, and life/death
- Respond with ONLY your move in standard Go notation (e.g., "D4", "Q16", "K10")
- If you want to pass, respond with "PASS"
- Column letters: ${COLUMNS.slice(0, engine.size)} (note: letter I is skipped)
- Row numbers: 1 to ${engine.size} (1 is bottom, ${engine.size} is top)
- Do NOT include any explanation, just the move coordinate

Your move:`;
}

function parseAIResponse(response, engine) {
  if (!response) return null;
  
  const cleaned = response.trim().toUpperCase();
  
  // Check for pass
  if (cleaned === 'PASS' || cleaned.includes('PASS')) {
    return { type: 'pass' };
  }
  
  // Try to extract coordinate pattern (letter + number)
  const patterns = [
    /^([A-HJ-T])(\d{1,2})$/,           // Exact match: D4
    /\b([A-HJ-T])(\d{1,2})\b/,          // Word boundary: "I play D4"
    /([A-HJ-T])[\s-]?(\d{1,2})/,        // With optional separator
  ];
  
  for (const pattern of patterns) {
    const match = cleaned.match(pattern);
    if (match) {
      const notation = `${match[1]}${match[2]}`;
      const coord = notationToCoord(notation, engine.size);
      if (coord && engine.isValidMove(coord.row, coord.col)) {
        return { type: 'move', ...coord, notation };
      }
    }
  }
  
  return null;
}

async function callOpenAICompatible(endpoint, apiKey, model, prompt, signal) {
  const url = `${endpoint.replace(/\/$/, '')}/chat/completions`;
  
  const headers = {
    'Content-Type': 'application/json',
  };
  if (apiKey) {
    headers['Authorization'] = `Bearer ${apiKey}`;
  }
  
  const response = await fetch(url, {
    method: 'POST',
    headers,
    signal,
    body: JSON.stringify({
      model: model || 'default',
      messages: [
        {
          role: 'system',
          content: 'You are an expert Go player. Respond with ONLY the move coordinate (e.g., "D4") or "PASS". No explanations.'
        },
        {
          role: 'user',
          content: prompt
        }
      ],
      temperature: 0.7,
      max_tokens: 20,
    }),
  });
  
  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`API error ${response.status}: ${errorText}`);
  }
  
  const data = await response.json();
  return data.choices?.[0]?.message?.content || '';
}

async function callOllama(endpoint, model, prompt, signal) {
  const url = `${endpoint.replace(/\/$/, '')}/api/generate`;
  
  const response = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    signal,
    body: JSON.stringify({
      model: model || 'llama3',
      prompt: `You are an expert Go player. Respond with ONLY the move coordinate (e.g., "D4") or "PASS". No explanations.\n\n${prompt}`,
      stream: false,
      options: {
        temperature: 0.7,
        num_predict: 20,
      },
    }),
  });
  
  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(`Ollama error ${response.status}: ${errorText}`);
  }
  
  const data = await response.json();
  return data.response || '';
}

export async function getAIMove(engine, playerConfig, signal) {
  const { provider, endpoint, apiKey, model } = playerConfig;
  const color = engine.currentPlayer;
  
  // Random player - no API needed
  if (provider === PROVIDER_TYPES.RANDOM) {
    await new Promise(resolve => setTimeout(resolve, 300 + Math.random() * 500));
    const move = engine.getRandomValidMove();
    if (!move) return { type: 'pass' };
    return { type: 'move', ...move };
  }
  
  const prompt = buildGoPrompt(engine, color);
  const maxRetries = 3;
  
  for (let attempt = 0; attempt < maxRetries; attempt++) {
    try {
      let response;
      
      if (provider === PROVIDER_TYPES.OLLAMA) {
        response = await callOllama(endpoint, model, prompt, signal);
      } else {
        // OpenAI and LM Studio both use OpenAI-compatible API
        response = await callOpenAICompatible(endpoint, apiKey, model, prompt, signal);
      }
      
      const parsed = parseAIResponse(response, engine);
      if (parsed) {
        return { ...parsed, rawResponse: response, attempts: attempt + 1 };
      }
      
      // If parsing failed, log and retry
      console.warn(`AI response parse failed (attempt ${attempt + 1}): "${response}"`);
      
    } catch (error) {
      if (error.name === 'AbortError') throw error;
      console.error(`AI call failed (attempt ${attempt + 1}):`, error.message);
      
      if (attempt === maxRetries - 1) {
        // Final fallback: random valid move
        console.warn('All AI attempts failed, falling back to random move');
        const move = engine.getRandomValidMove();
        if (!move) return { type: 'pass', fallback: true, error: error.message };
        return { type: 'move', ...move, fallback: true, error: error.message };
      }
    }
    
    // Brief delay between retries
    await new Promise(resolve => setTimeout(resolve, 500));
  }
  
  // Should not reach here, but safety fallback
  const move = engine.getRandomValidMove();
  if (!move) return { type: 'pass', fallback: true };
  return { type: 'move', ...move, fallback: true };
}

export async function fetchOllamaModels(endpoint) {
  try {
    const url = `${endpoint.replace(/\/$/, '')}/api/tags`;
    const response = await fetch(url);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    return (data.models || []).map(m => m.name || m.model);
  } catch (error) {
    console.error('Failed to fetch Ollama models:', error);
    return [];
  }
}

export async function fetchLMStudioModels(endpoint) {
  try {
    const url = `${endpoint.replace(/\/$/, '')}/models`;
    const response = await fetch(url);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    return (data.data || []).map(m => m.id);
  } catch (error) {
    console.error('Failed to fetch LM Studio models:', error);
    return [];
  }
}

export async function testConnection(playerConfig) {
  try {
    const { provider, endpoint } = playerConfig;
    
    if (provider === PROVIDER_TYPES.RANDOM) {
      return { success: true, message: 'Random player ready' };
    }
    
    if (provider === PROVIDER_TYPES.OLLAMA) {
      const models = await fetchOllamaModels(endpoint);
      if (models.length > 0) {
        return { success: true, message: `Connected. ${models.length} models available.`, models };
      }
      return { success: false, message: 'Connected but no models found' };
    }
    
    // OpenAI / LM Studio
    const models = await fetchLMStudioModels(endpoint);
    return { 
      success: true, 
      message: models.length > 0 ? `Connected. ${models.length} models available.` : 'Connected.',
      models 
    };
    
  } catch (error) {
    return { success: false, message: `Connection failed: ${error.message}` };
  }
}
