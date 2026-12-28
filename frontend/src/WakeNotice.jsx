// Render's free plan sleeps after ~15 idle minutes; the first request then waits while it boots (wireframe mục 14).
// Ask /health on load (this also wakes the backend while the user reads the landing) and when the tab comes back
// after a long time away; show a notice only if it takes a while.

import React, { useEffect, useState } from 'react';
import { Loader2 } from 'lucide-react';
import { backendAwake } from './api';

const SHOW_AFTER_MS = 2500;
const RETRY_MS = 3000;
const GIVE_UP_MS = 120_000;
const AWAY_MS = 14 * 60_000; // back on the tab after this long: the backend may have slept

export default function WakeNotice() {
  const [state, setState] = useState('ok'); // ok | waking | down

  useEffect(() => {
    let stopped = false;
    let checking = false;
    let hiddenAt = null;

    const check = async () => {
      if (checking) return;
      checking = true;
      const began = Date.now();
      const show = setTimeout(() => !stopped && setState('waking'), SHOW_AFTER_MS);
      let awake = await backendAwake();
      while (!awake && !stopped && Date.now() - began < GIVE_UP_MS) {
        await new Promise((resolve) => setTimeout(resolve, RETRY_MS));
        awake = await backendAwake();
      }
      clearTimeout(show);
      if (!stopped) setState(awake ? 'ok' : 'down');
      checking = false;
    };

    const onVisibility = () => {
      if (document.hidden) hiddenAt = Date.now();
      else if (hiddenAt && Date.now() - hiddenAt >= AWAY_MS) check();
    };

    check();
    document.addEventListener('visibilitychange', onVisibility);
    return () => {
      stopped = true;
      document.removeEventListener('visibilitychange', onVisibility);
    };
  }, []);

  if (state === 'ok') return null;
  return (
    <div role="status" className="fixed top-3 left-1/2 -translate-x-1/2 z-[100] w-max max-w-3xl flex items-center gap-2 bg-background text-textMain border border-border rounded-lg shadow-lg px-4 py-2.5 text-sm">
      {state === 'waking' ? (
        <>
          <Loader2 size={16} className="animate-spin text-primary shrink-0" />
          Máy chủ đang khởi động lại (bản demo chạy qua Render). Vui lòng chờ khoảng 30–60 giây…
        </>
      ) : (
        <>
          Máy chủ chưa phản hồi.
          <button onClick={() => window.location.reload()} className="text-primary font-medium hover:underline">Tải lại trang</button>
        </>
      )}
    </div>
  );
}
