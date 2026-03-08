import React from 'react';

export default function Header() {
  return (
    <header className="border-b border-gray-800 bg-bg-secondary/50 backdrop-blur-sm sticky top-0 z-50">
      <div className="max-w-7xl mx-auto px-4 py-3 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="relative w-8 h-8">
            <div className="absolute inset-0 rounded-full bg-stone-black shadow-lg" />
            <div className="absolute top-0 right-0 w-4 h-4 rounded-full bg-stone-white border border-gray-300 shadow" />
          </div>
          <div>
            <h1 className="text-xl font-display font-bold text-gray-100 tracking-wide">
              GO-AUTO
            </h1>
            <p className="text-xs text-gray-500 -mt-0.5">Autonomous AI Go Game</p>
          </div>
        </div>
        <div className="flex items-center gap-4 text-xs text-gray-500">
          <span className="hidden sm:inline">OpenAI</span>
          <span className="hidden sm:inline text-gray-700">|</span>
          <span className="hidden sm:inline">LM Studio</span>
          <span className="hidden sm:inline text-gray-700">|</span>
          <span className="hidden sm:inline">Ollama</span>
        </div>
      </div>
    </header>
  );
}
