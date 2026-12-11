"use client";

import { useEffect, useMemo, useState } from "react";
import { getMemories, refreshFromBackend } from "@/lib/clubmind-store";
import {
  Search, Bell, Plus, Clock3, CalendarDays, Users, Wallet,
  MessageSquare, FileText, ChevronDown, ChevronRight, Sparkles,
  Filter, Pin, ArrowUpRight, Bookmark, SlidersHorizontal
} from "lucide-react";

type MemoryType = "活动" | "成员" | "决策" | "财务" | "会议";
type Memory = {
  id: number; date: string; time: string; type: MemoryType; title: string;
  summary: string; source: string; tags: string[]; detail: string; pinned?: boolean;
};

const memories: Memory[] = [
  {
    id: 1, date: "2026-11-12", time: "19:30", type: "活动", title: "音乐剧主题交流会策划讨论",
    summary: "初步确定以《汉密尔顿》为主题，优先采用互动交流形式，减少单向讲解和完整舞台表演。",
    source: "AI 助手对话 · 社长", tags: ["活动策划", "汉密尔顿"], pinned: true,
    detail: "讨论结论：活动可以包含作品背景介绍、歌曲竞猜、成员观后感分享和经典片段讨论。后续需要收集成员空闲时间，并确认场地与预算。该记录来自当前项目的演示数据。"
  },
  {
    id: 2, date: "2026-11-12", time: "16:10", type: "成员", title: "成员近期兴趣更新",
    summary: "有成员主动表达了分享《汉密尔顿》观后感的意愿，另有成员具备声乐基础。",
    source: "活动反馈 · 成员自愿提交", tags: ["成员兴趣", "分享意愿"],
    detail: "成员兴趣和技能应以本人主动提供或授权记录为准。正式版本可在成员资料中设置可见范围、更新时间和撤回方式。"
  },
  {
    id: 3, date: "2026-11-11", time: "20:00", type: "会议", title: "社团例会：确定十一月活动方向",
    summary: "会议讨论了本月活动主题、宣传节奏和成员参与方式，要求活动策划案在发布前完成审核。",
    source: "会议纪要 · 管理员整理", tags: ["例会", "十一月计划"],
    detail: "待办事项：活动负责人完善流程；宣传负责人准备预热文案；成员负责人发起时间收集。正式会议记录可关联原始录音、转写稿和审核后的纪要。"
  },
  {
    id: 4, date: "2026-11-10", time: "14:25", type: "决策", title: "活动形式偏好：互动优先",
    summary: "复盘此前交流活动后，团队倾向于增加互动环节，避免全程采用单人分享形式。",
    source: "历史活动复盘", tags: ["经验沉淀", "活动形式"],
    detail: "这是一条可供后续策划调用的组织经验。系统应保留结论、形成依据、适用范围和关联活动，避免把一次反馈误认为所有成员的长期偏好。"
  },
  {
    id: 5, date: "2026-11-08", time: "11:40", type: "财务", title: "活动物资预算初步记录",
    summary: "讨论了活动基础物资与宣传材料的采购需求，预算仍待负责人确认。",
    source: "物资与财务 · 草稿", tags: ["预算", "待确认"],
    detail: "正式执行前需要补充物品名称、数量、单价、供应商、经办人和审批状态。当前记录不构成采购或报销凭证。"
  },
  {
    id: 6, date: "2026-11-05", time: "18:00", type: "活动", title: "音乐剧社新成员见面交流",
    summary: "完成新成员介绍与兴趣交流，收集了部分成员希望参与的活动方向。",
    source: "活动记录 · 管理员总结", tags: ["新成员", "破冰活动"],
    detail: "活动结束后可向参与者发送简短反馈入口，记录个人体验、贡献意愿和后续兴趣。成员不提交反馈也不应影响其正常参与社团活动。"
  }
];

const typeIcon: Record<MemoryType, typeof CalendarDays> = {
  活动: CalendarDays, 成员: Users, 决策: Pin, 财务: Wallet, 会议: MessageSquare
};

const typeTone: Record<MemoryType, string> = {
  活动: "blue", 成员: "green", 决策: "gold", 财务: "purple", 会议: "slate"
};

export default function Timeline() {
  const [query, setQuery] = useState("");
  const [type, setType] = useState<"全部" | MemoryType>("全部");
  const [period, setPeriod] = useState("全部时间");
  const [expanded, setExpanded] = useState<number | null>(1);
  const [saved, setSaved] = useState<number[]>([1]);
  const [liveMemories, setLiveMemories] = useState<Memory[]>([]);
  useEffect(() => {
    const sync = () => setLiveMemories(getMemories().map((m, index) => ({
      id: 10000 + index,
      date: m.date,
      time: m.time,
      type: (m.category.includes("成员") ? "成员" : m.category.includes("财务") ? "财务" : m.category.includes("会议") ? "会议" : m.category.includes("决策") ? "决策" : "活动") as MemoryType,
      title: m.title,
      summary: m.summary,
      source: m.source,
      tags: m.tags,
      detail: `该记录由 ${m.source} 写入共享工作区。它与社团业务模块联动，正式版本可进一步关联原始文件、负责人和审批状态。`
    })));
    sync();
    // 时间轴记忆来自后端 SQLite，网页 / 小程序 / QQ 任一端写入都要能立刻看到
    const pull = () => { refreshFromBackend().then(sync); };
    window.addEventListener("clubmind-store-updated", sync);
    window.addEventListener("focus", pull);
    pull();
    return () => {
      window.removeEventListener("clubmind-store-updated", sync);
      window.removeEventListener("focus", pull);
    };
  }, []);

  const allMemories = [...liveMemories, ...memories];
  const filtered = useMemo(() => allMemories.filter((item) => {
    const matchesQuery = `${item.title} ${item.summary} ${item.tags.join(" ")} ${item.detail}`.toLowerCase().includes(query.toLowerCase());
    const matchesType = type === "全部" || item.type === type;
    const matchesPeriod = period === "全部时间" || (period === "最近7天" && item.date >= "2026-11-07") || (period === "最近30天" && item.date >= "2026-10-14");
    return matchesQuery && matchesType && matchesPeriod;
  }), [query, type, period, liveMemories]);

  const grouped = filtered.reduce<Record<string, Memory[]>>((acc, item) => {
    (acc[item.date] ??= []).push(item);
    return acc;
  }, {});

  return (
    <>
      <header className="topbar">
        <div className="breadcrumb">工作空间 <ChevronRight size={14} /> <strong>时间轴记忆</strong></div>
        <div className="topbar-actions">
          <label className="search-box"><Search size={16}/><input placeholder="搜索社团事件、成员或决策..." value={query} onChange={(e) => setQuery(e.target.value)}/></label>
          <button className="icon-button" aria-label="通知"><Bell size={18}/></button>
          <button className="timeline-add-button" onClick={() => alert("正式版本将在这里创建一条经确认的记忆记录。")}><Plus size={15}/> 新增记录</button>
        </div>
      </header>

      <div className="timeline-page">
        <div className="timeline-page-heading">
          <div>
            <div className="eyebrow"><span/> CLUBMIND MEMORY</div>
            <h1>社团时间轴</h1>
            <p>把活动、成员动态、会议决策与组织经验连接起来，让每一次讨论都有迹可循。</p>
          </div>
          <div className="timeline-heading-stat"><strong>{memories.length}</strong><span>条演示记忆记录</span></div>
        </div>

        <section className="timeline-insight">
          <div className="timeline-insight-icon"><Sparkles size={19}/></div>
          <div className="timeline-insight-copy">
            <strong>记忆不只是存档，也可以成为下一次行动的依据</strong>
            <p>例如策划新活动时，AI 可以检索过去的活动反馈、成员自愿分享的兴趣，以及已经确认的组织决策。</p>
          </div>
          <span className="timeline-insight-label">记忆联动</span>
        </section>

        <div className="timeline-workspace">
          <section className="timeline-list-column">
            <div className="timeline-toolbar">
              <div className="timeline-toolbar-title"><h2>历史记录</h2><span>{filtered.length} 条结果</span></div>
              <div className="timeline-filters">
                <label className="timeline-select-wrap"><CalendarDays size={15}/><select value={period} onChange={(e) => setPeriod(e.target.value)}><option>全部时间</option><option>最近7天</option><option>最近30天</option></select><ChevronDown size={13}/></label>
                <label className="timeline-select-wrap"><Filter size={15}/><select value={type} onChange={(e) => setType(e.target.value as "全部" | MemoryType)}><option value="全部">全部类型</option><option>活动</option><option>成员</option><option>决策</option><option>财务</option><option>会议</option></select><ChevronDown size={13}/></label>
              </div>
            </div>

            {filtered.length === 0 ? (
              <div className="timeline-empty"><Search size={24}/><strong>没有找到匹配的记录</strong><p>试试更换关键词或筛选条件。</p><button onClick={() => {setQuery("");setType("全部");setPeriod("全部时间");}}>清除筛选</button></div>
            ) : (
              <div className="timeline-stream">
                {Object.entries(grouped).sort(([a],[b]) => b.localeCompare(a)).map(([date, items]) => (
                  <div className="timeline-day-group" key={date}>
                    <div className="timeline-date-rail"><span className="timeline-date-dot"/><strong>{date.slice(5).replace("-", "月")}日</strong><small>{date.slice(0,4)}</small></div>
                    <div className="timeline-day-items">
                      {items.map((item) => {
                        const Icon = typeIcon[item.type];
                        const isExpanded = expanded === item.id;
                        return (
                          <article className={`memory-event-card ${isExpanded ? "expanded" : ""}`} key={item.id}>
                            <div className="memory-event-top">
                              <span className={`memory-type-icon ${typeTone[item.type]}`}><Icon size={17}/></span>
                              <div className="memory-event-main">
                                <div className="memory-event-meta"><span>{item.type}</span><i/> <time>{item.time}</time>{item.pinned && <span className="memory-pinned"><Pin size={11}/> 重要记忆</span>}</div>
                                <h3>{item.title}</h3>
                                <p>{item.summary}</p>
                              </div>
                              <button className={`memory-save ${saved.includes(item.id) ? "saved" : ""}`} title="收藏记忆" onClick={() => setSaved((old) => old.includes(item.id) ? old.filter(x => x !== item.id) : [...old, item.id])}><Bookmark size={16}/></button>
                            </div>
                            <div className="memory-event-footer">
                              <span><FileText size={13}/>{item.source}</span>
                              <button onClick={() => setExpanded(isExpanded ? null : item.id)}>{isExpanded ? "收起详情" : "查看详情"} <ChevronDown size={13}/></button>
                            </div>
                            {isExpanded && (
                              <div className="memory-event-detail">
                                <p>{item.detail}</p>
                                <div className="memory-tags">{item.tags.map((tag) => <span key={tag}>#{tag}</span>)}</div>
                              </div>
                            )}
                          </article>
                        );
                      })}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          <aside className="timeline-side-column">
            <div className="timeline-side-card">
              <div className="timeline-side-title"><h3>记忆分类</h3><span>按事件类型整理</span></div>
              {(["活动", "成员", "决策", "会议", "财务"] as MemoryType[]).map((item) => {
                const Icon = typeIcon[item];
                const count = memories.filter((memory) => memory.type === item).length;
                return <button className={`memory-category-row ${type === item ? "active" : ""}`} key={item} onClick={() => setType(type === item ? "全部" : item)}><span className={`memory-category-icon ${typeTone[item]}`}><Icon size={15}/></span><strong>{item}</strong><span>{count}</span><ChevronRight size={14}/></button>;
              })}
            </div>
            <div className="timeline-side-card">
              <div className="timeline-side-title"><h3>重要记忆</h3><span>已收藏 {saved.length} 条</span></div>
              {memories.filter((item) => saved.includes(item.id)).length ? memories.filter((item) => saved.includes(item.id)).map((item) => <button className="pinned-memory-row" key={item.id} onClick={() => {setExpanded(item.id);setType("全部");setQuery("");setPeriod("全部时间");}}><Pin size={14}/><span>{item.title}</span><ArrowUpRight size={13}/></button>) : <p className="timeline-side-empty">收藏的记忆会显示在这里。</p>}
            </div>
            <div className="timeline-side-card timeline-ai-card">
              <div className="timeline-ai-heading"><Sparkles size={17}/><h3>记忆如何被使用？</h3></div>
              <p>当你在 AI 助手中提出任务，主控 Agent 可以按需检索相关记忆，而不是把全部历史记录塞进每一次对话。</p>
              <div className="timeline-ai-flow"><span>用户提出需求</span><ChevronRight size={13}/><span>检索相关记忆</span><ChevronRight size={13}/><span>形成任务上下文</span></div>
              <button onClick={() => window.location.href = "/assistant"}>前往 AI 助手 <ArrowUpRight size={14}/></button>
            </div>
          </aside>
        </div>
        <div className="timeline-data-note">当前为前端演示数据。正式版本将接入数据库、事件来源、时间戳、权限范围与可追溯的记忆更新记录。</div>
      </div>
    </>
  );
}
