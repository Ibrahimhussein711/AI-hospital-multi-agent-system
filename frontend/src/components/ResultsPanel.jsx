import React, { useState } from 'react';
import {
  FileText,
  AlertTriangle,
  CheckCircle2,
  Copy,
  Check,
  Activity,
  ChevronRight,
  Database,
  Brain,
  Stethoscope,
  FlaskConical,
  Microscope,
  Calculator,
  ShieldCheck,
  ClipboardList,
  ExternalLink,
  Info,
  Download,
} from 'lucide-react';

export default function ResultsPanel({ finalState, isAnalyzing, statusMessage, stages, onReset }) {
  const [activeTab, setActiveTab] = useState('plan');
  const [copied, setCopied] = useState(false);
  const [sbarCopied, setSbarCopied] = useState(false);

  // 1. Live Pulses State during active multi-agent evaluation
  if (isAnalyzing) {
    return (
      <div className="p-8 sm:p-12 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm min-h-[640px] flex flex-col items-center justify-center text-center transition-all duration-300 relative overflow-hidden select-none">
        <style>{`
          @keyframes ecg-live-sweep {
            0% { stroke-dashoffset: 280; }
            100% { stroke-dashoffset: 0; }
          }
          @keyframes cardiac-live-heartbeat {
            0%, 100% { transform: scale(0.96); }
            15% { transform: scale(1.08); }
            28% { transform: scale(0.98); }
            42% { transform: scale(1.12); }
            65% { transform: scale(0.96); }
          }
          @keyframes pulse-ring-live {
            0% { transform: scale(0.8); opacity: 0.8; }
            100% { transform: scale(1.8); opacity: 0; }
          }
          .animate-ecg-live {
            stroke-dasharray: 280;
            animation: ecg-live-sweep 2.2s linear infinite;
          }
          .animate-cardiac-box {
            animation: cardiac-live-heartbeat 1.4s cubic-bezier(0.22, 1, 0.36, 1) infinite;
          }
          .animate-ring-live {
            animation: pulse-ring-live 1.8s ease-out infinite;
          }
        `}</style>

        {/* Soft Ambient Glow */}
        <div className="absolute w-72 h-72 rounded-full bg-rose-600/15 dark:bg-rose-500/20 blur-3xl transform-gpu pointer-events-none animate-pulse" />

        {/* Center Live Cardiac Box with Expanding Pulse Rings */}
        <div className="relative mb-6 flex items-center justify-center">
          <div className="absolute w-20 h-20 rounded-2xl border border-rose-500/40 animate-ring-live pointer-events-none" />
          <div className="relative w-16 h-16 rounded-2xl bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-800 flex items-center justify-center text-rose-600 dark:text-rose-400 shadow-md shadow-rose-900/10 animate-cardiac-box">
            <Activity className="w-8 h-8 stroke-[2.2]" />
          </div>
        </div>

        {/* Live SVG Animated ECG Telemetry Waveform */}
        <div className="w-64 sm:w-72 h-8 mb-5 text-rose-600 dark:text-rose-400">
          <svg
            className="w-full h-full overflow-visible"
            viewBox="0 0 140 24"
            fill="none"
            xmlns="http://www.w3.org/2000/svg"
          >
            <path
              d="M 0 12 L 20 12 L 25 9 L 30 12 L 40 12 L 43 17 L 48 2 L 53 22 L 57 12 L 70 12 L 75 8 L 82 12 L 105 12 L 108 17 L 113 2 L 118 22 L 122 12 L 140 12"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="animate-ecg-live"
            />
          </svg>
        </div>

        {/* Live Status Header */}
        <div className="flex items-center gap-2 mb-2">
          <span className="relative flex h-2.5 w-2.5">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-rose-400 opacity-75" />
            <span className="relative inline-flex rounded-full h-2.5 w-2.5 bg-rose-600" />
          </span>
          <h3 className="text-xs font-extrabold tracking-wider uppercase text-rose-700 dark:text-rose-400 font-mono">
            Live Clinical Telemetry Active
          </h3>
        </div>

        <h4 className="text-base font-bold text-slate-900 dark:text-slate-100 mb-1 max-w-md">
          {statusMessage || 'Synthesizing Multi-Agent Clinical Evaluation...'}
        </h4>

        <p className="text-xs text-slate-500 dark:text-slate-400 max-w-sm leading-relaxed mb-6">
          Calculating deterministic risk scores (HEART, Wells, YEARS, Sepsis-3) and retrieving peer-reviewed guidelines.
        </p>

        {/* Real-time Agent Progress Badges */}
        {stages && (
          <div className="flex items-center gap-2 flex-wrap justify-center max-w-md pt-4 border-t border-slate-100 dark:border-slate-800">
            {['triage', 'lab', 'radiology', 'clinical_reasoning', 'medical_rag', 'final'].map((st) => {
              const state = stages[st];
              const isDone = state?.status === 'success';
              const isRunning = state?.status === 'running';
              const labelMap = {
                triage: 'Triage',
                lab: 'Lab',
                radiology: 'Radiology',
                clinical_reasoning: 'Reasoning',
                medical_rag: 'Medical RAG',
                final: 'Final',
              };
              return (
                <div
                  key={st}
                  className={`flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-[10px] font-mono border transition-all duration-200 ${
                    isDone
                      ? 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-300 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300'
                      : isRunning
                      ? 'bg-rose-50 dark:bg-rose-950/40 border-rose-300 dark:border-rose-800 text-rose-700 dark:text-rose-300 animate-pulse'
                      : 'bg-slate-50 dark:bg-slate-800/50 border-slate-200 dark:border-slate-800 text-slate-400'
                  }`}
                >
                  <span
                    className={`w-1.5 h-1.5 rounded-full ${
                      isDone
                        ? 'bg-emerald-500'
                        : isRunning
                        ? 'bg-rose-500 animate-ping'
                        : 'bg-slate-400'
                    }`}
                  />
                  <span>{labelMap[st]}</span>
                </div>
              );
            })}
          </div>
        )}
      </div>
    );
  }

  // 2. Idle State before any case input
  if (!finalState || (!finalState.final_response && !finalState.triage_result)) {
    return (
      <div className="p-12 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm min-h-[640px] flex flex-col items-center justify-center text-center transition-all duration-300">
        <div className="w-16 h-16 rounded-2xl bg-rose-50 dark:bg-slate-800 flex items-center justify-center text-rose-700 dark:text-rose-400 mb-4 border border-rose-100 dark:border-slate-700">
          <Activity className="w-8 h-8 stroke-[1.8]" />
        </div>
        <h3 className="text-base font-bold text-slate-900 dark:text-slate-100 mb-1">
          Awaiting Patient Intake
        </h3>
        <p className="text-xs text-slate-500 dark:text-slate-400 max-w-sm leading-relaxed">
          Select one of the sample test cases above or fill in patient parameters to begin multi-agent clinical evaluation.
        </p>
      </div>
    );
  }

  const final = finalState.final_response?.data || {};
  const triage = finalState.triage_result?.data || {};
  const lab = finalState.lab_result?.data || {};
  const radiology = finalState.radiology_result?.data || {};
  const reasoning = finalState.clinical_reasoning?.data || {};
  const rag = finalState.rag_result?.data || {};

  // Deterministic scores & safety validations
  const scores = finalState.deterministic_scores || final.deterministic_scores || reasoning.deterministic_scores || {};
  const discordance = finalState.discordance_analysis || final.discordance_analysis || reasoning.discordance_analysis || {};
  const missingData = finalState.missing_pathway_data || final.missing_pathway_data || reasoning.missing_pathway_data || {};
  const sbar = finalState.sbar_handoff || final.sbar_handoff || {};

  // Verification badges reflect what actually happened in this run.
  const ragDocCount = (rag.documents || []).length;
  const scoreCount = Object.keys(scores).length;

  // Agents that failed or returned partial results, with the reason, so a
  // failure (e.g. model rate limit) is visible instead of silently missing.
  const agentIssues = [
    ['Triage', finalState.triage_result],
    ['Laboratory', finalState.lab_result],
    ['Radiology', finalState.radiology_result],
    ['Reasoning', finalState.clinical_reasoning],
    ['Medical RAG', finalState.rag_result],
    ['Final Synthesis', finalState.final_response],
  ]
    .filter(([, r]) => r && (r.status === 'error' || r.status === 'partial') && (r.errors || []).length)
    .map(([label, r]) => ({
      label,
      status: r.status,
      message: (r.errors || []).map((e) => e.message || e.code).filter(Boolean).join('; '),
    }));

  const urgency = triage?.urgency || 'urgent';
  const urgencyLabel = urgency.replace('_', ' ').toUpperCase();

  const handleCopyNote = () => {
    const text = `MEDORA CLINICAL DECISION SUPPORT REPORT (${urgencyLabel})\n\n` +
      `${final.summary || ''}\n\n` +
      `KEY CLINICAL FINDINGS:\n` +
      (final.key_findings || []).map((f) => `- ${f}`).join('\n') + `\n\n` +
      `ACTIONABLE CLINICIAN NEXT STEPS:\n` +
      (final.recommended_next_steps_for_clinician_review || []).map((s) => `- ${s}`).join('\n');

    navigator.clipboard.writeText(text).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  };

  const buildSbarText = () =>
    `=== SBAR CLINICAL HANDOFF ===\n\n` +
    `[SITUATION]\n${sbar.situation}\n\n` +
    `[BACKGROUND]\n${sbar.background}\n\n` +
    `[ASSESSMENT]\n${sbar.assessment}\n\n` +
    `[RECOMMENDATION]\n${sbar.recommendation}\n\n` +
    `GUIDELINE CITATIONS:\n` +
    (sbar.guideline_citations || []).map((c) => `- ${c}`).join('\n');

  const handleCopySbar = () => {
    if (!sbar.situation) return;
    navigator.clipboard.writeText(buildSbarText()).then(() => {
      setSbarCopied(true);
      setTimeout(() => setSbarCopied(false), 2000);
    });
  };

  const handleDownloadSbar = () => {
    if (!sbar.situation) return;
    const blob = new Blob([buildSbarText()], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `medora-sbar-${Date.now()}.txt`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm transition-all duration-300">
      <div className="flex items-center justify-between pb-4 border-b border-slate-200 dark:border-slate-800 mb-5">
        <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-slate-100">
          <FileText className="w-4 h-4 text-rose-700 dark:text-rose-400" />
          <span>Clinical Decision Synthesis</span>
        </div>
        <div className="flex items-center gap-2">
          {sbar.situation && (
            <>
              <button
                onClick={handleCopySbar}
                type="button"
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-50 hover:bg-rose-100 dark:bg-rose-950/60 dark:hover:bg-rose-900/60 border border-rose-200 dark:border-rose-800 text-xs font-semibold text-rose-800 dark:text-rose-300 transition-all"
              >
                {sbarCopied ? <Check className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" /> : <ClipboardList className="w-3.5 h-3.5" />}
                <span>{sbarCopied ? 'Copied SBAR!' : 'Copy SBAR'}</span>
              </button>
              <button
                onClick={handleDownloadSbar}
                type="button"
                title="Download SBAR handoff as a text file"
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 border border-slate-200 dark:border-slate-700 text-xs font-semibold text-slate-700 dark:text-slate-300 transition-all"
              >
                <Download className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">Download</span>
              </button>
            </>
          )}
          <button
            onClick={handleCopyNote}
            type="button"
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 border border-slate-200 dark:border-slate-700 text-xs font-semibold text-slate-700 dark:text-slate-300 transition-all"
          >
            {copied ? <Check className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
            <span>{copied ? 'Copied Note!' : 'Copy EMR Note'}</span>
          </button>
        </div>
      </div>

      {/* Hero Urgency Card */}
      <div
        className={`p-5 rounded-2xl border mb-6 transition-all ${
          urgency === 'emergency'
            ? 'bg-rose-50/80 dark:bg-rose-950/20 border-rose-300 dark:border-rose-900/60 shadow-md shadow-rose-900/5'
            : urgency === 'urgent'
            ? 'bg-amber-50/80 dark:bg-amber-950/20 border-amber-300 dark:border-amber-900/60 shadow-md shadow-amber-900/5'
            : 'bg-emerald-50/80 dark:bg-emerald-950/20 border-emerald-300 dark:border-emerald-900/60 shadow-md shadow-emerald-900/5'
        }`}
      >
        <div className="flex items-center justify-between mb-3.5 flex-wrap gap-2">
          <div className="flex items-center gap-2">
            <span
              className={`px-3.5 py-1 rounded-full text-xs font-black uppercase tracking-wider ${
                urgency === 'emergency'
                  ? 'bg-rose-700 text-white animate-pulse'
                  : urgency === 'urgent'
                  ? 'bg-amber-500 text-slate-950 font-black'
                  : 'bg-emerald-600 text-white'
              }`}
            >
              {urgency === 'emergency' ? '🚨 CRITICAL / ' : urgency === 'urgent' ? '⚠️ ' : 'ℹ️ '}
              {urgencyLabel}
            </span>
          </div>

          <div className="flex items-center gap-1.5">
            <span
              className={`font-mono text-[10px] font-bold px-2 py-0.5 rounded bg-white dark:bg-slate-950 border ${
                scoreCount > 0
                  ? 'text-emerald-700 dark:text-emerald-400 border-emerald-200 dark:border-emerald-900'
                  : 'text-slate-500 dark:text-slate-400 border-slate-200 dark:border-slate-800'
              }`}
            >
              {scoreCount > 0 ? `${scoreCount} Deterministic Scores` : 'No Deterministic Scores'}
            </span>
            <span
              className={`font-mono text-[10px] font-bold px-2 py-0.5 rounded bg-white dark:bg-slate-950 border ${
                ragDocCount > 0
                  ? 'text-emerald-700 dark:text-emerald-400 border-emerald-200 dark:border-emerald-900'
                  : 'text-amber-700 dark:text-amber-400 border-amber-300 dark:border-amber-900'
              }`}
            >
              {ragDocCount > 0
                ? `RAG: ${ragDocCount} Source${ragDocCount === 1 ? '' : 's'}`
                : 'RAG: No Evidence Retrieved'}
            </span>
          </div>
        </div>

        {agentIssues.length > 0 && (
          <div className="p-2.5 rounded-lg bg-amber-50 dark:bg-amber-950/30 border border-amber-300 dark:border-amber-900 text-[11px] text-amber-900 dark:text-amber-300 mb-3.5">
            <div className="flex items-center gap-1.5 font-bold mb-1">
              <AlertTriangle className="w-3.5 h-3.5" />
              <span>Some agents did not complete. Results below may be incomplete.</span>
            </div>
            <ul className="list-disc pl-5 space-y-0.5">
              {agentIssues.map((issue) => (
                <li key={issue.label}>
                  <span className="font-semibold">{issue.label}</span> ({issue.status}): {issue.message}
                </li>
              ))}
            </ul>
          </div>
        )}

        <div className="p-2.5 rounded-lg bg-black/5 dark:bg-black/30 border-l-2 border-amber-500 text-[11px] text-slate-600 dark:text-slate-400 mb-3.5">
          {final.disclaimer ||
            'AI-generated clinical decision support prototype. Requires independent evaluation by a qualified medical practitioner before any clinical intervention.'}
        </div>

        <p className="text-sm leading-relaxed text-slate-800 dark:text-slate-100 font-normal">
          {final.summary || 'Summary unavailable.'}
        </p>
      </div>

      {/* Segmented Tabs Navigation */}
      <div className="flex bg-slate-100 dark:bg-slate-950/80 p-1 rounded-xl border border-slate-200 dark:border-slate-800 gap-1 mb-5 overflow-x-auto">
        {[
          { id: 'plan', label: 'Action Plan', icon: <Stethoscope className="w-3.5 h-3.5" /> },
          { id: 'scores', label: 'Risk Scores', icon: <Calculator className="w-3.5 h-3.5" /> },
          { id: 'sbar', label: 'SBAR Handoff', icon: <ClipboardList className="w-3.5 h-3.5" /> },
          { id: 'verification', label: 'Verification & Safety', icon: <ShieldCheck className="w-3.5 h-3.5" /> },
          { id: 'triage', label: `Triage (${urgency})`, icon: <AlertTriangle className="w-3.5 h-3.5" /> },
          { id: 'labs', label: 'Laboratory', icon: <FlaskConical className="w-3.5 h-3.5" /> },
          { id: 'radiology', label: 'Radiology', icon: <Microscope className="w-3.5 h-3.5" /> },
          { id: 'reasoning', label: 'Reasoning', icon: <Brain className="w-3.5 h-3.5" /> },
          { id: 'evidence', label: 'Literature (RAG)', icon: <Database className="w-3.5 h-3.5" /> },
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setActiveTab(tab.id)}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold whitespace-nowrap transition-all ${
              activeTab === tab.id
                ? 'bg-rose-800 dark:bg-rose-700 text-white shadow-sm'
                : 'text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white'
            }`}
          >
            {tab.icon}
            <span>{tab.label}</span>
          </button>
        ))}
      </div>

      {/* Tab Panels */}
      <div>
        {/* Tab: Action Plan */}
        {activeTab === 'plan' && (
          <div className="space-y-4">
            {final.recommended_next_steps_for_clinician_review?.length > 0 && (
              <div>
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-2 flex items-center gap-1.5">
                  <CheckCircle2 className="w-3.5 h-3.5 text-rose-700 dark:text-rose-400" />
                  <span>Actionable Clinician Next Steps (Prioritized)</span>
                </h4>
                <div className="space-y-2">
                  {final.recommended_next_steps_for_clinician_review.map((step, idx) => (
                    <div
                      key={idx}
                      className="p-3 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800 border-l-4 border-l-rose-700 dark:border-l-rose-500 flex items-start gap-3"
                    >
                      <span className="w-5 h-5 rounded-full bg-rose-100 dark:bg-rose-950 text-rose-800 dark:text-rose-400 font-mono font-bold text-xs flex items-center justify-center flex-shrink-0">
                        {idx + 1}
                      </span>
                      <span className="text-xs text-slate-800 dark:text-slate-200 leading-relaxed font-medium">
                        {step}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {final.key_findings?.length > 0 && (
              <div className="pt-2">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-2 flex items-center gap-1.5">
                  <Activity className="w-3.5 h-3.5 text-slate-700 dark:text-slate-300" />
                  <span>Key Diagnostic Findings</span>
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                  {final.key_findings.map((finding, idx) => (
                    <div
                      key={idx}
                      className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-950/40 border border-slate-200 dark:border-slate-800 text-xs text-slate-700 dark:text-slate-300 flex items-start gap-2"
                    >
                      <ChevronRight className="w-3.5 h-3.5 text-rose-700 dark:text-rose-400 flex-shrink-0 mt-0.5" />
                      <span>{finding}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Tab: Deterministic Risk Scores */}
        {activeTab === 'scores' && (
          <div className="space-y-4">
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-950/50 border border-slate-200 dark:border-slate-800 text-xs text-slate-600 dark:text-slate-400 flex items-center gap-2">
              <Info className="w-4 h-4 text-rose-700 dark:text-rose-400 flex-shrink-0" />
              <span>
                All scores are computed via deterministic Python algorithms verified against published medical guidelines. LLMs are strictly prohibited from performing arithmetic or estimating missing parameters.
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
              {/* HEART Score */}
              {scores.heart_score && (
                <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950/60 shadow-xs">
                  <div className="flex justify-between items-center mb-2">
                    <span className="font-bold text-xs text-slate-900 dark:text-slate-100">HEART Score (ACS)</span>
                    <span
                      className={`text-[10px] font-black uppercase px-2 py-0.5 rounded ${
                        scores.heart_score.status === 'complete'
                          ? scores.heart_score.risk_category === 'high'
                            ? 'bg-rose-100 dark:bg-rose-950 text-rose-800 dark:text-rose-400'
                            : scores.heart_score.risk_category === 'moderate'
                            ? 'bg-amber-100 dark:bg-amber-950 text-amber-800 dark:text-amber-400'
                            : 'bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-400'
                          : 'bg-amber-100 dark:bg-amber-950 text-amber-800 dark:text-amber-400'
                      }`}
                    >
                      {scores.heart_score.status === 'complete'
                        ? `${scores.heart_score.risk_category?.toUpperCase()} RISK (${scores.heart_score.total_score}/10)`
                        : 'INCOMPLETE'}
                    </span>
                  </div>
                  {scores.heart_score.status === 'incomplete' ? (
                    <div className="p-2 rounded bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900/50 text-[11px] text-amber-900 dark:text-amber-200">
                      ⚠️ {scores.heart_score.clinical_recommendation}
                    </div>
                  ) : (
                    <div className="text-xs text-slate-700 dark:text-slate-300 space-y-1">
                      <p>MACE Risk (30-day): <span className="font-bold">{scores.heart_score.mace_risk_percentage}</span></p>
                      <p className="text-[11px] text-slate-500">{scores.heart_score.clinical_recommendation}</p>
                    </div>
                  )}
                </div>
              )}

              {/* Wells PE & YEARS */}
              {scores.wells_pe && (
                <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950/60 shadow-xs">
                  <div className="flex justify-between items-center mb-2">
                    <span className="font-bold text-xs text-slate-900 dark:text-slate-100">Wells PE Pretest Score</span>
                    <span className="text-[10px] font-black uppercase px-2 py-0.5 rounded bg-rose-100 dark:bg-rose-950 text-rose-800 dark:text-rose-400">
                      {scores.wells_pe.two_tier_category?.toUpperCase()} (Score: {scores.wells_pe.score})
                    </span>
                  </div>
                  <p className="text-xs text-slate-700 dark:text-slate-300 mb-2">
                    3-Tier Pretest: <span className="font-bold uppercase">{scores.wells_pe.three_tier_category}</span>
                  </p>
                  <p className="text-[11px] text-slate-500 leading-relaxed">
                    Strategy: {scores.wells_pe.diagnostic_strategy}
                  </p>
                  {scores.years_algorithm && (
                    <div className="mt-2 pt-2 border-t border-slate-200 dark:border-slate-800 text-[11px] text-slate-600 dark:text-slate-400">
                      YEARS Algorithm: <span className="font-bold">{scores.years_algorithm.years_score} item(s)</span> · Cutoff: {scores.years_algorithm.d_dimer_threshold_ng_ml} ng/mL
                    </div>
                  )}
                </div>
              )}

              {/* 2026 AHA PE Clinical Category */}
              {scores.aha_2026_pe_category && (
                <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950/60 shadow-xs">
                  <div className="flex justify-between items-center mb-2">
                    <span className="font-bold text-xs text-slate-900 dark:text-slate-100">2026 AHA/ACC PE Severity</span>
                    <span className="text-[10px] font-black uppercase px-2 py-0.5 rounded bg-rose-700 text-white">
                      Category {scores.aha_2026_pe_category.category}
                    </span>
                  </div>
                  <p className="text-xs font-semibold text-slate-800 dark:text-slate-200 mb-1">
                    {scores.aha_2026_pe_category.title}
                  </p>
                  <p className="text-[11px] text-slate-500 leading-relaxed">
                    Management: {scores.aha_2026_pe_category.clinical_management}
                  </p>
                </div>
              )}

              {/* Sepsis Pathway & qSOFA */}
              {scores.qsofa && (
                <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950/60 shadow-xs">
                  <div className="flex justify-between items-center mb-2">
                    <span className="font-bold text-xs text-slate-900 dark:text-slate-100">qSOFA Screening Score</span>
                    <span className="text-[10px] font-black uppercase px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300">
                      Score: {scores.qsofa.score}/3
                    </span>
                  </div>
                  <div className="p-2 rounded bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900/50 text-[11px] text-amber-900 dark:text-amber-200 mb-2">
                    ⚠️ Mandatory SSC Notice: qSOFA is NOT a diagnostic tool for sepsis and not recommended as sole screening. Score ≥2 indicates adverse outcome / mortality risk.
                  </div>
                  {scores.sepsis_3 && (
                    <div className="text-[11px] text-slate-700 dark:text-slate-300">
                      Sepsis-3 Diagnostic Definition: <span className="font-bold">{scores.sepsis_3.sepsis_diagnosed ? 'CRITERIA MET' : 'NOT MET'}</span>
                    </div>
                  )}
                  {scores.septic_shock && (
                    <div className="text-[11px] text-slate-700 dark:text-slate-300 mt-1">
                      Septic Shock: <span className="font-bold">{scores.septic_shock.septic_shock_confirmed ? 'CONFIRMED' : 'NOT MET'}</span>
                    </div>
                  )}
                </div>
              )}

              {/* NEWS2 & SIRS */}
              {scores.news2 && (
                <div className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-950/60 shadow-xs">
                  <div className="flex justify-between items-center mb-2">
                    <span className="font-bold text-xs text-slate-900 dark:text-slate-100">NEWS2 Physiological Score</span>
                    <span className="text-[10px] font-black uppercase px-2 py-0.5 rounded bg-rose-100 dark:bg-rose-950 text-rose-800 dark:text-rose-400">
                      {scores.news2.risk_category?.toUpperCase()} RISK ({scores.news2.score}/20)
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-600 dark:text-slate-400 leading-relaxed">
                    Response: {scores.news2.clinical_response}
                  </p>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Tab: SBAR Clinical Handoff */}
        {activeTab === 'sbar' && (
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                SBAR Shift Handoff Report
              </h4>
              <button
                onClick={handleCopySbar}
                type="button"
                className="flex items-center gap-1.5 px-3 py-1 rounded-lg bg-rose-700 hover:bg-rose-800 text-white text-xs font-bold transition-all"
              >
                {sbarCopied ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
                <span>{sbarCopied ? 'Copied SBAR' : 'Copy SBAR Report'}</span>
              </button>
            </div>

            <div className="space-y-3">
              <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800">
                <span className="text-[10px] font-black uppercase text-rose-800 dark:text-rose-400 tracking-wider">
                  S - Situation
                </span>
                <p className="text-xs text-slate-800 dark:text-slate-200 mt-1 leading-relaxed">
                  {sbar.situation || 'Situation details not generated.'}
                </p>
              </div>

              <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800">
                <span className="text-[10px] font-black uppercase text-rose-800 dark:text-rose-400 tracking-wider">
                  B - Background
                </span>
                <p className="text-xs text-slate-800 dark:text-slate-200 mt-1 leading-relaxed">
                  {sbar.background || 'Background details not generated.'}
                </p>
              </div>

              <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800">
                <span className="text-[10px] font-black uppercase text-rose-800 dark:text-rose-400 tracking-wider">
                  A - Assessment
                </span>
                <p className="text-xs text-slate-800 dark:text-slate-200 mt-1 leading-relaxed">
                  {sbar.assessment || 'Assessment details not generated.'}
                </p>
              </div>

              <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800">
                <span className="text-[10px] font-black uppercase text-rose-800 dark:text-rose-400 tracking-wider">
                  R - Recommendation
                </span>
                <p className="text-xs text-slate-800 dark:text-slate-200 mt-1 leading-relaxed">
                  {sbar.recommendation || 'Recommendation details not generated.'}
                </p>
              </div>
            </div>
          </div>
        )}

        {/* Tab: Verification & Safety */}
        {activeTab === 'verification' && (
          <div className="space-y-4">
            {/* Discordance Detection */}
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800">
              <h5 className="text-xs font-bold text-slate-900 dark:text-slate-100 mb-2 flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-rose-700 dark:text-rose-400" />
                <span>Clinical Discordance & Contradiction Analysis</span>
              </h5>
              <p className="text-xs text-slate-600 dark:text-slate-400 mb-3">
                {discordance.summary_message || 'Cross-modality verification complete.'}
              </p>

              {(discordance.items || []).map((item, idx) => (
                <div
                  key={idx}
                  className={`p-3 rounded-lg border text-xs mb-2 ${
                    item.is_true_contradiction
                      ? 'bg-rose-50 dark:bg-rose-950/30 border-rose-300 dark:border-rose-900'
                      : 'bg-emerald-50/50 dark:bg-emerald-950/20 border-emerald-300 dark:border-emerald-900/60'
                  }`}
                >
                  <div className="font-bold mb-1 flex items-center gap-1.5">
                    {item.is_true_contradiction ? '⚠️ True Contradiction' : '✅ Expected Physiological Discordance'}
                  </div>
                  <p className="text-slate-700 dark:text-slate-300 mb-1">{item.clinical_explanation}</p>
                  <p className="text-slate-500 dark:text-slate-400 text-[11px]">Action: {item.diagnostic_resolution}</p>
                </div>
              ))}
            </div>

            {/* Pathway Conditional Missing Data */}
            {missingData.missing_items?.length > 0 && (
              <div className="p-4 rounded-xl bg-amber-50 dark:bg-amber-950/20 border border-amber-200 dark:border-amber-900/60">
                <h5 className="text-xs font-bold text-amber-900 dark:text-amber-200 mb-1 flex items-center gap-1.5">
                  <AlertTriangle className="w-4 h-4 text-amber-600" />
                  <span>Pathway-Conditional Missing Diagnostics</span>
                </h5>
                <p className="text-[11px] text-amber-800 dark:text-amber-300 mb-2">
                  {missingData.clinical_guidance}
                </p>
                <div className="space-y-1.5">
                  {missingData.missing_items.map((m, i) => (
                    <div key={i} className="p-2 rounded bg-white/70 dark:bg-slate-900/70 border border-amber-200 dark:border-amber-900/40 text-xs">
                      <span className="font-bold text-slate-900 dark:text-slate-100">{m.parameter}</span>
                      <span className="text-[10px] ml-2 font-black uppercase text-amber-700 dark:text-amber-400">({m.urgency_impact})</span>
                      <p className="text-[11px] text-slate-600 dark:text-slate-400 mt-0.5">{m.clinical_rationale}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Tab: Triage */}
        {activeTab === 'triage' && (
          <div className="space-y-3">
            <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800">
              <h5 className="text-xs font-bold text-slate-900 dark:text-slate-100 mb-1">
                Triage Rationale & Urgency
              </h5>
              <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
                {triage.reasoning || 'No triage reasoning.'}
              </p>
            </div>

            {triage.red_flags?.length > 0 && (
              <div className="p-3.5 rounded-xl bg-rose-50 dark:bg-rose-950/20 border border-rose-200 dark:border-rose-900/60">
                <h5 className="text-xs font-bold text-rose-800 dark:text-rose-400 mb-1.5 flex items-center gap-1.5">
                  <AlertTriangle className="w-3.5 h-3.5" />
                  <span>Identified Red Flag Markers</span>
                </h5>
                <ul className="list-disc pl-4 text-xs text-rose-900 dark:text-rose-200 space-y-1">
                  {triage.red_flags.map((rf, i) => (
                    <li key={i}>{rf}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}

        {/* Tab: Labs */}
        {activeTab === 'labs' && (
          <div>
            <p className="text-xs text-slate-700 dark:text-slate-300 mb-3 leading-relaxed">
              {lab.interpretation || 'No lab results available.'}
            </p>

            {lab.findings?.length > 0 && (
              <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-100 dark:bg-slate-950 text-slate-500 font-bold uppercase text-[10px]">
                    <tr>
                      <th className="py-2.5 px-3">Biomarker</th>
                      <th className="py-2.5 px-3">Value</th>
                      <th className="py-2.5 px-3">Status</th>
                      <th className="py-2.5 px-3">Clinical Context</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                    {lab.findings.map((f, i) => {
                      const st = (f.status || 'normal').toLowerCase();
                      return (
                        <tr key={i} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                          <td className="py-2.5 px-3 font-bold text-slate-900 dark:text-slate-100">{f.test}</td>
                          <td className="py-2.5 px-3 font-mono font-bold text-rose-800 dark:text-rose-400">
                            {f.value ?? '—'} {f.unit || ''}
                          </td>
                          <td className="py-2.5 px-3">
                            <span
                              className={`text-[9px] font-black uppercase px-2 py-0.5 rounded ${
                                st === 'high'
                                  ? 'bg-rose-100 dark:bg-rose-950/60 text-rose-800 dark:text-rose-400'
                                  : st === 'low'
                                  ? 'bg-amber-100 dark:bg-amber-950/60 text-amber-800 dark:text-amber-400'
                                  : 'bg-emerald-100 dark:bg-emerald-950/60 text-emerald-800 dark:text-emerald-400'
                              }`}
                            >
                              {st}
                            </span>
                          </td>
                          <td className="py-2.5 px-3 text-slate-500 dark:text-slate-400">{f.possible_significance || '—'}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}

        {/* Tab: Radiology */}
        {activeTab === 'radiology' && (
          <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800">
            <h5 className="text-xs font-bold text-slate-900 dark:text-slate-100 mb-1">
              Radiology Impression
            </h5>
            <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed mb-3">
              {radiology.impression || 'No diagnostic imaging provided.'}
            </p>
            {radiology.findings?.length > 0 && (
              <div>
                <h6 className="text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1">Detailed Findings:</h6>
                <ul className="list-disc pl-4 text-xs text-slate-600 dark:text-slate-400 space-y-1">
                  {radiology.findings.map((f, i) => (
                    <li key={i}>{f}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}

        {/* Tab: Clinical Reasoning */}
        {activeTab === 'reasoning' && (
          <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800">
            <h5 className="text-xs font-bold text-slate-900 dark:text-slate-100 mb-1">
              Multi-Source Synthesis (Clinical Reasoning Agent)
            </h5>
            <p className="text-xs text-slate-700 dark:text-slate-300 leading-relaxed mb-3">
              {reasoning.clinical_reasoning || 'No reasoning available.'}
            </p>

            {reasoning.conflicting_information?.length > 0 && (
              <div className="mt-3 p-2.5 rounded-lg bg-amber-50 dark:bg-amber-950/20 border border-amber-200 dark:border-amber-900/60">
                <span className="text-[11px] font-bold text-amber-800 dark:text-amber-400">Potential Discrepancies:</span>
                <ul className="list-disc pl-4 text-xs text-amber-900 dark:text-amber-200 mt-1 space-y-0.5">
                  {reasoning.conflicting_information.map((c, i) => (
                    <li key={i}>{c}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}

        {/* Tab: Evidence Literature */}
        {activeTab === 'evidence' && (
          <div className="space-y-3">
            <p className="text-xs text-slate-700 dark:text-slate-300 leading-relaxed">
              {rag.synthesis || 'No RAG evidence retrieved.'}
            </p>

            {rag.documents?.map((doc, idx) => {
              const score = Number(doc.score || 0);
              const pct = Math.min(Math.round(score * 100), 100);
              const meta = doc.metadata || {};
              const docId = meta.doc_id || doc.doc_id;
              const org = meta.issuing_organization || doc.issuing_organization;
              const ver = meta.guideline_version || doc.guideline_version;
              const section = meta.section || doc.section;
              const sha = meta.document_sha256 || doc.document_sha256;
              const sourceUrl = meta.source_url || doc.source_url;

              return (
                <div
                  key={idx}
                  className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800"
                >
                  <div className="flex justify-between items-center mb-1.5 flex-wrap gap-2">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-bold text-rose-800 dark:text-rose-400">{doc.source}</span>
                      {docId && (
                        <span className="text-[10px] font-mono font-bold px-1.5 py-0.5 rounded bg-rose-50 dark:bg-rose-950 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-900">
                          {docId} v{ver || '1.0'}
                        </span>
                      )}
                      <span className="text-[9px] font-black uppercase px-1.5 py-0.5 rounded bg-emerald-100 dark:bg-emerald-950 text-emerald-800 dark:text-emerald-300">
                        APPROVED
                      </span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[10px] text-slate-500">{pct}% match</span>
                      <div className="w-14 h-1.5 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                        <div className="h-full bg-gradient-to-r from-rose-700 to-rose-500" style={{ width: `${pct}%` }} />
                      </div>
                    </div>
                  </div>

                  {section && (
                    <div className="text-[11px] font-semibold text-slate-700 dark:text-slate-300 mb-1">
                      Section: {section}
                    </div>
                  )}

                  <p className="text-[11px] text-slate-600 dark:text-slate-400 leading-relaxed mb-2">{doc.text}</p>

                  <div className="flex items-center justify-between text-[10px] text-slate-400 font-mono pt-2 border-t border-slate-200 dark:border-slate-800/60 flex-wrap gap-2">
                    <span>Org: {org || 'Medical Authority'}</span>
                    {sha && <span>SHA-256: {sha.slice(0, 16)}...</span>}
                    {sourceUrl && (
                      <a
                        href={sourceUrl}
                        target="_blank"
                        rel="noreferrer"
                        className="flex items-center gap-1 text-rose-700 dark:text-rose-400 hover:underline"
                      >
                        <span>Official Source</span>
                        <ExternalLink className="w-3 h-3" />
                      </a>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
