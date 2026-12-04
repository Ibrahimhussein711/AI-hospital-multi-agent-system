import React from 'react';
import { Zap } from 'lucide-react';

const PRESETS = [
  {
    id: 'acs',
    title: 'Acute Coronary Syndrome',
    sub: 'Heart Attack / Emergency',
    icon: '🫀',
    data: {
      age: 62,
      sex: 'male',
      duration: '90 minutes, sudden onset at rest',
      symptoms: ['Crushing substernal chest pain', 'Pain radiating to left arm/jaw', 'Diaphoresis', 'Shortness of breath'],
      vitals: { hr: 108, bp: '160/95', spo2: 93, temp: 37.0, rr: 22 },
      history: 'Hypertension, Hyperlipidemia, Type 2 Diabetes',
      meds: 'Metformin 1000mg, Atorvastatin 40mg',
      notes: 'Patient clutching chest during triage. Cold diaphoresis noted.',
      labs: [
        { test: 'Troponin I', value: 2.8, unit: 'ng/mL' },
        { test: 'CK-MB', value: 32.0, unit: 'ng/mL' },
        { test: 'Creatinine', value: 1.0, unit: 'mg/dL' },
      ],
      has_imaging: false,
      imaging_modality: '',
    },
  },
  {
    id: 'pe',
    title: 'Pulmonary Embolism (DVT)',
    sub: 'Pleuritic Pain & Hypoxia',
    icon: '🫁',
    data: {
      age: 45,
      sex: 'female',
      duration: '4 hours',
      symptoms: ['Sudden sharp right-sided chest pain', 'Dyspnea on exertion', 'Right calf pain and swelling'],
      vitals: { hr: 116, bp: '118/75', spo2: 91, temp: 37.2, rr: 26 },
      history: 'Long-haul flight (14 hours) 2 days ago',
      meds: 'Oral contraceptive pills',
      notes: 'Pleuritic chest pain worsening with inspiration. Right calf is erythematous and tender.',
      labs: [
        { test: 'D-Dimer', value: 1850, unit: 'ng/mL' },
        { test: 'White Blood Cell', value: 7.8, unit: '10^3/uL' },
      ],
      has_imaging: false,
      imaging_modality: '',
    },
  },
  {
    id: 'sepsis',
    title: 'Septic Shock Alert',
    sub: 'Fever, Confusion & Hypotension',
    icon: '🦠',
    data: {
      age: 71,
      sex: 'male',
      duration: '24 hours',
      symptoms: ['High fever and chills', 'Confusion and lethargy', 'Severe flank pain and dysuria'],
      vitals: { hr: 124, bp: '85/52', spo2: 94, temp: 39.4, rr: 24 },
      history: 'Benign prostatic hyperplasia, chronic kidney disease',
      meds: 'Tamsulosin',
      notes: 'Hypotensive, altered mental status, warm flushed peripheries.',
      labs: [
        { test: 'White Blood Cell', value: 19.5, unit: '10^3/uL' },
        { test: 'Lactate', value: 4.2, unit: 'mmol/L' },
        { test: 'Creatinine', value: 2.3, unit: 'mg/dL' },
      ],
      has_imaging: false,
      imaging_modality: '',
    },
  },
  {
    id: 'mild',
    title: 'Routine URI (Non-urgent)',
    sub: 'Viral Upper Respiratory Cold',
    icon: '🌿',
    data: {
      age: 28,
      sex: 'female',
      duration: '2 days',
      symptoms: ['Mild sore throat', 'Nasal congestion', 'Low-grade fever'],
      vitals: { hr: 74, bp: '118/76', spo2: 99, temp: 37.4, rr: 14 },
      history: 'Seasonal allergies',
      meds: 'None',
      notes: 'Alert and oriented. Clear lung sounds bilaterally.',
      labs: [],
      has_imaging: false,
      imaging_modality: '',
    },
  },
  {
    id: 'pneumonia_cxr',
    title: 'Pneumonia (Chest X-Ray)',
    sub: 'Fever, Cough & Consolidation',
    icon: '🩻',
    hasImage: true,
    data: {
      age: 58,
      sex: 'male',
      duration: '3 days',
      symptoms: ['High fever and rigors', 'Productive cough with purulent sputum', 'Right-sided pleuritic chest pain', 'Shortness of breath'],
      vitals: { hr: 112, bp: '112/70', spo2: 90, temp: 38.9, rr: 24 },
      history: 'COPD, 30 pack-year smoking history',
      meds: 'Tiotropium inhaler',
      notes: 'Decreased breath sounds and dullness to percussion at right lung base.',
      labs: [
        { test: 'White Blood Cell', value: 16.4, unit: '10^3/uL' },
        { test: 'CRP', value: 142.0, unit: 'mg/L' },
        { test: 'Lactate', value: 2.1, unit: 'mmol/L' },
      ],
      has_imaging: true,
      imaging_modality: 'chest_xray',
      sampleImageUrl: '/samples/pneumonia_cxr.jpg',
      sampleImageName: 'pneumonia_cxr.jpg',
      sampleImageType: 'image/jpeg',
    },
  },
  {
    id: 'pe_ctpa',
    title: 'Massive PE (CTPA Scan)',
    sub: 'CT Angiography + Hypotension',
    icon: '🫁',
    hasImage: true,
    data: {
      age: 54,
      sex: 'female',
      duration: '2 hours',
      symptoms: ['Acute severe dyspnea', 'Pleuritic chest pain', 'Syncope'],
      vitals: { hr: 128, bp: '88/56', spo2: 88, temp: 37.1, rr: 28 },
      history: 'Recent knee arthroplasty 10 days ago',
      meds: 'None',
      notes: 'CTPA ordered and attached. Suspected RV strain and saddle pulmonary embolism.',
      labs: [
        { test: 'D-Dimer', value: 4200, unit: 'ng/mL' },
        { test: 'Troponin I', value: 0.18, unit: 'ng/mL' },
        { test: 'Lactate', value: 3.4, unit: 'mmol/L' },
      ],
      has_imaging: true,
      imaging_modality: 'ct',
      sampleImageUrl: '/samples/pe_ctpa.jpg',
      sampleImageName: 'pe_ctpa.jpg',
      sampleImageType: 'image/jpeg',
    },
  },
  {
    id: 'pneumothorax_cxr',
    title: 'Pneumothorax (Chest X-Ray)',
    sub: 'Sudden Chest Pain & Absent Sounds',
    icon: '🚨',
    hasImage: true,
    data: {
      age: 26,
      sex: 'male',
      duration: '45 minutes, sudden onset',
      symptoms: ['Sudden sharp unilateral chest pain', 'Severe shortness of breath', 'Tachycardia'],
      vitals: { hr: 122, bp: '102/68', spo2: 89, temp: 36.8, rr: 28 },
      history: 'Tall thin build, tobacco smoker',
      meds: 'None',
      notes: 'Absent breath sounds and hyperresonance over affected hemithorax.',
      labs: [],
      has_imaging: true,
      imaging_modality: 'chest_xray',
      sampleImageUrl: '/samples/pneumothorax_cxr.png',
      sampleImageName: 'pneumothorax_cxr.png',
      sampleImageType: 'image/png',
    },
  },
  {
    id: 'stroke_ct',
    title: 'Hemorrhagic Stroke (Head CT)',
    sub: 'Slurred Speech & Weakness',
    icon: '🧠',
    hasImage: true,
    data: {
      age: 68,
      sex: 'male',
      duration: '1 hour, sudden onset',
      symptoms: ['Sudden severe headache', 'Facial droop', 'Slurred speech', 'Left-sided weakness'],
      vitals: { hr: 92, bp: '198/110', spo2: 96, temp: 37.0, rr: 18 },
      history: 'Uncontrolled Hypertension, Atrial Fibrillation',
      meds: 'Warfarin 5mg',
      notes: 'GCS 13. Non-contrast Head CT attached.',
      labs: [
        { test: 'Platelets', value: 210, unit: '10^3/uL' },
        { test: 'Glucose', value: 148, unit: 'mg/dL' },
      ],
      has_imaging: true,
      imaging_modality: 'ct',
      sampleImageUrl: '/samples/stroke_ct_head.jpg',
      sampleImageName: 'stroke_ct_head.jpg',
      sampleImageType: 'image/jpeg',
    },
  },
];

export default function PresetsBar({ onSelectPreset }) {
  return (
    <div className="flex items-center gap-3 mb-6 flex-wrap">
      <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mr-1">
        <span className="relative flex h-2 w-2 mr-0.5">
          <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-rose-400 opacity-75" />
          <span className="relative inline-flex rounded-full h-2 w-2 bg-rose-600 dark:bg-rose-500" />
        </span>
        <Zap className="w-3.5 h-3.5 text-rose-700 dark:text-rose-400 fill-current" />
        <span>Sample Cases:</span>
      </div>
      {PRESETS.map((p) => (
        <button
          key={p.id}
          type="button"
          onClick={() => onSelectPreset(p.data)}
          className="group relative flex items-center gap-2.5 px-3.5 py-2 rounded-xl bg-white/90 dark:bg-slate-900/90 backdrop-blur-sm border border-slate-200 dark:border-slate-800 hover:border-rose-600 dark:hover:border-rose-500 hover:shadow-md hover:shadow-rose-950/10 shadow-xs transition-all duration-200 hover:-translate-y-0.5 active:translate-y-0"
        >
          <span className="text-base group-hover:scale-110 transition-transform duration-200">{p.icon}</span>
          <div className="text-left">
            <div className="flex items-center gap-1.5">
              <span className="text-xs font-bold text-slate-800 dark:text-slate-100 group-hover:text-rose-700 dark:group-hover:text-rose-400 transition-colors">
                {p.title}
              </span>
              {p.hasImage && (
                <span className="text-[9px] font-bold uppercase px-1.5 py-0.2 rounded bg-rose-100 dark:bg-rose-950/70 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-800">
                  IMG
                </span>
              )}
            </div>
            <div className="text-[10px] text-slate-500 dark:text-slate-400 font-medium">
              {p.sub}
            </div>
          </div>
        </button>
      ))}
    </div>
  );
}
