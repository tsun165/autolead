// First-login tour (ADR-044, wireframe mục 11): frontend only, 0 token, remembered on this browser.

import React, { useEffect, useState } from 'react';

const STEPS = [
  { target: 'lead-list', title: 'Danh sách khách', body: 'Mỗi thẻ là một khách, xếp theo điểm từ cao xuống. Bấm tên để xem lịch sử ghi chú.' },
  { target: 'lead-score', title: 'Điểm và lý do', body: 'Nút màu là Lead Score theo hạng hot / warm / cold. Mũi tên bên dưới mở "Vì sao nóng"; bấm kẹp giấy để xem câu gốc.' },
  { target: 'lead-filters', title: 'Tìm và lọc', body: 'Gõ tên hoặc mã khách (#12); bấm Hot / Warm / Cold để lọc theo hạng.' },
  { target: 'chat', title: 'Trợ lý AI', body: 'Kể về khách bằng lời tự nhiên như nhắn cho đồng nghiệp: trợ lý thêm khách, cập nhật ghi chú, chấm lại điểm. Hỏi cũng được.' },
  { target: 'chat-input', title: 'Ghi kênh liên lạc', body: 'Kênh đặt trong ngoặc vuông: SĐT [0912 345 678] · Zalo [..] · Messenger [..]; thiếu ngoặc thì tin bị chặn. Kênh được che trước khi gửi AI.' },
  { target: 'avatar', title: 'Xem lại hướng dẫn', body: 'Bấm avatar → "Xem lại hướng dẫn" để mở lại tour bất cứ lúc nào.' },
];

const KEY = 'tourDone';
export function tourSeen() {
  try { return localStorage.getItem(KEY) === '1'; } catch { return true; } // storage blocked: don't nag
}

const CARD_W = 320;
const GAP = 12;
const PAD = 6; // spotlight margin around the target

const findTarget = (step) => document.querySelector(`[data-tour="${step.target}"]`);

// Card beside the spotlight: right, else left, else below / above; kept inside the viewport.
function cardPosition(r) {
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const clampTop = (t) => Math.min(Math.max(t, GAP), vh - 200);
  if (r.right + GAP + CARD_W < vw) return { left: r.right + GAP, top: clampTop(r.top) };
  if (r.left - GAP - CARD_W > 0) return { left: r.left - GAP - CARD_W, top: clampTop(r.top) };
  const left = Math.min(Math.max(r.left, GAP), vw - CARD_W - GAP);
  if (r.bottom + 200 < vh) return { left, top: r.bottom + GAP };
  return { left, top: Math.max(r.top - 200, GAP) };
}

export default function Tour({ onClose }) {
  const [steps, setSteps] = useState([]);
  const [i, setI] = useState(0);
  const [rect, setRect] = useState(null);
  const step = steps[i];

  // After the first commit (the chat may have just opened): drop steps whose element isn't on screen,
  // e.g. the score of the first card when the lead list is empty.
  useEffect(() => setSteps(STEPS.filter(findTarget)), []);

  const close = () => {
    try { localStorage.setItem(KEY, '1'); } catch { /* storage blocked */ }
    onClose();
  };

  // Follow the target every frame: the chat slides in and the layout shifts while the tour is open.
  useEffect(() => {
    if (!step) return;
    findTarget(step)?.scrollIntoView({ block: 'nearest' });
    let frame;
    const track = () => {
      const r = findTarget(step)?.getBoundingClientRect();
      if (r) setRect((old) => (old && old.top === r.top && old.left === r.left && old.width === r.width && old.height === r.height ? old : r));
      frame = requestAnimationFrame(track);
    };
    track();
    return () => cancelAnimationFrame(frame);
  }, [step]);

  useEffect(() => {
    const onKey = (e) => { if (e.key === 'Escape') close(); };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  });

  if (!step || !rect) return null;
  const last = i === steps.length - 1;

  return (
    <div className="fixed inset-0 z-[100]" role="dialog" aria-modal="true" aria-label="Hướng dẫn sử dụng">
      {/* Spotlight: a hole in the dim layer; the outer div swallows clicks on the app. */}
      <div
        className="absolute rounded-xl ring-2 ring-primary pointer-events-none transition-all duration-200"
        style={{
          top: rect.top - PAD, left: rect.left - PAD, width: rect.width + PAD * 2, height: rect.height + PAD * 2,
          boxShadow: '0 0 0 9999px rgba(0, 0, 0, 0.55)',
        }}
      />
      <div
        className="absolute bg-background border border-border rounded-xl shadow-lg p-4 transition-all duration-200"
        style={{ width: CARD_W, ...cardPosition(rect) }}
      >
        <div className="text-xs text-muted mb-1">{i + 1} / {steps.length}</div>
        <div className="font-semibold text-textMain mb-1">{step.title}</div>
        <p className="text-sm text-textMain leading-relaxed mb-4">{step.body}</p>
        <div className="flex items-center gap-2">
          <button onClick={close} className="text-sm text-muted hover:text-textMain mr-auto">Bỏ qua</button>
          {i > 0 && (
            <button onClick={() => setI(i - 1)} className="px-3 py-1.5 text-sm border border-border rounded-lg hover:bg-surface">Trước</button>
          )}
          <button
            onClick={() => (last ? close() : setI(i + 1))}
            className="px-3 py-1.5 text-sm bg-primary text-white rounded-lg font-medium"
            autoFocus
          >
            {last ? 'Xong' : 'Tiếp'}
          </button>
        </div>
      </div>
    </div>
  );
}
