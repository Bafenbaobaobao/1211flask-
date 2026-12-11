"use client";

import { useState } from "react";
import Link from "next/link";
import {
  ChevronRight, Bot, Smartphone, Rocket, CheckCircle2, AlertTriangle,
  Terminal, QrCode, Wifi, Users, Upload, MessageSquareCode, Radio
} from "lucide-react";

type Step = { title: string; detail: string; code?: string };
type Faq = { q: string; a: string };

const QQ_STEPS: Step[] = [
  { title: "启动 NapCatQQ 协议端", detail: "双击 start_qq_login.bat（或 start_clubmind.bat 选 [4]）。NapCat 一键包放在 D:/ClubMindQQ 纯英文目录，脚本会写好正向 WS 3001 配置、拉起协议端并自动打开 WebUI。", code: "start_qq_login.bat" },
  { title: "在 WebUI 里扫码登录", detail: "浏览器打开 http://127.0.0.1:6099/webui（token 在 NapCat 控制台日志），选「QQ 登录 → 扫码」，用机器人号（2841044622）的手机 QQ 确认。登录后 3001 端口提供 OneBot v11。", code: "http://127.0.0.1:6099/webui" },
  { title: "接入层自动连接", detail: "启动器会同时拉起 qq_bot.py —— ClubMind 的接入层。它把 OneBot 消息事件转发给 FastAPI 后端的多智能体编排，再把回复（含语音）发回 QQ。", code: "python qq_bot.py   # 自动重连 · 好友请求自动同意" },
  { title: "群里对话测试", detail: "把机器人拉进群，@它 或在消息里带「小蓝」即可触发。支持全部演示场景：策划活动（含 Agent 接力与确认创建）、知识库问答、成员推荐、记忆查询——回复为文字 + Dylan 京腔语音气泡。", code: "@小蓝 策划一场汉密尔顿交流会 预算500元" },
  { title: "晨报主动推群（可选）", detail: "在启动 qq_bot.py 前设置环境变量 NAPCAT_PUSH_GROUPS 指定群号，每天 08:00 后接入层自动拉取当日晨报，文字 + 语音推送到群里。", code: "set NAPCAT_PUSH_GROUPS=123456789,987654321" }
];

const QQ_FAQ: Faq[] = [
  { q: "WebUI 打不开或二维码过期？", a: "确认 NapCat 控制台窗口还开着，刷新 WebUI 重新取二维码；token 在控制台日志或 config/webui.json。" },
  { q: "号被挤下线？", a: "重新扫码即可。qq_bot.py 内置断线重连，协议端恢复后 3 秒内自动接上。" },
  { q: "语音发不出来？", a: "语音由后端 /api/tts 实时合成（Dylan 京腔），确认后端 :8000 在线即可。" },
  { q: "换电脑部署？", a: "整目录拷走后跑 start_clubmind.bat 的 [5] 安装依赖，再 [1] 启动。" }
];

const MP_STEPS: Step[] = [
  { title: "注册小程序（已完成）", detail: "mp.weixin.qq.com 注册个人主体小程序，类目选工具。本平台 AppID：wx7dda98226ea17bf4。", code: "AppID: wx7dda98226ea17bf4" },
  { title: "下载代码上传密钥（已完成）", detail: "后台「开发管理 → 开发设置」下载小程序代码上传密钥，已存放在 miniprogram/ci/ 目录，供 miniprogram-ci 命令行上传使用。", code: "miniprogram/ci/private.wx7dda98226ea17bf4.key" },
  { title: "上传代码（已完成 v1.0.2）", detail: "使用微信官方 miniprogram-ci 工具上传，无需微信开发者工具。版本号递增即可覆盖上传。", code: "node node_modules/miniprogram-ci/bin/miniprogram-ci.js upload --project-path . --appid wx7dda98226ea17bf4 --private-key-path ./ci/private.wx7dda98226ea17bf4.key --upload-version 1.0.3 --enable-es6" },
  { title: "设为体验版", detail: "后台「版本管理 → 开发版本」里对最新上传的版本点「选为体验版」，生成永久有效的体验二维码，可下载图片分享给评委。", code: "版本管理 → 开发版本 1.0.2 → 选为体验版" },
  { title: "添加体验成员", detail: "体验版默认白名单制（最多 15 人）。后台「成员管理 → 体验成员」逐个添加评委微信号；或提供 AppSecret 由管理员通过 API 自动添加。", code: "成员管理 → 体验成员 → 添加" },
  { title: "真机联调", detail: "先双击项目根目录的 start_miniapp.bat 启动 FastAPI（自检看到 status:ok 即通），手机与电脑连同一 WiFi，打开体验版后点右上角胶囊菜单开启「开发调试」；小程序会自动在局域网 IP / 127.0.0.1 之间选择可用后端地址。", code: "start_miniapp.bat + 同一WiFi + 开发调试" }
];

const MP_FAQ: Faq[] = [
  { q: "小程序连不上后端？", a: "最常见原因是后端没启动。双击 start_miniapp.bat，看到自检输出 {\"status\":\"ok\"} 才说明通；后端窗口必须一直开着。真机还需开启「开发调试」。" },
  { q: "换了 WiFi 怎么办？", a: "重新双击 start_miniapp.bat，脚本会自动把电脑新的局域网 IP 同步进 miniprogram/config.js，无需手工改代码；改完在开发者工具点「编译」或重新上传一版。" },
  { q: "请求被域名校验拦截？", a: "project.config.json 已预置 urlCheck: false；真机上保持「开发调试」开启即不校验域名。" }
];

const LAUNCH_STEPS: Step[] = [
  { title: "首次部署", detail: "双击 start_clubmind.bat 选 [5] 安装依赖：自动创建 Python venv、安装后端 requirements、前端 npm 依赖、miniprogram-ci，并初始化数据库与种子数据（40 名成员 + 20 条知识库 + 演示活动）。", code: "[5] 安装/修复依赖" },
  { title: "日常启动", detail: "选 [1] 一键启动全部：后端 FastAPI（:8000）+ 前端 Next.js（:3000）+ NapCatQQ 协议端（WebUI :6099 / OneBot :3001）+ QQ 接入层，各窗口各司其职，关窗即停对应服务。", code: "[1] 一键启动全部" },
  { title: "环境自检", detail: "选 [6] 环境自检：逐项检查 venv、依赖、数据库、协议端、密钥与端口占用，出问题会直接告诉缺哪一项。", code: "[6] 环境自检" },
  { title: "访问平台", detail: "启动完成后：本机访问 localhost:3000，手机同 WiFi 访问 http://电脑当前局域网IP:3000（由 start_miniapp.bat 自检输出）；QQ 群里 @小蓝；小程序体验版扫码进入。", code: "http://localhost:3000" }
];

function StepList({ steps }: { steps: Step[] }) {
  return (
    <div className="tut-steps">
      {steps.map((s, i) => (
        <div className="tut-step" key={i}>
          <div className="tut-no">{i + 1}</div>
          <div className="tut-body">
            <strong>{s.title}</strong>
            <p>{s.detail}</p>
            {s.code && <pre className="tut-code">{s.code}</pre>}
          </div>
        </div>
      ))}
    </div>
  );
}

function FaqList({ faqs }: { faqs: Faq[] }) {
  return (
    <div className="tut-faqs">
      {faqs.map((f, i) => (
        <div className="tut-faq" key={i}>
          <div className="tut-faq-q"><AlertTriangle size={14} /> {f.q}</div>
          <div className="tut-faq-a">{f.a}</div>
        </div>
      ))}
    </div>
  );
}

export default function TutorialsPanel() {
  const [tab, setTab] = useState<"qq" | "mp" | "bat">("qq");

  return (
    <>
      <header className="topbar">
        <div className="breadcrumb">工作空间 <ChevronRight size={14} /> <strong>接入教程</strong></div>
      </header>

      <div className="dashboard-content">
        <section className="welcome-row">
          <div>
            <div className="eyebrow"><span className="eyebrow-line" /> CLUBMIND TUTORIALS</div>
            <h1>接入教程 <span>✦</span></h1>
            <p>QQ 机器人与微信小程序的完整接入流程，附一键启动器使用说明 —— 照着做就能跑通。</p>
          </div>
        </section>

        <div className="tut-tabs">
          <button className={`tut-tab ${tab === "qq" ? "on" : ""}`} onClick={() => setTab("qq")}>
            <Bot size={17} /> QQ 机器人接入
          </button>
          <button className={`tut-tab ${tab === "mp" ? "on" : ""}`} onClick={() => setTab("mp")}>
            <Smartphone size={17} /> 微信小程序接入
          </button>
          <button className={`tut-tab ${tab === "bat" ? "on" : ""}`} onClick={() => setTab("bat")}>
            <Rocket size={17} /> 一键启动器
          </button>
        </div>

        <section className="content-grid">
          <div className="main-column">
            {tab === "qq" && (
              <>
                <div className="tut-arch">
                  <div className="arch-node">手机 QQ / QQ 群</div>
                  <div className="arch-arrow">→</div>
                  <div className="arch-node">NapCatQQ<br /><span>协议端 :3001</span></div>
                  <div className="arch-arrow">→</div>
                  <div className="arch-node">qq_bot.py<br /><span>ClubMind 接入层</span></div>
                  <div className="arch-arrow">→</div>
                  <div className="arch-node">FastAPI<br /><span>多智能体 :8000</span></div>
                </div>
                <StepList steps={QQ_STEPS} />
                <FaqList faqs={QQ_FAQ} />
              </>
            )}
            {tab === "mp" && (
              <>
                <div className="tut-arch">
                  <div className="arch-node">微信体验版<br /><span>手机小程序</span></div>
                  <div className="arch-arrow">→</div>
                  <div className="arch-node">WiFi 局域网<br /><span>IP 自动同步</span></div>
                  <div className="arch-arrow">→</div>
                  <div className="arch-node">FastAPI<br /><span>:8000</span></div>
                  <div className="arch-arrow">→</div>
                  <div className="arch-node">多智能体<br /><span>同一大脑</span></div>
                </div>
                <StepList steps={MP_STEPS} />
                <FaqList faqs={MP_FAQ} />
              </>
            )}
            {tab === "bat" && (
              <>
                <div className="tut-arch">
                  <div className="arch-node">start_clubmind.bat</div>
                  <div className="arch-arrow">→</div>
                  <div className="arch-node">[1] 一键启动<br /><span>四窗口各司其职</span></div>
                  <div className="arch-arrow">→</div>
                  <div className="arch-node">[6] 环境自检<br /><span>缺啥补啥</span></div>
                  <div className="arch-arrow">→</div>
                  <div className="arch-node">三端在线<br /><span>网页/小程序/QQ</span></div>
                </div>
                <StepList steps={LAUNCH_STEPS} />
                <div className="tut-faqs">
                  <div className="tut-faq">
                    <div className="tut-faq-q"><AlertTriangle size={14} /> 同目录还有一份纯文字版</div>
                    <div className="tut-faq-a">tutorial_qq_miniprogram.bat —— 双击后在命令行里逐步阅读，适合给评委离线翻阅。</div>
                  </div>
                </div>
              </>
            )}
          </div>

          <aside className="right-column">
            <div className="suggestion-card">
              <div className="suggestion-label"><span/> 接入状态</div>
              <strong>设置页实时可见</strong>
              <p>QQ 协议端是否在线、后端健康度、语音试听 —— 全部在「设置与个性化」页实时展示。</p>
              <Link href="/settings" className="settings-link">前往设置页 <ChevronRight size={14}/></Link>
            </div>
            <div className="suggestion-card">
              <div className="suggestion-label"><span/> 交付物清单</div>
              <strong>开箱即跑</strong>
              <p>start_qq_login.bat（NapCat 扫码入口）、start_clubmind.bat（启动器）、tutorial_qq_miniprogram.bat（文字教程）、napcat_helper.py（协议端配置）、requirements.txt（依赖锁定）、miniprogram/（小程序源码+密钥）、D:/ClubMindQQ/（NapCat 一键包，纯英文路径）。</p>
            </div>
            <div className="suggestion-card">
              <div className="suggestion-label"><span/> 演示动线建议</div>
              <strong>评委三分钟看懂</strong>
              <p>网页端问知识库 → 手机小程序听晨报 → QQ 群 @小蓝 策划活动 → 设置页指着架构图讲三端一个大脑。</p>
            </div>
          </aside>
        </section>

        <footer className="page-footer">ClubMind AI <span>·</span> 接入教程 <span className="footer-right">QQ · 微信小程序 · 一键启动</span></footer>
      </div>
    </>
  );
}
