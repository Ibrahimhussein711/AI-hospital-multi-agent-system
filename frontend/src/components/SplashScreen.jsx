import React, { useState, useEffect } from 'react';

export default function SplashScreen({ theme, onFinish }) {
  const [isFadingOut, setIsFadingOut] = useState(false);
  const isDark = theme === 'dark';

  useEffect(() => {
    // 2.0 seconds display then smooth fade-out
    const timer = setTimeout(() => {
      setIsFadingOut(true);
      setTimeout(() => {
        if (onFinish) onFinish();
      }, 450);
    }, 2000);

    return () => clearTimeout(timer);
  }, [onFinish]);

  const handleSkip = () => {
    setIsFadingOut(true);
    setTimeout(() => {
      if (onFinish) onFinish();
    }, 250);
  };

  return (
    <div
      onClick={handleSkip}
      className={`fixed inset-0 z-50 flex items-center justify-center cursor-pointer select-none transition-opacity duration-400 ease-out transform-gpu ${
        isDark ? 'bg-slate-950' : 'bg-white'
      } ${
        isFadingOut ? 'opacity-0 pointer-events-none' : 'opacity-100'
      }`}
    >
      <style>{`
        @keyframes medora-cardiac {
          0%, 100% {
            transform: scale3d(0.96, 0.96, 1);
          }
          14% {
            transform: scale3d(1.06, 1.06, 1);
          }
          28% {
            transform: scale3d(0.98, 0.98, 1);
          }
          42% {
            transform: scale3d(1.08, 1.08, 1);
          }
          62% {
            transform: scale3d(0.96, 0.96, 1);
          }
        }

        @keyframes aura-cardiac {
          0%, 100% {
            transform: scale3d(0.85, 0.85, 1);
            opacity: 0.3;
          }
          14% {
            transform: scale3d(1.2, 1.2, 1);
            opacity: 0.8;
          }
          28% {
            transform: scale3d(0.95, 0.95, 1);
            opacity: 0.4;
          }
          42% {
            transform: scale3d(1.3, 1.3, 1);
            opacity: 0.9;
          }
          62% {
            transform: scale3d(0.85, 0.85, 1);
            opacity: 0.3;
          }
        }

        @keyframes ripple-ring {
          0% {
            transform: scale3d(0.65, 0.65, 1);
            opacity: 0.55;
          }
          100% {
            transform: scale3d(1.55, 1.55, 1);
            opacity: 0;
          }
        }

        .animate-cardiac-logo {
          animation: medora-cardiac 1.5s cubic-bezier(0.22, 1, 0.36, 1) infinite;
          will-change: transform;
        }

        .animate-cardiac-aura {
          animation: aura-cardiac 1.5s cubic-bezier(0.22, 1, 0.36, 1) infinite;
          will-change: transform, opacity;
        }

        .animate-ripple-ring {
          animation: ripple-ring 1.8s ease-out infinite;
          will-change: transform, opacity;
        }
      `}</style>

      {/* Hardware-accelerated ambient glowing aura */}
      <div className="relative flex items-center justify-center pointer-events-none">
        {/* Soft radial pulse backdrop */}
        <div
          className={`absolute w-64 h-64 sm:w-80 sm:h-80 rounded-full blur-3xl transform-gpu animate-cardiac-aura pointer-events-none ${
            isDark ? 'bg-rose-600/35' : 'bg-rose-500/25'
          }`}
        />

        {/* Expanding heartbeat medical ripple */}
        <div
          className={`absolute w-72 h-72 rounded-full border transform-gpu animate-ripple-ring pointer-events-none ${
            isDark ? 'border-rose-500/30' : 'border-rose-400/40'
          }`}
        />

        {/* Center Logo with Pure GPU scale3d animation */}
        <div className="relative z-10 p-6 flex items-center justify-center">
          <img
            src={isDark ? '/medora-logo-dark.png' : '/medora-logo.png'}
            alt="Medora Logo"
            className="w-56 sm:w-64 md:w-80 object-contain select-none transform-gpu animate-cardiac-logo"
            loading="eager"
            decoding="sync"
          />
        </div>
      </div>
    </div>
  );
}
