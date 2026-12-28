// The flow of one chat turn (ADR-047, wireframe mục 12, proposal flow-detail): (a) the step list under a reply,
// (b) the "Luồng AI" panel — one view: the turn as a flow of cards, each holding what the step read, decided, returned.
// Steps come from the backend as they happen (SSE `step`) and are kept on the reply (`steps`, `timing`).

import React, { useContext, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle, ArrowRight, Check, ChevronDown, ChevronLeft, ChevronRight, Cpu, FastForward, ListOrdered, Loader2, Play,
  Square, StepForward, Workflow, X, XCircle,
} from 'lucide-react';

const fmtMs = (ms) => (ms == null ? '' : ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1).replace('.', ',')} s`);
const fmtNum = (n) => (n == null ? '—' : n.toLocaleString('vi-VN'));

const TOOL_NAME = {
  find_leads: 'Tìm khách', record_note: 'Ghi ghi chú', create_lead: 'Tạo khách', record_purchase: 'Ghi mua xe',
  hide_lead: 'Ẩn khách', restore_lead: 'Hiện lại khách', mark_invalid: 'Đánh dấu không hợp lệ',
  ask_about_lead: 'Hỏi về một khách', search_leads: 'Lọc khách', get_inventory: 'Tra tồn kho',
  get_promotions: 'Tra khuyến mại', undo_last: 'Hoàn tác', explain_score: 'Giải thích điểm', respond: 'Trả lời',
};
const KIND = {
  write: 'ghi', lookup: 'tra cứu', clarify: 'hỏi lại', refuse: 'từ chối', help: 'hướng dẫn', error: 'lỗi',
};
const TIER = { hot: 'Nóng', warm: 'Ấm', cold: 'Lạnh' };
const BLOCK = {
  answer: 'Câu trả lời', write: 'Đã ghi', notice: 'Thông báo', confirm: 'Hỏi xác nhận', choose: 'Chọn khách',
  lead_list: 'Danh sách khách', hint: 'Gợi ý', score: 'Điểm', notes: 'Ghi chú',
};

// Events → finished steps (in order) + the step running now (innermost: a tool's inner step runs inside the tool).
function foldEvents(events) {
  const done = [];
  const open = [];
  for (const e of events) {
    if (e.state === 'start') open.push(e);
    else {
      const key = e.id != null ? 'id' : 'node';
      const i = open.map((o) => o[key]).lastIndexOf(e[key]);
      if (i >= 0) open.splice(i, 1);
      done.push(e);
    }
  }
  return { done, running: open[open.length - 1] || null, open };
}

// Replies stored before step ids existed: rebuild the tree (a tool's inner steps finish before it).
const INNER = new Set(['check', 'write', 'score', 'summary', 'answer']);
function withIds(done) {
  if (!done.length || done.every((s) => s.id != null)) return done;
  const out = [];
  let inner = [];
  let n = 0;
  for (const s of done) {
    if (INNER.has(s.node)) inner.push(s);
    else if (s.node === 'tool') {
      const tool = { ...s, id: ++n, parent_id: null };
      out.push(tool, ...inner.map((x) => ({ ...x, id: ++n, parent_id: tool.id })));
      inner = [];
    } else out.push({ ...s, id: ++n, parent_id: null });
  }
  return [...out, ...inner.map((x) => ({ ...x, id: ++n, parent_id: null }))];
}

// Rows in reading order (ids are given when a step starts), with depth and an estimated start time for the bars.
function layout(steps) {
  const rows = [...steps].sort((a, b) => a.id - b.id);
  const by = new Map(rows.map((s) => [s.id, s]));
  const at = new Map(); // id → { depth, start, next: where the next inner step starts }
  let cursor = 0;
  const out = rows.map((s) => {
    const parent = by.get(s.parent_id);
    const depth = parent && at.has(parent.id) ? at.get(parent.id).depth + 1 : 0;
    let start;
    if (parent?.node === 'tool' && at.has(parent.id)) {  // inside the tool's time
      start = at.get(parent.id).next;
      at.get(parent.id).next = start + (s.ms || 0);
    } else {  // gate, agent rounds, tools, reply run one after another
      start = cursor;
      cursor = start + (s.ms || 0);
    }
    at.set(s.id, { depth, start, next: start });
    return { step: s, depth, start };
  });
  return { rows: out, span: Math.max(cursor, 1) };
}

// One line saying what a step did, shown next to its label.
function hint(s) {
  const d = s.detail;
  if (!d) return '';
  switch (s.node) {
    case 'gate': {
      const failed = d.checks?.find((c) => c.state === 'fail');
      if (failed) return `chặn: ${failed.label}`;
      const n = Object.values(d.masked || {}).reduce((t, x) => t + x, 0);
      return n ? `che ${n} mục PII` : 'qua hết các kiểm';
    }
    case 'agent': {
      const names = (d.decision || []).map((c) => (c.tool === 'respond' ? `trả lời (${KIND[c.args?.kind] || c.args?.kind})` : c.tool ? c.tool : 'trả lời bằng chữ'));
      return names.length ? `→ ${names.join(', ')}` : '';
    }
    case 'tool': return argsInline(d.args);
    case 'check': return d.dropped?.length ? `loại ${d.dropped.length}` : 'giữ hết';
    case 'write': return d.changes?.length ? `${d.changes.length} trường` : 'chỉ lưu ghi chú';
    case 'score': return d.new != null ? `${d.old ?? '—'} → ${d.new}` : '';
    case 'answer': return d.citations?.length ? `${d.citations.length} trích dẫn` : '';
    case 'reply': return (d.blocks || []).map((b) => BLOCK[b] || b).join(', ');
    default: return '';
  }
}

function argsInline(args) {
  if (!args) return '';
  return Object.entries(args).filter(([, v]) => v != null && v !== '' && !(Array.isArray(v) && !v.length))
    .slice(0, 3).map(([k, v]) => `${k}=${typeof v === 'object' ? '…' : v}`).join(', ');
}

const AiTag = () => <span className="text-[10px] font-semibold text-violet-600 dark:text-violet-300 bg-violet-100 dark:bg-violet-900/50 px-1 rounded">AI</span>;

function StatusIcon({ step, running, size = 12 }) {
  if (running) return <Loader2 size={size} className="animate-spin text-orange-500 shrink-0" />;
  if (step.state === 'error') return <XCircle size={size} className="text-pastel-redText shrink-0" />;
  if (step.blocked) return <AlertTriangle size={size} className="text-orange-500 shrink-0" />;
  return <Check size={size} className="text-pastel-greenText shrink-0" />;
}

function StepRow({ step, running, depth = 0, onClick }) {
  const h = hint(step);
  const Tag = onClick ? 'button' : 'div';
  const live = running ? 'border border-yellow-400 dark:border-yellow-500 bg-yellow-50/60 dark:bg-yellow-950/20 rounded px-1 -mx-1' : '';
  return (
    <Tag onClick={onClick} className={`flex items-center gap-1.5 text-xs leading-6 w-full text-left ${live} ${onClick ? 'hover:bg-surface rounded px-1 -mx-1' : ''}`}
      style={{ marginLeft: depth * 14, width: depth ? `calc(100% - ${depth * 14}px)` : undefined }}>
      <StatusIcon step={step} running={running} />
      <span className="text-textMain shrink-0">{step.label}</span>
      {step.ai && <AiTag />}
      {step.blocked && <span className="text-[10px] text-pastel-redText">chặn</span>}
      {h && <span className="text-muted truncate min-w-0">{h}</span>}
      {!running && <span className="text-muted ml-auto pl-2 tabular-nums shrink-0">{fmtMs(step.ms)}</span>}
    </Tag>
  );
}

function treeRows(events) {
  const { done, open } = foldEvents(events);
  const steps = withIds(done);
  const depth = new Map();
  const all = [...steps, ...open.filter((o) => o.id != null).map((o) => ({ ...o, running: true }))].sort((a, b) => (a.id ?? 0) - (b.id ?? 0));
  return all.map((s) => {
    const d = s.parent_id != null && depth.has(s.parent_id) ? depth.get(s.parent_id) + 1 : 0;
    depth.set(s.id, d);
    return { step: s, depth: d };
  });
}

// While the agent works: the steps appear one by one, as a tree (replaces the single status line).
export function LiveSteps({ events }) {
  const rows = treeRows(events);
  const { running } = foldEvents(events);
  if (!rows.length && !running) return null;
  return (
    <div className="ml-1 w-full max-w-[95%] border border-border rounded-lg px-3 py-1.5 bg-background">
      {rows.map(({ step, depth }, i) => <StepRow key={step.id ?? i} step={step} depth={depth} running={step.running} />)}
      {running && running.id == null && <StepRow step={running} running />}
    </div>
  );
}

// (a) Under each reply: "N bước · X s · K lần gọi AI", folded; opens to the step tree. A row opens the panel at it.
export function StepSummary({ reply, onShowFlow }) {
  const [open, setOpen] = useState(false);
  const steps = reply?.steps || [];
  if (!steps.length) return null;
  const aiCalls = steps.filter((s) => s.ai).length;
  const total = reply.timing?.total_ms;
  const rows = treeRows(steps);
  return (
    <div className="ml-1 w-full max-w-[95%]">
      <div className="flex items-center gap-x-2 gap-y-0.5 flex-wrap text-[11px] text-muted">
        <button onClick={() => setOpen(!open)} className="flex items-center gap-1 hover:text-textMain text-left">
          {open ? <ChevronDown size={12} /> : <ChevronRight size={12} />}
          {steps.length} bước · {fmtMs(total)} · {aiCalls} lần gọi AI
          {reply.timing?.ttft_ms != null && <span>· TTFT {fmtMs(reply.timing.ttft_ms)}</span>}
        </button>
        <button onClick={() => onShowFlow(steps, null, reply.timing)} className="flex items-center gap-1 text-primary hover:underline whitespace-nowrap">
          <Workflow size={12} />Xem luồng
        </button>
      </div>
      {open && (
        <div className="mt-1 border border-border rounded-lg px-3 py-1.5 bg-background">
          {rows.map(({ step, depth }, i) => (
            <StepRow key={step.id ?? i} step={step} depth={depth} onClick={() => onShowFlow(steps, step.id, reply.timing)} />
          ))}
        </div>
      )}
    </div>
  );
}

// ---------- what a step card shows inside, per kind of step ----------
// Each part of a card has a key; a cursor walks the parts in order (live, then on replay) and lights the current
// one in yellow, so the inside of a card reads step by step: `${stepId}:${part}`. Every part is tagged VÀO (what the
// step read), XỬ LÝ (what it did) or RA (what it produced).

const LitCtx = React.createContext('');
const CardCtx = React.createContext(null);
const LIT = 'border-yellow-400 bg-yellow-50 dark:border-yellow-500 dark:bg-yellow-950/30 shadow-[0_0_0_3px_rgba(250,204,21,0.18)]';

function useLit(part) {
  const current = useContext(LitCtx);
  const id = useContext(CardCtx);
  const tok = `${id}:${part}`;
  return { tok, lit: current === tok };
}

const IO = {
  in: ['VÀO', 'bg-sky-100 text-sky-700 dark:bg-sky-950 dark:text-sky-300'],
  proc: ['XỬ LÝ', 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300'],
  out: ['RA', 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300'],
};

function Section({ part, io, title, children, aside }) {
  const { tok, lit } = useLit(part);
  const [tag, tone] = IO[io] || [];
  return (
    <section data-tok={tok} className={`rounded-lg border transition-colors duration-200 ${lit ? LIT : 'border-border bg-surface/40'}`}>
      <header className="flex items-center gap-2 px-3 pt-2 pb-1.5">
        {tag && <span className={`text-[10px] font-bold tracking-wider px-1.5 py-px rounded ${tone}`}>{tag}</span>}
        <h4 className="text-xs font-semibold text-textMain">{title}</h4>
        {aside && <span className="ml-auto text-[11px] text-muted text-right">{aside}</span>}
      </header>
      <div className="px-3 pb-2.5">{children}</div>
    </section>
  );
}

// One line of a list that lights on its own (the input gate's checks).
function LitRow({ part, children }) {
  const { tok, lit } = useLit(part);
  return (
    <li data-tok={tok} className={`relative flex items-center gap-2.5 text-xs px-2 py-1.5 rounded-md border transition-colors duration-200 ${lit ? LIT : 'border-transparent'}`}>
      {children}
    </li>
  );
}

function Value({ v }) {
  if (v == null || v === '') return <span className="text-muted">—</span>;
  if (typeof v === 'boolean') return <span>{v ? 'có' : 'không'}</span>;
  if (Array.isArray(v)) {
    if (!v.length) return <span className="text-muted">(trống)</span>;
    if (v.every((x) => typeof x !== 'object')) return <span>{v.join(', ')}</span>;
    return <div className="space-y-1">{v.map((x, i) => <div key={i} className="border-l-2 border-border pl-2"><KV data={x} /></div>)}</div>;
  }
  if (typeof v === 'object') return <KV data={v} />;
  return <span className="whitespace-pre-wrap break-words">{String(v)}</span>;
}

function KV({ data }) {
  const entries = Object.entries(data || {});
  if (!entries.length) return <span className="text-muted">(không có)</span>;
  return (
    <table className="w-full text-xs">
      <tbody>
        {entries.map(([k, v]) => (
          <tr key={k} className="align-top">
            <td className="py-0.5 pr-3 font-mono text-[11px] text-muted whitespace-nowrap w-0">{k}</td>
            <td className="py-0.5 text-textMain"><Value v={v} /></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

const Box = ({ children }) => (
  <div className="text-xs bg-background border border-border rounded-md px-2.5 py-2 whitespace-pre-wrap break-words">{children}</div>
);

const Pill = ({ children, tone = 'slate' }) => {
  const tones = {
    slate: 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-200',
    green: 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300',
    red: 'bg-red-50 text-red-700 dark:bg-red-950 dark:text-red-300',
    violet: 'bg-violet-50 text-violet-700 dark:bg-violet-950 dark:text-violet-300',
    orange: 'bg-orange-50 text-orange-700 dark:bg-orange-950 dark:text-orange-300',
    blue: 'bg-sky-50 text-sky-700 dark:bg-sky-950 dark:text-sky-300',
    yellow: 'bg-yellow-50 text-yellow-800 dark:bg-yellow-950 dark:text-yellow-300',
  };
  return <span className={`inline-flex items-center gap-1 text-[11px] px-1.5 py-0.5 rounded ${tones[tone]}`}>{children}</span>;
};

// A literal inside code: strings green and quoted, numbers amber, the rest pink.
function Lit({ v }) {
  if (v == null) return <span className="text-slate-500">None</span>;
  if (typeof v === 'string') return <span className="text-emerald-300">"{v}"</span>;
  if (typeof v === 'number') return <span className="text-amber-300">{v}</span>;
  if (typeof v === 'boolean') return <span className="text-pink-300">{v ? 'True' : 'False'}</span>;
  return <span className="text-slate-200">{JSON.stringify(v)}</span>;
}

// A tool call written as code: name(arg=value, …), one argument per line.
function Call({ name, args }) {
  const entries = Object.entries(args || {}).filter(([, v]) => v != null && v !== '' && !(Array.isArray(v) && !v.length));
  return (
    <pre className="font-mono text-[12px] leading-5 bg-slate-950 text-slate-100 rounded-md px-3 py-2 overflow-x-auto whitespace-pre-wrap break-words">
      <span className="text-violet-300">{name}</span><span className="text-slate-400">(</span>
      {entries.map(([k, v]) => (
        <div key={k} className="pl-4"><span className="text-sky-300">{k}</span><span className="text-slate-500">=</span><Lit v={v} /><span className="text-slate-500">,</span></div>
      ))}
      <span className="text-slate-400">)</span>
    </pre>
  );
}

// What a tool handed back to the agent, as a terminal line.
const Terminal = ({ children }) => (
  <pre className="font-mono text-[12px] leading-5 bg-slate-950 text-slate-100 rounded-md px-3 py-2 whitespace-pre-wrap break-words">
    <span className="text-emerald-400 select-none">↩ </span>{children}
  </pre>
);

const TIER_TONE = { hot: 'orange', warm: 'yellow', cold: 'slate' };
const ROLE_TONE = { 'Hệ thống': 'slate', 'Tư vấn viên': 'blue', Agent: 'violet', 'Kết quả tool': 'green' };

// The parts of a finished step, in the order its card shows them (the cursor walks exactly these).
function partsOf(step) {
  const d = step.detail;
  if (!d) return ['card'];
  switch (step.node) {
    case 'gate': return [...(d.checks || []).map((_, i) => `c${i}`), 'pii', ...(d.contacts?.length ? ['contacts'] : []), 'llm'];
    case 'agent': return ['context', 'decision', 'usage'];
    case 'check': return ['kept', 'dropped'];
    case 'write': return ['changes'];
    case 'score': return ['score', ...(d.contributions?.length ? ['contrib'] : [])];
    case 'summary': return ['added', ...(d.replaced?.length ? ['replaced'] : []), ...(d.note ? ['note'] : [])];
    case 'answer': return ['question', 'answer', 'citations'];
    case 'reply': return ['respond', 'blocks'];
    default: return ['card'];
  }
}

function GateDetail({ d }) {
  const dot = {
    ok: 'bg-emerald-500 text-white', fail: 'bg-red-500 text-white', skip: 'bg-slate-200 text-slate-500 dark:bg-slate-700 dark:text-slate-300',
  };
  const word = { ok: 'qua', fail: 'chặn tại đây', skip: 'bỏ qua' };
  const masked = Object.entries(d.masked || {});
  const n = (d.checks || []).length;
  return (
    <>
      <Section part="checks" io="proc" title="Kiểm câu theo thứ tự (code)" aside="dừng ở bước đầu tiên không qua">
        <ol className="relative space-y-0.5 before:absolute before:left-[17px] before:top-3 before:bottom-3 before:w-px before:bg-border">
          {(d.checks || []).map((c, i) => (
            <LitRow key={c.code} part={`c${i}`}>
              <span className={`relative z-10 w-5 h-5 rounded-full flex items-center justify-center text-[10px] font-bold shrink-0 ${dot[c.state]}`}>
                {c.state === 'ok' ? <Check size={11} /> : c.state === 'fail' ? <X size={11} /> : i + 1}
              </span>
              <span className={c.state === 'skip' ? 'text-muted' : 'text-textMain'}>{c.label}</span>
              <span className={`ml-auto text-[11px] ${c.state === 'fail' ? 'text-red-600 font-medium' : 'text-muted'}`}>{word[c.state]}</span>
            </LitRow>
          ))}
          <LitRow part="pii">
            <span className="relative z-10 w-5 h-5 rounded-full flex items-center justify-center bg-emerald-500 text-white shrink-0"><Check size={11} /></span>
            <span>Che PII trước khi gửi LLM</span>
            <span className="ml-auto flex gap-1 flex-wrap justify-end">
              {masked.length ? masked.map(([k, c]) => <Pill key={k} tone="orange">{k} × {c}</Pill>) : <span className="text-[11px] text-muted">không có mục nào cần che</span>}
            </span>
          </LitRow>
        </ol>
        <div className="text-[11px] text-muted mt-1 pl-2">{n + 1} bước kiểm · chạy bằng code, không gọi AI</div>
      </Section>
      {d.contacts?.length > 0 && (
        <Section part="contacts" io="proc" title="Kênh liên lạc đọc bằng code" aside="giá trị không gửi LLM, không hiện ở đây">
          <div className="flex gap-1 flex-wrap">{d.contacts.map((k) => <Pill key={k} tone="violet">{k}</Pill>)}</div>
        </Section>
      )}
      <Section part="llm" io="out" title="Câu gửi cho Agent">
        {d.llm_input ? <Terminal>{d.llm_input}</Terminal> : <div className="text-xs text-red-600">Bị chặn ở cổng vào: không gửi gì cho LLM.</div>}
      </Section>
    </>
  );
}

function AgentDetail({ d, step }) {
  const t = d.tokens || {};
  const chosen = new Set((d.decision || []).map((c) => c.tool));
  const ttft = step?.ttft_ms;
  const ms = step?.ms;
  const gen = ttft != null && ms != null ? Math.max(ms - ttft, 0) : null;
  const tokTotal = (t.input || 0) + (t.output || 0);
  return (
    <>
      <Section part="context" io="in" title="Ngữ cảnh gửi cho LLM" aside={`${d.input?.messages ?? 0} tin · ${d.input?.tools ?? 0} tool · ${d.model || ''}`}>
        {d.context?.length ? (
          <ol className="space-y-1">
            {d.context.map((m, i) => (
              <li key={i} className="flex items-start gap-2 text-xs">
                <span className="text-muted tabular-nums w-4 text-right shrink-0 pt-0.5">{i + 1}</span>
                <span className="w-24 shrink-0"><Pill tone={ROLE_TONE[m.role] || 'slate'}>{m.role}</Pill></span>
                <span className={`min-w-0 break-words line-clamp-2 ${m.role === 'Agent' || m.role === 'Kết quả tool' ? 'font-mono text-[11px]' : ''}`}>{m.text}</span>
              </li>
            ))}
          </ol>
        ) : <div className="text-xs text-muted">{d.input?.messages ?? 0} tin trong ngữ cảnh.</div>}
        {d.offered?.length > 0 && (
          <div className="mt-2 pt-2 border-t border-border">
            <div className="text-[11px] text-muted mb-1">Tool Agent có thể gọi ({d.offered.length}) — tô tím: tool Agent chọn ở vòng này</div>
            <div className="flex flex-wrap gap-1">
              {d.offered.map((n) => (
                <code key={n} className={`text-[11px] px-1.5 py-0.5 rounded border ${chosen.has(n) ? 'bg-violet-600 text-white border-violet-600' : 'border-border text-muted bg-background'}`}>{n}</code>
              ))}
            </div>
          </div>
        )}
      </Section>
      <Section part="decision" io="out" title="Agent quyết định" aside="tham số = tín hiệu trích từ câu; code kiểm lại trước khi ghi">
        <div className="space-y-2">
          {(d.decision || []).map((c, i) => (
            <div key={i}>
              <div className="text-[11px] text-muted mb-1 flex items-center gap-1"><ArrowRight size={11} className="text-violet-500" />{c.label || TOOL_NAME[c.tool] || c.tool}</div>
              {c.text != null ? <Box>{c.text}</Box> : <Call name={c.tool} args={c.args} />}
            </div>
          ))}
        </div>
      </Section>
      <Section part="usage" io="proc" title="Thời gian và token">
        {ms != null && (
          <div className="mb-2">
            <div className="flex h-2.5 rounded-full overflow-hidden bg-surface">
              {ttft != null && <div className="bg-amber-400" style={{ width: `${(ttft / ms) * 100}%` }} title="chờ token đầu" />}
              <div className="bg-violet-500 flex-1" title="sinh câu trả lời" />
            </div>
            <div className="flex justify-between text-[11px] text-muted mt-1">
              <span><span className="inline-block w-2 h-2 rounded-sm bg-amber-400 mr-1" />Chờ token đầu (TTFT) {fmtMs(ttft)}</span>
              <span><span className="inline-block w-2 h-2 rounded-sm bg-violet-500 mr-1" />Sinh tiếp {fmtMs(gen)} · tổng {fmtMs(ms)}</span>
            </div>
          </div>
        )}
        <div className="flex h-2.5 rounded-full overflow-hidden bg-surface">
          <div className="bg-sky-400" style={{ width: `${tokTotal ? ((t.input || 0) / tokTotal) * 100 : 0}%` }} />
          <div className="bg-emerald-400 flex-1" />
        </div>
        <div className="flex justify-between text-[11px] text-muted mt-1">
          <span><span className="inline-block w-2 h-2 rounded-sm bg-sky-400 mr-1" />Vào {fmtNum(t.input)} token</span>
          <span><span className="inline-block w-2 h-2 rounded-sm bg-emerald-400 mr-1" />Ra {fmtNum(t.output)} token{t.reasoning ? ` (suy luận ${fmtNum(t.reasoning)})` : ''}</span>
        </div>
      </Section>
    </>
  );
}

function CheckDetail({ d }) {
  const k = d.kept || {};
  return (
    <>
      <Section part="kept" io="out" title="Giữ lại — trích dẫn có thật trong câu" aside={`${k.signals ?? 0} tín hiệu · ${k.models ?? 0} dòng xe · ${k.events ?? 0} mốc`}>
        {d.items?.length ? (
          <ul className="space-y-1.5">
            {d.items.map((x, i) => (
              <li key={i} className="flex items-start gap-2 text-xs">
                <Check size={13} className="text-emerald-600 mt-0.5 shrink-0" />
                <Pill tone="green">{x.kind}</Pill>
                <span className="font-medium">{x.what}</span>
                <span className="text-muted italic min-w-0 break-words">“{x.quote}”</span>
              </li>
            ))}
          </ul>
        ) : <div className="text-xs text-muted">{(k.signals || 0) + (k.models || 0) + (k.events || 0) ? 'Đã giữ (lượt cũ, chưa có danh sách).' : 'Không có tín hiệu nào để giữ.'}</div>}
      </Section>
      <Section part="dropped" io="out" title="Bị loại — không khớp câu gốc" aside={`${d.dropped?.length || 0}`}>
        {d.dropped?.length ? (
          <ul className="space-y-1">
            {d.dropped.map((x, i) => (
              <li key={i} className="flex items-start gap-2 text-xs">
                <X size={13} className="text-red-500 mt-0.5 shrink-0" />
                <span className="line-through decoration-red-400/70 text-muted break-words">{x}</span>
              </li>
            ))}
          </ul>
        ) : <div className="text-xs text-muted">Không loại gì.</div>}
      </Section>
    </>
  );
}

function WriteDetail({ d }) {
  return (
    <Section part="changes" io="out" title={d.created ? `Tạo khách mới ${d.lead || ''}` : `Ghi vào hồ sơ ${d.lead || ''}`}
      aside={d.raw_id ? `lưu nguyên văn ghi chú #${d.raw_id} · có hoàn tác` : 'có hoàn tác'}>
      {d.changes?.length ? (
        <div className="divide-y divide-border rounded-md border border-border bg-background">
          {d.changes.map((c, i) => (
            <div key={i} className="grid grid-cols-[minmax(0,9rem)_1fr] gap-2 px-2.5 py-1.5 text-xs items-center">
              <span className="text-muted">{c.field}</span>
              <span className="flex items-center gap-2 flex-wrap">
                {c.old ? <span className="line-through text-muted">{c.old}</span> : <span className="text-muted">(trống)</span>}
                <ArrowRight size={12} className="text-muted" />
                <span className="font-semibold text-emerald-700 dark:text-emerald-300">{c.new}</span>
              </span>
            </div>
          ))}
        </div>
      ) : <div className="text-xs text-muted">Không đổi trường nào — chỉ lưu nguyên văn ghi chú.</div>}
      {d.confirm > 0 && <div className="mt-2"><Pill tone="orange"><AlertTriangle size={11} />{d.confirm} thay đổi ghi đè đang chờ tư vấn viên bấm Đồng ý</Pill></div>}
    </Section>
  );
}

function ScoreDetail({ d }) {
  const delta = d.old != null && d.new != null ? d.new - d.old : null;
  const max = Math.max(1, ...(d.contributions || []).map((c) => Math.abs(c.points)));
  return (
    <>
      <Section part="score" io="out" title="Điểm mới (code chấm, không dùng AI)" aside={d.barem ? `barem ${d.barem}` : ''}>
        <div className="flex items-center gap-3 flex-wrap">
          <span className="text-2xl font-bold tabular-nums text-muted">{d.old ?? '—'}</span>
          <ArrowRight size={18} className="text-muted" />
          <span className="text-2xl font-bold tabular-nums">{d.new ?? '—'}</span>
          {delta != null && <Pill tone={delta > 0 ? 'green' : delta < 0 ? 'red' : 'slate'}>{delta > 0 ? `+${delta}` : delta === 0 ? 'không đổi' : delta}</Pill>}
          <span className="flex items-center gap-1 ml-2">
            <Pill tone={TIER_TONE[d.tier_old] || 'slate'}>{TIER[d.tier_old] || d.tier_old || '—'}</Pill>
            <ArrowRight size={12} className="text-muted" />
            <Pill tone={TIER_TONE[d.tier_new] || 'slate'}>{TIER[d.tier_new] || d.tier_new || '—'}</Pill>
          </span>
        </div>
        {d.reason && <div className="text-xs mt-2"><span className="text-muted">Lý do chính: </span>{d.reason}</div>}
      </Section>
      {d.contributions?.length > 0 && (
        <Section part="contrib" io="proc" title="Đóng góp theo barem" aside="mỗi dòng: một luật của hãng cộng / trừ điểm">
          <div className="space-y-1">
            {d.contributions.map((c, i) => (
              <div key={i} className="grid grid-cols-[minmax(0,1fr)_8rem_2.5rem] items-center gap-2 text-xs">
                <span className="truncate" title={c.reason}>{c.reason}</span>
                <span className="h-2 rounded-full bg-surface overflow-hidden">
                  <span className={`block h-full rounded-full ${c.points > 0 ? 'bg-emerald-500' : 'bg-rose-500'}`} style={{ width: `${(Math.abs(c.points) / max) * 100}%` }} />
                </span>
                <span className={`tabular-nums text-right font-medium ${c.points > 0 ? 'text-emerald-700 dark:text-emerald-300' : 'text-rose-600'}`}>{c.points > 0 ? `+${c.points}` : c.points}</span>
              </div>
            ))}
          </div>
        </Section>
      )}
    </>
  );
}

function SummaryDetail({ d }) {
  return (
    <>
      <Section part="added" io="out" title="Thêm vào tóm tắt khách (trí nhớ)">
        {d.added?.length ? (
          <ul className="space-y-1">{d.added.map((x, i) => <li key={i} className="text-xs flex gap-2"><span className="text-emerald-600 font-bold">+</span><span>{x}</span></li>)}</ul>
        ) : <div className="text-xs text-muted">Không thêm dòng nào.</div>}
      </Section>
      {d.replaced?.length > 0 && <Section part="replaced" io="out" title="Thay dòng cũ"><Value v={d.replaced} /></Section>}
      {d.note && <Section part="note" io="out" title="Ghi chú"><div className="text-xs">{d.note}</div></Section>}
    </>
  );
}

function AnswerDetail({ d }) {
  const cites = (d.citations || []).map((c) => {
    const m = /^\[(.+?)\]\s*(.*)$/s.exec(c);
    return m ? { tag: m[1], quote: m[2] } : { tag: '', quote: c };
  });
  return (
    <>
      <Section part="question" io="in" title="Câu hỏi Agent chuyển cho AI đọc ghi chú"><Terminal>{d.question}</Terminal></Section>
      <Section part="answer" io="out" title="AI trả lời">
        <div className="text-sm font-medium">{d.answer || <span className="text-muted text-xs">Chưa có ghi chép để trả lời.</span>}</div>
      </Section>
      <Section part="citations" io="out" title="Trích dẫn — code kiểm có thật trong ghi chú" aside={`${cites.length}`}>
        {cites.length ? (
          <ul className="space-y-1.5">
            {cites.map((c, i) => (
              <li key={i} className="text-xs flex items-start gap-2">
                {c.tag && <Pill tone="violet">{c.tag}</Pill>}
                <span className="italic border-l-2 border-violet-300 pl-2 min-w-0 break-words">“{c.quote}”</span>
              </li>
            ))}
          </ul>
        ) : <div className="text-xs text-muted">Không có.</div>}
      </Section>
    </>
  );
}

function ReplyDetail({ d }) {
  const shown = d.shown || (d.blocks || []).map((k) => ({ kind: k, text: '' }));
  return (
    <>
      <Section part="respond" io="in" title="Agent kết thúc bằng">
        {d.respond ? <Call name="respond" args={d.respond} /> : <div className="text-xs text-orange-700">Vòng lặp không kết thúc bình thường.</div>}
        {d.stop?.length > 0 && <div className="mt-1.5 flex gap-1 flex-wrap">{d.stop.map((s) => <Pill key={s} tone="orange">{s}</Pill>)}</div>}
      </Section>
      <Section part="blocks" io="out" title="Khối hiện trong khung chat" aside="code soạn từ kết quả đã kiểm, không để AI tự viết">
        <ol className="space-y-1">
          {shown.map((b, i) => (
            <li key={i} className="flex items-start gap-2 text-xs">
              <span className="text-muted tabular-nums w-4 text-right">{i + 1}</span>
              <Pill>{BLOCK[b.kind] || b.kind}</Pill>
              <span className="min-w-0 break-words">{b.text}</span>
            </li>
          ))}
        </ol>
      </Section>
    </>
  );
}

// ---------- (b) one view: the turn as a flow, each step a card holding what it read, decided and returned ----------

const BODY = {
  gate: GateDetail, agent: AgentDetail, check: CheckDetail, write: WriteDetail, score: ScoreDetail,
  summary: SummaryDetail, answer: AnswerDetail, reply: ReplyDetail,
};

// Where a step sits in the turn's time: a thin bar under the card title.
function TimeBar({ start, ms, span, ai }) {
  const left = Math.min((start / span) * 100, 99);
  const width = Math.max(((ms || 0) / span) * 100, 0.8);
  return (
    <div className="relative h-1 rounded bg-surface mt-1.5" title={`+${fmtMs(start) || '0 ms'} → +${fmtMs(start + (ms || 0))}`}>
      <div className={`absolute inset-y-0 rounded ${ai ? 'bg-violet-400' : 'bg-slate-400 dark:bg-slate-500'}`}
        style={{ left: `${left}%`, width: `${Math.min(width, 100 - left)}%` }} />
    </div>
  );
}

// The arrow between two cards, labelled with what passes along it; dashed when it loops back to the agent.
function Connector({ label, loop }) {
  const line = loop ? 'border-l border-dashed border-slate-400' : 'border-l border-slate-300 dark:border-slate-600';
  return (
    <div className="flex flex-col items-center select-none" aria-hidden>
      <div className={`h-3 ${line}`} />
      {label && (
        <div className={`text-[11px] px-2 py-0.5 rounded-full border text-muted bg-background ${loop ? 'border-dashed border-slate-400' : 'border-border'}`}>
          {loop && '↻ '}{label}
        </div>
      )}
      <div className={`h-2.5 ${line}`} />
      <ChevronDown size={12} className="-mt-1.5 text-slate-400" />
    </div>
  );
}

function FlowCard({ row, span, state, open, onToggle, cardRef, children, compact, onRunTo }) {
  const { step, start } = row;
  const Body = BODY[step.node];
  const d = step.detail;
  const ring = state === 'live' ? 'border-yellow-400 dark:border-yellow-500 ring-2 ring-yellow-300/70 shadow-[0_0_0_4px_rgba(250,204,21,0.15)]'
    : state === 'focus' ? 'ring-2 ring-primary/50' : '';
  const frame = state === 'live' ? (step.ai ? 'bg-violet-50/50 dark:bg-violet-950/20' : 'bg-background') : step.ai
    ? 'border-violet-200 dark:border-violet-800 bg-violet-50/50 dark:bg-violet-950/20'
    : 'border-border bg-background';
  const title = step.node === 'agent' && d?.round ? `Agent · vòng ${d.round}/${d.max_rounds}` : step.label;
  return (
    <CardCtx.Provider value={step.id}>
      <div ref={cardRef} data-tok={`${step.id}:card`} className={`relative rounded-xl border ${frame} ${ring} transition-all duration-200 ${state === 'dim' ? 'opacity-40' : ''}`}>
        {onRunTo && (  // step-by-step mode: like a notebook cell's run button, jump the cursor to this step
          <button onClick={() => onRunTo(step.id)} title="Chạy tới bước này" aria-label={`Chạy tới: ${step.label}`}
            className="absolute -left-9 top-2 w-6 h-6 rounded-full border border-border bg-background flex items-center justify-center text-muted hover:text-primary hover:border-primary shadow-sm">
            <Play size={11} className="ml-px" />
          </button>
        )}
        <button onClick={onToggle} className="w-full text-left px-3 py-2">
          <div className="flex items-center gap-2 min-w-0">
            <StatusIcon step={step} running={step.running} size={14} />
            <span className={`font-semibold whitespace-nowrap ${compact ? 'text-xs' : 'text-sm'}`}>{title}</span>
            {step.ai ? <Pill tone="violet"><Cpu size={11} />AI</Pill> : <Pill><Square size={10} />Code</Pill>}
            {step.node === 'tool' && d?.tool && <code className="text-[11px] text-muted">{d.tool}</code>}
            {step.blocked && <Pill tone="orange">chặn</Pill>}
            {step.state === 'error' && <Pill tone="red">lỗi</Pill>}
            {!open && <span className="text-[11px] text-muted truncate min-w-0">{hint(step)}</span>}
            <span className="ml-auto pl-2 text-[11px] text-muted tabular-nums whitespace-nowrap">
              {step.ttft_ms != null && `TTFT ${fmtMs(step.ttft_ms)} · `}
              {step.tokens ? `${fmtNum(step.tokens)} token · ` : ''}
              <b className="text-textMain">{step.running ? '…' : fmtMs(step.ms)}</b>
            </span>
            {open ? <ChevronDown size={14} className="text-muted shrink-0" /> : <ChevronRight size={14} className="text-muted shrink-0" />}
          </div>
          {!compact && <TimeBar start={start} ms={step.ms} span={span} ai={step.ai} />}
        </button>
        {open && (
          <div className="px-3 pb-3 pt-2 border-t border-border/60">
            {step.node === 'tool' ? <div className="space-y-2">{children}</div>
              : d && Body ? <div className="space-y-2"><Body d={d} step={step} /></div>
              : d ? <KV data={d} />
              : <div className="text-xs text-muted">{step.running ? 'Đang chạy…' : 'Bước này chưa có chi tiết (lượt cũ).'}</div>}
          </div>
        )}
      </div>
    </CardCtx.Provider>
  );
}

// A tool card's inside: arguments in → its own steps as a small flow → what it returned to the agent.
function ToolBody({ row, inner, span, cardState, openSet, toggle, cardRef, onRunTo }) {
  const d = row.step.detail || {};
  return (
    <>
      <Section part="args" io="in" title="Agent gọi tool"><Call name={d.tool || row.step.label} args={d.args} /></Section>
      {inner.length > 0 && (
        <Section part="inner" io="proc" title="Bên trong tool" aside={`${inner.length} bước`}>
          <div className="rounded-lg border border-dashed border-slate-300 dark:border-slate-600 p-2">
            {inner.map((r, i) => (
              <React.Fragment key={r.step.id}>
                {i > 0 && <Connector />}
                <FlowCard row={r} span={span} compact state={cardState(r.step.id)} open={openSet.has(r.step.id)}
                  onToggle={() => toggle(r.step.id)} cardRef={cardRef(r.step.id)} onRunTo={onRunTo} />
              </React.Fragment>
            ))}
          </div>
        </Section>
      )}
      <Section part="result" io="out" title="Kết quả trả cho Agent">
        {d.rolled_back && <div className="mb-1"><Pill tone="red"><AlertTriangle size={11} />Lỗi — đã hoàn tác phần tool này ghi (savepoint)</Pill></div>}
        <Terminal>{d.result ?? (row.step.running ? 'Đang chạy…' : '—')}</Terminal>
      </Section>
    </>
  );
}

// What travels from one main card to the next: { text, loop }.
function edgeLabel(prev, next) {
  if (!prev) return {};
  if (prev.node === 'gate') return { text: 'câu đã che PII → Agent' };
  if (next.node === 'tool') return { text: `gọi ${next.detail?.tool || 'tool'}` };
  if (prev.node === 'tool' && next.node === 'agent') return { text: `kết quả → Agent, vòng ${next.detail?.round ?? ''}`, loop: true };
  if (next.node === 'reply') {
    const r = prev.detail?.decision?.find((c) => c.tool === 'respond');
    return { text: r ? `respond(${KIND[r.args?.kind] || r.args?.kind || ''}) → soạn khối` : 'soạn khối' };
  }
  return {};
}

// Every part of the turn in reading order, for the yellow cursor. A tool: its arguments (known when it starts),
// the steps inside it, then its result (when it ends). A step still running has no parts yet — its card glows instead.
function partSequence(main, innerOf) {
  const seq = [];
  const add = (step) => { if (!step.running) partsOf(step).forEach((p) => seq.push(`${step.id}:${p}`)); };
  for (const r of main) {
    const s = r.step;
    if (s.node !== 'tool') { add(s); continue; }
    if (s.detail?.args) seq.push(`${s.id}:args`);
    innerOf(s.id).forEach((x) => add(x.step));
    if (!s.running) seq.push(`${s.id}:result`);
  }
  return seq;
}

const PACE_LIVE = 300; // ms per part while the turn runs; faster when the cursor is behind
const PACE_CATCH_UP = 110;
const PACE_REPLAY = 650;
const PART_LABEL = {
  pii: 'Che PII', llm: 'Câu gửi Agent', contacts: 'Kênh liên lạc', context: 'Ngữ cảnh gửi LLM', decision: 'Quyết định',
  usage: 'Thời gian và token', contrib: 'Đóng góp điểm',
  args: 'Tham số', result: 'Kết quả', kept: 'Giữ lại', dropped: 'Bị loại', changes: 'Trường đã ghi', score: 'Điểm',
  added: 'Dòng thêm', replaced: 'Dòng thay', note: 'Ghi chú', question: 'Câu hỏi', answer: 'Trả lời', citations: 'Trích dẫn',
  respond: 'Kết thúc bằng', blocks: 'Khối đã soạn', card: 'Cả bước',
};

export function FlowPanel({ events, timing, focus, sending, onClose }) {
  const steps = useMemo(() => {
    const { done, open } = foldEvents(events);
    const running = open.filter((o) => o.id != null).map((o) => ({ ...o, running: true }));
    return [...withIds(done), ...running];
  }, [events]);
  const { rows, span } = useMemo(() => layout(steps), [steps]);
  const byId = new Map(rows.map((r) => [r.step.id, r]));
  const isInner = (r) => byId.get(r.step.parent_id)?.step.node === 'tool';
  const main = rows.filter((r) => !isInner(r));
  const innerOf = (id) => rows.filter((r) => r.step.parent_id === id && isInner(r));
  const seq = partSequence(main, innerOf);

  const [closed, setClosed] = useState(() => new Set()); // cards the user folded; the rest stay open
  // The yellow cursor: live from the first step of a turn (the panel remounts per turn), or a replay.
  const [walk, setWalk] = useState(() => (sending ? { mode: 'live', pos: -1 } : null));
  const body = useRef(null);
  const refs = useRef(new Map());
  const cardRef = (id) => (el) => { if (el) refs.current.set(id, el); else refs.current.delete(id); };
  useEffect(() => { if (focus != null) refs.current.get(focus)?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); }, [focus]);

  useEffect(() => {
    if (!walk || walk.mode === 'step') return undefined; // step by step: only the user moves the cursor
    const last = seq.length - 1;
    if (walk.pos >= last) {  // caught up: wait for more parts while live, else finish
      if (walk.mode === 'live' && sending) return undefined;
      const t = setTimeout(() => setWalk(null), walk.mode === 'replay' ? PACE_REPLAY : PACE_LIVE * 2);
      return () => clearTimeout(t);
    }
    const pace = walk.mode === 'replay' ? PACE_REPLAY : last - walk.pos > 6 ? PACE_CATCH_UP : PACE_LIVE;
    const t = setTimeout(() => setWalk((w) => w && { ...w, pos: w.pos + 1 }), walk.pos < 0 ? 0 : pace);
    return () => clearTimeout(t);
  }, [walk, seq.length, sending]);

  const caughtUp = !walk || walk.pos >= seq.length - 1;
  const waiting = sending && caughtUp && steps.some((s) => s.running); // only the running card glows then
  const current = walk && walk.pos >= 0 && !waiting ? seq[walk.pos] || '' : '';
  const currentId = current ? Number(current.split(':')[0]) : null;
  useEffect(() => {  // keep the lit part (else the running card) in view
    const panel = body.current;
    if (!panel) return;
    const target = current ? panel.querySelector(`[data-tok="${current}"]`) : null;
    const running = sending && caughtUp ? steps.filter((s) => s.running).pop() : null;
    (target || (running && refs.current.get(running.id)))?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }, [current, sending, caughtUp, steps]);

  const openSet = new Set(rows.map((r) => r.step.id).filter((id) => !closed.has(id)));
  const toggle = (id) => setClosed((s) => { const n = new Set(s); if (n.has(id)) n.delete(id); else n.add(id); return n; });
  const allOpen = closed.size === 0;

  const firstPart = new Map();
  seq.forEach((tok, i) => { const id = Number(tok.split(':')[0]); if (!firstPart.has(id)) firstPart.set(id, i); });
  const cardState = (id) => {
    const r = byId.get(id);
    const inside = currentId != null && (currentId === id || (r?.step.node === 'tool' && byId.get(currentId)?.step.parent_id === id));
    if (inside) return 'live';
    if (walk?.mode === 'replay' || walk?.mode === 'step') return (firstPart.get(id) ?? Infinity) > walk.pos ? 'dim' : '';
    if (sending && caughtUp && r?.step.running) return 'live'; // waiting on it right now (e.g. the LLM)
    return focus === id ? 'focus' : '';
  };

  const last = seq.length - 1;
  const startReplay = () => { setClosed(new Set()); setWalk({ mode: 'replay', pos: -1 }); };
  const startSteps = () => { setClosed(new Set()); setWalk({ mode: 'step', pos: 0 }); };
  const next = () => setWalk((w) => (w && w.pos < last ? { ...w, pos: w.pos + 1 } : w));
  const prev = () => setWalk((w) => (w && w.pos > 0 ? { ...w, pos: w.pos - 1 } : w));
  const runRest = () => setWalk((w) => w && { mode: 'replay', pos: w.pos });
  const stop = () => setWalk(null);
  const runTo = (id) => setWalk((w) => w && { ...w, pos: firstPart.get(id) ?? w.pos });
  const stepping = walk?.mode === 'step';
  useEffect(() => {  // notebook keys while stepping: Shift+Enter / → next, ← back, Esc stop
    if (!stepping) return undefined;
    const onKey = (e) => {
      if (e.target.closest?.('input, textarea')) return;
      if ((e.key === 'Enter' && e.shiftKey) || e.key === 'ArrowRight') {
        e.preventDefault();
        setWalk((w) => (w && w.pos < seq.length - 1 ? { ...w, pos: w.pos + 1 } : w));
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        setWalk((w) => (w && w.pos > 0 ? { ...w, pos: w.pos - 1 } : w));
      } else if (e.key === 'Escape') setWalk(null);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [stepping, seq.length]);
  const curStep = currentId != null ? byId.get(currentId)?.step : null;
  const curPart = current ? current.split(':')[1] : '';
  const curPartLabel = /^c[0-9]+$/.test(curPart)
    ? curStep?.detail?.checks?.[Number(curPart.slice(1))]?.label || 'Kiểm'
    : PART_LABEL[curPart] || curPart;
  const curTitle = !curStep ? '' : curStep.node === 'agent' && curStep.detail?.round ? `Agent vòng ${curStep.detail.round}` : curStep.label;

  const finished = steps.filter((s) => !s.running);
  const aiCalls = finished.filter((s) => s.ai).length;
  const tokens = finished.reduce((t, s) => t + (s.tokens || 0), 0);
  const model = finished.find((s) => s.node === 'agent')?.detail?.model;
  const total = timing?.total_ms ?? (finished.length ? span : null);
  const blocked = finished.some((s) => s.blocked);
  const failed = finished.some((s) => s.state === 'error');
  const status = sending ? ['Đang chạy', 'orange'] : !finished.length ? ['Chưa có lượt', 'slate']
    : blocked ? ['Chặn ở cổng vào', 'orange'] : failed ? ['Có bước lỗi', 'red'] : ['Xong', 'green'];

  return (
    <div className="fixed z-40 top-20 bottom-4 left-4 bg-background border border-border rounded-xl shadow-2xl flex flex-col overflow-hidden max-lg:!right-4"
      style={{ right: 396 }} role="dialog" aria-label="Luồng AI">
      <div className="flex items-center gap-3 px-4 py-2.5 border-b border-border">
        <Workflow size={16} className="text-primary shrink-0" />
        <div className="font-semibold text-sm">Luồng AI của lượt</div>
        <div className="ml-auto flex items-center gap-2">
          <button onClick={() => setClosed(allOpen ? new Set(rows.map((r) => r.step.id)) : new Set())} disabled={!rows.length}
            className="text-xs border border-border rounded px-2 py-1 hover:bg-surface disabled:opacity-50">
            {allOpen ? 'Thu gọn tất cả' : 'Mở tất cả'}
          </button>
          <div className="flex rounded border border-border overflow-hidden text-xs" role="group" aria-label="Phát lại">
            <button onClick={startReplay} disabled={sending || !rows.length || walk != null} title="Tự chạy lại cả luồng"
              className="flex items-center gap-1 px-2 py-1 hover:bg-surface disabled:opacity-50">
              <Play size={12} />Phát lại toàn bộ
            </button>
            <button onClick={startSteps} disabled={sending || !rows.length || walk != null} title="Chạy từng bước như từng cell (Shift+Enter)"
              className="flex items-center gap-1 px-2 py-1 border-l border-border hover:bg-surface disabled:opacity-50">
              <ListOrdered size={12} />Chạy từng bước
            </button>
          </div>
          <button onClick={onClose} className="p-1 rounded hover:bg-surface" aria-label="Đóng"><X size={16} /></button>
        </div>
      </div>
      <div className="flex items-center gap-x-4 gap-y-1 flex-wrap px-4 py-2 border-b border-border bg-surface/50 text-xs">
        <Pill tone={status[1]}>{sending && <Loader2 size={11} className="animate-spin" />}{status[0]}</Pill>
        <Stat label="Bước" value={finished.length} />
        <Stat label="Tổng" value={fmtMs(total) || '—'} />
        <Stat label="TTFT" value={fmtMs(timing?.ttft_ms) || '—'} />
        <Stat label="Gọi AI" value={aiCalls} />
        <Stat label="Token" value={fmtNum(tokens || null)} />
        {model && <Stat label="Model" value={model} />}
      </div>
      {stepping && (
        <div className="flex items-center gap-2 flex-wrap px-4 py-2 border-b border-yellow-300 bg-yellow-50 dark:bg-yellow-950/30 dark:border-yellow-700 text-xs">
          <span className="font-semibold tabular-nums">Phần {walk.pos + 1}/{seq.length}</span>
          <span className="text-muted truncate min-w-0">{curTitle} › <b className="text-textMain">{curPartLabel}</b></span>
          <div className="ml-auto flex items-center gap-1.5">
            <button onClick={prev} disabled={walk.pos <= 0} title="Lùi (←)"
              className="flex items-center gap-0.5 border border-border bg-background rounded px-2 py-1 hover:bg-surface disabled:opacity-40">
              <ChevronLeft size={12} />Trước
            </button>
            <button onClick={next} disabled={walk.pos >= last} title="Chạy bước tiếp (Shift+Enter hoặc →)"
              className="flex items-center gap-1 rounded px-2.5 py-1 bg-primary text-white hover:opacity-90 disabled:opacity-40">
              <StepForward size={12} />Bước tiếp
            </button>
            <button onClick={runRest} disabled={walk.pos >= last} title="Tự chạy phần còn lại"
              className="flex items-center gap-1 border border-border bg-background rounded px-2 py-1 hover:bg-surface disabled:opacity-40">
              <FastForward size={12} />Chạy hết
            </button>
            <button onClick={stop} title="Dừng (Esc)"
              className="flex items-center gap-1 border border-border bg-background rounded px-2 py-1 hover:bg-surface">
              <Square size={11} />Dừng
            </button>
          </div>
          <span className="basis-full text-[11px] text-muted">Shift+Enter hoặc → chạy bước tiếp · ← lùi · Esc dừng · nút ▶ bên trái mỗi khối: chạy tới khối đó</span>
        </div>
      )}
      <div ref={body} className={`flex-1 min-h-0 overflow-y-auto py-4 ${stepping ? 'pl-12 pr-4' : 'px-4'}`}>
        {!main.length ? (
          <div className="text-sm text-muted p-6 text-center">{sending ? 'Đang chờ bước đầu tiên…' : 'Gửi một tin để xem luồng.'}</div>
        ) : (
          <LitCtx.Provider value={current}>
            <div className="max-w-[820px] mx-auto">
              <div className="flex justify-center"><Pill>Tin của tư vấn viên</Pill></div>
              <Connector />
              {main.map((r, i) => {
                const edge = edgeLabel(main[i - 1]?.step, r.step);
                return (
                  <React.Fragment key={r.step.id}>
                    {i > 0 && <Connector label={edge.text} loop={edge.loop} />}
                    <FlowCard row={r} span={span} state={cardState(r.step.id)} open={openSet.has(r.step.id)}
                      onToggle={() => toggle(r.step.id)} cardRef={cardRef(r.step.id)} onRunTo={stepping ? runTo : undefined}>
                      {r.step.node === 'tool' && (
                        <ToolBody row={r} inner={innerOf(r.step.id)} span={span} cardState={cardState}
                          openSet={openSet} toggle={toggle} cardRef={cardRef} onRunTo={stepping ? runTo : undefined} />
                      )}
                    </FlowCard>
                  </React.Fragment>
                );
              })}
              {!sending && main[main.length - 1]?.step.node === 'reply' && (
                <>
                  <Connector />
                  <div className="flex justify-center"><Pill tone="green">Câu trả lời trong khung chat</Pill></div>
                </>
              )}
            </div>
          </LitCtx.Provider>
        )}
      </div>
      <div className="flex items-center gap-4 px-4 py-2 border-t border-border text-[11px] text-muted">
        <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-sm bg-violet-400" />AI (LLM)</span>
        <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-sm bg-slate-400" />Code</span>
        <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 rounded-sm border-2 border-yellow-400" />Đang chạy / đang đọc tới</span>
        <span className="ml-auto">AI chỉ đọc câu và viết tóm tắt; điểm do code chấm theo barem của hãng. Dữ liệu đã che PII.</span>
      </div>
    </div>
  );
}

const Stat = ({ label, value }) => (
  <span className="flex items-baseline gap-1"><span className="text-muted">{label}</span><span className="font-semibold tabular-nums">{value}</span></span>
);
