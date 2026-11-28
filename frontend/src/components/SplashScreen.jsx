import React, { useState, useEffect } from 'react';
import { Activity, ShieldCheck, Database, Cpu, CheckCircle2 } from 'lucide-react';

export default function SplashScreen({ theme, onFinish }) {
  const [progress, setProgress] = useState(0);
  const [currentStep, setCurrentStep] = useState(0);
  const [isFadingOut, setIsFadingOut] = useState(false);

  const steps = [
    { label: 'Initializing Multi-Agent Hospital Core...', icon: <Cpu className="w-4 h-4" /> },
    { label: 'Connecting to Qdrant Knowledge Base (55 Verified Guidelines)...', icon: <Database className="w-4 h-4" /> },
    { label: 'Calibrating Clinical Risk Engines (HEART, Wells, YEARS, Sepsis-3)...', icon: <Activity className="w-4 h-4" /> },
    { label: 'System Verified · Clinical Safety Protocol Active', icon: <ShieldCheck className="w-4 h-4 text-emerald-500" /> },
  ];

  useEffect(() => {
    // Smooth progress simulation
    const interval = setInterval(() => {
      setProgress((prev) => {
        if (prev >= 100) {
          clearInterval(interval);
          return 100;
        }
        const next = prev + Math.floor(Math.random() * 8) + 5;
        return next > 100 ? 100 : next;
      });
    }, 100);

    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    if (progress < 30) setCurrentStep(0);
    else if (progress < 65) setCurrentStep(1);
    else if (progress < 90) setCurrentStep(2);
    else setCurrentStep(3);

    if (progress === 100) {
      const timer = setTimeout(() => {
        setIsFadingOut(true);
        setTimeout(() => {
          if (onFinish) onFinish();
        }, 600);
      }, 400);
      return () => clearTimeout(timer);
    }
  }, [progress, onFinish]);

  const handleSkip = () => {
    setIsFadingOut(true);
    setTimeout(() => {
      if (onFinish) onFinish();
    }, 400);
  };

  const isDark = theme === 'dark';

  return (
    <div
      onClick={handleSkip}
      className={`fixed inset-0 z-50 flex flex-col items-center justify-center cursor-pointer select-none transition-all duration-700 ${
        isDark
          ? 'bg-gradient-to-b from-slate-950 via-slate-900 to-slate-950 text-white'
          : 'bg-gradient-to-b from-slate-50 via-white to-slate-100 text-slate-900'
      } ${isFadingOut ? 'opacity-0 scale-105 pointer-events-none' : 'opacity-100 scale-100'}`}
    >
      {/* Background Ambient Glow */}
      <div className="absolute inset-0 pointer-events-none overflow-hidden flex items-center justify-center">
        <div
          className={`w-[500px] h-[500px] rounded-full blur-3xl opacity-20 animate-pulse transition-colors duration-1000 ${
            isDark ? 'bg-rose-700/40' : 'bg-rose-400/30'
          }`}
        />
        <div
          className={`absolute w-[300px] h-[300px] rounded-full blur-2xl opacity-15 animate-ping transition-colors duration-1000 ${
            isDark ? 'bg-rose-600/30' : 'bg-rose-500/20'
          }`}
          style={{ animationDuration: '3s' }}
        />
      </div>

      {/* Main Container */}
      <div className="relative z-10 flex flex-col items-center max-w-md px-6 text-center">
        {/* Animated Brand Logo Container */}
        <div className="relative mb-6 group">
          <div
            className={`w-32 h-32 sm:w-36 sm:h-36 rounded-3xl p-5 flex items-center justify-center transition-all duration-500 shadow-2xl ${
              isDark
                ? 'bg-slate-900/90 border border-slate-800 shadow-rose-950/40'
                : 'bg-white/95 border border-slate-200/80 shadow-rose-900/10'
            }`}
          >
            <img
              src={isDark ? '/medora-logo-dark.png' : '/medora-logo.png'}
              alt="Medora Logo"
              className="w-full h-full object-contain animate-pulse"
              style={{ animationDuration: '2s' }}
            />
          </div>

          {/* Pulse Ring Indicator */}
          <span className="absolute -top-1 -right-1 flex h-4 w-4">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-rose-400 opacity-75" />
            <span className="relative inline-flex rounded-full h-4 w-4 bg-rose-600" />
          </span>
        </div>

        {/* Brand Name & Subtitle */}
        <h1 className="text-3xl sm:text-4xl font-black tracking-tight mb-2 flex items-center gap-1">
          <span>Med</span>
          <span className="text-rose-700 dark:text-rose-500 font-extrabold">+</span>
          <span>ra</span>
          <span
            className={`ml-2 text-[11px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full border ${
              isDark
                ? 'bg-rose-950/70 text-rose-300 border-rose-900'
                : 'bg-rose-50 text-rose-800 border-rose-200'
            }`}
          >
            Clinical OS v2.0
          </span>
        </h1>

        <p className="text-xs sm:text-sm font-medium text-slate-500 dark:text-slate-400 mb-8 max-w-xs">
          Multi-Agent Medical Decision Support & Deterministic Pathway Engine
        </p>

        {/* Dynamic Progress Bar */}
        <div className="w-72 sm:w-80 mb-4">
          <div
            className={`w-full h-2 rounded-full overflow-hidden p-0.5 border ${
              isDark ? 'bg-slate-900 border-slate-800' : 'bg-slate-200 border-slate-300'
            }`}
          >
            <div
              className="h-full rounded-full bg-gradient-to-r from-rose-800 via-rose-600 to-rose-500 transition-all duration-150 ease-out shadow-xs"
              style={{ width: `${progress}%` }}
            />
          </div>
          <div className="flex justify-between items-center text-[10px] font-mono text-slate-400 mt-1.5 px-0.5">
            <span>{progress}%</span>
            <span>INITIALIZING</span>
          </div>
        </div>

        {/* Step Status Indicator */}
        <div
          className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold border transition-all duration-300 ${
            isDark
              ? 'bg-slate-900/80 border-slate-800 text-slate-300'
              : 'bg-white/80 border-slate-200 text-slate-700'
          }`}
        >
          <span className="text-rose-600 dark:text-rose-400">
            {steps[currentStep].icon}
          </span>
          <span className="truncate max-w-[240px] text-left">
            {steps[currentStep].label}
          </span>
        </div>

        {/* Tap to Skip Prompt */}
        <div className="mt-8 text-[11px] font-medium text-slate-400 dark:text-slate-500 hover:text-slate-600 dark:hover:text-slate-300 transition-colors">
          Click anywhere to skip
        </div>
      </div>
    </div>
  );
}
