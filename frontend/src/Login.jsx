import React, { useEffect, useRef, useState } from 'react';
import { LogOut, Compass } from 'lucide-react';
import { supabase, LOGIN_EMAIL, LOGIN_PASSWORD } from './auth';
import Landing from './Landing';
import logoSymbol from './assets/autolead-symbol.svg';

// Avatar at the bottom of the nav bar; a click opens the account menu (replay tour; with login on, also sign out).
export function AccountMenu({ onReplayTour }) {
  const [open, setOpen] = useState(false);
  const [email, setEmail] = useState('');
  const box = useRef(null);

  useEffect(() => {
    if (!open) return;
    supabase?.auth.getSession().then(({ data }) => setEmail(data.session?.user?.email || ''));
    const close = (e) => { if (box.current && !box.current.contains(e.target)) setOpen(false); };
    document.addEventListener('mousedown', close);
    return () => document.removeEventListener('mousedown', close);
  }, [open]);

  const avatar = 'w-10 h-10 rounded-full bg-white/20 text-white flex items-center justify-center font-bold text-sm';

  return (
    <div ref={box} data-tour="avatar" className="relative">
      <button onClick={() => setOpen((v) => !v)} className={`${avatar} hover:bg-white/30`} title="Tài khoản">S</button>
      {open && (
        <div className="absolute left-14 bottom-0 w-56 bg-background border border-border rounded-xl shadow-lg p-3 z-50 space-y-2">
          {supabase && (
            <>
              <div className="text-xs text-muted">Đang đăng nhập</div>
              <div className="text-sm font-medium text-textMain truncate mb-1" title={email}>{email || '…'}</div>
            </>
          )}
          <button
            onClick={() => { setOpen(false); onReplayTour(); }}
            className="w-full flex items-center justify-center gap-2 border border-border rounded-lg py-2 text-sm hover:bg-surface"
          >
            <Compass size={16} /> Xem lại hướng dẫn
          </button>
          {supabase && (
            <button
              onClick={() => supabase.auth.signOut()}
              className="w-full flex items-center justify-center gap-2 border border-border rounded-lg py-2 text-sm hover:bg-surface"
            >
              <LogOut size={16} /> Đăng xuất
            </button>
          )}
        </div>
      )}
    </div>
  );
}

// Logged out: landing page (ADR-044) → login form → app. With a Supabase session (ADR-031) the app shows
// straight away. Auth off (local dev): landing → app, remembered for this tab.
export default function AuthGate({ children }) {
  const [entered, setEntered] = useState(() => {
    try { return !supabase && sessionStorage.getItem('landingSeen') === '1'; } catch { return false; }
  });
  const [session, setSession] = useState(undefined); // undefined = still checking
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!supabase) return;
    supabase.auth.getSession().then(({ data }) => setSession(data.session));
    const { data } = supabase.auth.onAuthStateChange((_event, s) => setSession(s));
    return () => data.subscription.unsubscribe();
  }, []);

  const enter = () => {
    if (!supabase) try { sessionStorage.setItem('landingSeen', '1'); } catch { /* storage blocked */ }
    setEntered(true);
  };

  if (supabase && session === undefined) return null;
  if (session) return children;
  if (!entered) return <Landing onStart={enter} />;
  if (!supabase) return children;

  // The build's demo account (ADR-031, 11/10): one button, the credentials are never shown.
  const demo = Boolean(LOGIN_EMAIL && LOGIN_PASSWORD);

  const signIn = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const { error: err } = await supabase.auth.signInWithPassword(
      demo ? { email: LOGIN_EMAIL, password: LOGIN_PASSWORD } : { email, password },
    );
    if (err) setError(demo ? 'Chưa vào được bản demo, thử lại sau.' : 'Sai email hoặc mật khẩu.');
    setBusy(false);
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-surface">
      <form onSubmit={signIn} className="w-80 bg-background border border-border rounded-xl p-6 shadow-sm space-y-4">
        <div className="text-center">
          <img src={logoSymbol} alt="" className="w-14 mx-auto mb-2" />
          <div className="text-xl font-semibold text-primary">AutoLead</div>
          <div className="text-sm text-muted">{demo ? 'Tài khoản demo dùng chung — dữ liệu khách là mock' : 'Đăng nhập để tiếp tục'}</div>
        </div>
        {!demo && (<>
        <input
          type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Email" required
          className="w-full border border-border rounded-lg px-3 py-2 text-sm"
        />
        <input
          type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Mật khẩu" required
          className="w-full border border-border rounded-lg px-3 py-2 text-sm"
        />
        </>)}
        {error && <div className="text-sm text-red-600">{error}</div>}
        <button type="submit" disabled={busy} className="w-full bg-primary text-white rounded-lg py-2 text-sm font-medium disabled:opacity-60">
          {busy ? 'Đang đăng nhập…' : demo ? 'Dùng thử bản demo' : 'Đăng nhập'}
        </button>
        <button type="button" onClick={() => setEntered(false)} className="w-full text-xs text-muted hover:text-primary">
          ← Về trang giới thiệu
        </button>
      </form>
    </div>
  );
}
