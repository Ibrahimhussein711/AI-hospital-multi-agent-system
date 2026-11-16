import React, { useState, useEffect } from 'react';

export default function SplashScreen({ theme, onFinish }) {
  const [isFadingOut, setIsFadingOut] = useState(false);
  const isDark = theme === 'dark';

  useEffect(() => {
    // Show splash for 2.2s then fade out smoothly into the dashboard
    const timer = setTimeout(() => {
      setIsFadingOut(true);
      setTimeout(() => {
        if (onFinish) onFinish();
      }, 700);
    }, 2200);

    return () => clearTimeout(timer);
  }, [onFinish]);

  const handleSkip = () => {
    setIsFadingOut(true);
    setTimeout(() => {
      if (onFinish) onFinish();
    }, 400);
  };

  return (
    <div
      onClick={handleSkip}
      className={`fixed inset-0 z-50 flex items-center justify-center cursor-pointer select-none transition-all duration-700 ease-in-out ${
        isDark ? 'bg-slate-950 text-white' : 'bg-white text-slate-900'
      } ${
        isFadingOut
          ? 'opacity-0 scale-105 pointer-events-none'
          : 'opacity-100 scale-100'
      }`}
    >
      <style>{`
        @keyframes medora-heartbeat {
          0% {
            transform: scale(0.95);
            opacity: 0.85;
            filter: drop-shadow(0 0 12px rgba(225, 29, 72, 0.2));
          }
          15% {
            transform: scale(1.05);
            opacity: 1;
            filter: drop-shadow(0 0 35px rgba(225, 29, 72, 0.65));
          }
          28% {
            transform: scale(0.98);
            opacity: 0.9;
            filter: drop-shadow(0 0 18px rgba(225, 29, 72, 0.3));
          }
          42% {
            transform: scale(1.08);
            opacity: 1;
            filter: drop-shadow(0 0 45px rgba(225, 29, 72, 0.75));
          }
          65% {
            transform: scale(0.95);
            opacity: 0.85;
            filter: drop-shadow(0 0 15px rgba(225, 29, 72, 0.25));
          }
          100% {
            transform: scale(0.95);
            opacity: 0.85;
            filter: drop-shadow(0 0 12px rgba(225, 29, 72, 0.2));
          }
        }
        @keyframes pulse-ring {
          0% {
            transform: scale(0.7);
            opacity: 0.5;
          }
          50% {
            transform: scale(1.25);
            opacity: 0.18;
          }
          100% {
            transform: scale(1.6);
            opacity: 0;
          }
        }
        .animate-medora-load {
          animation: medora-heartbeat 1.6s cubic-bezier(0.215, 0.61, 0.355, 1) infinite;
        }
        .animate-ring-expand {
          animation: pulse-ring 2s ease-out infinite;
        }
      `}</style>

      {/* Ambient Medical Glow */}
      <div className="absolute inset-0 pointer-events-none flex items-center justify-center overflow-hidden">
        <div
          className={`w-[450px] h-[450px] rounded-full blur-3xl transition-opacity duration-1000 ${
            isDark ? 'bg-rose-900/25 opacity-70' : 'bg-rose-500/15 opacity-80'
          } animate-pulse`}
          style={{ animationDuration: '2s' }}
        />
        {/* Expanding heartbeat ripple ring */}
        <div
          className={`absolute w-72 h-72 rounded-full border ${
            isDark ? 'border-rose-500/30' : 'border-rose-400/40'
          } animate-ring-expand pointer-events-none`}
        />
      </div>

      {/* Centered Logo with Loading Cardiac Pulse */}
      <div className="relative z-10 flex items-center justify-center p-4">
        <img
          src={isDark ? '/medora-logo-dark.png' : '/medora-logo.png'}
          alt="Medora Logo"
          className="w-56 sm:w-64 md:w-80 object-contain select-none animate-medora-load"
        />
      </div>
    </div>
  );
}
