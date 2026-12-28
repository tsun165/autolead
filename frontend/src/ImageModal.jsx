// Read a chat screenshot (ADR-043, ADR-049, wireframe mục 13): code splits the bubbles and tells who spoke, a VLM copies
// the text; the consultant reviews every line and picks the lead before anything is written. "Gửi vào chat" sends the
// transcript as one chat message (source = image): the agent, the citation check, the barem and undo work as for chat.

import React, { useEffect, useRef, useState } from 'react';
import { AlertTriangle, ArrowLeftRight, ImagePlus, Loader2, Plus, ScanText, Send, Trash2, X } from 'lucide-react';
import { readChatImage } from './api';

const MAX_CHARS = 2000; // the chat's own limit (config chat_max_chars)
const SPEAKER = {
  KH: { label: 'KH', name: 'Khách', tone: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300', box: '#0ca678' },
  TVV: { label: 'TVV', name: 'Tư vấn viên', tone: 'bg-orange-100 text-orange-800 dark:bg-orange-950 dark:text-orange-300', box: '#e8590c' },
};
const HAS_DIGITS = /\d{3}[\s.-]?\d{3}/; // looks like (part of) a phone number

function transcriptMessage(app, lines, leadId) {
  const head = `${leadId ? `#${leadId} ` : ''}Đoạn chat ${app} (ảnh chụp, TVV = tư vấn viên, KH = khách):`;
  return [head, ...lines.filter((l) => l.text.trim()).map((l) => `${l.speaker}: ${l.text.trim()}`)].join('\n');
}

export default function ImageModal({ leads, model, onClose, onSend }) {
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState('');
  const [result, setResult] = useState(null); // {app, size, lines, bubbles, ms, model}
  const [lines, setLines] = useState([]);
  const [leadId, setLeadId] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [hover, setHover] = useState(null);
  const input = useRef(null);

  function pick(f) {
    if (!f) return;
    if (!f.type.startsWith('image/')) { setError('Chỉ nhận ảnh PNG, JPG hoặc WEBP.'); return; }
    setError('');
    setResult(null);
    setLines([]);
    setFile(f);
    setPreview(URL.createObjectURL(f));
  }

  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);
  useEffect(() => {  // paste a screenshot straight from the clipboard
    const onPaste = (e) => {
      const item = [...(e.clipboardData?.items || [])].find((i) => i.type.startsWith('image/'));
      if (item && !result && !busy) pick(item.getAsFile());
    };
    window.addEventListener('paste', onPaste);
    return () => window.removeEventListener('paste', onPaste);
  });

  const read = async () => {
    setBusy(true);
    setError('');
    try {
      const out = await readChatImage(file);
      setResult(out);
      setLines(out.lines.map((l, i) => ({ ...l, key: i })));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const update = (key, patch) => setLines((ls) => ls.map((l) => (l.key === key ? { ...l, ...patch } : l)));
  const remove = (key) => setLines((ls) => ls.filter((l) => l.key !== key));
  const add = () => setLines((ls) => [...ls, { key: Date.now(), speaker: 'KH', text: '', kind: 'text', box: null }]);
  const message = result ? transcriptMessage(result.app, lines, leadId) : '';
  const tooLong = message.length > MAX_CHARS;
  const empty = !lines.some((l) => l.text.trim());
  const withDigits = lines.filter((l) => HAS_DIGITS.test(l.text)).length;
  const sortedLeads = [...(leads || [])].sort((a, b) => `${a.title} ${a.name}`.localeCompare(`${b.title} ${b.name}`, 'vi'));

  return (
    <div className="fixed inset-0 z-50 bg-black/40 flex items-center justify-center p-4" onClick={onClose}>
      <div className="bg-background border border-border rounded-2xl shadow-2xl w-full max-w-5xl max-h-[92vh] flex flex-col overflow-hidden"
        onClick={(e) => e.stopPropagation()} role="dialog" aria-label="Đọc ảnh chụp đoạn chat">
        <div className="flex items-center gap-3 px-5 py-3 border-b border-border">
          <ScanText size={18} className="text-primary" />
          <div>
            <div className="font-semibold text-sm">Đọc ảnh chụp đoạn chat</div>
            <div className="text-[11px] text-muted">Zalo / Messenger giao diện sáng · VLM {result?.model || model || ''} đọc trên máy chủ · ảnh không được lưu</div>
          </div>
          <button onClick={onClose} className="ml-auto p-1 rounded hover:bg-surface" aria-label="Đóng"><X size={18} /></button>
        </div>

        {/* steps */}
        <div className="flex items-center gap-2 px-5 py-2 border-b border-border text-xs text-muted">
          {['Chọn ảnh', 'Đọc ảnh', 'Duyệt & chọn khách', 'Gửi vào chat'].map((s, i) => {
            const at = !preview ? 0 : !result ? 1 : 2;
            return (
              <React.Fragment key={s}>
                {i > 0 && <span className="text-border">—</span>}
                <span className={`flex items-center gap-1.5 ${i === at ? 'text-textMain font-semibold' : i < at ? 'text-emerald-600' : ''}`}>
                  <span className={`w-5 h-5 rounded-full flex items-center justify-center text-[10px] ${i === at ? 'bg-primary text-white' : i < at ? 'bg-emerald-500 text-white' : 'bg-surface'}`}>{i + 1}</span>{s}
                </span>
              </React.Fragment>
            );
          })}
        </div>

        <div className="flex-1 min-h-0 overflow-y-auto p-5">
          {!preview ? (
            <button onClick={() => input.current?.click()}
              onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); pick(e.dataTransfer.files?.[0]); }}
              className="w-full border-2 border-dashed border-border rounded-xl py-16 flex flex-col items-center gap-3 text-muted hover:border-primary hover:text-primary transition-colors">
              <ImagePlus size={36} />
              <div className="text-sm font-medium text-textMain">Kéo thả, bấm để chọn, hoặc dán (Ctrl+V) ảnh chụp đoạn chat</div>
              <div className="text-xs">Code tách bong bóng và nhận ai nói (TVV bên phải, khách bên trái); VLM chỉ chép chữ. Bạn duyệt từng dòng trước khi ghi.</div>
            </button>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] gap-5">
              {/* the screenshot, with the bubbles code found */}
              <div>
                <div className="relative rounded-lg overflow-hidden border border-border bg-surface">
                  <img src={preview} alt="Ảnh chụp đoạn chat" className="w-full block" />
                  {result && lines.filter((l) => l.box).map((l, i) => {
                    const [x0, y0, x1, y1] = l.box;
                    const [w, h] = result.size;
                    return (
                      <div key={l.key} className="absolute rounded-md transition-all pointer-events-none"
                        style={{ left: `${(x0 / w) * 100}%`, top: `${(y0 / h) * 100}%`, width: `${((x1 - x0) / w) * 100}%`, height: `${((y1 - y0) / h) * 100}%`,
                          border: `${hover === l.key ? 3 : 2}px solid ${SPEAKER[l.speaker].box}`, background: hover === l.key ? 'rgba(250,204,21,0.25)' : 'transparent' }}>
                        <span className="absolute -top-2 -left-2 text-[10px] font-bold text-white rounded px-1" style={{ background: SPEAKER[l.speaker].box }}>{i + 1}</span>
                      </div>
                    );
                  })}
                  {busy && (
                    <div className="absolute inset-0 bg-background/70 flex flex-col items-center justify-center gap-2 text-sm">
                      <Loader2 className="animate-spin text-primary" size={28} />
                      Đang tách bong bóng và đọc chữ…
                      <span className="text-xs text-muted">Vintern trên GPU tích hợp mất khoảng 15 giây mỗi ảnh</span>
                    </div>
                  )}
                </div>
                <div className="flex items-center gap-2 mt-2 text-xs">
                  <button onClick={() => input.current?.click()} disabled={busy} className="border border-border rounded px-2 py-1 hover:bg-surface disabled:opacity-50">Chọn ảnh khác</button>
                  {result && <span className="text-muted">{result.app} · {result.bubbles} bong bóng · {(result.ms / 1000).toFixed(1).replace('.', ',')} s</span>}
                </div>
              </div>

              {/* the transcript the consultant reviews */}
              <div className="min-w-0">
                {!result ? (
                  <div className="h-full flex flex-col items-center justify-center gap-3 text-center py-10">
                    <div className="text-sm text-muted max-w-sm">Bấm đọc ảnh để tách bong bóng và chép chữ. Chưa có gì được ghi.</div>
                    <button onClick={read} disabled={busy} className="flex items-center gap-2 bg-primary text-white rounded-lg px-5 py-2.5 text-sm font-semibold hover:bg-primary/90 disabled:opacity-60">
                      {busy ? <Loader2 size={16} className="animate-spin" /> : <ScanText size={16} />}Đọc ảnh
                    </button>
                  </div>
                ) : (
                  <>
                    <div className="flex items-center justify-between mb-2">
                      <div className="text-sm font-semibold">Duyệt từng dòng <span className="text-muted font-normal text-xs">— sửa chữ VLM đọc sai, đổi người nói nếu nhầm</span></div>
                    </div>
                    <ol className="space-y-1.5">
                      {lines.map((l, i) => (
                        <li key={l.key} onMouseEnter={() => setHover(l.key)} onMouseLeave={() => setHover(null)}
                          className={`flex items-start gap-2 rounded-lg border px-2 py-1.5 ${hover === l.key ? 'border-yellow-400 bg-yellow-50 dark:bg-yellow-950/30' : 'border-border'}`}>
                          <span className="text-[11px] text-muted tabular-nums w-4 pt-1.5 text-right">{i + 1}</span>
                          <button onClick={() => update(l.key, { speaker: l.speaker === 'KH' ? 'TVV' : 'KH' })} title={`${SPEAKER[l.speaker].name} — bấm để đổi`}
                            className={`shrink-0 mt-0.5 flex items-center gap-1 text-[11px] font-bold rounded px-1.5 py-1 ${SPEAKER[l.speaker].tone}`}>
                            {SPEAKER[l.speaker].label}<ArrowLeftRight size={10} />
                          </button>
                          <div className="flex-1 min-w-0">
                            <textarea value={l.text} onChange={(e) => update(l.key, { text: e.target.value })} rows={Math.min(4, Math.max(1, Math.ceil(l.text.length / 60)))}
                              className="w-full text-sm bg-transparent resize-none focus:outline-none focus:ring-1 focus:ring-primary rounded px-1 py-0.5" />
                            {HAS_DIGITS.test(l.text) && (
                              <div className="text-[11px] text-amber-700 dark:text-amber-400 flex items-center gap-1"><AlertTriangle size={11} />Có số: sẽ được che trước khi gửi AI, không lưu thành kênh liên lạc</div>
                            )}
                          </div>
                          <button onClick={() => remove(l.key)} className="p-1 text-muted hover:text-red-600" aria-label={`Xoá dòng ${i + 1}`}><Trash2 size={14} /></button>
                        </li>
                      ))}
                    </ol>
                    <button onClick={add} className="mt-2 flex items-center gap-1 text-xs text-primary hover:underline"><Plus size={12} />Thêm dòng</button>

                    <div className="mt-4 rounded-lg border border-border p-3 bg-surface/40">
                      <label className="text-xs font-semibold" htmlFor="image-lead">Ghi cho khách nào?</label>
                      <select id="image-lead" value={leadId} onChange={(e) => setLeadId(e.target.value)}
                        className="mt-1 w-full text-sm bg-background border border-border rounded-md px-2 py-1.5">
                        <option value="">Để trợ lý tìm theo tên trong đoạn chat (hỏi lại nếu không rõ)</option>
                        {sortedLeads.map((ld) => <option key={ld.id} value={ld.id}>{`${ld.title ? `${ld.title} ` : ''}${ld.name} · #${ld.id}`}</option>)}
                      </select>
                      {withDigits > 0 && (
                        <div className="text-[11px] text-muted mt-2">Muốn lưu SĐT của khách: gửi riêng một tin chat dạng <code>SĐT [0912 345 678]</code>.</div>
                      )}
                    </div>
                  </>
                )}
                {error && <div className="mt-3 text-sm text-red-600 flex items-start gap-1.5"><AlertTriangle size={14} className="mt-0.5 shrink-0" />{error}</div>}
              </div>
            </div>
          )}
          <input ref={input} type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={(e) => { pick(e.target.files?.[0]); e.target.value = ''; }} />
          {!preview && error && <div className="mt-3 text-sm text-red-600">{error}</div>}
        </div>

        <div className="flex items-center gap-3 px-5 py-3 border-t border-border">
          <span className={`text-[11px] tabular-nums ${tooLong ? 'text-red-600 font-semibold' : 'text-muted'}`}>
            {result ? `${message.length.toLocaleString('vi-VN')} / ${MAX_CHARS.toLocaleString('vi-VN')} ký tự` : ''}
            {tooLong && ' — xoá bớt dòng không cần'}
          </span>
          <span className="text-[11px] text-muted hidden md:inline">Gửi vào chat: trợ lý trích tín hiệu, code kiểm trích dẫn và chấm điểm; có hoàn tác.</span>
          <button onClick={onClose} className="ml-auto text-sm px-3 py-2 rounded-lg hover:bg-surface">Huỷ</button>
          <button onClick={() => onSend(message)} disabled={!result || empty || tooLong}
            className="flex items-center gap-2 bg-primary text-white rounded-lg px-4 py-2 text-sm font-semibold hover:bg-primary/90 disabled:opacity-50">
            <Send size={14} />Gửi vào chat
          </button>
        </div>
      </div>
    </div>
  );
}
