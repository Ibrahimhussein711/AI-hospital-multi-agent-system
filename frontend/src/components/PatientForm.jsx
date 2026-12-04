import React, { useState } from 'react';
import { User, Plus, Trash2, Play } from 'lucide-react';

const COMMON_TESTS = [
  { name: 'Troponin I', unit: 'ng/mL' },
  { name: 'CK-MB', unit: 'ng/mL' },
  { name: 'D-Dimer', unit: 'ng/mL' },
  { name: 'White Blood Cell', unit: '10^3/uL' },
  { name: 'Hemoglobin', unit: 'g/dL' },
  { name: 'Creatinine', unit: 'mg/dL' },
  { name: 'Lactate', unit: 'mmol/L' },
  { name: 'Platelets', unit: '10^3/uL' },
  { name: 'Potassium', unit: 'mmol/L' },
  { name: 'Sodium', unit: 'mmol/L' },
];

export default function PatientForm({
  formData,
  setFormData,
  onSubmit,
  isAnalyzing,
  statusMessage,
  errorMessage,
}) {
  const [symptomInput, setSymptomInput] = useState('');

  const addSymptom = (text) => {
    const val = text.trim();
    if (val && !formData.symptoms.includes(val)) {
      setFormData((prev) => ({ ...prev, symptoms: [...prev.symptoms, val] }));
      setSymptomInput('');
    }
  };

  const removeSymptom = (idx) => {
    setFormData((prev) => ({
      ...prev,
      symptoms: prev.symptoms.filter((_, i) => i !== idx),
    }));
  };

  const addLabRow = (test = '', value = '', unit = '') => {
    setFormData((prev) => ({
      ...prev,
      labs: [...prev.labs, { test, value, unit }],
    }));
  };

  const updateLabRow = (index, field, val) => {
    setFormData((prev) => {
      const next = [...prev.labs];
      next[index] = { ...next[index], [field]: val };
      return { ...prev, labs: next };
    });
  };

  const removeLabRow = (index) => {
    setFormData((prev) => ({
      ...prev,
      labs: prev.labs.filter((_, i) => i !== index),
    }));
  };

  return (
    <div className="p-5 sm:p-6 rounded-2xl bg-white/95 dark:bg-slate-900/95 border border-slate-200 dark:border-slate-800 shadow-sm transition-all duration-300 w-full min-w-0 overflow-hidden">
      <div className="flex items-center justify-between pb-4 border-b border-slate-200 dark:border-slate-800 mb-5">
        <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-slate-100">
          <User className="w-4 h-4 text-rose-700 dark:text-rose-400" />
          <span>Patient Intake & Parameters</span>
        </div>
        <span className="text-[11px] font-semibold text-slate-500">Clinical Input</span>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (symptomInput.trim()) {
            addSymptom(symptomInput);
          }
          onSubmit();
        }}
        className="space-y-5"
      >
        {/* Step 1: Demographics */}
        <div>
          <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-2.5">
            <span className="w-4 h-4 rounded-full bg-rose-50 dark:bg-rose-950/60 text-rose-700 dark:text-rose-400 text-[10px] font-black flex items-center justify-center">1</span>
            <span>Demographics & Timeline</span>
          </div>
          <div className="grid grid-cols-2 gap-3 mb-2.5">
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                Age (years)
              </label>
              <input
                type="number"
                min="0"
                max="130"
                value={formData.age}
                onChange={(e) => setFormData({ ...formData, age: e.target.value })}
                placeholder="e.g. 62"
                className="w-full px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-300 dark:border-slate-800 text-xs text-slate-900 dark:text-slate-100 focus:outline-none focus:border-rose-700 dark:focus:border-rose-500 focus:ring-2 focus:ring-rose-500/20"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                Biological Sex
              </label>
              <select
                value={formData.sex}
                onChange={(e) => setFormData({ ...formData, sex: e.target.value })}
                className="w-full px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-300 dark:border-slate-800 text-xs text-slate-900 dark:text-slate-100 focus:outline-none focus:border-rose-700 dark:focus:border-rose-500 focus:ring-2 focus:ring-rose-500/20"
              >
                <option value="">Select Sex</option>
                <option value="male">Male</option>
                <option value="female">Female</option>
                <option value="other">Other</option>
              </select>
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              Onset & Duration
            </label>
            <input
              type="text"
              value={formData.duration}
              onChange={(e) => setFormData({ ...formData, duration: e.target.value })}
              placeholder="e.g. 90 minutes, sudden onset at rest"
              className="w-full px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-300 dark:border-slate-800 text-xs text-slate-900 dark:text-slate-100 focus:outline-none focus:border-rose-700 dark:focus:border-rose-500 focus:ring-2 focus:ring-rose-500/20"
            />
          </div>
        </div>

        {/* Step 2: Symptoms */}
        <div>
          <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-2">
            <span className="w-4 h-4 rounded-full bg-rose-50 dark:bg-rose-950/60 text-rose-700 dark:text-rose-400 text-[10px] font-black flex items-center justify-center">2</span>
            <span>Chief Presenting Symptoms</span>
          </div>

          <div className="p-2 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-300 dark:border-slate-800 flex flex-wrap gap-1.5 items-center min-h-[44px] focus-within:border-rose-700 dark:focus-within:border-rose-500 focus-within:ring-2 focus-within:ring-rose-500/20">
            {formData.symptoms.map((sym, i) => (
              <span
                key={i}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-rose-50 dark:bg-rose-950/40 text-rose-900 dark:text-rose-300 border border-rose-200 dark:border-rose-900 text-xs font-medium"
              >
                <span>{sym}</span>
                <button
                  type="button"
                  onClick={() => removeSymptom(i)}
                  className="hover:text-rose-600 font-bold ml-1 text-sm leading-none"
                >
                  ×
                </button>
              </span>
            ))}
            <div className="flex items-center gap-1 flex-1 min-w-[140px]">
              <input
                type="text"
                value={symptomInput}
                onChange={(e) => setSymptomInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    addSymptom(symptomInput);
                  }
                }}
                placeholder="Type symptom..."
                className="w-full bg-transparent border-none text-xs text-slate-900 dark:text-slate-100 focus:outline-none p-1"
              />
              <button
                type="button"
                onClick={() => addSymptom(symptomInput)}
                className="px-2 py-0.5 rounded bg-rose-700 dark:bg-rose-600 text-white font-bold text-[11px] hover:bg-rose-800"
              >
                +Add
              </button>
            </div>
          </div>

          {/* Quick Symptoms Chips */}
          <div className="flex flex-wrap gap-1.5 mt-2">
            {['Chest pain', 'Dyspnea / SOB', 'Diaphoresis', 'High fever', 'Calf swelling', 'Syncope / Dizziness'].map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => addSymptom(s)}
                className="px-2.5 py-1 rounded-full bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-[11px] text-slate-600 dark:text-slate-400 hover:text-rose-700 dark:hover:text-rose-400 hover:border-rose-400 transition-colors"
              >
                +{s}
              </button>
            ))}
          </div>
        </div>

        {/* Step 3: Vitals Matrix */}
        <div>
          <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-2">
            <span className="w-4 h-4 rounded-full bg-rose-50 dark:bg-rose-950/60 text-rose-700 dark:text-rose-400 text-[10px] font-black flex items-center justify-center">3</span>
            <span>Vital Signs Matrix</span>
          </div>

          <div className="grid grid-cols-3 gap-2">
            <div className="p-2 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-300 dark:border-slate-800">
              <div className="flex justify-between items-center text-[10px] font-bold text-slate-500 mb-0.5">
                <span>Heart Rate</span>
                <span className="font-mono text-slate-400">bpm</span>
              </div>
              <input
                type="number"
                value={formData.vitals.hr}
                onChange={(e) => setFormData({ ...formData, vitals: { ...formData.vitals, hr: e.target.value } })}
                placeholder="75"
                className="w-full bg-transparent font-mono text-sm font-bold text-slate-900 dark:text-slate-100 focus:outline-none"
              />
              <div className="text-[9px] text-slate-400 mt-0.5">Norm: 60-100</div>
            </div>

            <div className="p-2 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-300 dark:border-slate-800">
              <div className="flex justify-between items-center text-[10px] font-bold text-slate-500 mb-0.5">
                <span>Blood Press.</span>
                <span className="font-mono text-slate-400">mmHg</span>
              </div>
              <input
                type="text"
                value={formData.vitals.bp}
                onChange={(e) => setFormData({ ...formData, vitals: { ...formData.vitals, bp: e.target.value } })}
                placeholder="120/80"
                className="w-full bg-transparent font-mono text-sm font-bold text-slate-900 dark:text-slate-100 focus:outline-none"
              />
              <div className="text-[9px] text-slate-400 mt-0.5">Norm: 120/80</div>
            </div>

            <div className="p-2 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-300 dark:border-slate-800">
              <div className="flex justify-between items-center text-[10px] font-bold text-slate-500 mb-0.5">
                <span>SpO2</span>
                <span className="font-mono text-slate-400">%</span>
              </div>
              <input
                type="number"
                value={formData.vitals.spo2}
                onChange={(e) => setFormData({ ...formData, vitals: { ...formData.vitals, spo2: e.target.value } })}
                placeholder="98"
                className="w-full bg-transparent font-mono text-sm font-bold text-slate-900 dark:text-slate-100 focus:outline-none"
              />
              <div className="text-[9px] text-slate-400 mt-0.5">Norm: 95-100</div>
            </div>

            <div className="p-2 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-300 dark:border-slate-800">
              <div className="flex justify-between items-center text-[10px] font-bold text-slate-500 mb-0.5">
                <span>Temperature</span>
                <span className="font-mono text-slate-400">°C</span>
              </div>
              <input
                type="number"
                step="0.1"
                value={formData.vitals.temp}
                onChange={(e) => setFormData({ ...formData, vitals: { ...formData.vitals, temp: e.target.value } })}
                placeholder="37.0"
                className="w-full bg-transparent font-mono text-sm font-bold text-slate-900 dark:text-slate-100 focus:outline-none"
              />
              <div className="text-[9px] text-slate-400 mt-0.5">Norm: 36.5-37.5</div>
            </div>

            <div className="p-2 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-300 dark:border-slate-800">
              <div className="flex justify-between items-center text-[10px] font-bold text-slate-500 mb-0.5">
                <span>Resp Rate</span>
                <span className="font-mono text-slate-400">/min</span>
              </div>
              <input
                type="number"
                value={formData.vitals.rr}
                onChange={(e) => setFormData({ ...formData, vitals: { ...formData.vitals, rr: e.target.value } })}
                placeholder="16"
                className="w-full bg-transparent font-mono text-sm font-bold text-slate-900 dark:text-slate-100 focus:outline-none"
              />
              <div className="text-[9px] text-slate-400 mt-0.5">Norm: 12-20</div>
            </div>
          </div>
        </div>

        {/* Step 4: Medical History */}
        <div>
          <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-2">
            <span className="w-4 h-4 rounded-full bg-rose-50 dark:bg-rose-950/60 text-rose-700 dark:text-rose-400 text-[10px] font-black flex items-center justify-center">4</span>
            <span>Medical History & Exam</span>
          </div>

          <div className="space-y-2">
            <input
              type="text"
              value={formData.history}
              onChange={(e) => setFormData({ ...formData, history: e.target.value })}
              placeholder="Past Medical History (e.g. Hypertension, Type 2 Diabetes)"
              className="w-full px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-300 dark:border-slate-800 text-xs text-slate-900 dark:text-slate-100 focus:outline-none focus:border-rose-700 dark:focus:border-rose-500"
            />
            <input
              type="text"
              value={formData.meds}
              onChange={(e) => setFormData({ ...formData, meds: e.target.value })}
              placeholder="Active Medications (e.g. Metformin 1000mg, Atorvastatin 40mg)"
              className="w-full px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-300 dark:border-slate-800 text-xs text-slate-900 dark:text-slate-100 focus:outline-none focus:border-rose-700 dark:focus:border-rose-500"
            />
            <textarea
              rows={2}
              value={formData.notes}
              onChange={(e) => setFormData({ ...formData, notes: e.target.value })}
              placeholder="Physician Exam Notes (e.g. Patient clutching chest, diaphoresis...)"
              className="w-full px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-300 dark:border-slate-800 text-xs text-slate-900 dark:text-slate-100 focus:outline-none focus:border-rose-700 dark:focus:border-rose-500 resize-none"
            />
          </div>
        </div>

        {/* Step 5: Lab Biomarkers */}
        <div>
          <div className="flex items-center justify-between mb-2">
            <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              <span className="w-4 h-4 rounded-full bg-rose-50 dark:bg-rose-950/60 text-rose-700 dark:text-rose-400 text-[10px] font-black flex items-center justify-center">5</span>
              <span>Laboratory Biomarkers</span>
            </div>
            <button
              type="button"
              onClick={() => addLabRow()}
              className="text-xs font-bold text-rose-700 dark:text-rose-400 hover:text-rose-800 dark:hover:text-rose-300 flex items-center gap-1"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Add Row</span>
            </button>
          </div>

          <div className="space-y-2">
            {formData.labs.map((lab, index) => (
              <div key={index} className="flex items-center gap-1.5 w-full min-w-0">
                <input
                  type="text"
                  list="common-tests"
                  value={lab.test}
                  onChange={(e) => {
                    const found = COMMON_TESTS.find((ct) => ct.name.toLowerCase() === e.target.value.toLowerCase());
                    updateLabRow(index, 'test', e.target.value);
                    if (found && !lab.unit) {
                      updateLabRow(index, 'unit', found.unit);
                    }
                  }}
                  placeholder="Test (e.g. Troponin I)"
                  className="flex-[2] min-w-0 w-full px-2.5 py-1.5 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-300 dark:border-slate-800 text-xs text-slate-900 dark:text-slate-100 focus:outline-none focus:border-rose-700 dark:focus:border-rose-500"
                />
                <input
                  type="number"
                  step="any"
                  value={lab.value}
                  onChange={(e) => updateLabRow(index, 'value', e.target.value)}
                  placeholder="Val"
                  className="flex-[1] min-w-0 w-full px-2 py-1.5 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-300 dark:border-slate-800 text-xs text-slate-900 dark:text-slate-100 font-mono focus:outline-none focus:border-rose-700 dark:focus:border-rose-500"
                />
                <input
                  type="text"
                  value={lab.unit}
                  onChange={(e) => updateLabRow(index, 'unit', e.target.value)}
                  placeholder="Unit"
                  className="flex-[1] min-w-0 w-full px-2 py-1.5 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-300 dark:border-slate-800 text-xs text-slate-500 font-mono focus:outline-none focus:border-rose-700 dark:focus:border-rose-500"
                />
                <button
                  type="button"
                  onClick={() => removeLabRow(index)}
                  title="Remove Biomarker"
                  className="flex-shrink-0 w-8 h-8 rounded-lg bg-rose-50 dark:bg-rose-950/40 text-rose-700 dark:text-rose-400 hover:bg-rose-100 dark:hover:bg-rose-900/60 flex items-center justify-center transition-colors"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            ))}
          </div>

          <datalist id="common-tests">
            {COMMON_TESTS.map((t) => (
              <option key={t.name} value={t.name} />
            ))}
          </datalist>
        </div>

        {/* Step 6: Diagnostic Imaging */}
        <div>
          <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-2">
            <span className="w-4 h-4 rounded-full bg-rose-50 dark:bg-rose-950/60 text-rose-700 dark:text-rose-400 text-[10px] font-black flex items-center justify-center">6</span>
            <span>Diagnostic Imaging</span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 w-full min-w-0">
            <select
              value={formData.imaging_modality}
              onChange={(e) => setFormData({ ...formData, imaging_modality: e.target.value })}
              className="w-full min-w-0 px-3 py-2 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-300 dark:border-slate-800 text-xs text-slate-900 dark:text-slate-100 focus:outline-none focus:border-rose-700 dark:focus:border-rose-500"
            >
              <option value="">No imaging attached</option>
              <option value="chest_xray">Chest X-ray</option>
              <option value="ct">CT Scan</option>
            </select>
            <input
              type="file"
              accept="image/png,image/jpeg"
              onChange={(e) => setFormData({ ...formData, imageFile: e.target.files[0] || null })}
              className="w-full min-w-0 px-2 py-1.5 rounded-lg bg-slate-50 dark:bg-slate-950 border border-slate-300 dark:border-slate-800 text-xs text-slate-500 file:mr-2 file:py-1 file:px-2 file:rounded-md file:border-0 file:text-[10px] file:font-semibold file:bg-rose-50 dark:file:bg-rose-950/60 file:text-rose-700 dark:file:text-rose-400 hover:file:bg-rose-100"
            />
          </div>

          {formData.imageFile && (
            <div className="mt-2 flex items-center justify-between px-3 py-1.5 rounded-lg bg-emerald-50 dark:bg-emerald-950/30 border border-emerald-300 dark:border-emerald-800 text-xs text-emerald-800 dark:text-emerald-300">
              <span className="font-mono truncate">
                Attached: {formData.imageFile.name} ({Math.round(formData.imageFile.size / 1024)} KB)
              </span>
              <button
                type="button"
                onClick={() => setFormData({ ...formData, imageFile: null })}
                className="ml-2 text-[11px] font-bold text-rose-700 dark:text-rose-400 hover:underline"
              >
                Clear
              </button>
            </div>
          )}
        </div>

        {/* Submit Actions */}
        <div className="pt-2">
          <button
            type="submit"
            disabled={isAnalyzing}
            className={`w-full py-3.5 px-6 rounded-xl font-bold text-sm flex items-center justify-center gap-2.5 shadow-lg transition-all ${
              isAnalyzing
                ? 'bg-slate-400 dark:bg-slate-800 text-slate-200 cursor-not-allowed'
                : 'bg-gradient-to-r from-rose-900 via-rose-800 to-rose-700 text-white hover:shadow-rose-900/30 hover:scale-[1.01] active:scale-[0.99]'
            }`}
          >
            <Play className={`w-4 h-4 fill-current ${isAnalyzing ? 'animate-spin' : ''}`} />
            <span>{isAnalyzing ? 'Medora Multi-Agent System Processing…' : 'Run Multi-Agent Clinical Analysis'}</span>
          </button>

          {statusMessage && (
            <div className="text-center font-mono text-xs text-rose-700 dark:text-rose-400 mt-2.5 animate-pulse font-semibold">
              {statusMessage}
            </div>
          )}

          {errorMessage && (
            <div className="mt-2.5 p-3 rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-300 dark:border-rose-900 text-rose-800 dark:text-rose-300 text-xs font-semibold">
              {errorMessage}
            </div>
          )}
        </div>
      </form>
    </div>
  );
}
