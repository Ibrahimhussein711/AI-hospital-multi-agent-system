import React from 'react';
import { Moon, Sun, RefreshCw, Activity, ShieldCheck, BookOpen } from 'lucide-react';

export default function Navbar({ health, theme, toggleTheme, onReset, onOpenKnowledgeBase }) {
  return (
    <header className="flex items-center justify-between px-6 py-3.5 rounded-2xl bg-white/95 dark:bg-slate-900/95 backdrop-blur-xl border border-slate-200 dark:border-slate-800 shadow-md mb-6 transition-all duration-300">
      {/* Brand & Logo from user image - Completely flexible transparent container */}
      <div className="flex items-center gap-3.5">
        <div className="h-11 flex items-center justify-center">
          <img
            src={theme === 'dark' ? '/medora-logo-dark.png' : '/medora-logo.png'}
            alt="Medora Logo"
            className="h-10 w-auto object-contain transition-opacity duration-200"
          />
        </div>
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-black tracking-tight text-slate-900 dark:text-white flex items-center">
              Med<span className="text-rose-700 dark:text-rose-500 font-extrabold">+</span>ra
            </h1>
            <span className="text-[10px] font-bold tracking-wider uppercase px-2 py-0.5 rounded-full bg-rose-50 dark:bg-rose-950/60 text-rose-700 dark:text-rose-400 border border-rose-200 dark:border-rose-900">
              Clinical OS v2.0
            </span>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Multi-Agent Medical AI · Groq Qwen 27B & Qdrant RAG
          </p>
        </div>
      </div>

      {/* Right Controls */}
      <div className="flex items-center gap-2.5 sm:gap-3">
        {/* Knowledge Base Explorer Button */}
        <button
          onClick={onOpenKnowledgeBase}
          type="button"
          title="Browse Indexed Clinical Documents & Protocols"
          className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-rose-50 hover:bg-rose-100 dark:bg-rose-950/40 dark:hover:bg-rose-900/60 border border-rose-200 dark:border-rose-900 text-xs font-bold text-rose-800 dark:text-rose-300 transition-all hover:scale-[1.02] active:scale-[0.98] shadow-xs"
        >
          <BookOpen className="w-3.5 h-3.5 text-rose-700 dark:text-rose-400" />
          <span className="hidden sm:inline">Clinical Docs</span>
          <span className="px-1.5 py-0.2 rounded-full bg-rose-200/80 dark:bg-rose-900 text-[10px] font-black text-rose-900 dark:text-rose-200">
            {health?.knowledge_base_documents || 4}
          </span>
        </button>

        {/* Live System Status - Dot color matching brand (Burgundy/Rose) */}
        <div className="hidden md:flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-slate-100 dark:bg-slate-950/80 border border-slate-200 dark:border-slate-800 text-xs font-medium text-slate-700 dark:text-slate-300">
          <span className="relative flex h-2.5 w-2.5">
            <span
              className={`animate-ping absolute inline-flex h-full w-full rounded-full opacity-75 ${
                health?.status === 'ok' ? 'bg-rose-400' : 'bg-amber-400'
              }`}
            />
            <span
              className={`relative inline-flex rounded-full h-2.5 w-2.5 ${
                health?.status === 'ok' ? 'bg-rose-600' : 'bg-amber-500'
              }`}
            />
          </span>
          <span className="font-semibold">
            {health?.status === 'ok' ? 'All Agents Active' : 'Service Unavailable'}
          </span>
        </div>

        {/* Theme Toggle Button (Dark / Light) */}
        <button
          onClick={toggleTheme}
          type="button"
          aria-label="Toggle Theme"
          className="w-10 h-10 rounded-xl bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 flex items-center justify-center transition-all hover:scale-105 active:scale-95 shadow-sm"
        >
          {theme === 'dark' ? (
            <Sun className="w-5 h-5 text-amber-400 transition-transform hover:rotate-45" />
          ) : (
            <Moon className="w-5 h-5 text-rose-800 transition-transform hover:-rotate-12" />
          )}
        </button>

        {/* Reset Button */}
        <button
          onClick={onReset}
          type="button"
          className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 border border-slate-200 dark:border-slate-700 text-xs font-bold text-slate-700 dark:text-slate-300 transition-all hover:scale-105 active:scale-95 shadow-sm"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          <span>Reset</span>
        </button>
      </div>
    </header>
  );
}
