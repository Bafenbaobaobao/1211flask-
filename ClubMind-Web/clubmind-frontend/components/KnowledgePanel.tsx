"use client";

import { useEffect, useMemo, useState } from "react";
import Markdown from "@/components/Markdown";
import { apiBase } from "@/lib/api-base";
import {
  Search, BookOpen, ChevronRight, Sparkles, Clock3, Loader2
} from "lucide-react";

type KnowledgeItem = {
  id: number; title: string; category: string;
  content: string; tags: string[]; source: string;
};

const CATEGORY_COLORS: Record<string, string> = {
  "基础知识": "blue", "剧目知识": "gold", "声乐知识": "green",
  "舞美知识": "purple", "舞蹈知识": "blue", "表演知识": "gold",
  "社团制度": "green", "排练管理": "purple", "活动案例": "red"
};

export default function KnowledgePanel() {
  const [items, setItems] = useState<KnowledgeItem[]>([]);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [openId, setOpenId] = useState<number | null>(null);
  const [askResult, setAskResult] = useState<{ reply: string; loading: boolean } | null>(null);

  useEffect(() => {
    fetch(`${apiBase()}/api/knowledge?club_id=1`)
      .then(r => r.json())
      .then(d => { setItems(d); setLoading(false); })
      .catch(() => setLoading(false));
  }, []);

  const filtered = useMemo(() => {
    if (!query.trim()) return items;
    return items.filter(i => (i.title + i.content + i.category + i.tags.join("")).toLowerCase().includes(query.toLowerCase()));
  }, [items, query]);

  const grouped = useMemo(() => {
    const map = new Map<string, KnowledgeItem[]>();
    for (const i of filtered) {
      if (!map.has(i.category)) map.set(i.category, []);
      map.get(i.category)!.push(i);
    }
    return Array.from(map.entries());
  }, [filtered]);

  function askAssistant() {
    if (!query.trim()) return;
    setAskResult({ reply: "", loading: true });
    const KEY = "clubmind_kb_conversation_v1";
    let convId = window.localStorage.getItem(KEY) || "";
    if (!convId) {
      convId = "kb-web-" + Math.random().toString(36).slice(2, 10);
      window.localStorage.setItem(KEY, convId);
    }
    fetch(`${apiBase()}/api/assistant/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ club_id: 1, conversation_id: convId, message: query, channel: "web" })
    })
      .then(r => r.json())
      .then(d => setAskResult({ reply: d.reply || "", loading: false }))
      .catch(() => setAskResult({ reply: "后端未连接，无法调用知识问答。", loading: false }));
  }

  return (
    <>
      <header className="topbar">
        <div className="breadcrumb">工作空间 <ChevronRight size={14} /> <strong>专业知识库</strong></div>
        <div className="topbar-actions">
          <label className="search-box"><Search size={16} /><input placeholder="搜索知识条目..." /></label>
        </div>
      </header>

      <div className="dashboard-content">
        <section className="welcome-row">
          <div>
            <div className="eyebrow"><span className="eyebrow-line" /> CLUBMIND KNOWLEDGE</div>
            <h1>专业知识库 <span>✦</span></h1>
            <p>唱法训练、舞美技术、剧目研究、社团 SOP —— Agent 与成员共用同一份知识底座。</p>
          </div>
        </section>

        <section className="content-grid">
          <div className="main-column">
            <div className="section-heading">
              <div><h2><BookOpen size={19}/> 知识条目</h2><p>共 {filtered.length} 条 · 点击展开全文</p></div>
              <div className="kb-search-row">
                <input className="kb-search" placeholder="搜标题/内容/标签" value={query}
                       onChange={e => setQuery(e.target.value)} />
              </div>
            </div>
            {loading && <div className="kb-loading">加载中……</div>}
            {!loading && grouped.map(([cat, list]) => (
              <div className="kb-group" key={cat}>
                <div className="kb-cat"><span className={`kb-cat-dot ${CATEGORY_COLORS[cat] || "blue"}`}/> {cat} · {list.length}</div>
                {list.map(item => (
                  <div className="kb-item" key={item.id}>
                    <button className="kb-item-head" onClick={() => setOpenId(openId === item.id ? null : item.id)}>
                      <strong>{item.title}</strong>
                      <span className="kb-meta">{item.source}</span>
                      <ChevronRight size={15} className={openId === item.id ? "kb-open" : ""}/>
                    </button>
                    {openId === item.id && (
                      <div className="kb-body">
                        <p>{item.content}</p>
                        {item.tags.length > 0 && (
                          <div className="kb-tags">{item.tags.map(t => <span key={t}>#{t}</span>)}</div>
                        )}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            ))}
            {!loading && filtered.length === 0 && <div className="kb-loading">没有匹配的条目</div>}
          </div>

          <aside className="right-column">
            <div className="section-heading compact-heading suggestion-heading">
              <div><h2><Sparkles size={18}/> 问知识助手</h2><p>基于知识库+记忆的分点回答</p></div>
            </div>
            <div className="suggestion-card kb-ask-card">
              <input className="kb-ask-input" placeholder="例如：我们该怎么练说唱段位？"
                     value={query} onChange={e => setQuery(e.target.value)}
                     onKeyDown={e => { if (e.key === "Enter") askAssistant(); }} />
              <button className="subtle-button kb-ask-btn" onClick={askAssistant} disabled={askResult?.loading}>
                {askResult?.loading ? <Loader2 size={14} className="spin"/> : "提问"}
              </button>
              {askResult && !askResult.loading && askResult.reply && (
                <div className="kb-answer"><Markdown text={askResult.reply} /></div>
              )}
            </div>
            <div className="suggestion-card">
              <div className="suggestion-label"><span/> 使用说明</div>
              <strong>Agent 也读这份知识库</strong>
              <p>在 AI 助手页问「怎么练说唱」「报销流程」，主控 Agent 会自动路由到知识库并分点作答——网页端与小程序共用同一底座。</p>
            </div>
          </aside>
        </section>

        <footer className="page-footer">ClubMind AI <span>·</span> 专业知识库 <span className="footer-right">FastAPI · 与 Agent 路由共用</span></footer>
      </div>
    </>
  );
}
