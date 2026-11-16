import React from 'react';
import { GitCommit } from 'lucide-react';

const NODES_CONFIG = [
  { id: 'triage', label: 'Triage Agent', desc: 'Urgency & Red Flags', icon: '🚨' },
  { id: 'lab', label: 'Lab Analyzer', desc: 'Biomarkers & Ranges', icon: '🧪' },
  { id: 'radiology', label: 'Radiology', desc: 'Imaging Review', icon: '🩻' },
  { id: 'clinical_reasoning', label: 'Reasoning', desc: 'Cross-Modal Synthesis', icon: '🧠' },
  { id: 'medical_rag', label: 'Medical RAG', desc: 'Qdrant Vector Store', icon: '📚' },
  { id: 'final', label: 'Final Synthesis', desc: 'Executive Groq AI', icon: '📋' },
];

export default function PipelineRail({ stages }) {
  return (
    <section className="p-5 rounded-2xl bg-white/85 dark:bg-slate-900/85 backdrop-blur-sm border border-slate-200/90 dark:border-slate-800/90 shadow-sm mb-7 transition-colors duration-150">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <GitCommit className="w-4 h-4 text-rose-700 dark:text-rose-400 rotate-90" />
          <h2 className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            Medora Neural Multi-Agent Flow
          </h2>
        </div>
        <span className="font-mono text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-rose-50 dark:bg-rose-950/60 text-rose-700 dark:text-rose-400 border border-rose-200 dark:border-rose-900">
          LangGraph 6-Node Architecture
        </span>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3">
        {NODES_CONFIG.map((node) => {
          const state = stages[node.id] || { status: 'idle', detail: '—' };
          const isRunning = state.status === 'running';
          const isDone = state.status === 'success';
          const isError = state.status === 'error';

          return (
            <div
              key={node.id}
              className={`relative flex flex-col justify-between p-3.5 rounded-xl border transition-all duration-200 overflow-hidden ${
                isRunning
                  ? 'bg-rose-50/90 dark:bg-rose-950/30 border-rose-600 dark:border-rose-500 shadow-md shadow-rose-500/10 -translate-y-0.5'
                  : isDone
                  ? 'bg-emerald-50/70 dark:bg-emerald-950/20 border-emerald-400/60 dark:border-emerald-500/40 hover:-translate-y-0.5 hover:shadow-xs'
                  : isError
                  ? 'bg-rose-100 dark:bg-rose-950/40 border-rose-500'
                  : 'bg-slate-50/80 dark:bg-slate-950/50 border-slate-200 dark:border-slate-800/80 hover:border-slate-300 dark:hover:border-slate-700 hover:-translate-y-0.5'
              }`}
            >
              {isRunning && (
                <div className="absolute top-0 left-0 right-0 h-0.5 bg-gradient-to-r from-rose-600 via-rose-500 to-amber-500 animate-shimmer" />
              )}

              <div className="flex items-center justify-between mb-2">
                <div
                  className={`w-7 h-7 rounded-lg flex items-center justify-center text-sm ${
                    isRunning
                      ? 'bg-rose-100 dark:bg-rose-900/40 animate-pulse'
                      : 'bg-white dark:bg-slate-800 shadow-xs'
                  }`}
                >
                  {node.icon}
                </div>

                <span
                  className={`text-[9px] font-extrabold uppercase tracking-wider px-2 py-0.5 rounded ${
                    isRunning
                      ? 'bg-rose-600 text-white animate-pulse'
                      : isDone
                      ? 'bg-emerald-600 text-white'
                      : isError
                      ? 'bg-rose-600 text-white'
                      : 'bg-slate-200 dark:bg-slate-800 text-slate-600 dark:text-slate-400'
                  }`}
                >
                  {isRunning ? 'Active' : isDone ? 'Done' : isError ? 'Error' : 'Idle'}
                </span>
              </div>

              <div>
                <div className="text-xs font-bold text-slate-900 dark:text-slate-100 mb-0.5">
                  {node.label}
                </div>
                <div className="text-[10px] text-slate-500 dark:text-slate-400 truncate mb-1">
                  {node.desc}
                </div>
                <div className="font-mono text-[10px] text-rose-700 dark:text-rose-400 font-medium truncate min-h-[14px]">
                  {state.detail || '—'}
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
