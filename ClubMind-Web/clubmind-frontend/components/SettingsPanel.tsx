"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  Settings, Bot, Smartphone, Volume2, Activity, ChevronRight,
  CheckCircle2, XCircle, Loader2, RefreshCw, Radio
} from "lucide-react";
import { apiBase } from "@/lib/api-base";

type BotStatus = {
  ws_url: string; ws_host: string; ws_port: number; ws_online: boolean;
  bot_qq: string; trigger: string; voice: string; daily_push: string;
  protocol: string;
  webui_url: string; webui_online: boolean; webui_detail: string;
  napcat_dir: string; napcat_installed: boolean; napcat_config_dir: string;
  qr_available: boolean; qr_file: string; qr_dir: string;
  qr_age_seconds: number | null; qr_stale: boolean;
  sign_server: string; sign_server_ok: boolean | null; sign_server_detail: string;
};
type Health = {
  status: string; database: string; llm_configured: boolean; time: string;
};

export default function SettingsPanel() {
  const [bot, setBot] = useState<BotStatus | null>(null);
  const [health, setHealth] = useState<Health | null>(null);
  const [loading, setLoading] = useState(true);
  const [testing, setTesting] = useState(false);
  const [tested, setTested] = useState(false);
  const BASE = apiBase();

  const load = () => {
    setLoading(true);
    fetch(`${BASE}/api/bot/status`).then(r => r.json()).then(d => setBot(d)).catch(() => setBot(null));
    fetch(`${BASE}/api/health`).then(r => r.json()).then(d => setHealth(d)).catch(() => setHealth(null));
    setLoading(false);
  };

  useEffect(load, []);

  // 协议端离线时每 3 秒刷新状态，扫码登录成功后自动变绿
  useEffect(() => {
    if (bot && !bot.ws_online) {
      const t = setInterval(() => { load(); }, 3000);
      return () => clearInterval(t);
    }
  }, [bot?.ws_online]);

  function testVoice() {
    setTesting(true); setTested(false);
    fetch(`${BASE}/api/tts`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: "主人你好呀，这是 ClubMind 的京腔语音测试， All systems nominal!", voice: "Dylan" })
    })
      .then(r => r.blob())
      .then(b => {
        const url = URL.createObjectURL(b);
        new Audio(url).play();
        setTested(true);
      })
      .catch(() => setTested(false))
      .finally(() => setTesting(false));
  }

  return (
    <>
      <header className="topbar">
        <div className="breadcrumb">工作空间 <ChevronRight size={14} /> <strong>设置与个性化</strong></div>
        <div className="topbar-actions">
          <button className="subtle-button" onClick={load} disabled={loading}>
            <RefreshCw size={14} className={loading ? "spin" : ""}/> 刷新状态
          </button>
        </div>
      </header>

      <div className="dashboard-content">
        <section className="welcome-row">
          <div>
            <div className="eyebrow"><span className="eyebrow-line" /> CLUBMIND SETTINGS</div>
            <h1>设置与个性化 <span>✦</span></h1>
            <p>全渠道接入状态一目了然 —— 网页端、微信小程序、QQ 机器人共用同一套后端与记忆。</p>
          </div>
        </section>

        <section className="content-grid">
          <div className="main-column">
            {/* QQ 机器人接入 */}
            <div className="card-block bot-card">
              <div className="cb-head">
                <div className="cb-icon bot"><Bot size={20}/></div>
                <div className="cb-title">
                  <h2>QQ 机器人接入</h2>
                  <p>OneBot v11 · NapCatQQ 协议端 · 群聊/私聊全程在线</p>
                </div>
                {loading ? (
                  <span className="bot-badge"><Loader2 size={14} className="spin"/> 检测中</span>
                ) : bot?.ws_online ? (
                  <span className="bot-badge on"><CheckCircle2 size={14}/> 已连接</span>
                ) : (
                  <span className="bot-badge off"><XCircle size={14}/> 未连接</span>
                )}
              </div>
              <div className="bot-grid">
                <div className="bot-kv"><span>机器人 QQ</span><strong>{bot?.bot_qq || "未配置"}</strong></div>
                <div className="bot-kv"><span>协议端地址</span><strong>{bot?.ws_url || "-"}</strong></div>
                <div className="bot-kv"><span>触发方式</span><strong>{bot?.trigger || "-"}</strong></div>
                <div className="bot-kv"><span>语音回复</span><strong>{bot?.voice || "-"}</strong></div>
                <div className="bot-kv wide"><span>主动提醒</span><strong>{bot?.daily_push || "-"}</strong></div>
              </div>
              {!bot?.ws_online && (
                <div className="bot-tip">
                  <Radio size={15}/> 协议端离线：完成 QQ 扫码登录后本鱼会拉起接入层，此处状态将实时变绿。
                </div>
              )}
              {bot?.ws_online && (
                <div className="bot-tip ok">
                  <Radio size={15}/> 协议端在线：在任意群里 @机器人 说出需求即可召唤 ClubMind 多智能体。
                </div>
              )}
              {bot && !bot.ws_online && (
                <div className="bot-qr-box">
                  <div className="bot-qr-title">📱 NapCatQQ 登录与扫码{bot.bot_qq ? `（机器人 QQ ${bot.bot_qq}）` : ""}</div>
                  {!bot.napcat_installed && (
                    <div className="bot-qr-error">
                      ⚠️ 还没检测到 NapCat 安装目录：{bot.napcat_dir}。
                      请先运行该目录里的 NapCatInstaller.exe 完成自动部署（会下载内置 QQ 内核）。
                    </div>
                  )}
                  {bot.webui_online ? (
                    <div className="bot-qr-empty">
                      <strong>WebUI 已在线 · 去扫码</strong>
                      <p>点下面按钮打开 NapCat WebUI，选「QQ 登录 → 扫码」，用手机 QQ 确认。</p>
                      <a className="bot-qr-open" href={bot.webui_url} target="_blank" rel="noreferrer">
                        打开 NapCat WebUI →
                      </a>
                      <p className="bot-qr-path">
                        WebUI token 在 NapCat 控制台日志里，或 {bot.napcat_config_dir || "NapCat 目录"}\webui.json
                      </p>
                      <p>登录成功后 3001 端口就绪，此框会自动消失。</p>
                    </div>
                  ) : (
                    <div className="bot-qr-empty">
                      <strong>协议端还没启动</strong>
                      <p>在项目根目录运行 <code>start_qq_login.bat</code>，它会启动 NapCat 并自动打开 WebUI。</p>
                      <p>控制台会打印带 token 的 WebUI 地址；首次进入按提示设置密码，再选「QQ 登录 → 扫码」。</p>
                      <p className="bot-qr-path">WebUI：{bot.webui_url}（{bot.webui_detail}）</p>
                      <button className="subtle-button" onClick={load}>
                        <RefreshCw size={14}/> 重新检测
                      </button>
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* 小程序接入 */}
            <div className="card-block">
              <div className="cb-head">
                <div className="cb-icon mini"><Smartphone size={20}/></div>
                <div className="cb-title">
                  <h2>微信小程序</h2>
                  <p>原生小程序 · 已上传体验版 · 手机直连局域网后端</p>
                </div>
                <span className="bot-badge on"><CheckCircle2 size={14}/> v1.0.2</span>
              </div>
              <div className="bot-grid">
                <div className="bot-kv"><span>AppID</span><strong>wx7dda98226ea17bf4</strong></div>
                <div className="bot-kv"><span>页面数</span><strong>8 页（首页/助手/时间轴/成员/活动/财务/宣传/知识库）</strong></div>
                <div className="bot-kv wide"><span>后端地址</span><strong>{BASE}（小程序自动同步电脑局域网 IP，运行 start_miniapp.bat 启动）</strong></div>
              </div>
              <div className="bot-tip ok"><Radio size={15}/> 真机打开「开发调试」即可连本机后端，体验与网页端完全一致的功能与语音。</div>
            </div>

            {/* 语音 */}
            <div className="card-block">
              <div className="cb-head">
                <div className="cb-icon voice"><Volume2 size={20}/></div>
                <div className="cb-title">
                  <h2>语音播报</h2>
                  <p>阿里云百炼 TTS · qwen3-tts-flash</p>
                </div>
                <button className="subtle-button" onClick={testVoice} disabled={testing}>
                  {testing ? <Loader2 size={14} className="spin"/> : <Volume2 size={14}/>} {testing ? "合成中" : "试听"}
                </button>
              </div>
              <div className="bot-grid">
                <div className="bot-kv"><span>音色</span><strong>Dylan · 京腔男声</strong></div>
                <div className="bot-kv"><span>使用位置</span><strong>网页助手气泡 / 小程序听晨报 / QQ 语音回复</strong></div>
                <div className="bot-kv wide"><span>自动播报</span><strong>网页端开启语音模式后，每条回复自动朗读</strong></div>
              </div>
              {tested && <div className="bot-tip ok"><Radio size={15}/> 测试语音已播放，若没听到请检查系统音量。</div>}
            </div>

            {/* 系统状态 */}
            <div className="card-block">
              <div className="cb-head">
                <div className="cb-icon sys"><Activity size={20}/></div>
                <div className="cb-title">
                  <h2>系统状态</h2>
                  <p>FastAPI 后端 · SQLite · LLM 服务</p>
                </div>
                {health?.status === "ok"
                  ? <span className="bot-badge on"><CheckCircle2 size={14}/> 正常</span>
                  : <span className="bot-badge off"><XCircle size={14}/> 异常</span>}
              </div>
              <div className="bot-grid">
                <div className="bot-kv"><span>后端服务</span><strong>{BASE}</strong></div>
                <div className="bot-kv"><span>数据库</span><strong>{health?.database || "sqlite"}</strong></div>
                <div className="bot-kv"><span>LLM 服务</span><strong>{health?.llm_configured ? "已连接 CUC DeepSeek" : "未配置（规则兜底模式）"}</strong></div>
                <div className="bot-kv"><span>服务器时间</span><strong>{health?.time ? health.time.slice(0, 19).replace("T", " ") : "-"}</strong></div>
              </div>
            </div>
          </div>

          <aside className="right-column">
            <div className="suggestion-card">
              <div className="suggestion-label"><span/> 快速开始</div>
              <strong>三端一个大脑</strong>
              <p>无论在网页、小程序还是 QQ 群里说话，请求都路由到同一套 Agent 与记忆库 —— 换个入口，答案不断片。</p>
              <Link href="/assistant" className="settings-link">去 AI 助手试试 <ChevronRight size={14}/></Link>
            </div>
            <div className="suggestion-card">
              <div className="suggestion-label"><span/> 接入架构</div>
              <strong>OneBot v11 标准协议</strong>
              <p>QQ 侧使用 NapCatQQ 协议端（本地注入 QQNT，无需中央签名服务），经正向 WebSocket 3001 与 ClubMind 接入层通信，回复文字后自动合成京腔语音。</p>
            </div>
            <div className="suggestion-card">
              <div className="suggestion-label"><span/> 隐私边界</div>
              <strong>最小化采集</strong>
              <p>成员兴趣与技能仅在本人授权范围内用于社团管理；bot 聊天记录不落地长期存储。</p>
            </div>
          </aside>
        </section>

        <footer className="page-footer">ClubMind AI <span>·</span> 设置与个性化 <span className="footer-right">FastAPI · 全渠道接入</span></footer>
      </div>
    </>
  );
}
