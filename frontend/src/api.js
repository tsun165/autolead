// Calls the FastAPI backend (docs/api-contract.md) and maps responses to the shapes the UI uses.
// In dev, Vite proxies /api to http://localhost:8000 (vite.config.js).

import { authHeader } from './auth';
import { mockUploadImport, mockUpdateImport, mockCommitImport, mockGetImport, mockUndoImport } from './mockImport';

const BASE = '/api/v1';

async function get(path) {
  const res = await fetch(BASE + path, { headers: await authHeader() });
  if (!res.ok) throw new Error(`${path}: HTTP ${res.status}`);
  return res.json();
}

// Render's free plan sleeps when idle (wireframe mục 14): a 2xx from /health means the backend is up.
export async function backendAwake() {
  try {
    return (await fetch('/health', { cache: 'no-store' })).ok;
  } catch {
    return false;
  }
}

export const SOURCE_LABEL ={ import: 'ghi chú', chat: 'chat', image: 'ảnh', spreadsheet: 'bảng tính' }; // ADR-036

const formatDayMonth = (iso) => {
  if (!iso) return '';
  const [, m, d] = iso.split('-');
  return `${d}/${m}`;
};

const formatDate = (iso) => {
  if (!iso) return '';
  const [y, m, d] = iso.split('-');
  return `${d}/${m}/${y}`;
};

const daysSince = (iso) => {
  const then = new Date(`${iso}T00:00:00`);
  const now = new Date();
  now.setHours(0, 0, 0, 0);
  return Math.round((now - then) / 86400000);
};

const relativeDay = (iso) => {
  if (!iso) return '—';
  const days = daysSince(iso);
  return days <= 0 ? 'hôm nay' : `${days} ngày trước`;
};

const formatPrice = (vnd) => `${vnd.toLocaleString('vi-VN')} VNĐ`;

const capitalize = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : '');

function toLead(card) {
  const title = capitalize(card.salutation);
  const display = card.display_name || '';
  const name = title && display.startsWith(title + ' ') ? display.slice(title.length + 1) : display;
  const channels = Object.fromEntries(Object.entries(card.contact).filter(([, v]) => v));
  return {
    id: String(card.id),
    name,
    title,
    score: card.score ?? 0,
    rank: card.tier,
    carModel: card.interested_models.length ? card.interested_models.join(', ') : 'chưa rõ',
    channels,
    lastContactDate: relativeDay(card.last_contact_at),
    tag: card.tag || '',
    hidden: card.hidden,
    pendingProcessing: card.pending_processing,
    summary_md: card.summary_md || '',
    reasons: card.reasons.map((r) => ({
      text: r.text,
      rawText: r.quote || '',
      date: formatDayMonth(r.occurred_at),
      source: SOURCE_LABEL[r.source] || r.source || '',
    })),
  };
}

function toCar(model) {
  return {
    car_model_id: model.car_model_id,
    name: model.name,
    total_qty: model.total_qty,
    price_from: formatPrice(model.price_from),
    colors: model.colors.map((c) => ({
      color: c.color,
      hex: c.hex,
      price: formatPrice(c.price),
      stock_qty: c.stock_qty,
    })),
  };
}

function toPromo(p) {
  return {
    id: String(p.id),
    name: p.title,
    validFrom: formatDate(p.valid_from),
    validTo: formatDate(p.valid_to),
    models: p.applies_to,
    content: p.body_text,
    expired: p.is_expired,
  };
}

export const fetchLeads = async () => (await get('/leads')).map(toLead);
export const fetchLead = async (id) => toLead(await get(`/leads/${id}`));
export const fetchTimeline = async (id, includeUndone) =>
  get(`/leads/${id}/timeline?include_undone=${includeUndone ? 'true' : 'false'}`);
export const formatDayMonthIso = formatDayMonth;
export const fetchCarModels = async () => (await get('/car-models')).map(toCar);
export const fetchPromotions = async () => (await get('/promotions')).map(toPromo);

// --- Chat (docs/api-contract.md; ADR-032, ADR-037, ADR-040) ---
// The backend composes every reply as blocks; the UI only renders them.

async function errorMessage(res) {
  try {
    const body = await res.json();
    return body.message || `HTTP ${res.status}`;
  } catch {
    return `HTTP ${res.status}`;
  }
}

async function post(path, body) {
  const res = await fetch(BASE + path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...(await authHeader()) },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!res.ok) throw new Error(await errorMessage(res));
  return res.status === 204 ? null : res.json();
}

export const newClientMsgId = () =>
  (crypto.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(36).slice(2)}`).replace(/-/g, '');

export const startChatSession = async () => (await post('/chat/sessions')).session_id;

// SSE over fetch (EventSource cannot POST or send Authorization). If the stream breaks, ask again with
// the same client_msg_id: the backend returns the stored reply and never writes twice (ADR-040).
// `source` = 'image': a chat read from a screenshot and reviewed by the consultant (ADR-049).
export async function sendChatMessage(sessionId, text, clientMsgId, onStatus, onStep, source = 'chat') {
  const body = { text, client_msg_id: clientMsgId, ...(source === 'image' ? { source } : {}) };
  let res;
  try {
    res = await fetch(`${BASE}/chat/sessions/${sessionId}/messages/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...(await authHeader()) },
      body: JSON.stringify(body),
    });
  } catch {
    return post(`/chat/sessions/${sessionId}/messages`, body);
  }
  if (!res.ok) throw new Error(await errorMessage(res));
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const events = buffer.split('\n\n');
      buffer = events.pop();
      for (const raw of events) {
        if (!raw.startsWith('data: ')) continue;
        const event = JSON.parse(raw.slice(6));
        if (event.type === 'status') onStatus?.(event.text);
        else if (event.type === 'step') onStep?.(event); // ADR-047
        else if (event.type === 'reply') return event.reply;
        else if (event.type === 'error') throw new Error(event.message);
      }
    }
  } catch (err) {
    if (err instanceof SyntaxError || err.name === 'TypeError') {
      return post(`/chat/sessions/${sessionId}/messages`, body);
    }
    throw err;
  }
  return post(`/chat/sessions/${sessionId}/messages`, body); // stream ended without a reply
}

export const pressAction = (sessionId, actionId, choice) =>
  post(`/chat/sessions/${sessionId}/actions/${actionId}`, { choice });
export const undoChat = (sessionId) => post(`/chat/sessions/${sessionId}/undo`);
export const reportReply = (messageId, reason) => post(`/chat/messages/${messageId}/report`, { reason: reason || null });

// --- Imports (ADR-045) ---

// Chat screenshot (ADR-049): is the VLM up, then read one image into bubbles. Nothing is stored server-side.
export const chatImageStatus = async () => {
  try {
    return await get('/chat/image/status');
  } catch {
    return { enabled: false, reason: 'Không kiểm tra được VLM đọc ảnh.' };
  }
};

export const readChatImage = async (file) => {
  const formData = new FormData();
  formData.append('file', file);
  const res = await fetch(`${BASE}/chat/image`, { method: 'POST', headers: await authHeader(), body: formData });
  if (!res.ok) throw new Error(await errorMessage(res));
  return res.json();
};

export const uploadImport = async (file) => {
  if (import.meta.env.VITE_USE_MOCK === 'true') return mockUploadImport(file);
  const formData = new FormData();
  formData.append('file', file);
  const res = await fetch(`${BASE}/imports`, {
    method: 'POST',
    headers: await authHeader(),
    body: formData,
  });
  if (!res.ok) throw new Error(await errorMessage(res));
  return res.json();
};

export const updateImport = async (id, data) => {
  if (import.meta.env.VITE_USE_MOCK === 'true') return mockUpdateImport(id, data);
  const res = await fetch(`${BASE}/imports/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json', ...(await authHeader()) },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error(await errorMessage(res));
  return res.json();
};

export const commitImport = async (id) => {
  if (import.meta.env.VITE_USE_MOCK === 'true') return mockCommitImport(id);
  const res = await fetch(`${BASE}/imports/${id}/commit`, {
    method: 'POST',
    headers: await authHeader(),
  });
  if (!res.ok) throw new Error(await errorMessage(res));
  return res.json();
};

export const getImport = async (id) => {
  if (import.meta.env.VITE_USE_MOCK === 'true') return mockGetImport(id);
  const res = await fetch(`${BASE}/imports/${id}`, {
    headers: await authHeader(),
  });
  if (!res.ok) throw new Error(await errorMessage(res));
  return res.json();
};

export const undoImport = async (id) => {
  if (import.meta.env.VITE_USE_MOCK === 'true') return mockUndoImport(id);
  const res = await fetch(`${BASE}/imports/${id}/undo`, {
    method: 'POST',
    headers: await authHeader(),
  });
  if (!res.ok) throw new Error(await errorMessage(res));
  return res.json();
};
