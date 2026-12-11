"use client";

import { useEffect, useRef, useState } from "react";
import { createAssistantWorkflow, syncBackendData, ensureSynced } from "@/lib/clubmind-store";
import { apiBase } from "@/lib/api-base";
import Markdown from "@/components/Markdown";
import {
  Search, Bell, Sparkles, Paperclip, Mic, ArrowUp, Plus,
  MessageSquare, Clock3, Users, CalendarDays, BookOpen,
  ChevronRight, MoreHorizontal, PanelRightClose, BrainCircuit,
  CheckCircle2, Circle, SlidersHorizontal, Volume2
} from "lucide-react";

type PipelineStep = { agent: string; status: string; duration_ms: number; output?: Record<string, unknown> };
type ChatMessage = { id?: string; role: "assistant" | "user"; text: string; pipeline?: PipelineStep[]; memories?: unknown[]; confirm?: boolean };
type Conversation = {
  id: string; title: string; channel: string; updated_at: string;
  message_count: number; preview: string;
};
const ACTIVE_CONV_KEY = "clubmind_active_conversation_v1";
const CHANNEL_LABEL: Record<string, string> = { web: "网页", miniprogram: "小程序", qq: "QQ 群" };

function cleanForSpeech(t: string): string {
  return t.replace(/[*_`#>|]/g, "").replace(/https?:\/\/\S+/g, "链接")
    .replace(/\s{2,}/g, " ").trim().slice(0, 300);
}

function summarizeStep(step: PipelineStep): string {
  const o = (step.output || {}) as any;
  if (step.agent.includes("成员")) return o.picks?.length ? "推荐：" + o.picks.map((p: any) => p.name).join("、") : "成员档案为空";
  if (step.agent.includes("财务")) return `预算合计 ${Math.round(o.total ?? 0)} 元 · ${o.items?.length ?? 0} 项${o.over_budget ? "（超支已标注）" : ""}`;
  if (step.agent.includes("活动")) return `${o.title ?? ""} · ${o.event_date ?? ""} · ${o.venue ?? "场地待定"}`;
  if (step.agent.includes("宣传")) return "推文与群通知草稿已生成";
  return "完成";
}

const initialMessages: ChatMessage[] = [
  {
    role: "assistant",
    text: "你好！我是 ClubMind，你的社团智能管理伙伴。你可以直接告诉我想完成的工作，我会根据需求协调相应的专业智能体，并结合社团已有的资料和历史记录为你提供帮助。"
  }
];

const agentItems = [
  { name: "活动策划 Agent", detail: "活动主题、流程与资源协调", icon: CalendarDays, color: "blue" },
  { name: "成员管理 Agent", detail: "成员档案、兴趣与参与情况", icon: Users, color: "green" },
  { name: "社团管理 Agent", detail: "学校制度、审批与档案", icon: BookOpen, color: "gold" },
  { name: "时间轴记忆 Agent", detail: "历史事件、决策与长期记忆", icon: Clock3, color: "purple" }
];

const suggestions = [
  { title: "策划一场活动", desc: "从主题构思到执行安排", icon: CalendarDays, prompt: "帮我策划一场音乐剧主题交流活动。" },
  { title: "查询成员情况", desc: "了解成员兴趣与参与记录", icon: Users, prompt: "帮我查询近期对音乐剧感兴趣、愿意参与分享的成员。" },
  { title: "回顾历史记录", desc: "找回过去的活动与决策", icon: Clock3, prompt: "帮我回顾社团上一次音乐剧交流活动的情况。" },
  { title: "整理社团事务", desc: "处理通知、档案和会议", icon: BookOpen, prompt: "帮我整理本周社团需要处理的行政事务。" }
];

export default function Assistant() {
  const [messages, setMessages] = useState<ChatMessage[]>(initialMessages);
  const [input, setInput] = useState("");
  const [showContext, setShowContext] = useState(true);
  const [activeMode, setActiveMode] = useState<"auto" | "manual">("auto");
  const [selectedAgent, setSelectedAgent] = useState("活动策划 Agent");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [historyQuery, setHistoryQuery] = useState("");
  const [restoring, setRestoring] = useState(true);
  const [memoryHint, setMemoryHint] = useState<string | null>(null);
  const [pendingConfirmation, setPendingConfirmation] = useState(false);
  const [sending, setSending] = useState(false);
  const [memoriesUsed, setMemoriesUsed] = useState<any[]>([]);
  const [runPhase, setRunPhase] = useState<"idle" | "running" | "done">("idle");
  const [voiceMode, setVoiceMode] = useState(false);
  const [speakingId, setSpeakingId] = useState<string | null>(null);
  const [synthHint, setSynthHint] = useState<string | null>(null);
  const audioCacheRef = useRef<Map<string, string>>(new Map());
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const historyKeyword = historyQuery.trim().toLowerCase();
  const visibleConversations = historyKeyword
    ? conversations.filter(c => `${c.title} ${c.preview} ${CHANNEL_LABEL[c.channel] || c.channel || ""}`.toLowerCase().includes(historyKeyword))
    : conversations;

  async function refreshConversations() {
    try {
      const resp = await fetch(`${apiBase()}/api/conversations?club_id=1&limit=50`);
      if (resp.ok) setConversations(await resp.json());
    } catch { /* 后端离线时保留当前对话 */ }
  }

  async function loadConversation(id: string) {
    setRestoring(true);
    try {
      const resp = await fetch(`${apiBase()}/api/conversations/${encodeURIComponent(id)}`);
      if (!resp.ok) throw new Error("会话不存在");
      const detail = await resp.json();
      const restored: ChatMessage[] = (detail.messages || []).map((m: any, index: number) => ({
        id: `h-${index}`,
        role: m.role === "user" ? "user" : "assistant",
        text: m.content || ""
      }));
      setMessages([...initialMessages, ...restored]);
      setConversationId(id);
      window.localStorage.setItem(ACTIVE_CONV_KEY, id);
      setMemoryHint(`已从后端恢复 ${restored.length} 条消息，网页 / 小程序 / QQ 共用这份记忆`);
    } catch {
      window.localStorage.removeItem(ACTIVE_CONV_KEY);
      setConversationId(null);
      setMessages(initialMessages);
      setMemoryHint("历史会话读取失败，已开始新对话");
    } finally {
      setRestoring(false);
      setHistoryOpen(false);
      setHistoryQuery("");
    }
  }

  function newChat() {
    window.localStorage.removeItem(ACTIVE_CONV_KEY);
    setConversationId(null);
    setMessages(initialMessages);
    setPendingConfirmation(false);
    setMemoriesUsed([]);
    setRunPhase("idle");
    setHistoryOpen(false);
    setHistoryQuery("");
    setMemoryHint("已开始新对话 · 之前的对话仍在历史记录中，AI 可跨会话引用");
    refreshConversations();
  }

  useEffect(() => {
    ensureSynced(apiBase());
    refreshConversations();
    const saved = window.localStorage.getItem(ACTIVE_CONV_KEY);
    if (saved) loadConversation(saved);
    else setRestoring(false);
  }, []);

  useEffect(() => {
    if (!memoryHint) return;
    const timer = setTimeout(() => setMemoryHint(null), 5000);
    return () => clearTimeout(timer);
  }, [memoryHint]);

  async function speak(text: string, msgId: string) {
    if (!text) return;
    if (audioRef.current) { audioRef.current.pause(); audioRef.current = null; }
    const cached = audioCacheRef.current.get(msgId);
    const play = (url: string) => {
      const audio = new Audio(url);
      audioRef.current = audio;
      setSpeakingId(msgId);
      audio.onended = () => setSpeakingId(null);
      audio.play().catch(() => {
        setSpeakingId(null);
        setSynthHint("浏览器拦了自动播放，点一下「Dylan 京腔」按钮就能听");
      });
    };
    if (cached) { play(cached); return; }
    const base = apiBase();
    setSynthHint("Dylan 正在开口…");
    try {
      const resp = await fetch(`${base}/api/tts`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: cleanForSpeech(text), voice: "Dylan" })
      });
      if (!resp.ok) throw new Error(`TTS ${resp.status}`);
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      audioCacheRef.current.set(msgId, url);
      setSynthHint(null);
      play(url);
    } catch {
      setSynthHint("语音合成失败，请确认后端已启动且能连上百炼");
      setTimeout(() => setSynthHint(null), 3500);
    }
  }

  async function sendMessage(value?: string) {
    const text = (value ?? input).trim();
    if (!text || sending) return;
    setMessages((current) => [...current, { role: "user", text }]);
    setInput("");
    setSending(true);
    setRunPhase("running");
    try {
      const base = apiBase();
      const response = await fetch(`${base}/api/assistant/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ club_id: 1, conversation_id: conversationId, message: text, channel: "web" })
      });
      if (!response.ok) throw new Error(`API ${response.status}`);
      const data = await response.json();
      setConversationId(data.conversation_id);
      window.localStorage.setItem(ACTIVE_CONV_KEY, data.conversation_id);
      const mem = data.memory;
      if (mem) setMemoryHint(`已带上本会话 ${mem.history_turns ?? 0} 轮记忆${mem.cross_channel ? " + 其他端口近期对话" : ""}`);
      refreshConversations();
      setPendingConfirmation(Boolean(data.confirmation_required));
      if (data.executed) {
        try { await syncBackendData(base); } catch { /* Keep the assistant response; sync can be retried later. */ }
      }
      setMemoriesUsed(Array.isArray(data.memories_used) ? data.memories_used : []);
      setRunPhase(data.pipeline?.length ? "done" : "idle");
      const msgId = `a-${Date.now()}`;
      setMessages((current) => [...current, {
        id: msgId,
        role: "assistant", text: data.reply,
        pipeline: Array.isArray(data.pipeline) ? data.pipeline : undefined,
        memories: Array.isArray(data.memories_used) ? data.memories_used : undefined,
        confirm: Boolean(data.confirmation_required)
      }]);
      if (voiceMode) speak(data.reply, msgId);
    } catch {
      const workflow = createAssistantWorkflow(text);
      setMessages((current) => [...current, {
        role: "assistant",
        text: workflow?.response ?? "暂时无法连接 ClubMind 后端。我已保留本次对话显示；请确认 FastAPI 服务已启动，并检查 NEXT_PUBLIC_API_BASE_URL。也可以先继续浏览前端演示数据。"
      }]);
    } finally {
      setSending(false);
    }
  }

  return (
    <>
      <header className="topbar">
        <div className="breadcrumb">工作空间 <ChevronRight size={14} /> <strong>AI 助手</strong></div>
        <div className="topbar-actions">
          <label className="search-box"><Search size={16} /><input
            value={historyQuery} placeholder="搜索历史对话..."
            onFocus={() => { if (!historyOpen) { setHistoryOpen(true); refreshConversations(); } }}
            onChange={(e) => {
              setHistoryQuery(e.target.value);
              if (!historyOpen) { setHistoryOpen(true); refreshConversations(); }
            }}
          /></label>
          <button className="icon-button" aria-label="通知"><Bell size={18} /></button>
          <button className={`assistant-new-chat ${historyOpen ? "active" : ""}`}
                  onClick={() => { setHistoryOpen(v => !v); refreshConversations(); }}>
            <Clock3 size={15}/> 历史对话{conversations.length ? ` · ${conversations.length}` : ""}
          </button>
          <button className="assistant-new-chat" onClick={newChat}><Plus size={15}/> 新建对话</button>
        </div>
        {historyOpen && (
          <div className="chat-history-panel">
            <div className="chat-history-head"><strong>历史对话</strong><small>网页 / 小程序 / QQ 共用后端记忆</small></div>
            {visibleConversations.length === 0 && <div className="chat-history-empty">{conversations.length === 0 ? "还没有历史对话，或后端暂时未连接。" : "没有匹配的历史对话，换个关键词试试。"}</div>}
            {visibleConversations.map(c => (
              <button key={c.id} className={`chat-history-item ${c.id === conversationId ? "current" : ""}`}
                      onClick={() => loadConversation(c.id)}>
                <span className="chat-history-title">{c.title || "未命名对话"}</span>
                <span className="chat-history-meta">
                  <em>{CHANNEL_LABEL[c.channel] || c.channel || "网页"}</em>
                  {String(c.updated_at || "").slice(5, 16).replace("T", " ")} · {c.message_count} 条
                </span>
                <span className="chat-history-preview">{c.preview}</span>
              </button>
            ))}
          </div>
        )}
      </header>
      {memoryHint && <div className="memory-hint"><BrainCircuit size={14}/> {memoryHint}</div>}
      {restoring && <div className="memory-hint">正在恢复上次的对话……</div>}

      <div className={`assistant-layout ${showContext ? "" : "context-hidden"}`}>
        <section className="assistant-chat-panel">
          <div className="assistant-heading">
            <div className="assistant-title-group">
              <div className="assistant-avatar"><Sparkles size={21}/></div>
              <div>
                <h1>AI 助手</h1>
                <p>统一交互入口 · 多智能体协作 · 社团长期记忆</p>
              </div>
            </div>
            <div className="assistant-heading-actions">
              <span className="assistant-online"><i/> 主控 Agent 就绪</span>
              <button className={`voice-toggle ${voiceMode ? "on" : ""}`} onClick={() => setVoiceMode(v => !v)}
                      title="开启后每条回复自动合成 Dylan 京腔语音">
                <Volume2 size={15}/> {voiceMode ? "语音模式 · 开" : "语音模式 · 关"}
              </button>
              <button className="assistant-panel-toggle" onClick={() => setShowContext(!showContext)} title="切换任务面板"><PanelRightClose size={17}/></button>
            </div>
          </div>

          <div className="assistant-conversation">
            {messages.length === 1 && (
              <div className="assistant-welcome">
                <div className="welcome-sparkle"><Sparkles size={22}/></div>
                <h2>今天有什么社团工作需要我帮忙？</h2>
                <p>直接用自然语言告诉我目标。我会理解任务，并在需要时协调不同的专业智能体。</p>
                <div className="assistant-suggestion-grid">
                  {suggestions.map(({ title, desc, icon: Icon, prompt }) => (
                    <button className="assistant-suggestion" key={title} onClick={() => sendMessage(prompt)}>
                      <span className="suggestion-icon"><Icon size={18}/></span>
                      <span className="suggestion-text"><strong>{title}</strong><small>{desc}</small></span>
                      <ChevronRight size={15}/>
                    </button>
                  ))}
                </div>
              </div>
            )}

            <div className="assistant-messages">
              {messages.map((message, index) => (
                <div className={`message-row ${message.role}`} key={`${index}-${message.role}`}>
                  {message.role === "assistant" && <div className="message-avatar"><Sparkles size={15}/></div>}
                  <div className="message-bubble">
                    <div className="message-author">{message.role === "assistant" ? "ClubMind" : "我"}</div>
                    {message.role === "assistant"
                      ? <Markdown text={message.text} />
                      : <p className="user-plain">{message.text}</p>}
                    {message.confirm && (
                      <div className="bubble-confirm">
                        <button className="confirm-btn yes" onClick={() => sendMessage("确认创建")} disabled={sending}>✅ 确认创建</button>
                        <button className="confirm-btn no" onClick={() => sendMessage("先不创建了 我再想想")} disabled={sending}>✖️ 先不弄</button>
                      </div>
                    )}
                    {message.pipeline && message.pipeline.length > 0 && (
                      <div className="agent-pipeline">
                        <div className="pipeline-head"><BrainCircuit size={13}/> Agent 接力过程</div>
                        {message.pipeline.map((step) => (
                          <div className={`pipeline-step ${step.status}`} key={step.agent}>
                            <span className={`pipeline-dot ${step.status}`}/>
                            <div className="pipeline-copy">
                              <strong>{step.agent}</strong>
                              <small>{step.status === "ok" ? "LLM 协作完成" : "规则兜底"} · {(step.duration_ms / 1000).toFixed(1)}s · {summarizeStep(step)}</small>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                    {message.role === "assistant" && message.id && (
                      <div className="bubble-actions">
                        <button className={`bubble-voice-btn ${speakingId === message.id ? "speaking" : ""}`}
                                onClick={() => speak(message.text, message.id!)}>
                          <Volume2 size={13}/> {speakingId === message.id ? "播报中…" : "Dylan 京腔播报"}
                        </button>
                      </div>
                    )}
                  </div>
                  {message.role === "user" && <div className="user-message-avatar">M</div>}
                </div>
              ))}
            </div>
          </div>

          <div className="assistant-composer-wrap">
            {synthHint && <div className="synth-hint">{synthHint}</div>}
            <div className="composer-chips">
              {["预算500元", "场地小剧场", "周五晚7点", "全员参加"].map((c) => (
                <button key={c} className="composer-chip" onClick={() => setInput((v) => (v ? `${v} ${c}` : c))} disabled={sending}>{c}</button>
              ))}
            </div>
            <div className="composer-mode-row">
              <div className="mode-switch">
                <button className={activeMode === "auto" ? "selected" : ""} onClick={() => setActiveMode("auto")}><BrainCircuit size={14}/> 自动调度</button>
                <button className={activeMode === "manual" ? "selected" : ""} onClick={() => setActiveMode("manual")}><SlidersHorizontal size={14}/> 指定 Agent</button>
              </div>
              {activeMode === "manual" && (
                <select value={selectedAgent} onChange={(e) => setSelectedAgent(e.target.value)} aria-label="选择专业智能体">
                  {agentItems.map((agent) => <option key={agent.name}>{agent.name}</option>)}
                </select>
              )}
              <span className="composer-hint">{activeMode === "auto" ? "由主控 Agent 自动判断任务类型" : `当前指定：${selectedAgent}`}</span>
            </div>
            <div className="assistant-composer">
              <textarea
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(); } }}
                placeholder="输入你的需求，例如：帮我安排下周的社团活动……"
                rows={2}
              />
              <div className="composer-bottom">
                <div className="composer-tools">
                  <button title="上传文件"><Paperclip size={17}/><span>添加资料</span></button>
                  <button title="语音输入"><Mic size={17}/></button>
                </div>
                <div className="composer-send-group">
                  <span>Enter 发送 · Shift + Enter 换行</span>
                  <button className="send-button" onClick={() => sendMessage()} disabled={!input.trim() || sending} aria-label="发送"><ArrowUp size={18}/></button>
                </div>
              </div>
            </div>
            <div className="assistant-disclaimer">AI 生成内容可能需要核实。涉及正式通知、审批、财务和成员信息的操作，将在执行前请求确认。</div>
          </div>
        </section>

        {showContext && (
          <aside className="assistant-context-panel">
            <div className="context-panel-heading"><div><h2>工作上下文</h2><p>当前对话关联的信息</p></div><button className="context-more"><MoreHorizontal size={18}/></button></div>
            <div className="context-card current-task-card">
              <div className="context-card-title"><span className="context-icon blue"><BrainCircuit size={16}/></span><strong>当前任务</strong><span className="context-empty-tag">{runPhase === "running" ? "Agent 协作中" : runPhase === "done" ? "方案已生成" : "待创建"}</span></div>
              <p>{runPhase === "running"
                ? "主控 Agent 正在调度成员/财务/活动/宣传专业智能体接力执行，各自维护独立上下文……"
                : runPhase === "done"
                  ? "方案已汇总，请在对话中确认创建或继续调整细节。"
                  : "发送需求后，主控 Agent 将识别任务并建立独立的 Task Context。"}</p>
            </div>
            <div className="context-section">
              <div className="context-section-title"><strong>可调用的专业智能体</strong><span>4 个</span></div>
              <div className="agent-list">
                {agentItems.map(({ name, detail, icon: Icon, color }) => (
                  <div className="agent-list-item" key={name}>
                    <span className={`context-icon ${color}`}><Icon size={15}/></span>
                    <span className="agent-list-copy"><strong>{name}</strong><small>{detail}</small></span>
                    <span className="agent-ready-dot"/>
                  </div>
                ))}
              </div>
            </div>
            <div className="context-section">
              <div className="context-section-title"><strong>相关长期记忆</strong><button>查看时间轴 <ChevronRight size={13}/></button></div>
              {memoriesUsed.length > 0 ? (
                <div className="memory-list">
                  {memoriesUsed.slice(0, 5).map((m: any) => (
                    <div className="memory-item" key={m.id}>
                      <strong>{m.title}</strong>
                      <small>{String(m.occurred_at).slice(0, 10)} · {m.category} · 来源：{m.source}</small>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="memory-placeholder">
                  <Clock3 size={18}/>
                  <strong>等待关联记忆</strong>
                  <p>当你提出具体需求后，系统会检索相关活动、成员和历史决策。</p>
                </div>
              )}
            </div>
            <div className="context-section">
              <div className="context-section-title"><strong>最近任务</strong><button>全部任务 <ChevronRight size={13}/></button></div>
              <div className="recent-task"><span className="recent-task-dot"/><span><strong>音乐剧交流会策划</strong><small>上次更新 · 11月12日</small></span></div>
              <div className="recent-task"><span className="recent-task-dot gold"/><span><strong>活动总结推文</strong><small>待继续 · 11月13日</small></span></div>
            </div>
            <div className="context-privacy-note"><CheckCircle2 size={15}/> Agent 仅获取完成当前任务所需且已授权的信息。</div>
          </aside>
        )}
      </div>
    </>
  );
}
