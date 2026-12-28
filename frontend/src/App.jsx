import React, { useState, useMemo, useRef, useEffect } from 'react';
import {
  Search, MessageSquare, Paperclip, Plus,
  ChevronDown, Send, X, Check, Users, LayoutList, ChevronUp, History, Shield, RotateCcw, Workflow, Image as ImageIcon
} from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import {
  fetchLeads, fetchCarModels, fetchPromotions,
  startChatSession, sendChatMessage, pressAction, undoChat, reportReply, newClientMsgId, undoImport, chatImageStatus,
} from './api';
import { AgentReply } from './ChatBlocks';
import { FlowPanel, LiveSteps } from './FlowView';
import LeadDetail from './LeadDetail';
import Privacy from './Privacy';
import { AccountMenu } from './Login';
import ImportModal from './ImportModal';
import ImageModal from './ImageModal';
import ThemeToggle from './ThemeToggle';
import Tour, { tourSeen } from './Tour';
import logoSymbol from './assets/autolead-symbol.svg';

const getScoreButtonColors = (rank) => {
  switch (rank) {
    case 'hot': return 'bg-orange-500 text-white border-orange-600';
    case 'warm': return 'bg-yellow-400 text-yellow-900 border-yellow-500';
    case 'cold': return 'bg-slate-400 text-white border-slate-500';
    default: return 'bg-gray-200 text-gray-700 border-gray-300';
  }
};

const removeAccents = (str) => {
  return str.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
};

const highlightText = (text, query) => {
  if (!query) return text;
  const queryClean = removeAccents(query);
  if (!queryClean) return text;

  const result = [];
  let currentIndex = 0;

  while (currentIndex < text.length) {
    const remainingText = text.substring(currentIndex);
    const normalizedRemaining = removeAccents(remainingText);
    const matchIndex = normalizedRemaining.indexOf(queryClean);

    if (matchIndex === -1) {
      result.push(text.substring(currentIndex));
      break;
    }

    result.push(text.substring(currentIndex, currentIndex + matchIndex));
    const matchLength = query.length;
    result.push(
      <mark key={currentIndex} className="bg-yellow-200 text-black rounded px-0.5">
        {text.substring(currentIndex + matchIndex, currentIndex + matchIndex + matchLength)}
      </mark>
    );
    currentIndex += matchIndex + matchLength;
  }

  return result.length > 0 ? result : text;
};

export default function App() {
  const [currentView, setCurrentView] = useState('lead'); // 'lead' | 'danh-muc'

  // Lead states
  const [leads, setLeads] = useState([]);
  const [inventory, setInventory] = useState([]);
  const [promos, setPromos] = useState([]);
  const [loadError, setLoadError] = useState(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    Promise.all([fetchLeads(), fetchCarModels(), fetchPromotions()])
      .then(([leadData, carData, promoData]) => {
        setLeads(leadData);
        setInventory(carData);
        setPromos(promoData);
      })
      .catch((err) => setLoadError(err.message))
      .finally(() => setIsLoading(false));
  }, []);
  const [expandedLeads, setExpandedLeads] = useState(new Set());
  const [leadFilters, setLeadFilters] = useState({
    hot: false, warm: false, cold: false
  });
  const [leadSearch, setLeadSearch] = useState('');

  // Danh Muc states
  const [inventorySearch, setInventorySearch] = useState('');
  const [promoSearch, setPromoSearch] = useState('');

  // Chat states
  const [isChatOpen, setIsChatOpen] = useState(true);
  const [chatInputValue, setChatInputValue] = useState('');
  const [chatMessages, setChatMessages] = useState([]); // a new session starts blank
  const [chatSessionId, setChatSessionId] = useState(null);
  const [isSending, setIsSending] = useState(false);
  const [isImportModalOpen, setIsImportModalOpen] = useState(false);
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const [isImageModalOpen, setIsImageModalOpen] = useState(false);
  const [imageStatus, setImageStatus] = useState(null); // {enabled, model, reason}: the VLM, asked when "+" opens (ADR-049)

  // First-login tour (ADR-044): starts once the lead list has loaded; replay from the avatar menu.
  const [isTourOpen, setIsTourOpen] = useState(false);
  const startTour = () => {
    setCurrentView('lead');
    setIsChatOpen(true);
    setIsTourOpen(true);
  };
  useEffect(() => {
    if (!isLoading && !tourSeen()) startTour();
  }, [isLoading]);


  // Reloading the page = a new chat session (docs/spec/chat.md).
  useEffect(() => {
    startChatSession()
      .then(setChatSessionId)
      // An error block, not an agent reply: a reply without blocks used to blank the whole page.
      .catch((err) => setChatMessages((msgs) => (msgs.some((m) => m.id === 'session-error') ? msgs : [...msgs, {
        id: 'session-error', role: 'error', text: `Không mở được phiên chat (${err.message}). Tải lại trang để thử lại.`,
      }])));
  }, []);

  // Detail overlay (US-13) and cards touched by the last reply (highlight ~2 s).
  const [openLeadId, setOpenLeadId] = useState(null);
  const [detailVersion, setDetailVersion] = useState(0);
  const [highlighted, setHighlighted] = useState(new Set());
  const [chatStatus, setChatStatus] = useState('');
  const [liveSteps, setLiveSteps] = useState([]); // SSE `step` events of the turn in flight (ADR-047)
  const [flowSteps, setFlowSteps] = useState([]); // what the flow panel shows: live, else the last reply
  const [flowMeta, setFlowMeta] = useState({ timing: null, focus: null }); // that turn's timing + the step to open at
  const [flowTurn, setFlowTurn] = useState(0); // new turn → the flow panel starts over (its yellow cursor goes live)
  const [isFlowOpen, setIsFlowOpen] = useState(false);

  const refreshLeads = () => fetchLeads().then(setLeads).catch(() => {});

  // After any reply, reload the list (hidden / invalid leads drop out) and flash the touched cards.
  const afterReply = (reply) => {
    if (!reply.lead_ids?.length) return;
    refreshLeads();
    setDetailVersion((v) => v + 1);
    setHighlighted(new Set(reply.lead_ids.map(String)));
    setTimeout(() => setHighlighted(new Set()), 2000);
  };

  const agentMessage = (reply) => ({ id: `a-${reply.message_id ?? Date.now()}-${Math.random().toString(36).slice(2, 6)}`, role: 'agent', reply, text: reply.text });

  const runTurn = async (text, clientMsgId, source = 'chat') => {
    setIsSending(true);
    setChatStatus('');
    setLiveSteps([]);
    setFlowSteps([]);
    setFlowMeta({ timing: null, focus: null });
    setFlowTurn((n) => n + 1);
    const onStep = (event) => {
      setLiveSteps((s) => [...s, event]);
      setFlowSteps((s) => [...s, event]);
    };
    try {
      const reply = await sendChatMessage(chatSessionId, text, clientMsgId, setChatStatus, onStep, source);
      setChatMessages((msgs) => [...msgs, agentMessage(reply)]);
      if (reply.steps?.length) { setFlowSteps(reply.steps); setFlowMeta({ timing: reply.timing, focus: null }); }
      afterReply(reply);
    } catch (err) {
      // Retry resends the same text and client_msg_id: never written twice (ADR-040).
      setChatMessages((msgs) => [...msgs, { id: `err-${Date.now()}`, role: 'error', text: err.message, retry: { text, clientMsgId, source } }]);
    } finally {
      setIsSending(false);
      setChatStatus('');
      setLiveSteps([]);
    }
  };

  const sendToAgent = (text, source = 'chat') => {
    if (!text.trim() || !chatSessionId || isSending) return;
    const clientMsgId = newClientMsgId();
    setChatMessages((msgs) => [...msgs, { id: `u-${clientMsgId}`, role: 'user', text, source }]);
    runTurn(text, clientMsgId, source);
  };

  const retry = (msg) => {
    setChatMessages((msgs) => msgs.filter((m) => m.id !== msg.id));
    runTurn(msg.retry.text, msg.retry.clientMsgId, msg.retry.source);
  };

  const patchMessage = (id, patch) => setChatMessages((msgs) => msgs.map((m) => (m.id === id ? { ...m, ...patch(m) } : m)));

  // A button's write for a lead already written in this message joins that block: one "Đã cập nhật…" per lead,
  // the summary shown once (wireframe mục 7). A later change of the same field wins.
  const mergeWrites = (blocks) => {
    const uniq = (items, key) => [...new Map(items.map((x) => [key(x), x])).values()];
    const out = [];
    for (const b of blocks) {
      const i = b.kind === 'write' ? out.findIndex((x) => x.kind === 'write' && x.lead_id === b.lead_id) : -1;
      if (i < 0) {
        out.push(b);
        continue;
      }
      const a = out[i];
      out[i] = {
        ...a,
        ...b,
        changes: uniq([...(a.changes || []), ...(b.changes || [])], (c) => c.label),
        summary: {
          added: [...new Set([...(a.summary?.added || []), ...(b.summary?.added || [])])],
          replaced: uniq([...(a.summary?.replaced || []), ...(b.summary?.replaced || [])], (r) => r.new),
        },
        score: b.score || a.score,
        note: b.note || a.note,
      };
    }
    return out;
  };

  // A button press goes straight to the backend; no agent call (ADR-035).
  // The result of a button replaces the question in the same message: no new message.
  const handlePress = async (msg, actionId, choice) => {
    patchMessage(msg.id, (m) => ({ chosen: { ...(m.chosen || {}), [actionId]: choice } }));
    setIsSending(true);
    try {
      const reply = await pressAction(chatSessionId, actionId, choice);
      patchMessage(msg.id, (m) => {
        const blocks = mergeWrites(m.reply.blocks.flatMap((b) => (b.action_id === actionId ? reply.blocks : [b])));
        const merged = {
          ...m.reply,
          blocks,
          text: [m.reply.text, reply.text].filter(Boolean).join('\n\n'),
          can_undo: m.reply.can_undo || reply.can_undo,
          lead_ids: [...new Set([...(m.reply.lead_ids || []), ...(reply.lead_ids || [])])],
        };
        return { reply: merged, text: merged.text, undone: false };
      });
      afterReply(reply);
    } catch (err) {
      setChatMessages((msgs) => [...msgs, { id: `err-${Date.now()}`, role: 'error', text: err.message }]);
    } finally {
      setIsSending(false);
    }
  };

  const handleUndo = async (msg) => {
    patchMessage(msg.id, () => ({ undone: true }));
    setIsSending(true);
    try {
      if (msg.import_id) {
        await undoImport(msg.import_id);
        refreshLeads(); // the batch's leads became invalid: drop them from the list
      } else {
        afterReply(await undoChat(chatSessionId));
      }
    } catch (err) {
      patchMessage(msg.id, () => ({ undone: false }));
      setChatMessages((msgs) => [...msgs, { id: `err-${Date.now()}`, role: 'error', text: err.message }]);
    } finally {
      setIsSending(false);
    }
  };

  const handleReport = async (msg, reason) => {
    try {
      await reportReply(msg.reply.message_id, reason);
      patchMessage(msg.id, () => ({ reported: true }));
    } catch (err) {
      setChatMessages((msgs) => [...msgs, { id: `err-${Date.now()}`, role: 'error', text: err.message }]);
    }
  };

  const chatInputRef = useRef(null);
  // Prefill "#<id> " and put the cursor right after it, so the consultant just keeps typing.
  const chatAboutLead = (lead) => {
    setIsChatOpen(true);
    setChatInputValue(`#${lead.id} `);
    setTimeout(() => {
      const el = chatInputRef.current;
      if (el) {
        el.focus();
        el.setSelectionRange(el.value.length, el.value.length);
      }
    }, 50);
  };

  // Grow the chat box with its content (up to ~6 lines, then scroll inside).
  // Empty box stays one line: the long placeholder would otherwise wrap and make it tall.
  useEffect(() => {
    const el = chatInputRef.current;
    if (!el) return;
    el.style.height = 'auto';
    if (!chatInputValue) return;
    el.style.height = `${Math.min(el.scrollHeight + el.offsetHeight - el.clientHeight, 160)}px`;
  }, [chatInputValue, isChatOpen]);

  // Chat Search states
  const [isChatSearchOpen, setIsChatSearchOpen] = useState(false);
  const [chatSearchQuery, setChatSearchQuery] = useState('');
  const [currentMatchIndex, setCurrentMatchIndex] = useState(0);
  const chatContainerRef = useRef(null);

  // Keep the newest message in view: on every new message, while waiting, and when the chat reopens.
  useEffect(() => {
    const el = chatContainerRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [chatMessages, isSending, isChatOpen]);

  const toggleLeadFilter = (key) => setLeadFilters(f => ({ ...f, [key]: !f[key] }));

  // Lead counts (total regardless of search)
  const counts = {
    hot: leads.filter(l => l.rank === 'hot').length,
    warm: leads.filter(l => l.rank === 'warm').length,
    cold: leads.filter(l => l.rank === 'cold').length,
  };

  const displayedLeads = leads
    .filter(l => {
      // rank filter
      if (leadFilters.hot || leadFilters.warm || leadFilters.cold) {
        if (!leadFilters[l.rank]) return false;
      }
      // search filter
      if (leadSearch.trim()) {
        const query = removeAccents(leadSearch.trim());
        const cleanIdQuery = query.replace('#', '');

        const nameMatch = removeAccents(l.name).includes(query) || removeAccents(l.title + ' ' + l.name).includes(query);
        const idMatch = l.id.includes(cleanIdQuery);

        if (!nameMatch && !idMatch) return false;
      }
      return true;
    })
    .sort((a, b) => b.score - a.score);

  // Expand logic applies only to displayedLeads
  const isAllExpanded = displayedLeads.length > 0 &&
    displayedLeads.every(l => expandedLeads.has(l.id));

  const toggleExpandAll = () => {
    if (isAllExpanded) {
      setExpandedLeads(new Set());
    } else {
      const newSet = new Set(expandedLeads);
      displayedLeads.forEach(l => newSet.add(l.id));
      setExpandedLeads(newSet);
    }
  };

  const toggleExpand = (id) => {
    const newSet = new Set(expandedLeads);
    if (newSet.has(id)) {
      newSet.delete(id);
    } else {
      newSet.add(id);
    }
    setExpandedLeads(newSet);
  };

  // Danh Muc filtered
  const displayedInventory = inventory.filter(car =>
    removeAccents(car.name).includes(removeAccents(inventorySearch))
  );

  const displayedPromos = promos.filter(promo =>
    !promo.expired && removeAccents(promo.name).includes(removeAccents(promoSearch))
  );

  const handleAskAssistant = (lead) => {
    setIsChatOpen(true);
    setChatInputValue(`${lead.title.toLowerCase()} ${lead.name} #${lead.id} `);
  };

  // Chat search logic
  const chatSearchMatches = useMemo(() => {
    if (!chatSearchQuery.trim()) return [];
    const query = removeAccents(chatSearchQuery);

    return chatMessages.filter(m => {
      let t = "";
      if (m.text) t += m.text + " ";

      return removeAccents(t).includes(query);
    });
  }, [chatSearchQuery, chatMessages]);

  useEffect(() => {
    if (chatSearchMatches.length > 0) {
      setCurrentMatchIndex(0);
    }
  }, [chatSearchMatches]);

  const scrollToMatch = (index) => {
    if (chatSearchMatches.length === 0) return;
    setCurrentMatchIndex(index);
    const matchMsg = chatSearchMatches[index];
    const el = document.getElementById(`chat-msg-${matchMsg.id}`);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  };

  return (
    <div className="flex h-screen bg-background text-textMain overflow-hidden font-sans relative">

      {/* FIXED CHAT BUTTON - 1 single global button */}
      <button
        onClick={() => setIsChatOpen(!isChatOpen)}
        className={`fixed top-[15px] right-6 p-2 rounded-full shadow-md transition-all duration-300 z-50 flex items-center justify-center border ${
          isChatOpen
            ? 'bg-background text-primary border-primary hover:bg-surface'
            : 'bg-primary text-white border-primary hover:bg-primary/90'
        }`}
        title={isChatOpen ? 'Đóng trợ lý AI' : 'Mở trợ lý AI'}
        aria-label={isChatOpen ? 'Đóng trợ lý AI' : 'Mở trợ lý AI'}
      >
        <MessageSquare size={16} />
      </button>

      {/* NARROW SIDEBAR */}
      <aside className="w-[72px] bg-primary flex flex-col items-center py-6 flex-shrink-0 z-20 shadow-lg">
        <div className="w-11 h-11 rounded-xl bg-white flex items-center justify-center mb-8 cursor-pointer">
          <img src={logoSymbol} alt="AutoLead" className="w-8" />
        </div>

        <div className="flex flex-col gap-4 w-full px-2">
          <button
            onClick={() => setCurrentView('lead')}
            className={`w-full flex justify-center py-3 rounded-lg transition-colors ${currentView === 'lead' ? 'bg-white/20 text-white' : 'text-white/60 hover:bg-white/10 hover:text-white'}`}
            title="Lead"
          >
            <Users size={22} />
          </button>
          <button
            onClick={() => setCurrentView('danh-muc')}
            className={`w-full flex justify-center py-3 rounded-lg transition-colors ${currentView === 'danh-muc' ? 'bg-white/20 text-white' : 'text-white/60 hover:bg-white/10 hover:text-white'}`}
            title="Danh mục"
          >
            <LayoutList size={22} />
          </button>
        </div>

        <div className="mt-auto flex flex-col items-center gap-3">
          <button
            onClick={() => setCurrentView('privacy')}
            className={`p-2 rounded-lg transition-colors ${currentView === 'privacy' ? 'bg-white/20 text-white' : 'text-white/60 hover:bg-white/10 hover:text-white'}`}
            title="Quyền riêng tư"
            aria-label="Quyền riêng tư"
          >
            <Shield size={18} />
          </button>
          <ThemeToggle />
          <AccountMenu onReplayTour={startTour} />
        </div>
      </aside>

      {/* MAIN CONTENT AREA */}
      <main className="flex-1 flex flex-col h-full overflow-hidden relative transition-all duration-300">

        {currentView === 'lead' && (
          <>
            {/* TOP BAR - LEAD */}
            <header className="min-h-16 py-3 px-6 pr-16 flex items-center justify-between border-b border-border bg-background flex-shrink-0 z-10">
              <div data-tour="lead-filters" className="flex flex-wrap items-center gap-x-6 gap-y-2 flex-1">
                <h1 className="text-xl font-bold whitespace-nowrap">Khách hàng</h1>

                <div className="relative flex-1 min-w-[160px] max-w-80">
                  <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" size={16} />
                  <input
                    type="text"
                    placeholder="Tìm kiếm..."
                    value={leadSearch}
                    onChange={(e) => setLeadSearch(e.target.value)}
                    className="pl-9 pr-4 py-1.5 w-full rounded-md border border-border bg-surface focus:outline-none focus:border-primary text-sm transition-colors"
                  />
                </div>

                <div className="flex items-center gap-2 text-sm flex-shrink-0">
                  <button onClick={() => toggleLeadFilter('hot')} className={`px-3 py-1.5 rounded-full border flex items-center gap-2 transition-colors ${leadFilters.hot ? 'bg-pastel-red text-pastel-redText border-pastel-redText/30' : 'bg-surface border-border hover:bg-border'}`}>
                    Hot <span className="text-xs bg-background/60 px-1.5 rounded font-medium text-textMain">{counts.hot}</span>
                  </button>
                  <button onClick={() => toggleLeadFilter('warm')} className={`px-3 py-1.5 rounded-full border flex items-center gap-2 transition-colors ${leadFilters.warm ? 'bg-pastel-yellow text-pastel-yellowText border-pastel-yellowText/30' : 'bg-surface border-border hover:bg-border'}`}>
                    Warm <span className="text-xs bg-background/60 px-1.5 rounded font-medium text-textMain">{counts.warm}</span>
                  </button>
                  <button onClick={() => toggleLeadFilter('cold')} className={`px-3 py-1.5 rounded-full border flex items-center gap-2 transition-colors ${leadFilters.cold ? 'bg-pastel-blue text-pastel-blueText border-pastel-blueText/30' : 'bg-surface border-border hover:bg-border'}`}>
                    Cold <span className="text-xs bg-background/60 px-1.5 rounded font-medium text-textMain">{counts.cold}</span>
                  </button>
                  <div className="w-px h-5 bg-border mx-1"></div>
                  <button onClick={toggleExpandAll} className="px-3 py-1.5 rounded text-primary hover:bg-primary/5 transition-colors font-medium">
                    {isAllExpanded ? 'Collapse all' : 'Expand all'}
                  </button>
                </div>
              </div>
              <div className="w-8 flex-shrink-0"></div> {/* spacer for fixed chat button */}
            </header>

            {/* LIST AREA */}
            <div data-tour="lead-list" className="flex-1 overflow-y-auto overflow-x-hidden p-6 bg-surface/30">
              <div className="max-w-5xl mx-auto space-y-3 pb-20">
                {displayedLeads.length > 0 ? (
                  displayedLeads.map((lead, i) => {
                    const isExpanded = expandedLeads.has(lead.id);
                    return (
                      <div key={lead.id} className={`border border-border rounded-xl shadow-sm transition-colors duration-700 overflow-hidden flex flex-col ${highlighted.has(lead.id) ? 'bg-primary/10' : 'bg-background'}`}>

                        {/* ROW 1 */}
                        <div className="p-4 px-5 border-b border-border/50 flex items-start gap-4">

                          {/* Col 1: Tên + tag */}
                          <div className="w-1/4 min-w-[200px]">
                            <div className="font-bold text-base flex flex-col items-start gap-1">
                              <div>
                                <button onClick={() => setOpenLeadId(lead.id)} className="hover:text-primary hover:underline text-left">{lead.title} {lead.name}</button>
                                <span className="text-muted font-normal text-sm ml-2">#{lead.id}</span>
                              </div>
                              {lead.channels?.full_name && (
                                <span className="text-xs font-normal text-muted">{lead.channels.full_name}</span>
                              )}
                              {lead.pendingProcessing && (
                                <span className="text-[10px] px-2 py-0.5 rounded border bg-surface border-border text-muted font-normal">chờ xử lý</span>
                              )}
                              {lead.tag && (
                                <span className="text-[10px] px-2 py-0.5 rounded uppercase tracking-wider font-semibold border bg-surface border-border text-muted">
                                  {lead.tag}
                                </span>
                              )}
                            </div>
                          </div>

                          {/* Col 2: Kênh liên lạc */}
                          <div className="flex-1 flex flex-col gap-1 text-sm text-muted justify-center min-w-[150px]">
                            {lead.channels?.zalo && <div>Zalo: <span className="text-textMain">{lead.channels.zalo}</span></div>}
                            {lead.channels?.messenger && <div>Messenger: <span className="text-textMain">{lead.channels.messenger}</span></div>}
                            {lead.channels?.phone && <div>SĐT: <span className="text-textMain">{lead.channels.phone}</span></div>}
                          </div>

                          {/* Col 3: Xe + Thời gian */}
                          <div className="flex-1 flex flex-col gap-1 text-sm">
                            <div className="font-medium text-textMain">
                              {lead.carModel}
                            </div>
                            <div className="text-muted">
                              {lead.lastContactDate}
                            </div>
                          </div>

                          {/* Col 4: Score + Arrow */}
                          <div data-tour={i === 0 ? 'lead-score' : undefined} className="w-[10%] min-w-[70px] flex flex-col items-end gap-3 justify-start pr-2">
                            <button
                              onClick={() => handleAskAssistant(lead)}
                              className={`w-12 h-12 rounded-full font-bold text-lg shadow-sm border flex items-center justify-center transition-transform hover:scale-105 ${getScoreButtonColors(lead.rank)}`}
                              title={`${lead.score} điểm · hạng ${lead.rank}`}
                              aria-label={`${lead.score} điểm · hạng ${lead.rank}`}
                            >
                              {lead.score}
                            </button>
                            <button
                              onClick={() => toggleExpand(lead.id)}
                              className="text-muted hover:text-textMain transition-colors w-12 flex justify-center cursor-pointer p-1 rounded hover:bg-surface"
                            >
                              <ChevronDown size={20} className={`transition-transform duration-300 ${isExpanded ? 'rotate-180 text-primary' : ''}`} />
                            </button>
                          </div>
                        </div>

                        {/* ROW 2: EXPANDED CONTENT */}
                        {isExpanded && (
                          <div className="p-6 bg-surface/10 animate-in fade-in slide-in-from-top-2 duration-200">
                            <div className="flex gap-8">

                              {/* Left Column: HỒ SƠ NGOÀI LỀ */}
                              <div className="flex-1">
                                <div className="text-[10px] font-bold uppercase tracking-widest text-muted mb-4 flex items-center gap-2">
                                  <span>HỒ SƠ NGOÀI LỀ</span>
                                  <div className="flex-1 h-px bg-border"></div>
                                </div>
                                {lead.summary_md ? (
                                  <div className="prose dark:prose-invert prose-sm max-w-none text-muted prose-headings:text-[10px] prose-headings:font-bold prose-headings:uppercase prose-headings:tracking-widest prose-headings:mt-4 prose-headings:mb-1 prose-p:my-1 prose-p:text-textMain prose-p:text-sm prose-strong:text-textMain">
                                    <ReactMarkdown remarkPlugins={[remarkGfm]}>{lead.summary_md}</ReactMarkdown>
                                  </div>
                                ) : (
                                  <div className="text-muted italic text-sm">Chưa có ghi chép</div>
                                )}
                              </div>

                              {/* Right Column: VÌ SAO NÓNG */}
                              <div className="flex-1">
                                <div className="text-[10px] font-bold uppercase tracking-widest text-muted mb-4 flex items-center gap-2">
                                  <span>VÌ SAO NÓNG (tối đa 5)</span>
                                  <div className="flex-1 h-px bg-border"></div>
                                </div>
                                <div className="space-y-3 text-sm">
                                  {lead.reasons.length > 0 ? lead.reasons.map((r, i) => (
                                    <div key={i} className="flex items-start gap-2 group">
                                      <Check size={16} className="text-pastel-greenText shrink-0" />
                                      <span className="flex-1">{r.text}</span>
                                      <div className="relative">
                                        <Paperclip size={16} className="text-muted cursor-help peer hover:text-primary transition-colors" />
                                        <div className="absolute right-0 bottom-full mb-1 hidden peer-hover:block w-56 p-3 bg-textMain text-background text-xs rounded shadow-lg z-20 font-mono leading-relaxed">
                                          "{r.rawText}"<br/><span className="text-muted text-[10px] uppercase tracking-wider">{r.date} - {r.source}</span>
                                        </div>
                                      </div>
                                    </div>
                                  )) : <div className="text-muted italic">Chưa rõ</div>}
                                </div>
                                <div className="flex justify-end mt-3">
                                  <button
                                    onClick={() => setOpenLeadId(lead.id)}
                                    className="flex items-center gap-1 text-xs font-medium text-primary px-2 py-1 rounded hover:bg-primary/5 transition-colors"
                                    title="Lịch sử"
                                  >
                                    <History size={14} />Lịch sử
                                  </button>
                                </div>
                              </div>

                            </div>
                          </div>
                        )}
                      </div>
                    );
                  })
                ) : (
                  <div className="text-center text-muted py-12 italic bg-background border border-border rounded-xl">
                    {isLoading ? <span className="animate-pulse">Đang tải dữ liệu…</span>
                      : loadError ? `Không tải được dữ liệu từ máy chủ (${loadError})` : 'Không tìm thấy khách nào'}
                  </div>
                )}
              </div>
            </div>
          </>
        )}

        {currentView === 'privacy' && <Privacy />}

        {openLeadId && (
          <LeadDetail
            leadId={openLeadId}
            version={detailVersion}
            onClose={() => setOpenLeadId(null)}
            onChat={chatAboutLead}
          />
        )}

        {currentView === 'danh-muc' && (
          <>
            {/* TOP BAR - DANH MUC */}
            <header className="h-16 px-6 pr-16 flex items-center justify-between border-b border-border bg-background flex-shrink-0 z-10">
              <h1 className="text-xl font-bold whitespace-nowrap">Danh mục</h1>
              <div className="w-8 flex-shrink-0"></div> {/* spacer for fixed chat button */}
            </header>

            {/* TWO COLUMNS */}
            <div className="flex-1 flex overflow-hidden">
              {/* XE COLUMN */}
              <div className="flex-1 flex flex-col border-r border-border bg-surface/30">
                <div className="p-4 bg-background border-b border-border sticky top-0 z-10 shadow-sm">
                  <div className="relative">
                    <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" size={16} />
                    <input
                      type="text"
                      placeholder="Tìm tên xe..."
                      value={inventorySearch}
                      onChange={e => setInventorySearch(e.target.value)}
                      className="pl-9 pr-4 py-2 w-full rounded-md border border-border bg-surface focus:outline-none focus:border-primary text-sm transition-colors"
                    />
                  </div>
                </div>
                <div className="flex-1 overflow-auto p-6 space-y-4">
                  {displayedInventory.length > 0 ? displayedInventory.map(car => (
                    <div key={car.car_model_id} className="bg-background border border-border rounded-xl p-5 shadow-sm">
                      <div className="font-bold text-lg mb-4">{car.name}</div>
                      <table className="w-full text-sm text-left">
                        <thead>
                          <tr className="text-xs uppercase tracking-wider text-muted border-b border-border">
                            <th className="pb-2 font-medium">Màu</th>
                            <th className="pb-2 font-medium">Giá</th>
                            <th className="pb-2 font-medium text-right">Tồn kho</th>
                          </tr>
                        </thead>
                        <tbody>
                          {car.colors.map((c, i) => (
                            <tr key={i} className="border-b border-border/50 last:border-0">
                              <td className="py-2.5 flex items-center gap-2">
                                <span className="w-3 h-3 rounded-full border border-border/50 shadow-inner" style={{backgroundColor: c.hex}}></span>
                                <span>{c.color}</span>
                              </td>
                              <td className="py-2.5 font-medium">{c.price}</td>
                              <td className="py-2.5 text-right">
                                {c.stock_qty === 0 ? (
                                  <span className="text-xs bg-pastel-red text-pastel-redText px-2 py-0.5 rounded font-medium">hết hàng</span>
                                ) : (
                                  <span>{c.stock_qty}</span>
                                )}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )) : (
                    <div className="text-center text-muted py-8 italic">
                      {isLoading ? <span className="animate-pulse">Đang tải dữ liệu…</span> : 'Không tìm thấy xe phù hợp'}
                    </div>
                  )}
                </div>
              </div>

              {/* KHUYEN MAI COLUMN */}
              <div className="flex-1 flex flex-col bg-surface/30">
                <div className="p-4 bg-background border-b border-border sticky top-0 z-10 shadow-sm">
                  <div className="relative">
                    <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-muted" size={16} />
                    <input
                      type="text"
                      placeholder="Tìm khuyến mại..."
                      value={promoSearch}
                      onChange={e => setPromoSearch(e.target.value)}
                      className="pl-9 pr-4 py-2 w-full rounded-md border border-border bg-surface focus:outline-none focus:border-primary text-sm transition-colors"
                    />
                  </div>
                </div>
                <div className="flex-1 overflow-auto p-6 space-y-4">
                  {displayedPromos.length > 0 ? displayedPromos.map(promo => (
                    <div key={promo.id} className="bg-background border border-border rounded-xl p-5 shadow-sm">
                      <div className="font-bold text-base mb-1">{promo.name}</div>
                      <div className="text-xs text-muted mb-3 font-mono">Hiệu lực: {promo.validFrom} – {promo.validTo}</div>
                      <div className="flex gap-2 flex-wrap mb-4">
                        {promo.models.map((m, i) => (
                          <span key={i} className="text-[10px] uppercase tracking-wider bg-surface border border-border px-2 py-1 rounded text-muted font-medium">{m}</span>
                        ))}
                      </div>
                      <details className="group">
                        <summary className="text-xs font-medium text-primary cursor-pointer list-none flex items-center gap-1 hover:underline">
                          Nội dung gốc
                          <ChevronDown size={14} className="group-open:rotate-180 transition-transform" />
                        </summary>
                        <div className="mt-2 p-3 bg-surface border border-border rounded text-sm text-textMain leading-relaxed font-mono">
                          {promo.content}
                        </div>
                      </details>
                    </div>
                  )) : (
                    <div className="text-center text-muted py-8 italic">
                      {isLoading ? <span className="animate-pulse">Đang tải dữ liệu…</span> : 'Không tìm thấy khuyến mại phù hợp'}
                    </div>
                  )}
                </div>
              </div>
            </div>
          </>
        )}
      </main>

      {isChatOpen && isFlowOpen && (
        <FlowPanel key={`${flowTurn}-${flowMeta.focus ?? ''}`} events={flowSteps} timing={flowMeta.timing} focus={flowMeta.focus} sending={isSending} onClose={() => setIsFlowOpen(false)} />
      )}

      {/* RIGHT CHAT SIDEBAR */}
      {isChatOpen && (
        <aside data-tour="chat" className="w-[380px] bg-background border-l border-border flex flex-col shadow-[-8px_0_24px_rgba(0,0,0,0.04)] flex-shrink-0 animate-in slide-in-from-right duration-300 z-30 relative">
          <div className="h-16 bg-primary text-white px-4 pr-16 flex items-center justify-between shadow-sm">
            <div className="flex items-center gap-2 font-medium">
              <MessageSquare size={16} />
              Trợ lý AI
            </div>
            <div className="flex items-center gap-2">
              <button onClick={() => setIsFlowOpen(!isFlowOpen)} className={`flex items-center gap-1 px-2 py-1 rounded text-xs transition-colors ${isFlowOpen ? 'bg-white/20' : 'hover:bg-white/10'}`} title="Sơ đồ luồng AI">
                <Workflow size={14} />Luồng AI
              </button>
              <button onClick={() => setIsChatSearchOpen(!isChatSearchOpen)} className={`p-1.5 rounded transition-colors ${isChatSearchOpen ? 'bg-white/20' : 'hover:bg-white/10'}`} title="Tìm trong chat">
                <Search size={16} />
              </button>
            </div>
          </div>

          {/* CHAT SEARCH BAR */}
          {isChatSearchOpen && (
            <div className="p-3 bg-surface border-b border-border flex items-center gap-2 animate-in slide-in-from-top-1 duration-200">
              <div className="relative flex-1">
                <input
                  type="text"
                  autoFocus
                  placeholder="Tìm tin nhắn..."
                  value={chatSearchQuery}
                  onChange={(e) => setChatSearchQuery(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Escape') {
                      setIsChatSearchOpen(false);
                      setChatSearchQuery('');
                    } else if (e.key === 'Enter') {
                      if (chatSearchMatches.length > 0) {
                        scrollToMatch((currentMatchIndex + 1) % chatSearchMatches.length);
                      }
                    }
                  }}
                  className="w-full pl-3 pr-8 py-1.5 text-sm rounded border border-border bg-background focus:outline-none focus:border-primary"
                />
                {chatSearchQuery && (
                  <button onClick={() => setChatSearchQuery('')} className="absolute right-2 top-1/2 -translate-y-1/2 text-muted hover:text-textMain">
                    <X size={16} />
                  </button>
                )}
              </div>

              <div className="flex items-center gap-1 text-xs text-muted flex-shrink-0">
                {chatSearchQuery ? (
                  <span>{chatSearchMatches.length > 0 ? `${currentMatchIndex + 1}/${chatSearchMatches.length}` : '0 kết quả'}</span>
                ) : null}
                <div className="flex flex-col ml-1">
                  <button onClick={() => scrollToMatch((currentMatchIndex - 1 + chatSearchMatches.length) % chatSearchMatches.length)} disabled={chatSearchMatches.length === 0} className="hover:bg-border rounded p-0.5 disabled:opacity-50"><ChevronUp size={12}/></button>
                  <button onClick={() => scrollToMatch((currentMatchIndex + 1) % chatSearchMatches.length)} disabled={chatSearchMatches.length === 0} className="hover:bg-border rounded p-0.5 disabled:opacity-50"><ChevronDown size={12}/></button>
                </div>
              </div>
            </div>
          )}

          <div className="flex-1 overflow-auto p-4 space-y-5 bg-surface/30" ref={chatContainerRef}>
            {chatMessages.map((msg) => (
              <div key={msg.id} id={`chat-msg-${msg.id}`} className={`flex flex-col gap-1 ${msg.role === 'user' ? 'items-end' : 'items-start'}`}>
                {msg.role === 'user' && msg.source === 'image' && (
                  <div className="text-[11px] text-muted flex items-center gap-1"><ImageIcon size={11} />Đoạn chat đọc từ ảnh chụp (đã duyệt)</div>
                )}
                {msg.role === 'user' && (
                  <div className="border p-3 text-sm whitespace-pre-wrap max-w-[90%] shadow-sm leading-relaxed bg-primary text-white border-primary rounded-2xl rounded-tr-sm">
                    {isChatSearchOpen ? highlightText(msg.text, chatSearchQuery) : msg.text}
                  </div>
                )}
                {msg.role === 'agent' && (
                  <>
                    <div className="text-[10px] uppercase tracking-wider text-muted ml-1 font-bold">Trợ lý</div>
                    <AgentReply
                      msg={msg}
                      busy={isSending}
                      onPress={(actionId, choice) => handlePress(msg, actionId, choice)}
                      onUndo={() => handleUndo(msg)}
                      onReport={(reason) => handleReport(msg, reason)}
                      onOpenLead={(id) => setOpenLeadId(String(id))}
                      onShowFlow={(steps, focus, timing) => { setFlowSteps(steps); setFlowMeta({ timing, focus }); setIsFlowOpen(true); }}
                    />
                  </>
                )}
                {msg.role === 'error' && (
                  <div className="flex items-center gap-3 p-3 bg-pastel-red rounded-xl text-sm text-pastel-redText max-w-[90%]">
                    <span className="flex-1">{msg.text}</span>
                    {msg.retry && (
                      <button onClick={() => retry(msg)} disabled={isSending} className="flex items-center gap-1 underline disabled:opacity-50">
                        <RotateCcw size={13} />Thử lại
                      </button>
                    )}
                  </div>
                )}
              </div>
            ))}
            {isSending && (liveSteps.length ? <LiveSteps events={liveSteps} /> : (
              <div className="text-xs text-muted italic ml-1 animate-pulse">{chatStatus || 'Trợ lý đang xử lý…'}</div>
            ))}
          </div>

          <div className="p-4 bg-background border-t border-border">
            <div data-tour="chat-input" className="flex items-end gap-2 relative">
              <div className="relative">
                <button
                  onClick={() => {
                    if (!isMenuOpen) chatImageStatus().then(setImageStatus);
                    setIsMenuOpen(!isMenuOpen);
                  }}
                  className="p-2.5 bg-surface hover:bg-surface/80 border border-border rounded-lg text-muted transition-colors h-[42px] flex items-center justify-center"
                  title="Thêm"
                >
                  <Plus size={16} />
                </button>
                {isMenuOpen && (
                  <div className="absolute bottom-full left-0 mb-2 w-60 bg-background border border-border shadow-lg rounded-xl overflow-hidden z-50 animate-in slide-in-from-bottom-2 duration-200">
                    <button
                      onClick={() => {
                        setIsMenuOpen(false);
                        setIsImportModalOpen(true);
                      }}
                      className="w-full text-left px-4 py-2.5 text-sm hover:bg-surface transition-colors"
                    >
                      Bảng tính
                    </button>
                    <button
                      onClick={() => {
                        if (!imageStatus?.enabled) return;
                        setIsMenuOpen(false);
                        setIsImageModalOpen(true);
                      }}
                      disabled={!imageStatus?.enabled}
                      className="w-full text-left px-4 py-2.5 text-sm hover:bg-surface transition-colors disabled:opacity-60 disabled:cursor-not-allowed disabled:hover:bg-transparent"
                      title={imageStatus?.enabled ? `Đọc ảnh chụp đoạn chat bằng ${imageStatus.model}` : imageStatus?.reason || 'Đang kiểm tra VLM…'}
                    >
                      Ảnh chụp đoạn chat
                      <span className="block text-[11px] text-muted leading-snug">
                        {!imageStatus ? 'Đang kiểm tra VLM…' : imageStatus.enabled ? `VLM ${imageStatus.model}${imageStatus.local ? ' · trên máy chủ' : ''}` : imageStatus.reason}
                      </span>
                    </button>
                  </div>
                )}
              </div>
              <div className="relative flex-1">
                <textarea
                  ref={chatInputRef}
                  rows={1}
                  value={chatInputValue}
                  onChange={(e) => setChatInputValue(e.target.value)}
                  onKeyDown={(e) => {
                    // Enter sends, Shift+Enter adds a new line.
                    if (e.key === 'Enter' && !e.shiftKey) {
                      e.preventDefault();
                      if (chatInputValue.trim() && !isSending) {
                        sendToAgent(chatInputValue);
                        setChatInputValue('');
                      }
                    }
                  }}
                  placeholder="Kể về khách… Kênh liên lạc: SĐT [0912 345 678] · Zalo [..] · Messenger [..]"
                  className="block w-full pl-4 pr-10 py-2.5 bg-surface border border-border rounded-lg text-sm resize-none focus:outline-none focus:border-primary transition-colors"
                />
                <button
                  onClick={() => { if (chatInputValue.trim() && !isSending) { sendToAgent(chatInputValue); setChatInputValue(''); } }}
                  disabled={isSending}
                  className="absolute right-2 bottom-1.5 p-1.5 text-primary hover:bg-primary/10 rounded-md transition-colors disabled:opacity-50"
                >
                  <Send size={16} />
                </button>
              </div>
            </div>
          </div>
        </aside>
      )}

      {isImageModalOpen && (
        <ImageModal
          leads={leads}
          model={imageStatus?.model}
          onClose={() => setIsImageModalOpen(false)}
          onSend={(text) => {
            setIsImageModalOpen(false);
            sendToAgent(text, 'image');
          }}
        />
      )}

      {isImportModalOpen && (
        <ImportModal
          onClose={() => setIsImportModalOpen(false)}
          onDone={(job) => {
            setIsImportModalOpen(false);
            if (job && job.status === 'done' && job.tiers) {
              // Summary in the chat, frontend only: no API call, no LLM (wireframe mục 9).
              const text = `Đã nạp ${job.counts.done} khách từ ${job.filename}: ${job.tiers.hot || 0} hot · ${job.tiers.warm || 0} warm · ${job.tiers.cold || 0} cold`;
              const msgId = `sys-import-${Date.now()}`;
              setChatMessages((msgs) => [...msgs, {
                id: msgId,
                role: 'agent',
                text,
                import_id: job.import_id,
                reply: { message_id: msgId, text, can_undo: true, blocks: [{ kind: 'notice', level: 'info', text }] },
              }]);
              afterReply({ lead_ids: job.rows.filter(r => r.state === 'done' && r.lead_id).map(r => r.lead_id) });
            } else if (job && job.status === 'undone') {
              refreshLeads();
            }
          }}
          openLeadDetail={(id) => setOpenLeadId(String(id))}
        />
      )}

      {isTourOpen && <Tour onClose={() => setIsTourOpen(false)} />}
    </div>
  );
}
