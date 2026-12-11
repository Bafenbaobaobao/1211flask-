"use client";

import { useEffect, useMemo, useState } from "react";
import { getRecords, saveRecord, appendMemory, createEventWorkflow, refreshFromBackend, postToBackend } from "@/lib/clubmind-store";
import {
  Search, Bell, Plus, ChevronRight, ChevronDown, ArrowUpRight, CalendarDays,
  Users, Wallet, FileText, BookOpen, Megaphone, Clock3, CheckCircle2,
  Filter, Download, Sparkles, Music2, Pencil, X, Send, ShieldCheck, MessageSquare, RefreshCw
} from "lucide-react";

type Section = "club" | "events" | "members" | "finance" | "collaboration";
type RecordItem = { id: number; title: string; subtitle: string; status: string; date: string; owner: string; tag: string };

const sectionMeta: Record<Section, {title:string;desc:string;icon:typeof BookOpen;eyebrow:string;action:string}> = {
  club: {title:"社团管理",desc:"维护社团基础档案、组织架构、制度文件与年度工作资料。",icon:BookOpen,eyebrow:"CLUB ADMINISTRATION",action:"编辑社团档案"},
  events: {title:"活动管理",desc:"从活动构思、人员协调到执行复盘，管理社团活动全流程。",icon:CalendarDays,eyebrow:"EVENT OPERATIONS",action:"创建活动"},
  members: {title:"成员管理",desc:"维护成员资料、兴趣技能、参与记录与自愿反馈。",icon:Users,eyebrow:"MEMBER DIRECTORY",action:"添加成员"},
  finance: {title:"物资与财务",desc:"管理采购需求、预算、报销材料与物资库存。",icon:Wallet,eyebrow:"PURCHASING & FINANCE",action:"新增申请"},
  collaboration: {title:"宣传与会议",desc:"统一管理会议纪要、通知发布、活动推文与宣传素材。",icon:Megaphone,eyebrow:"COMMUNICATION HUB",action:"新建内容"}
};

const initialRecords: Record<Section, RecordItem[]> = {
  club: [
    {id:1,title:"社团章程与管理办法",subtitle:"制度文件 · 版本 1.2",status:"已归档",date:"2026-10-18",owner:"社长",tag:"制度"},
    {id:2,title:"2026–2027 学年社团注册材料",subtitle:"学校审批 · 年度注册",status:"待审核",date:"2026-11-15",owner:"社团管理员",tag:"审批"},
    {id:3,title:"音乐剧社组织架构",subtitle:"负责人、部门与岗位职责",status:"已更新",date:"2026-11-01",owner:"社长",tag:"组织架构"},
    {id:4,title:"上一学年社团年度报告",subtitle:"活动、成员与经费总结",status:"已归档",date:"2026-09-20",owner:"上一届负责人",tag:"年度报告"}
  ],
  events: [
    {id:1,title:"《汉密尔顿》主题交流会",subtitle:"作品赏析 · 互动分享",status:"策划中",date:"2026-11-18",owner:"活动部",tag:"艺术交流"},
    {id:2,title:"新成员音乐剧入门工作坊",subtitle:"基础知识 · 经典选段",status:"待确认",date:"2026-11-23",owner:"教学组",tag:"工作坊"},
    {id:3,title:"社团月度例会",subtitle:"工作复盘 · 下月计划",status:"已完成",date:"2026-11-11",owner:"社长",tag:"例会"},
    {id:4,title:"校园艺术节舞台展示",subtitle:"节目排练 · 舞台协调",status:"准备中",date:"2026-12-06",owner:"演出组",tag:"校级活动"}
  ],
  members: [
    {id:1,title:"林同学",subtitle:"2026级 · 表演部 · 女高音",status:"活跃",date:"2026-11-12",owner:"成员负责人",tag:"声乐"},
    {id:2,title:"陈同学",subtitle:"2025级 · 宣传部 · 海报设计",status:"活跃",date:"2026-11-10",owner:"成员负责人",tag:"设计"},
    {id:3,title:"周同学",subtitle:"2024级 · 活动部 · 主持",status:"待联系",date:"2026-10-28",owner:"社长",tag:"主持"},
    {id:4,title:"王同学",subtitle:"2026级 · 普通成员",status:"新成员",date:"2026-11-05",owner:"成员负责人",tag:"新成员"}
  ],
  finance: [
    {id:1,title:"主题交流会物资采购",subtitle:"桌牌、打印材料、互动道具",status:"待审批",date:"2026-11-14",owner:"活动部",tag:"采购"},
    {id:2,title:"新生见面会费用报销",subtitle:"已提交发票与支付凭证",status:"审核中",date:"2026-11-09",owner:"财务负责人",tag:"报销"},
    {id:3,title:"社团常用物资库存盘点",subtitle:"麦克风、转接线、展架",status:"待盘点",date:"2026-11-16",owner:"物资负责人",tag:"库存"},
    {id:4,title:"本学期活动预算表",subtitle:"学期预算 · 已使用情况",status:"已更新",date:"2026-11-01",owner:"财务负责人",tag:"预算"}
  ],
  collaboration: [
    {id:1,title:"《汉密尔顿》主题交流会预告",subtitle:"活动推文 · 初稿待审核",status:"草稿",date:"2026-11-14",owner:"宣传部",tag:"推文"},
    {id:2,title:"11月社团例会纪要",subtitle:"会议记录 · 待负责人确认",status:"待确认",date:"2026-11-11",owner:"会议记录员",tag:"会议"},
    {id:3,title:"新成员群通知",subtitle:"社群消息 · 已发布",status:"已发布",date:"2026-11-06",owner:"成员负责人",tag:"通知"},
    {id:4,title:"校园艺术节宣传素材",subtitle:"海报与节目介绍 · 资料收集中",status:"进行中",date:"2026-11-12",owner:"宣传部",tag:"素材"}
  ]
};

const statusClass = (s:string) => {
  if (["已完成","已归档","已更新","活跃","已发布"].includes(s)) return "state-green";
  if (["待审批","待审核","待确认","审核中","待联系","待盘点"].includes(s)) return "state-gold";
  if (["策划中","准备中","进行中","新成员"].includes(s)) return "state-blue";
  return "state-gray";
};

export default function BusinessWorkspace({section}:{section:Section}) {
  const meta = sectionMeta[section];
  const Icon = meta.icon;
  const [records,setRecords] = useState(initialRecords[section]);
  const [syncState,setSyncState] = useState<"idle"|"syncing"|"ok"|"offline">("idle");
  useEffect(() => {
    setRecords(getRecords(section, initialRecords[section]));
    const refresh = () => setRecords(getRecords(section, initialRecords[section]));
    const pull = async () => {
      setSyncState("syncing");
      const ok = await refreshFromBackend();
      setSyncState(ok ? "ok" : "offline");
      refresh();
    };
    const onVisible = () => { if (!document.hidden) pull(); };
    window.addEventListener("clubmind-store-updated", refresh);
    window.addEventListener("focus", onVisible);
    document.addEventListener("visibilitychange", onVisible);
    pull();
    return () => {
      window.removeEventListener("clubmind-store-updated", refresh);
      window.removeEventListener("focus", onVisible);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [section]);
  const [query,setQuery] = useState("");
  const [status,setStatus] = useState("全部状态");
  const [activeTab,setActiveTab] = useState("全部");
  const [selected,setSelected] = useState<number|null>(null);
  const [showCreate,setShowCreate] = useState(false);
  const [draftTitle,setDraftTitle] = useState("");
  const [draftNote,setDraftNote] = useState("");

  const filtered = useMemo(()=>records.filter(r=>{
    const q = `${r.title} ${r.subtitle} ${r.owner} ${r.tag}`.toLowerCase();
    return q.includes(query.toLowerCase()) && (status==="全部状态" || r.status===status) && (activeTab==="全部" || r.tag===activeTab);
  }),[records,query,status,activeTab]);

  const tabs = ["全部",...Array.from(new Set(records.map(r=>r.tag)))];
  const doneStatuses = ["已完成","已归档","已更新","活跃","已发布"];
  const countPending = records.filter(r=>!doneStatuses.includes(r.status)).length;
  const thisMonth = new Date().toISOString().slice(0,7);
  const doneThisMonth = records.filter(r=>doneStatuses.includes(r.status) && (r.date||"").startsWith(thisMonth)).length;
  const addedThisMonth = records.filter(r=>(r.date||"").startsWith(thisMonth)).length;

  async function addRecord() {
    if (!draftTitle.trim()) return;
    const today = new Date().toISOString().slice(0,10);
    const title = draftTitle.trim();
    const note = draftNote.trim();
    // 网页端新建必须写回后端 SQLite，否则小程序 / QQ 端永远看不到
    const res = section === "events"
      ? await postToBackend("/api/events", { title, description: note, event_date: today, venue: "", budget: 0 })
      : await postToBackend("/api/records", {
          section, title, subtitle: note || "新建记录 · 待补充详细信息",
          status: section==="members"?"新成员":section==="finance"?"待审批":section==="collaboration"?"草稿":"待审核",
          record_date: today, owner: "当前管理员",
          tag: section==="members"?"新成员":section==="finance"?"申请":section==="collaboration"?"新内容":"新档案",
          source: "网页端 · " + meta.title
        });
    const saved = Boolean(res?.ok);
    // 成员档案在小程序读的是 /api/members，网页新建时同步写一份，避免只在网页可见
    if (saved && section === "members") {
      await postToBackend("/api/members", {
        name: title, department: "", role: "成员",
        interests: [], skills: [], consent_scope: "社团管理可见"
      });
    }
    if (saved) {
      await refreshFromBackend();
      setRecords(getRecords(section, initialRecords[section]));
    } else if (section === "events") {
      createEventWorkflow(title, note, today);
      setRecords(getRecords("events", initialRecords.events));
    } else {
      const created = {id:Date.now(),title,subtitle:note || "新建记录 · 待补充详细信息",status:section==="members"?"新成员":section==="finance"?"待审批":section==="collaboration"?"草稿":"待审核",date:today,owner:"当前管理员",tag:section==="members"?"新成员":section==="finance"?"申请":section==="collaboration"?"新内容":"新档案"};
      saveRecord(section, created);
      setRecords(old=>[created,...old]);
      appendMemory({date:today,time:new Date().toLocaleTimeString("zh-CN",{hour:"2-digit",minute:"2-digit"}),category:section==="members"?"成员动态":section==="finance"?"财务记录":section==="collaboration"?"宣传与会议":"社团档案",title:`新增${meta.title}记录：${created.title}`,summary:created.subtitle,source:meta.title,tags:[meta.title,"新增记录"]});
    }
    setSyncState(saved ? "ok" : "offline");
    setDraftTitle("");setDraftNote("");setShowCreate(false);
  }

  return (
    <>
      <header className="topbar">
        <div className="breadcrumb">社团运营 <ChevronRight size={14}/> <strong>{meta.title}</strong></div>
        <div className="topbar-actions">
          <label className="search-box"><Search size={16}/><input placeholder="搜索当前模块..." value={query} onChange={e=>setQuery(e.target.value)}/></label>
          <button className="icon-button" aria-label="通知"><Bell size={18}/></button>
          <button className="business-primary-action" onClick={()=>setShowCreate(true)}><Plus size={15}/>{meta.action}</button>
        </div>
      </header>

      <div className="business-page">
        <div className="business-page-heading">
          <div>
            <div className="eyebrow"><span/>{meta.eyebrow}</div>
            <h1>{meta.title}</h1>
            <p>{meta.desc}</p>
          </div>
          <div className="business-heading-tools">
            <span className={`sync-status ${syncState}`}>
              {syncState === "ok" ? "● 已同步后端 · 三端共享" : syncState === "offline" ? "● 后端未连接 · 仅本地" : syncState === "syncing" ? "● 同步中…" : ""}
            </span>
            <button className="business-outline-action" onClick={async () => {
              setSyncState("syncing");
              const ok = await refreshFromBackend();
              setSyncState(ok ? "ok" : "offline");
              setRecords(getRecords(section, initialRecords[section]));
            }}><RefreshCw size={15}/> 刷新</button>
            <button className="business-outline-action" onClick={()=>setQuery("")}><Download size={15}/> 导出视图</button>
            <button className="business-outline-action" onClick={()=>setShowCreate(true)}><Plus size={15}/> 新建</button>
          </div>
        </div>

        <div className="business-kpi-grid">
          <div className="business-kpi"><span className="business-kpi-icon blue"><Icon size={18}/></span><span className="business-kpi-label">{section==="club"?"档案条目":section==="events"?"活动总数":section==="members"?"成员记录":section==="finance"?"申请与记录":"内容与纪要"}</span><strong>{String(records.length).padStart(2,"0")}</strong><small>来自后端共享数据库</small></div>
          <div className="business-kpi"><span className="business-kpi-icon gold"><Clock3 size={18}/></span><span className="business-kpi-label">待处理事项</span><strong>{String(countPending).padStart(2,"0")}</strong><small>需要负责人跟进</small></div>
          <div className="business-kpi"><span className="business-kpi-icon green"><CheckCircle2 size={18}/></span><span className="business-kpi-label">本月已完成</span><strong>{String(doneThisMonth).padStart(2,"0")}</strong><small>本月已归档的记录</small></div>
          <div className="business-kpi"><span className="business-kpi-icon purple"><Sparkles size={18}/></span><span className="business-kpi-label">本月新增</span><strong>{String(addedThisMonth).padStart(2,"0")}</strong><small>本月登记的记录</small></div>
        </div>

        {section==="club" && <div className="club-profile-grid">
          <section className="business-panel club-profile-main">
            <div className="business-panel-heading"><div><h2>社团基础档案</h2><p>组织基本信息与对外介绍</p></div><button className="business-text-action" onClick={()=>setSelected(selected===-1?null:-1)}><Pencil size={14}/> 编辑资料</button></div>
            <div className="club-identity"><div className="club-identity-mark"><Music2 size={26}/></div><div><h3>音乐剧社</h3><p>以音乐剧为媒介，连接表演、音乐与舞台创作。</p><span className="verified-chip"><ShieldCheck size={13}/> 校内社团档案</span></div></div>
            <div className="club-facts"><div><span>社团类别</span><strong>艺术类 · 表演艺术</strong></div><div><span>成立时间</span><strong>2022 年</strong></div><div><span>指导单位</span><strong>校团委 / 指导教师</strong></div><div><span>当前成员</span><strong>42 人 · 4 个部门</strong></div></div>
            {selected===-1 && <div className="inline-edit-note">档案编辑入口已打开。正式版本将在此处提供可保存的字段表单与修改记录。</div>}
          </section>
          <section className="business-panel">
            <div className="business-panel-heading"><div><h2>组织架构</h2><p>当前学年负责人配置</p></div><button className="business-text-action" onClick={()=>setShowCreate(true)}><Plus size={14}/> 添加岗位</button></div>
            <div className="org-structure"><div className="org-leader"><span>社</span><div><strong>社长 · Mia</strong><small>统筹社团事务与对外协调</small></div></div><div className="org-branches">{[["活动部","活动策划与执行"],["宣传部","推文、海报与内容"],["成员部","招新、成员与反馈"],["财务部","预算、采购与报销"]].map(([a,b])=><div className="org-branch" key={a}><span>{a}</span><small>{b}</small></div>)}</div></div>
          </section>
        </div>}

        {section==="events" && <div className="business-feature-strip"><div className="feature-strip-icon"><CalendarDays size={20}/></div><div><strong>活动全流程工作台</strong><p>建议按「构思 → 方案确认 → 资源协调 → 活动执行 → 反馈复盘」推进，每个阶段的决策都会沉淀到时间轴。</p></div><button onClick={()=>setShowCreate(true)}>创建活动 <ArrowUpRight size={14}/></button></div>}
        {section==="members" && <div className="business-feature-strip green-strip"><div className="feature-strip-icon"><Users size={20}/></div><div><strong>成员画像与参与记录</strong><p>兴趣、技能和活动反馈应以成员主动提供或授权记录为基础，并支持查看范围与更正。</p></div><button onClick={()=>setActiveTab("全部")}>查看成员分组 <ArrowUpRight size={14}/></button></div>}
        {section==="finance" && <div className="business-finance-summary"><div><span>本学期预算</span><strong>¥ 8,000</strong><small>演示数据 · 需录入真实预算</small></div><div><span>已登记支出</span><strong>¥ 2,460</strong><small>预算使用率约 30.8%</small></div><div><span>待审批金额</span><strong>¥ 680</strong><small>以审批结果为准</small></div><div className="budget-progress"><span>预算使用情况</span><div><i/></div><small>建议采购前先核对剩余预算与审批要求</small></div></div>}
        {section==="collaboration" && <div className="collab-shortcuts"><button onClick={()=>setActiveTab("会议")}><MessageSquare size={17}/><span><strong>会议纪要</strong><small>整理议题、结论与待办</small></span><ChevronRight size={15}/></button><button onClick={()=>setActiveTab("推文")}><FileText size={17}/><span><strong>活动推文</strong><small>生成并管理宣传内容</small></span><ChevronRight size={15}/></button><button onClick={()=>setActiveTab("通知")}><Send size={17}/><span><strong>通知发布</strong><small>整理通知并确认发布</small></span><ChevronRight size={15}/></button></div>}

        <section className="business-panel business-record-panel">
          <div className="business-panel-heading records-heading">
            <div><h2>{section==="club"?"制度与档案":section==="events"?"活动列表":section==="members"?"成员名录":section==="finance"?"财务与物资记录":"宣传与会议内容"}</h2><p>共 {filtered.length} 条记录 · 点击条目查看详细信息</p></div>
            <div className="business-filter-actions"><label><Filter size={14}/><select value={status} onChange={e=>setStatus(e.target.value)}><option>全部状态</option>{Array.from(new Set(records.map(r=>r.status))).map(s=><option key={s}>{s}</option>)}</select><ChevronDown size={13}/></label></div>
          </div>
          <div className="business-tabs">{tabs.map(tab=><button key={tab} className={activeTab===tab?"active":""} onClick={()=>setActiveTab(tab)}>{tab}</button>)}</div>
          <div className="business-record-list">
            {filtered.length===0?<div className="business-empty"><Search size={23}/><strong>没有匹配的记录</strong><span>请调整搜索词或筛选条件。</span></div>:filtered.map(record=><div className={`business-record-row ${selected===record.id?"selected":""}`} key={record.id}>
              <button className="business-record-main" onClick={()=>setSelected(selected===record.id?null:record.id)}>
                <span className={`business-record-icon ${section}`}><Icon size={18}/></span>
                <span className="business-record-copy"><strong>{record.title}</strong><small>{record.subtitle}</small></span>
                <span className="business-record-tag">{record.tag}</span>
                <span className={`business-status ${statusClass(record.status)}`}>{record.status}</span>
                <span className="business-record-date">{record.date}</span>
                <ChevronRight size={16}/>
              </button>
              {selected===record.id && <div className="business-record-expanded"><div><span>负责人</span><strong>{record.owner}</strong></div><div><span>最近更新</span><strong>{record.date}</strong></div><div><span>当前状态</span><strong>{record.status}</strong></div><p>该条目为前端演示记录。正式版本可关联原始文件、审批记录、相关成员与时间轴事件。</p><button onClick={()=>setShowCreate(true)}><Pencil size={13}/> 编辑 / 补充信息</button></div>}
            </div>)}
          </div>
          <div className="business-list-footer"><span>显示 {filtered.length} 条记录</span><button onClick={()=>{setQuery("");setStatus("全部状态");setActiveTab("全部");}}>重置筛选</button></div>
        </section>

        <section className="business-ai-advice">
          <div className="business-ai-icon"><Sparkles size={18}/></div><div><strong>ClubMind AI 管理建议</strong><p>{section==="club"?"建议优先核对本学年社团注册材料的提交期限，并将章程、审批文件和负责人变更记录统一归档。":section==="events"?"建议先收集成员可参与时间，再确认场地与活动流程；活动结束后自动发起反馈，沉淀下一次策划可复用的经验。":section==="members"?"建议在活动后邀请成员自愿填写简短反馈，逐步完善兴趣与参与画像；避免仅凭出勤次数给成员作单一评价。":section==="finance"?"建议所有采购在执行前完成预算核对与审批，报销记录同时保存发票、支付凭证和经办人信息。":"建议发布前设置内容审核步骤，并将会议结论拆分为负责人、截止时间明确的待办任务。"}</p></div><button onClick={()=>window.location.href="/assistant"}>交给 AI 助手处理 <ArrowUpRight size={14}/></button>
        </section>
      </div>

      {showCreate && <div className="business-modal-backdrop" onClick={()=>setShowCreate(false)}><div className="business-modal" onClick={e=>e.stopPropagation()}>
        <div className="business-modal-heading"><div><span>CLUBMIND WORKSPACE</span><h2>{meta.action}</h2></div><button onClick={()=>setShowCreate(false)} aria-label="关闭"><X size={19}/></button></div>
        <label className="business-form-field"><span>名称 / 标题 <b>*</b></span><input autoFocus value={draftTitle} onChange={e=>setDraftTitle(e.target.value)} placeholder={`输入${meta.title}名称...`}/></label>
        <label className="business-form-field"><span>补充说明</span><textarea value={draftNote} onChange={e=>setDraftNote(e.target.value)} placeholder="填写简要背景、负责人或需要跟进的信息..." rows={4}/></label>
        <div className="business-modal-note"><ShieldCheck size={15}/> 当前创建的数据仅保存在本次页面状态中，刷新后不会保留。</div>
        <div className="business-modal-actions"><button className="business-outline-action" onClick={()=>setShowCreate(false)}>取消</button><button className="business-primary-action" disabled={!draftTitle.trim()} onClick={addRecord}><Plus size={15}/> 创建记录</button></div>
      </div></div>}
    </>
  );
}
