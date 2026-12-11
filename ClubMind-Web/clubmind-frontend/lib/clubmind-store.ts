import { apiBase } from "@/lib/api-base";

export type ClubSection = "club" | "events" | "members" | "finance" | "collaboration";
export type SharedRecord = {
  id: number; title: string; subtitle: string; status: string;
  date: string; owner: string; tag: string; source?: string;
};
export type TimelineMemory = {
  id: string; date: string; time: string; category: string;
  title: string; summary: string; source: string; tags: string[];
};
export type SharedTask = {
  id: string; title: string; owner: string; due: string; status: string;
  source: string; relatedEvent?: string;
};
type Store = {
  records: Partial<Record<ClubSection, SharedRecord[]>>;
  memories: TimelineMemory[];
  tasks: SharedTask[];
  updatedAt: string;
};
const KEY = "clubmind_shared_workspace_v1";

const emptyStore = (): Store => ({ records: {}, memories: [], tasks: [], updatedAt: new Date().toISOString() });

export function readStore(): Store {
  if (typeof window === "undefined") return emptyStore();
  try {
    const raw = window.localStorage.getItem(KEY);
    return raw ? { ...emptyStore(), ...JSON.parse(raw) } : emptyStore();
  } catch { return emptyStore(); }
}
export function writeStore(store: Store) {
  if (typeof window === "undefined") return;
  store.updatedAt = new Date().toISOString();
  window.localStorage.setItem(KEY, JSON.stringify(store));
  window.dispatchEvent(new CustomEvent("clubmind-store-updated"));
}
export function getRecords(section: ClubSection, fallback: SharedRecord[]): SharedRecord[] {
  const stored = readStore().records[section];
  return stored?.length ? stored : fallback;
}
export function saveRecord(section: ClubSection, record: SharedRecord) {
  const store = readStore();
  const current = store.records[section] ?? [];
  store.records[section] = [record, ...current.filter(x => x.id !== record.id)];
  writeStore(store);
}
export function appendMemory(memory: Omit<TimelineMemory,"id">) {
  const store = readStore();
  store.memories = [{ ...memory, id: `${Date.now()}-${Math.random().toString(36).slice(2,7)}` }, ...store.memories].slice(0,300);
  writeStore(store);
}
export function appendTask(task: Omit<SharedTask,"id">) {
  const store = readStore();
  store.tasks = [{ ...task, id: `${Date.now()}-${Math.random().toString(36).slice(2,7)}` }, ...store.tasks];
  writeStore(store);
}
export function getMemories() { return readStore().memories; }
export function getTasks() { return readStore().tasks; }

export function createEventWorkflow(title: string, note: string, date: string) {
  const store = readStore();
  const event: SharedRecord = { id: Date.now(), title, subtitle: note || "活动方案待补充", status: "策划中", date, owner: "活动负责人", tag: "社团活动", source: "活动管理" };
  const finance: SharedRecord = { id: Date.now()+1, title: `${title}｜预算与采购核对`, subtitle: "由活动创建自动生成，请补充预算并提交审批", status: "待审批", date, owner: "财务负责人", tag: "活动预算", source: title };
  const promo: SharedRecord = { id: Date.now()+2, title: `${title}｜活动预告与宣传`, subtitle: "由活动创建自动生成，请确认宣传渠道与发布时间", status: "草稿", date, owner: "宣传部", tag: "活动宣传", source: title };
  store.records.events = [event, ...(store.records.events ?? [])];
  store.records.finance = [finance, ...(store.records.finance ?? [])];
  store.records.collaboration = [promo, ...(store.records.collaboration ?? [])];
  store.tasks = [
    { id: `${Date.now()}-budget`, title: `核对「${title}」预算与采购需求`, owner: "财务负责人", due: date, status: "待处理", source: "活动管理自动关联", relatedEvent: title },
    { id: `${Date.now()}-promo`, title: `准备「${title}」活动宣传内容`, owner: "宣传部", due: date, status: "待处理", source: "活动管理自动关联", relatedEvent: title },
    ...(store.tasks ?? [])
  ];
  store.memories = [{ id: `${Date.now()}-memory`, date, time: new Date().toLocaleTimeString("zh-CN",{hour:"2-digit",minute:"2-digit"}), category: "活动决策", title: `创建活动：${title}`, summary: `活动已创建，并自动关联预算采购、宣传准备与待办任务。补充说明：${note || "暂无"}`, source: "活动管理", tags: ["活动", "跨模块联动", "待执行"] }, ...(store.memories ?? [])];
  writeStore(store);
  return { event, finance, promo };
}

export function createAssistantWorkflow(userText: string) {
  const lower = userText.toLowerCase();
  const isEvent = /策划|组织|创建|安排/.test(userText) && /活动|交流会|工作坊|演出|讲座/.test(userText);
  if (!isEvent) return null;
  const titleMatch = userText.match(/《([^》]+)》/);
  const title = titleMatch ? `《${titleMatch[1]}》主题交流活动` : (userText.includes("音乐剧") ? "音乐剧主题交流活动" : "社团主题活动");
  const date = new Date(Date.now()+14*86400000).toISOString().slice(0,10);
  createEventWorkflow(title, userText, date);
  return {
    title,
    response: `我识别到这是一个活动策划任务，并已在当前演示工作区创建「${title}」的协作草案。\\n\\n已联动生成：\\n1. 活动管理：新增活动，状态为“策划中”。\\n2. 物资与财务：生成预算与采购核对记录，等待负责人补充金额和审批。\\n3. 宣传与会议：生成活动预告草稿，等待宣传部确认。\\n4. 任务与时间轴：创建预算核对、宣传准备待办，并记录本次活动创建事件。\\n\\n目前这是本地前端工作流演示，不会自动联系成员、发布消息或产生真实审批。下一步请进入活动管理补充日期、地点、人数和预算，再确认执行。`
  };
}

let lastSync = 0;
/** 进站自动同步后端数据（60s 节流，失败静默走本地缓存） */
export async function ensureSynced(baseUrl?: string) {
  const base = baseUrl || apiBase();
  if (Date.now() - lastSync < 60000) return false;
  lastSync = Date.now();
  try { await syncBackendData(base); return true; } catch { return false; }
}

const SECTIONS: ClubSection[] = ["club", "events", "members", "finance", "collaboration"];
/** 本地离线新建、尚未写入后端的记录（时间戳 id） */
const isLocalOnly = (r: { id: number }) => Number(r.id) >= 1e12;
const isLocalTask = (t: { id: string }) => !String(t.id).startsWith("api-");

/** 把后端 SQLite 的数据拉到前端缓存。
 * 老版本每次都 concat，重复同步会把同一条活动复制 N 份；
 * 这里改为「以后端为准重建 + 保留本地离线新增」，三端数据才能真正对齐。 */
export async function syncBackendData(baseUrl?: string) {
  const base = baseUrl || apiBase();
  const [eventsRes, recordsRes, tasksRes, memoriesRes] = await Promise.all([
    fetch(`${base}/api/events?club_id=1`),
    fetch(`${base}/api/records?club_id=1`),
    fetch(`${base}/api/tasks?club_id=1`),
    fetch(`${base}/api/memories?club_id=1&limit=100`)
  ]);
  if (![eventsRes, recordsRes, tasksRes, memoriesRes].every(r => r.ok)) throw new Error("Backend sync failed");
  const [events, records, tasks, memories] = await Promise.all([
    eventsRes.json(), recordsRes.json(), tasksRes.json(), memoriesRes.json()
  ]);
  const store = readStore();

  const next: Partial<Record<ClubSection, SharedRecord[]>> = {};
  for (const section of SECTIONS) next[section] = [];
  next.events = (events || []).map((e: any) => ({
    id: Number(e.id), title: e.title, subtitle: e.description || "活动方案待补充",
    status: e.status, date: e.event_date || "", owner: "活动负责人",
    tag: "社团活动", source: e.source || "FastAPI / 活动库"
  }));
  for (const r of records || []) {
    const section = r.section as ClubSection;
    if (!SECTIONS.includes(section)) continue;
    next[section]!.push({
      id: Number(r.id), title: r.title, subtitle: r.subtitle, status: r.status,
      date: r.record_date || "", owner: r.owner, tag: r.tag, source: r.source || "FastAPI"
    });
  }
  // 追加本地离线新增，并按「标题+日期」去重
  for (const section of SECTIONS) {
    const combined = [...next[section]!, ...(store.records[section] || []).filter(isLocalOnly)];
    const seen = new Set<string>();
    next[section] = combined.filter(item => {
      const key = `${item.title}|${item.date}`;
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
  }
  store.records = next;

  store.tasks = [
    ...(tasks || []).map((t: any) => ({
      id: `api-${t.id}`, title: t.title, owner: t.owner, due: t.due_date || "",
      status: t.status, source: t.source,
      relatedEvent: t.related_event_id ? String(t.related_event_id) : undefined
    })),
    ...(store.tasks || []).filter(isLocalTask)
  ];
  const apiMemories = (memories || []).map((m: any) => ({
    id: `api-${m.id}`, date: (m.occurred_at || "").slice(0, 10), time: (m.occurred_at || "").slice(11, 16),
    category: m.category, title: m.title, summary: m.summary, source: m.source, tags: m.tags || []
  }));
  const apiIds = new Set(apiMemories.map((m: any) => m.id));
  store.memories = [...apiMemories, ...(store.memories || []).filter(m => !apiIds.has(m.id) && !String(m.id).startsWith("api-"))];
  writeStore(store);
}

/** 需要立刻看到其他端口新写入的数据时调用（不受 60s 节流影响） */
export async function refreshFromBackend(): Promise<boolean> {
  try { await syncBackendData(apiBase()); return true; } catch { return false; }
}

/** 网页端新建内容写回后端，让小程序 / QQ 端也能读到 */
export async function postToBackend(path: string, payload: Record<string, unknown>): Promise<any | null> {
  try {
    const resp = await fetch(`${apiBase()}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ club_id: 1, ...payload })
    });
    if (!resp.ok) return null;
    return await resp.json();
  } catch { return null; }
}
