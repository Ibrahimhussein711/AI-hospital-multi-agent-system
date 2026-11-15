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
} from 'lucide-react';

export default function ResultsPanel({ finalState, onReset }) {
  const [activeTab, setActiveTab] = useState('plan');
  const [copied, setCopied] = useState(false);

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

  return (
    <div className="p-6 rounded-2xl bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 shadow-sm transition-all duration-300">
      <div className="flex items-center justify-between pb-4 border-b border-slate-200 dark:border-slate-800 mb-5">
        <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-slate-100">
          <FileText className="w-4 h-4 text-rose-700 dark:text-rose-400" />
          <span>Clinical Decision Synthesis</span>
        </div>
        <button
          onClick={handleCopyNote}
          type="button"
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 border border-slate-200 dark:border-slate-700 text-xs font-semibold text-slate-700 dark:text-slate-300 transition-all"
        >
          {copied ? <Check className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
          <span>{copied ? 'Copied Note!' : 'Copy EMR Note'}</span>
        </button>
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
            <span className="font-mono text-[10px] font-bold px-2 py-0.5 rounded bg-white dark:bg-slate-950 text-rose-800 dark:text-rose-400 border border-slate-200 dark:border-slate-800">
              Groq AI · Qwen 27B
            </span>
            <span className="font-mono text-[10px] font-bold px-2 py-0.5 rounded bg-white dark:bg-slate-950 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-800">
              Qdrant RAG Verified
            </span>
          </div>
        </div>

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

            {triage.missing_information?.length > 0 && (
              <div className="p-3.5 rounded-xl bg-amber-50 dark:bg-amber-950/20 border border-amber-200 dark:border-amber-900/60">
                <h5 className="text-xs font-bold text-amber-800 dark:text-amber-400 mb-1.5">Missing Parameters for Complete Risk Stratification</h5>
                <ul className="list-disc pl-4 text-xs text-amber-900 dark:text-amber-200 space-y-1">
                  {triage.missing_information.map((m, i) => (
                    <li key={i}>{m}</li>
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
              Multi-Source Synthesis (Groq AI)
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
              return (
                <div
                  key={idx}
                  className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-950/60 border border-slate-200 dark:border-slate-800"
                >
                  <div className="flex justify-between items-center mb-1.5">
                    <span className="text-xs font-bold text-rose-800 dark:text-rose-400">{doc.source}</span>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[10px] text-slate-500">{pct}% match</span>
                      <div className="w-14 h-1.5 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                        <div className="h-full bg-gradient-to-r from-rose-700 to-rose-500" style={{ width: `${pct}%` }} />
                      </div>
                    </div>
                  </div>
                  <p className="text-[11px] text-slate-600 dark:text-slate-400 leading-relaxed">{doc.text}</p>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
