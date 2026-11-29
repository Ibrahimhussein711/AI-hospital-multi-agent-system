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
} from 'lucide-react';

export default function ResultsPanel({ finalState, onReset }) {
  const [activeTab, setActiveTab] = useState('plan');
  const [copied, setCopied] = useState(false);
  const [sbarCopied, setSbarCopied] = useState(false);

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

  const handleCopySbar = () => {
    if (!sbar.situation) return;
    const text = `=== SBAR CLINICAL HANDOFF ===\n\n` +
      `[SITUATION]\n${sbar.situation}\n\n` +
      `[BACKGROUND]\n${sbar.background}\n\n` +
      `[ASSESSMENT]\n${sbar.assessment}\n\n` +
      `[RECOMMENDATION]\n${sbar.recommendation}\n\n` +
      `GUIDELINE CITATIONS:\n` +
      (sbar.guideline_citations || []).map((c) => `- ${c}`).join('\n');

    navigator.clipboard.writeText(text).then(() => {
      setSbarCopied(true);
      setTimeout(() => setSbarCopied(false), 2000);
    });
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
            <button
              onClick={handleCopySbar}
              type="button"
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-50 hover:bg-rose-100 dark:bg-rose-950/60 dark:hover:bg-rose-900/60 border border-rose-200 dark:border-rose-800 text-xs font-semibold text-rose-800 dark:text-rose-300 transition-all"
            >
              {sbarCopied ? <Check className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" /> : <ClipboardList className="w-3.5 h-3.5" />}
              <span>{sbarCopied ? 'Copied SBAR!' : 'Copy SBAR'}</span>
            </button>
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
