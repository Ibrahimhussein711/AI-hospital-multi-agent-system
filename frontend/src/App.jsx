import React, { useState, useEffect } from 'react';
import Navbar from './components/Navbar.jsx';
import PresetsBar from './components/PresetsBar.jsx';
import PipelineRail from './components/PipelineRail.jsx';
import PatientForm from './components/PatientForm.jsx';
import ResultsPanel from './components/ResultsPanel.jsx';
import KnowledgeBaseModal from './components/KnowledgeBaseModal.jsx';
import SplashScreen from './components/SplashScreen.jsx';
import { apiFetch } from './api.js';

const INITIAL_FORM = {
  age: '',
  sex: '',
  duration: '',
  symptoms: [],
  vitals: { hr: '', bp: '', spo2: '', temp: '', rr: '' },
  history: '',
  meds: '',
  notes: '',
  labs: [],
  has_imaging: false,
  imaging_modality: '',
  imageFile: null,
};

const STAGE_ORDER = ['triage', 'lab', 'radiology', 'clinical_reasoning', 'medical_rag', 'final'];

export default function App() {
  const [theme, setTheme] = useState(() => localStorage.getItem('medora_theme') || 'dark');
  const [health, setHealth] = useState(null);
  const [formData, setFormData] = useState(INITIAL_FORM);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [statusMessage, setStatusMessage] = useState('');
  const [errorMessage, setErrorMessage] = useState('');
  const [stages, setStages] = useState({});
  const [finalState, setFinalState] = useState(null);
  const [isKBOpen, setIsKBOpen] = useState(false);
  const [showSplash, setShowSplash] = useState(true);

  // Apply dark / light class to <html> element
  useEffect(() => {
    const root = document.documentElement;
    if (theme === 'dark') {
      root.classList.add('dark');
      root.classList.remove('light');
    } else {
      root.classList.remove('dark');
      root.classList.add('light');
    }
    localStorage.setItem('medora_theme', theme);
  }, [theme]);

  const toggleTheme = () => {
    setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'));
  };

  // Periodic health check with auto-recovery
  useEffect(() => {
    let isMounted = true;
    async function checkHealth() {
      try {
        const res = await apiFetch('/api/v1/health');
        if (res.ok) {
          const data = await res.json();
          if (isMounted) setHealth(data);
        } else {
          if (isMounted) setHealth({ status: 'error' });
        }
      } catch (err) {
        if (isMounted) setHealth({ status: 'error' });
      }
    }
    checkHealth();
    const interval = setInterval(checkHealth, 8000);
    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, []);

  const resetAll = () => {
    setFormData(INITIAL_FORM);
    setStages({});
    setFinalState(null);
    setErrorMessage('');
    setStatusMessage('');
  };

  const setStageState = (stage, status, detail = '') => {
    setStages((prev) => ({
      ...prev,
      [stage]: { status, detail },
    }));
  };

  const handleSelectPreset = async (presetData) => {
    const { sampleImageUrl, sampleImageName, sampleImageType, ...cleanData } = presetData;
    setFormData({
      ...INITIAL_FORM,
      ...cleanData,
      vitals: { ...cleanData.vitals },
      labs: [...cleanData.labs],
      symptoms: [...cleanData.symptoms],
      imageFile: null,
    });
    setStages({});
    setFinalState(null);
    setErrorMessage('');

    if (sampleImageUrl) {
      try {
        const resp = await fetch(sampleImageUrl);
        if (resp.ok) {
          const blob = await resp.blob();
          const file = new File([blob], sampleImageName || 'sample.jpg', {
            type: sampleImageType || blob.type || 'image/jpeg',
          });
          setFormData((prev) => ({ ...prev, imageFile: file, has_imaging: true }));
        }
      } catch (err) {
        console.warn('Could not load preset sample image:', err);
      }
    }
  };

  const runAnalysis = async () => {
    setErrorMessage('');
    if (formData.symptoms.length === 0 && !formData.notes.trim()) {
      setErrorMessage('Please add at least one symptom or doctor exam note to evaluate.');
      return;
    }

    setIsAnalyzing(true);
    setStatusMessage('Medora Neural Multi-Agent Pipeline Running…');
    setFinalState(null);

    const initStages = {};
    STAGE_ORDER.forEach((s) => (initStages[s] = { status: 'running', detail: 'Processing…' }));
    setStages(initStages);

    const vitalsClean = {
      heart_rate: formData.vitals.hr ? parseFloat(formData.vitals.hr) : null,
      blood_pressure: formData.vitals.bp || null,
      temperature: formData.vitals.temp ? parseFloat(formData.vitals.temp) : null,
      oxygen_saturation: formData.vitals.spo2 ? parseFloat(formData.vitals.spo2) : null,
      respiratory_rate: formData.vitals.rr ? parseFloat(formData.vitals.rr) : null,
    };
    const hasVitals = Object.values(vitalsClean).some((v) => v !== null);

    const patientPayload = {
      age: formData.age ? parseInt(formData.age, 10) : null,
      sex: formData.sex || null,
      symptoms: formData.symptoms,
      duration: formData.duration || null,
      medical_history: formData.history
        ? formData.history.split(',').map((s) => s.trim()).filter(Boolean)
        : [],
      medications: formData.meds
        ? formData.meds.split(',').map((s) => s.trim()).filter(Boolean)
        : [],
      vital_signs: hasVitals ? vitalsClean : null,
      lab_results: formData.labs
        .filter((l) => l.test.trim())
        .map((l) => ({
          test: l.test.trim(),
          value: l.value !== '' && l.value !== null ? parseFloat(l.value) : null,
          unit: l.unit || null,
        })),
      // A modality without an attached file is not an image review; the
      // radiology agent correctly reports "no imaging provided" in that case.
      has_imaging: !!formData.imageFile,
      imaging_modality: formData.imaging_modality || null,
      free_text_notes: formData.notes || null,
    };

    try {
      if (formData.imageFile) {
        const form = new FormData();
        form.append('patient', JSON.stringify(patientPayload));
        form.append('image', formData.imageFile);

        const resp = await apiFetch('/api/v1/cases/with-image', { method: 'POST', body: form });
        if (!resp.ok) throw new Error(`Server returned HTTP ${resp.status}`);
        const body = await resp.json();

        STAGE_ORDER.forEach((s) => {
          const map = {
            triage: 'triage_result',
            lab: 'lab_result',
            radiology: 'radiology_result',
            clinical_reasoning: 'clinical_reasoning',
            medical_rag: 'rag_result',
            final: 'final_response',
          };
          const val = body[map[s]];
          setStageState(s, val?.status || 'success', describeResult(s, val));
        });
        setFinalState(body);
      } else {
        const resp = await apiFetch('/api/v1/cases/stream', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ patient: patientPayload }),
        });

        if (!resp.ok || !resp.body) throw new Error(`Server returned HTTP ${resp.status}`);

        const reader = resp.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        const state = { trace: [], errors: [] };

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          let idx;
          while ((idx = buffer.indexOf('\n\n')) !== -1) {
            const rawEvent = buffer.slice(0, idx);
            buffer = buffer.slice(idx + 2);
            const dataLine = rawEvent.split('\n').find((l) => l.startsWith('data:'));
            if (!dataLine) continue;
            const payload = JSON.parse(dataLine.slice(5).trim());
            if (payload.node) {
              const nodeLabels = {
                triage: 'Triage Agent assessing clinical urgency & red flags...',
                lab: 'Lab Analyzer checking biomarker thresholds...',
                radiology: 'Radiology reviewing imaging findings...',
                clinical_reasoning: 'Synthesizing clinical reasoning & deterministic risk scores...',
                medical_rag: 'Medical RAG retrieving approved guidelines from Qdrant...',
                final: 'Final Synthesis preparing executive report & SBAR handoff...',
              };
              if (nodeLabels[payload.node]) {
                setStatusMessage(nodeLabels[payload.node]);
              }
              const update = payload.update || {};
              Object.assign(state, update);
              for (const [key, value] of Object.entries(update)) {
                const stageName = keyToStage(key);
                if (stageName && key !== 'trace' && key !== 'errors') {
                  const status = value?.status || 'success';
                  const detail = describeResult(stageName, value);
                  setStageState(stageName, status, detail);
                }
              }
            }
          }
        }
        setFinalState(state);
      }
    } catch (err) {
      setErrorMessage(`Clinical Pipeline error: ${err.message}`);
    } finally {
      setIsAnalyzing(false);
      setStatusMessage('');
    }
  };

  const keyToStage = (key) => ({
    triage_result: 'triage',
    lab_result: 'lab',
    radiology_result: 'radiology',
    clinical_reasoning: 'clinical_reasoning',
    rag_result: 'medical_rag',
    final_response: 'final',
  }[key]);

  const describeResult = (stage, resultObj) => {
    if (!resultObj) return '';
    if (resultObj.status === 'error') return 'Failed';
    const d = resultObj.data || {};
    if (stage === 'triage') return d.urgency ? `Urgency: ${d.urgency.replace('_', ' ')}` : 'Done';
    if (stage === 'lab') return d.abnormal_count !== undefined ? `${d.abnormal_count} abnormal(s)` : 'Done';
    if (stage === 'radiology') return d.image_present ? 'Image review' : 'No imaging';
    if (stage === 'clinical_reasoning') return d.key_findings ? `${d.key_findings.length} findings` : 'Synthesized';
    if (stage === 'medical_rag') return d.documents ? `${d.documents.length} docs retrieved` : 'Done';
    if (stage === 'final') return 'Summary ready';
    return 'Done';
  };

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100 transition-colors duration-150">
      {showSplash && (
        <SplashScreen
          theme={theme}
          onFinish={() => setShowSplash(false)}
        />
      )}

      {/* Clean ambient radial glow */}
      <div className="fixed inset-0 pointer-events-none overflow-hidden z-0">
        <div className="absolute -top-32 -left-32 w-96 h-96 rounded-full bg-rose-500/10 dark:bg-rose-900/20 blur-3xl transform-gpu" />
        <div className="absolute -bottom-32 -right-32 w-[32rem] h-[32rem] rounded-full bg-slate-400/10 dark:bg-slate-800/25 blur-3xl transform-gpu" />
      </div>

      <div className="relative z-10 max-w-7xl mx-auto px-4 sm:px-6 py-6">
        <Navbar
          health={health}
          theme={theme}
          toggleTheme={toggleTheme}
          onReset={resetAll}
          onOpenKnowledgeBase={() => setIsKBOpen(true)}
        />
        <PresetsBar onSelectPreset={handleSelectPreset} />
        <PipelineRail stages={stages} />

        <div className="grid grid-cols-1 lg:grid-cols-[460px_minmax(0,1fr)] gap-6 items-start">
          <PatientForm
            formData={formData}
            setFormData={setFormData}
            onSubmit={runAnalysis}
            isAnalyzing={isAnalyzing}
            statusMessage={statusMessage}
            errorMessage={errorMessage}
          />
          <ResultsPanel
            finalState={finalState}
            isAnalyzing={isAnalyzing}
            statusMessage={statusMessage}
            stages={stages}
            onReset={resetAll}
          />
        </div>
      </div>

      <KnowledgeBaseModal
        isOpen={isKBOpen}
        onClose={() => setIsKBOpen(false)}
      />

      <footer className="relative z-10 max-w-7xl mx-auto px-4 sm:px-6 pb-8 text-center">
        <p className="text-[11px] leading-relaxed text-slate-500 dark:text-slate-500">
          Investigational clinical decision-support prototype — not a medical device and not a
          substitute for licensed physician judgement. Knowledge-base entries are curated
          educational summaries; always verify against the original publisher before clinical use.
        </p>
      </footer>
    </div>
  );
}
