import React, { useState } from 'react';
import { Moon, Sun } from 'lucide-react';

// Light / dark switch (app sidebar, landing page); the choice is remembered on this browser.
export default function ThemeToggle({ className = 'text-white/60 hover:bg-white/10 hover:text-white' }) {
  const [dark, setDark] = useState(() => document.documentElement.classList.contains('dark'));
  const toggle = () => {
    const next = !dark;
    document.documentElement.classList.toggle('dark', next);
    try { localStorage.setItem('theme', next ? 'dark' : 'light'); } catch { /* storage blocked */ }
    setDark(next);
  };
  const label = dark ? 'Chuyển sang giao diện sáng' : 'Chuyển sang giao diện tối';
  return (
    <button onClick={toggle} className={`p-2 rounded-lg transition-colors ${className}`} title={label} aria-label={label}>
      {dark ? <Sun size={18} /> : <Moon size={18} />}
    </button>
  );
}
