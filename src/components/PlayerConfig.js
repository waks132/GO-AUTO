import React, { useState, useCallback } from 'react';
import { PROVIDER_TYPES, DEFAULT_ENDPOINTS, DEFAULT_MODELS, testConnection, fetchOllamaModels, fetchLMStudioModels } from '../ai/AIProvider';
import { BLACK } from '../engine/GoEngine';

const PROVIDERS = [
  { value: PROVIDER_TYPES.RANDOM, label: 'Random Player' },
  { value: PROVIDER_TYPES.OLLAMA, label: 'Ollama (Local)' },
  { value: PROVIDER_TYPES.LM_STUDIO, label: 'LM Studio (Local)' },
  { value: PROVIDER_TYPES.OPENAI, label: 'OpenAI Compatible API' },
];

export default function PlayerConfig({ color, config, setConfig, disabled }) {
  const [connectionStatus, setConnectionStatus] = useState(null);
  const [availableModels, setAvailableModels] = useState([]);
  const [testing, setTesting] = useState(false);
  
  const isBlack = color === BLACK;
  const colorLabel = isBlack ? 'Black' : 'White';
  const stoneColor = isBlack ? 'bg-stone-black' : 'bg-stone-white';

  const updateConfig = useCallback((updates) => {
    setConfig(prev => ({ ...prev, ...updates }));
  }, [setConfig]);

  const handleProviderChange = useCallback((provider) => {
    updateConfig({
      provider,
      endpoint: DEFAULT_ENDPOINTS[provider],
      model: DEFAULT_MODELS[provider],
      apiKey: '',
    });
    setConnectionStatus(null);
    setAvailableModels([]);
  }, [updateConfig]);

  const handleTestConnection = useCallback(async () => {
    setTesting(true);
    setConnectionStatus(null);
    
    try {
      const result = await testConnection(config);
      setConnectionStatus(result);
      
      if (result.models && result.models.length > 0) {
        setAvailableModels(result.models);
      }
    } catch (err) {
      setConnectionStatus({ success: false, message: err.message });
    }
    
    setTesting(false);
  }, [config]);

  const handleFetchModels = useCallback(async () => {
    setTesting(true);
    try {
      let models = [];
      if (config.provider === PROVIDER_TYPES.OLLAMA) {
        models = await fetchOllamaModels(config.endpoint);
      } else if (config.provider === PROVIDER_TYPES.LM_STUDIO || config.provider === PROVIDER_TYPES.OPENAI) {
        models = await fetchLMStudioModels(config.endpoint);
      }
      setAvailableModels(models);
      if (models.length > 0 && !models.includes(config.model)) {
        updateConfig({ model: models[0] });
      }
    } catch (err) {
      console.error('Failed to fetch models:', err);
    }
    setTesting(false);
  }, [config, updateConfig]);

  return (
    <div className={`card p-4 border-l-4 ${isBlack ? 'border-l-gray-400' : 'border-l-white'}`}>
      <div className="flex items-center gap-3 mb-4">
        <div className={`w-6 h-6 rounded-full ${stoneColor} ${!isBlack ? 'border border-gray-400' : ''} shadow-md`} />
        <h3 className="text-lg font-display font-bold text-gray-200">{colorLabel} Player</h3>
      </div>

      {/* Provider Selection */}
      <div className="mb-3">
        <label className="label-text">AI Provider</label>
        <select
          className="select-field"
          value={config.provider}
          onChange={(e) => handleProviderChange(e.target.value)}
          disabled={disabled}
        >
          {PROVIDERS.map(p => (
            <option key={p.value} value={p.value}>{p.label}</option>
          ))}
        </select>
      </div>

      {config.provider !== PROVIDER_TYPES.RANDOM && (
        <>
          {/* Endpoint */}
          <div className="mb-3">
            <label className="label-text">Endpoint URL</label>
            <input
              type="text"
              className="input-field text-sm"
              value={config.endpoint}
              onChange={(e) => updateConfig({ endpoint: e.target.value })}
              placeholder={DEFAULT_ENDPOINTS[config.provider]}
              disabled={disabled}
            />
          </div>

          {/* API Key (only for OpenAI) */}
          {config.provider === PROVIDER_TYPES.OPENAI && (
            <div className="mb-3">
              <label className="label-text">API Key</label>
              <input
                type="password"
                className="input-field text-sm"
                value={config.apiKey}
                onChange={(e) => updateConfig({ apiKey: e.target.value })}
                placeholder="sk-..."
                disabled={disabled}
              />
            </div>
          )}

          {/* Model */}
          <div className="mb-3">
            <label className="label-text">Model</label>
            <div className="flex gap-2">
              {availableModels.length > 0 ? (
                <select
                  className="select-field text-sm flex-1"
                  value={config.model}
                  onChange={(e) => updateConfig({ model: e.target.value })}
                  disabled={disabled}
                >
                  {availableModels.map(m => (
                    <option key={m} value={m}>{m}</option>
                  ))}
                </select>
              ) : (
                <input
                  type="text"
                  className="input-field text-sm flex-1"
                  value={config.model}
                  onChange={(e) => updateConfig({ model: e.target.value })}
                  placeholder={DEFAULT_MODELS[config.provider]}
                  disabled={disabled}
                />
              )}
              <button
                onClick={handleFetchModels}
                disabled={disabled || testing}
                className="btn-outline text-xs px-2 py-1 whitespace-nowrap"
                title="Fetch available models"
              >
                {testing ? '...' : 'Fetch'}
              </button>
            </div>
          </div>

          {/* Test Connection */}
          <div className="flex items-center gap-2">
            <button
              onClick={handleTestConnection}
              disabled={disabled || testing}
              className="btn-secondary text-xs px-3 py-1"
            >
              {testing ? 'Testing...' : 'Test Connection'}
            </button>
            {connectionStatus && (
              <span className={`text-xs ${connectionStatus.success ? 'text-accent-green' : 'text-accent-primary'}`}>
                {connectionStatus.message}
              </span>
            )}
          </div>
        </>
      )}

      {config.provider === PROVIDER_TYPES.RANDOM && (
        <p className="text-xs text-gray-500 mt-2">
          Random player selects valid moves randomly. Good for testing.
        </p>
      )}
    </div>
  );
}
