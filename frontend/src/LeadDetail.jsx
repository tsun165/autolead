// Lead detail overlay (US-13, wireframe mục 6): floats over the list, which blurs; the chat stays usable.

import React, { useEffect, useState } from 'react';
import { Check, MessageSquare, Paperclip, X } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { SOURCE_LABEL, fetchLead, fetchTimeline } from './api';

const FILTERS = {
  all: { label: 'Tất cả', kinds: null },
  note: { label: 'Ghi chú', kinds: ['note'] },
  milestone: { label: 'Mốc', kinds: ['milestone'] },
  change: { label: 'Thay đổi', kinds: ['field', 'contact', 'summary', 'visibility'] },
  tier: { label: 'Hạng', kinds: ['tier'] },
};
const TIER = { hot: 'bg-orange-500 text-white', warm: 'bg-yellow-400 text-yellow-900', cold: 'bg-slate-400 text-white' };

const day = (iso) => {
  const [y, m, d] = iso.split('-');
  return y === String(new Date().getFullYear()) ? `${d}/${m}` : `${d}/${m}/${y}`;
};

export default function LeadDetail({ leadId, version, onClose, onChat }) {
  const [lead, setLead] = useState(null);
  const [items, setItems] = useState([]);
  const [filter, setFilter] = useState('all');
  const [showUndone, setShowUndone] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    Promise.all([fetchLead(leadId), fetchTimeline(leadId, showUndone)])
      .then(([l, t]) => { setLead(l); setItems(t); setError(null); })
      .catch((e) => setError(e.message));
  }, [leadId, showUndone, version]);

  useEffect(() => {
    const onKey = (e) => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  const shown = items.filter((x) => !FILTERS[filter].kinds || FILTERS[filter].kinds.includes(x.kind));

  return (
    <div className="absolute inset-0 z-40 flex items-start justify-center p-6 backdrop-blur-sm bg-black/10" onClick={onClose}>
      <div className="bg-background rounded-2xl shadow-2xl w-[72%] max-h-full flex flex-col overflow-hidden" onClick={(e) => e.stopPropagation()}>
        {error && <div className="p-6 text-pastel-redText">Không tải được khách ({error})</div>}
        {lead && (
          <>
            <div className="p-5 border-b border-border flex items-start gap-4">
              <div className="flex-1">
                <div className="text-lg font-bold flex items-center gap-2 flex-wrap">
                  {lead.title} {lead.name} <span className="text-muted font-normal text-sm">#{lead.id}</span>
                  {lead.tag && <span className="text-[10px] px-2 py-0.5 rounded uppercase border bg-surface border-border text-muted">{lead.tag}</span>}
                  {lead.hidden && <span className="text-[10px] px-2 py-0.5 rounded uppercase border bg-surface border-border text-muted">Đang ẩn</span>}
                  {lead.pendingProcessing && <span className="text-[10px] px-2 py-0.5 rounded border bg-surface border-border text-muted">chờ xử lý</span>}
                </div>
                {lead.channels.full_name && <div className="text-sm mt-1">Họ tên: {lead.channels.full_name}</div>}
                <div className="text-sm text-muted mt-1">
                  {[lead.channels.phone && `SĐT ${lead.channels.phone}`, lead.channels.zalo && `Zalo ${lead.channels.zalo}`, lead.channels.messenger && `Messenger ${lead.channels.messenger}`].filter(Boolean).join(' · ') || 'Chưa có kênh liên lạc'}
                </div>
                <div className="text-sm mt-1">Quan tâm: {lead.carModel} · Liên lạc gần nhất: {lead.lastContactDate}</div>
              </div>
              <div className={`w-12 h-12 rounded-full font-bold text-lg flex items-center justify-center ${TIER[lead.rank] || 'bg-gray-200'}`} title={`${lead.score} điểm · hạng ${lead.rank}`}>{lead.score}</div>
              <button onClick={() => onChat(lead)} className="text-xs font-medium text-primary border border-primary rounded px-3 py-2 hover:bg-primary/5 flex items-center gap-1">
                <MessageSquare size={14} />Chat về khách này
              </button>
              <button onClick={onClose} className="p-1 text-muted hover:text-textMain" aria-label="Đóng"><X size={20} /></button>
            </div>

            <div className="flex gap-8 p-5 border-b border-border">
              <div className="flex-1">
                <div className="text-[10px] font-bold uppercase tracking-widest text-muted mb-2">Vì sao nóng</div>
                {lead.reasons.length ? lead.reasons.map((r, i) => (
                  <div key={i} className="flex items-start gap-2 text-sm py-0.5">
                    <Check size={15} className="text-pastel-greenText shrink-0 mt-0.5" />
                    <span className="flex-1">{r.text}</span>
                    <span className="relative group">
                      <Paperclip size={14} className="text-muted cursor-help" />
                      <span className="absolute right-0 bottom-full mb-1 hidden group-hover:block w-56 p-2 bg-textMain text-background text-xs rounded shadow-lg z-50">"{r.rawText}"<br />{r.date} · {r.source}</span>
                    </span>
                  </div>
                )) : <div className="text-sm text-muted italic">Chưa rõ</div>}
              </div>
              <div className="flex-1">
                <div className="text-[10px] font-bold uppercase tracking-widest text-muted mb-2">Hồ sơ ngoài lề</div>
                {lead.summary_md ? (
                  <div className="prose dark:prose-invert prose-sm max-w-none prose-headings:text-[10px] prose-headings:uppercase prose-headings:tracking-widest prose-headings:mt-3 prose-headings:mb-1">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>{lead.summary_md}</ReactMarkdown>
                  </div>
                ) : <div className="text-sm text-muted italic">Chưa có ghi chép</div>}
              </div>
            </div>

            <div className="px-5 pt-4 pb-2 flex items-center gap-2 flex-wrap">
              <div className="text-[10px] font-bold uppercase tracking-widest text-muted mr-2">Timeline</div>
              {Object.entries(FILTERS).map(([key, f]) => (
                <button key={key} onClick={() => setFilter(key)} className={`text-xs px-2.5 py-1 rounded-full border ${filter === key ? 'bg-primary text-white border-primary' : 'bg-surface border-border'}`}>{f.label}</button>
              ))}
              <label className="ml-auto text-xs text-muted flex items-center gap-1 cursor-pointer">
                <input type="checkbox" checked={showUndone} onChange={(e) => setShowUndone(e.target.checked)} />Hiện mục đã hoàn tác
              </label>
            </div>
            <div className="flex-1 overflow-auto px-5 pb-5">
              {shown.length === 0 && <div className="text-sm text-muted italic py-4">Chưa có mục nào</div>}
              {shown.map((x, i) => (
                <div key={i} className={`flex items-start gap-3 py-1.5 text-sm border-b border-border/40 ${x.undone ? 'opacity-50' : ''}`}>
                  <span className="w-12 text-muted shrink-0">{day(x.at)}</span>
                  <span className="w-16 text-muted shrink-0 text-xs pt-0.5">{SOURCE_LABEL[x.source] || x.source}</span>
                  <span className={`flex-1 ${x.undone ? 'line-through' : ''}`}>{x.title}</span>
                  {/* Like "Vì sao nóng": the quote sits behind a paperclip at the end of the row. */}
                  <span className="relative group w-4 shrink-0 pt-0.5">
                    {x.quote && (
                      <>
                        <Paperclip size={14} className="text-muted cursor-help" />
                        <span className={`absolute right-0 ${i < 2 ? 'top-full mt-1' : 'bottom-full mb-1'} hidden group-hover:block w-96 p-2 bg-textMain text-background text-xs rounded shadow-lg z-50`}>"{x.quote}"<br />{day(x.at)} · {SOURCE_LABEL[x.source] || x.source}</span>
                      </>
                    )}
                  </span>
                </div>
              ))}
            </div>
          </>
        )}
      </div>
    </div>
  );
}
