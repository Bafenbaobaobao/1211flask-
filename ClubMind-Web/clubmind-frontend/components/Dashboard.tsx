"use client";

import { useEffect, useState } from "react";
import { getTasks, ensureSynced } from "@/lib/clubmind-store";
import { apiBase } from "@/lib/api-base";
import type { SharedTask } from "@/lib/clubmind-store";
import {
  Bell, Search, CalendarDays, CheckCircle2, Clock3, ArrowUpRight,
  Sparkles, Users, FileText, CircleAlert, ChevronRight, Plus,
  MoreHorizontal, CalendarCheck, Wallet
} from "lucide-react";

type DailyBrief = {
  summary: string; risks: string[]; due: string[];
  upcoming: string[]; llm: boolean | null;
};

const BASE = apiBase();

function toneOf(status: string): string {
  if (status === "待处理") return "gold";
  if (status === "进行中") return "blue";
  return "gray";
}

export default function Dashboard() {
  const [linkedTasks, setLinkedTasks] = useState<SharedTask[]>([]);
  const [brief, setBrief] = useState<DailyBrief | null>(null);
  const [topTasks, setTopTasks] = useState<any[]>([]);
  const [upcomingEvents, setUpcomingEvents] = useState<any[]>([]);
  const [stats, setStats] = useState({ tasks: 0, events7: 0, members: 0, pending: 0 });

  useEffect(() => {
    let alive = true;
    (async () => {
      await ensureSynced(BASE);
      if (!alive) return;
      setLinkedTasks(getTasks());
      try {
        const [tasks, events, members] = await Promise.all([
          fetch(`${BASE}/api/tasks?club_id=1`).then(r => r.json()),
          fetch(`${BASE}/api/events?club_id=1`).then(r => r.json()),
          fetch(`${BASE}/api/members?club_id=1`).then(r => r.json()),
        ]);
        if (!alive) return;
        const today = new Date().toISOString().slice(0, 10);
        const open = (Array.isArray(tasks) ? tasks : []).filter((t: any) => t.status && t.status !== "已完成");
        setTopTasks(open.slice(0, 5));
        const ev7 = (Array.isArray(events) ? events : [])
          .filter((e: any) => e.event_date && e.event_date >= today && e.status !== "已完成")
          .sort((a: any, b: any) => (a.event_date > b.event_date ? 1 : -1));
        setUpcomingEvents(ev7.slice(0, 3));
        setStats({
          tasks: open.length,
          events7: ev7.length,
          members: Array.isArray(members) ? members.length : 0,
          pending: open.filter((t: any) => t.status === "待处理").length,
        });
      } catch { /* 后端不可用时保留占位 */ }
      try {
        const r = await fetch(`${BASE}/api/daily/summary?club_id=1`, { method: "POST" });
        const d = await r.json();
        if (!alive) return;
        setBrief({
          summary: d.summary || "",
          risks: d.data?.risks || [],
          due: d.data?.due_soon || [],
          upcoming: d.data?.upcoming_events || [],
          llm: d.llm_used,
        });
      } catch { /* keep fallback */ }
    })();
    return () => { alive = false; };
  }, []);

  const now = new Date();
  const dateStr = `${now.getFullYear()}年${now.getMonth() + 1}月${now.getDate()}日`;
  const hour = now.getHours();
  const greeting = hour < 11 ? "早上好" : hour < 14 ? "中午好" : hour < 19 ? "下午好" : "晚上好";
  const pad = (n: number) => String(n).padStart(2, "0");

  return (
    <>
      <header className="topbar">
        <div className="breadcrumb">工作空间 <ChevronRight size={14} /> <strong>首页概览</strong></div>
        <div className="topbar-actions">
          <label className="search-box"><Search size={16} /><input placeholder="搜索活动、成员或历史记录..." /></label>
          <button className="icon-button" aria-label="通知"><Bell size={18} /><i /></button>
          <div className="top-date"><CalendarDays size={16} /> {dateStr}</div>
        </div>
      </header>

      <div className="dashboard-content">
        <section className="welcome-row">
          <div>
            <div className="eyebrow"><span className="eyebrow-line" /> CLUBMIND WORKSPACE</div>
            <h1>{greeting}，社团管理员 <span>✦</span></h1>
            <p>今天也一起把社团的事情安排得井井有条。</p>
          </div>
          <button className="primary-button"><Plus size={17} /> 新建任务</button>
        </section>

        <section className="stat-grid">
          <div className="stat-card">
            <div className="stat-top"><span>进行中待办</span><span className="stat-icon blue"><CheckCircle2 size={18}/></span></div>
            <div className="stat-number">{pad(stats.tasks)} <small>项</small></div>
            <div className="stat-foot"><span className="status-dot blue-dot"/> 其中 {stats.pending} 项待处理</div>
          </div>
          <div className="stat-card">
            <div className="stat-top"><span>进行中活动</span><span className="stat-icon gold"><CalendarDays size={18}/></span></div>
            <div className="stat-number">{pad(stats.events7)} <small>场</small></div>
            <div className="stat-foot">按活动日期排序展示</div>
          </div>
          <div className="stat-card">
            <div className="stat-top"><span>社团成员</span><span className="stat-icon green"><Users size={18}/></span></div>
            <div className="stat-number">{pad(stats.members)} <small>人</small></div>
            <div className="stat-foot">档案由成员管理 Agent 维护</div>
          </div>
          <div className="stat-card">
            <div className="stat-top"><span>待处理事项</span><span className="stat-icon red"><CircleAlert size={18}/></span></div>
            <div className="stat-number">{pad(stats.pending)} <small>项</small></div>
            <div className="stat-foot">建议今天完成确认</div>
          </div>
        </section>

        <section className="content-grid">
          <div className="main-column">
            <div className="section-heading">
              <div><h2><Sparkles size={19}/> 今日社团简报</h2><p>Daily Planning Agent 根据任务、活动和时间轴记录生成</p></div>
              <button className="text-button">查看完整简报 <ArrowUpRight size={15}/></button>
            </div>
            <div className="briefing-card">
              <div className="briefing-header">
                <div className="briefing-mark"><Sparkles size={18}/></div>
                <div><strong>今日运营晨报</strong><span>{dateStr}</span></div>
                <span className="generated-tag">{brief ? (brief.llm === true ? "AI 已生成" : "已缓存") : "生成中…"}</span>
              </div>
              {brief ? (
                <>
                  <p className="briefing-intro">{brief.summary}</p>
                  {brief.risks.length > 0 && (
                    <div className="briefing-points">
                      {brief.risks.map((risk) => (
                        <div key={risk}><CircleAlert size={16}/><span>{risk}</span></div>
                      ))}
                    </div>
                  )}
                </>
              ) : (
                <p className="briefing-intro">正在连接后端生成今日晨报……如果长时间没有内容，请确认 FastAPI 服务已启动。</p>
              )}
              <div className="briefing-footer">
                <span>{brief ? "实时数据 · FastAPI 后端自动生成" : "基于模拟数据 · 接入后将由后台自动生成"}</span>
                <button className="subtle-button">与 AI 讨论 <ChevronRight size={15}/></button>
              </div>
            </div>

            <div className="section-heading task-heading">
              <div><h2><CheckCircle2 size={19}/> 今日重点任务</h2><p>优先处理即将到期的工作</p></div>
              <button className="text-button">全部任务 <ArrowUpRight size={15}/></button>
            </div>
            {linkedTasks.length > 0 && <div className="linked-task-panel">
              <div className="linked-task-heading"><Sparkles size={15}/> 跨模块自动生成的待办 <span>{linkedTasks.length}</span></div>
              {linkedTasks.slice(0,3).map(task => <div className="linked-task-row" key={task.id}>
                <span className="linked-task-dot"/>
                <div><strong>{task.title}</strong><small>{task.owner} · {task.source}</small></div>
                <em>{task.status}</em>
              </div>)}
            </div>}
            <div className="task-card">
              {topTasks.length > 0 ? topTasks.map((task) => (
                <div className="task-row" key={task.id}>
                  <button className="task-check" aria-label="任务完成状态" />
                  <div className="task-copy"><strong>{task.title}</strong><span>{task.owner || "未分配"}</span></div>
                  <span className={`task-status ${toneOf(task.status)}`}>{task.status}</span>
                  <span className="task-date">{task.due_date || "待定"}</span>
                  <button className="more-button"><MoreHorizontal size={18}/></button>
                </div>
              )) : (
                <div className="task-row"><div className="task-copy"><strong>暂无待办任务</strong><span>创建活动后会自动生成关联任务</span></div></div>
              )}
            </div>
          </div>

          <aside className="right-column">
            <div className="section-heading compact-heading">
              <div><h2><CalendarDays size={18}/> 近期活动</h2><p>进行中的安排</p></div>
              <button className="more-button"><MoreHorizontal size={18}/></button>
            </div>
            <div className="upcoming-card">
              {upcomingEvents.length > 0 ? upcomingEvents.map((event) => {
                const d = String(event.event_date || "").split("-");
                return (
                  <div className="event-row" key={event.id}>
                    <div className="event-date blue"><strong>{d[2] || "?"}</strong><span>{d[1] ? `${Number(d[1])}月` : ""}</span></div>
                    <div className="event-copy"><strong>{event.title}</strong><span>{event.venue || "场地待定"} · 预算 {Math.round(event.budget || 0)} 元</span></div>
                  </div>
                );
              }) : (
                <div className="event-row"><div className="event-date blue"><strong>--</strong><span>暂无</span></div>
                  <div className="event-copy"><strong>没有进行中的活动</strong><span>去 AI 助手策划一场吧</span></div></div>
              )}
              <button className="full-width-link">查看完整日历 <ChevronRight size={15}/></button>
            </div>

            <div className="section-heading compact-heading suggestion-heading">
              <div><h2><Sparkles size={18}/> AI 主动建议</h2><p>根据当前进度生成</p></div>
            </div>
            <div className="suggestion-card">
              <div className="suggestion-label"><span/> {brief?.risks.length ? "优先级较高" : "状态良好"}</div>
              {brief?.risks.length ? (
                <>
                  <strong>{brief.risks[0]}</strong>
                  <p>{brief.due.length ? `临期任务：${brief.due[0]}` : "可在今日简报中查看细节，或让 AI 助手帮你拆解处理。"}</p>
                </>
              ) : (
                <>
                  <strong>节奏不错，保持住</strong>
                  <p>当前没有临期任务和风险项。可以先看一眼今日晨报，安排新的活动计划。</p>
                </>
              )}
              <button className="subtle-button">查看建议 <ChevronRight size={15}/></button>
            </div>

            <div className="quick-card">
              <h3>快捷操作</h3>
              <button><CalendarCheck size={16}/> 策划新活动 <ChevronRight size={15}/></button>
              <button><FileText size={16}/> 生成会议纪要 <ChevronRight size={15}/></button>
              <button><Wallet size={16}/> 整理采购清单 <ChevronRight size={15}/></button>
            </div>
          </aside>
        </section>

        <footer className="page-footer">ClubMind AI <span>·</span> 高校社团智能管理与协作平台 <span className="footer-right">数据已接入 FastAPI 后端 · 实时生成</span></footer>
      </div>
    </>
  );
}
