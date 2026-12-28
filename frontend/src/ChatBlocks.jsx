// Renders one agent reply as blocks (docs/api-contract.md "ChatReply và các khối", wireframe mục 7).
// No business logic here: the backend decides what each block says.

import React, { useState } from 'react';
import { Check, ChevronDown, Flag, Info, Paperclip } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { SOURCE_LABEL } from './api';
import { StepSummary } from './FlowView';

const TIER_DOT = { hot: 'bg-orange-500', warm: 'bg-yellow-400', cold: 'bg-slate-400' };
const TIER_TEXT = { hot: 'text-orange-600', warm: 'text-yellow-700', cold: 'text-slate-500' };
const BUTTON = {
  primary: 'bg-primary text-white border-primary hover:bg-primary/90',
  secondary: 'bg-background text-textMain border-border hover:bg-surface',
  danger: 'bg-pastel-red text-pastel-redText border-pastel-redText/30 hover:opacity-90',
};

const money = (vnd) => `${Math.round(vnd / 1_000_000).toLocaleString('vi-VN')} triệu`;

function Buttons({ buttons, chosen, busy, onPress }) {
  return (
    <div className="flex flex-wrap gap-2 mt-2">
      {buttons.map((b) => (
        <button
          key={b.value}
          disabled={Boolean(chosen) || busy}
          onClick={() => onPress(b.value)}
          className={`text-xs font-medium px-3 py-1.5 rounded border shadow-sm transition-colors disabled:opacity-50 ${BUTTON[b.style] || BUTTON.secondary} ${chosen === b.value ? 'ring-2 ring-primary/40' : ''}`}
        >
          {chosen === b.value ? `✓ ${b.label}` : b.label}
        </button>
      ))}
    </div>
  );
}

function Change({ row }) {
  return (
    <div>
      <span className="text-muted">{row.label}: </span>
      {row.old ? <span className="line-through text-muted mr-1">{row.old}</span> : null}
      {row.old ? <span className="text-muted mr-1">→</span> : null}
      <span className="font-medium">{row.new}</span>
    </div>
  );
}

function Citation({ c }) {
  return (
    <span className="relative inline-flex items-center group mr-1">
      <Paperclip size={13} className="text-muted cursor-help group-hover:text-primary" />
      <span className="absolute left-0 bottom-full mb-1 hidden group-hover:block w-60 p-2 bg-textMain text-background text-xs rounded shadow-lg z-30">
        "{c.quote}"<br />
        <span className="text-[10px] uppercase tracking-wider opacity-70">{c.date} · {SOURCE_LABEL[c.source] || c.source}</span>
      </span>
    </span>
  );
}

function WriteDetail({ block }) {
  return (
    <>
      <div className="space-y-0.5">{block.changes.map((r, i) => <Change key={i} row={r} />)}</div>
      {block.score && (
        <div className="mt-1">
          <span className="text-muted">Điểm: </span>
          {block.score.old != null && <span className="text-muted">{block.score.old} {block.score.tier_old} → </span>}
          <span className={`font-semibold ${TIER_TEXT[block.score.tier_new] || ''}`}>{block.score.new} {block.score.tier_new}</span>
          {block.score.main_reason && <span className="text-muted"> (lý do chính: {block.score.main_reason})</span>}
        </div>
      )}
      {(block.summary?.added?.length > 0 || block.summary?.replaced?.length > 0) && (
        <div className="mt-1 text-xs text-muted space-y-0.5">
          {block.summary.added.map((x, i) => <div key={`a${i}`}>Tóm tắt: + {x}</div>)}
          {block.summary.replaced.map((x, i) => (
            <div key={`r${i}`}>Tóm tắt: <span className="line-through">{x.old}</span> → <span className="text-textMain">{x.new}</span></div>
          ))}
        </div>
      )}
      {block.note && <div className="mt-1 text-xs text-muted italic">{block.note}</div>}
    </>
  );
}

// With a lead sentence (ADR-053) the write card folds to name + score chip; "Chi tiết" opens the rows.
function WriteBlock({ block, led, onOpenLead, card }) {
  const [open, setOpen] = useState(false);
  const name = (
    <button onClick={() => onOpenLead(block.lead_id)} className="text-primary hover:underline font-semibold">
      {block.lead_name} (#{block.lead_id})
    </button>
  );
  if (!led) {
    return (
      <div className={`${card} border-l-4 border-l-primary rounded-l-none`}>
        <div className="font-medium mb-1">{block.title}{' '}{name}</div>
        <WriteDetail block={block} />
      </div>
    );
  }
  return (
    <div className={`${card} border-l-4 border-l-primary rounded-l-none`}>
      <div className="flex flex-wrap items-center gap-2">
        {name}
        {block.score && (
          <span className={`text-xs font-semibold px-2 py-0.5 rounded bg-surface ${TIER_TEXT[block.score.tier_new] || ''}`}>
            {block.score.old != null ? `${block.score.old} ${block.score.tier_old} → ` : ''}{block.score.new} {block.score.tier_new}
          </span>
        )}
        {block.changes.length > 0 && <span className="text-xs text-muted">{block.changes.length} trường đổi</span>}
        <button onClick={() => setOpen(!open)} className="ml-auto text-xs text-muted hover:text-primary flex items-center gap-0.5">
          Chi tiết <ChevronDown size={13} className={`transition-transform ${open ? 'rotate-180' : ''}`} />
        </button>
      </div>
      {open && <div className="mt-2 pt-2 border-t border-border/60"><WriteDetail block={block} /></div>}
    </div>
  );
}

function Block({ block, state, busy, onPress, onOpenLead, led }) {
  const card = 'bg-background border border-border rounded-xl p-3 text-sm shadow-sm w-full';
  switch (block.kind) {
    case 'write':
      return <WriteBlock block={block} led={led} onOpenLead={onOpenLead} card={card} />;
    case 'answer':
      return (
        <div className={card}>
          <div className="prose dark:prose-invert prose-sm max-w-none prose-p:my-1"><ReactMarkdown remarkPlugins={[remarkGfm]}>{block.text}</ReactMarkdown></div>
          {block.citations?.length > 0 && <div className="mt-1">{block.citations.map((c, i) => <Citation key={i} c={c} />)}</div>}
        </div>
      );
    case 'lead_list':
      return (
        <div className={card}>
          <div className={led ? 'text-xs text-muted mb-1' : 'font-medium mb-1'}>{block.title}</div>
          {block.items.map((it) => (
            <button key={it.lead_id} onClick={() => onOpenLead(it.lead_id)} className="flex items-center gap-2 w-full text-left py-0.5 hover:text-primary">
              <span className={`w-2 h-2 rounded-full ${TIER_DOT[it.tier] || 'bg-gray-300'}`} />
              <span>{it.label}</span>
            </button>
          ))}
        </div>
      );
    case 'inventory':
      return (
        <div className={card}>
          <div className={led ? 'text-xs text-muted mb-1' : 'font-medium mb-1'}>Tồn kho {block.model}</div>
          {block.colors.map((c) => (
            <div key={c.color} className="flex items-center gap-2 py-0.5">
              <span className="w-3 h-3 rounded-full border border-border" style={{ backgroundColor: c.hex }} />
              <span className="flex-1">{c.color}</span>
              <span className="text-muted">{money(c.price)}</span>
              {c.stock_qty === 0
                ? <span className="text-xs bg-pastel-red text-pastel-redText px-2 rounded">hết hàng</span>
                : <span>còn {c.stock_qty}</span>}
            </div>
          ))}
        </div>
      );
    case 'promotions':
      return (
        <div className={card}>
          {block.items.length === 0 ? <div className="text-muted">Không có khuyến mại.</div> : block.items.map((p) => (
            <details key={p.id} className="py-1 border-b border-border/50 last:border-0">
              <summary className="cursor-pointer font-medium">{p.title}</summary>
              <div className="text-xs text-muted">Hiệu lực {p.valid_from} – {p.valid_to} · {p.models.join(', ')}</div>
              <div className="text-xs mt-1">{p.body_text}</div>
            </details>
          ))}
        </div>
      );
    case 'lead_snapshot': {
      const l = block.lead;
      return (
        <div className={card}>
          <button onClick={() => onOpenLead(l.id)} className="font-semibold text-primary hover:underline">{l.display_name} (#{l.id})</button>
          <span className={`ml-2 text-xs font-semibold ${TIER_TEXT[l.tier] || ''}`}>{l.score} {l.tier}</span>
          <div className="text-xs text-muted mt-1">
            {[l.contact.phone && `SĐT ${l.contact.phone}`, l.contact.zalo && `Zalo ${l.contact.zalo}`, l.contact.messenger && `Messenger ${l.contact.messenger}`].filter(Boolean).join(' · ')}
          </div>
          <div className="text-xs mt-1">Quan tâm: {l.interested_models.join(', ') || 'chưa rõ'}</div>
          {l.reasons.length > 0 && <ul className="text-xs mt-1 list-disc pl-4">{l.reasons.map((r, i) => <li key={i}>{r.text}</li>)}</ul>}
          {l.summary_md && <div className="prose dark:prose-invert prose-xs max-w-none mt-1 text-xs"><ReactMarkdown remarkPlugins={[remarkGfm]}>{l.summary_md}</ReactMarkdown></div>}
        </div>
      );
    }
    case 'confirm':
      return (
        <div className={`${card} border-primary/40`}>
          <div className="font-medium">{(state && block.done?.[state]) || block.title}</div>
          {block.details.map((r, i) => <Change key={i} row={r} />)}
          <Buttons buttons={block.buttons} chosen={state} busy={busy} onPress={(v) => onPress(block.action_id, v)} />
        </div>
      );
    case 'choose':
      return (
        <div className={`${card} border-primary/40`}>
          <div className="font-medium mb-2">{block.title}</div>
          <div className="space-y-2">
            {block.options.map((o) => (
              <div key={o.value} className="border border-border rounded-lg p-2">
                <div className="font-medium">
                  {o.label} {o.hidden && <span className="text-[10px] uppercase bg-surface border border-border px-1.5 rounded text-muted ml-1">Đang ẩn</span>}
                </div>
                <div className="text-xs text-muted">
                  {[o.contacts.phone && `SĐT ${o.contacts.phone}`, o.contacts.zalo && `Zalo ${o.contacts.zalo}`, o.contacts.messenger && `Messenger ${o.contacts.messenger}`].filter(Boolean).join(' · ') || 'chưa có kênh liên lạc'}
                </div>
                {o.summary_md && (
                  <details className="text-xs mt-1"><summary className="cursor-pointer text-primary">Tóm tắt</summary>
                    <div className="prose dark:prose-invert prose-xs max-w-none"><ReactMarkdown remarkPlugins={[remarkGfm]}>{o.summary_md}</ReactMarkdown></div>
                  </details>
                )}
                <Buttons buttons={o.buttons} chosen={state} busy={busy} onPress={(v) => onPress(block.action_id, v)} />
              </div>
            ))}
          </div>
          <Buttons buttons={block.buttons} chosen={state} busy={busy} onPress={(v) => onPress(block.action_id, v)} />
        </div>
      );
    case 'lead':
      return <div className="text-sm leading-relaxed px-1">{block.text}</div>;
    case 'hint':
      return <div className="flex items-start gap-1 text-xs text-muted"><Info size={13} className="mt-0.5 shrink-0" />{block.text}</div>;
    case 'notice': {
      const tone = block.level === 'error' ? 'bg-pastel-red border-pastel-redText/30 text-pastel-redText'
        : block.level === 'warn' ? 'bg-pastel-yellow border-pastel-yellowText/30 text-pastel-yellowText'
          : 'bg-background border-border text-textMain';
      return <div className={`border rounded-xl p-3 text-sm whitespace-pre-wrap shadow-sm w-full ${tone}`}>{block.text}</div>;
    }
    default:
      return null;
  }
}

export function AgentReply({ msg, busy, onPress, onUndo, onReport, onOpenLead, onShowFlow }) {
  const { reply } = msg;
  const [reporting, setReporting] = useState(false);
  const [reason, setReason] = useState('');
  if (!reply?.blocks) return <div className="text-sm text-muted">{msg.text}</div>;
  const led = reply.blocks.some((b) => b.kind === 'lead');
  return (
    <div className="flex flex-col gap-2 w-full max-w-[95%] group/reply">
      {reply.blocks.map((b, i) => (
        <Block key={i} block={b} state={msg.chosen?.[b.action_id]} busy={busy} onPress={onPress} onOpenLead={onOpenLead} led={led} />
      ))}
      {reply.degraded && <div className="text-[11px] text-muted italic">Trợ lý đang chạy chế độ dự phòng</div>}
      <StepSummary reply={reply} onShowFlow={onShowFlow} />
      <div className="flex items-center gap-3 ml-1">
        {reply.can_undo && (
          <button onClick={onUndo} disabled={msg.undone || busy} className="text-xs font-medium text-primary hover:underline disabled:text-muted disabled:no-underline">
            {msg.undone ? 'Đã hoàn tác' : 'Hoàn tác'}
          </button>
        )}
        {reply.message_id && (
          msg.reported ? (
            <span className="text-[11px] text-muted flex items-center gap-1"><Check size={12} />Đã báo sai</span>
          ) : (
            <button onClick={() => setReporting(!reporting)} className="text-[11px] text-muted hover:text-pastel-redText flex items-center gap-1 opacity-0 group-hover/reply:opacity-100 transition-opacity">
              <Flag size={12} />Báo sai
            </button>
          )
        )}
      </div>
      {reporting && !msg.reported && (
        <div className="flex gap-2 ml-1">
          <input value={reason} onChange={(e) => setReason(e.target.value)} maxLength={300} placeholder="Sai ở đâu? (tuỳ chọn)"
            className="flex-1 text-xs px-2 py-1 border border-border rounded focus:outline-none focus:border-primary" />
          <button onClick={() => { onReport(reason); setReporting(false); }} className="text-xs bg-primary text-white px-2 rounded">Gửi</button>
        </div>
      )}
    </div>
  );
}
