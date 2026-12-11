"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard, MessageCircle, Clock3, Users, CalendarDays,
  Wallet, Megaphone, BookOpen, Settings, ChevronDown, Plus, GraduationCap, MessageSquareCode
} from "lucide-react";

const groups = [
  {
    title: "工作空间",
    items: [
      { label: "首页概览", icon: LayoutDashboard, href: "/" },
      { label: "AI 助手", icon: MessageCircle, href: "/assistant" },
      { label: "时间轴记忆", icon: Clock3, href: "/timeline", dot: true },
      { label: "专业知识库", icon: GraduationCap, href: "/knowledge" },
      { label: "接入教程", icon: MessageSquareCode, href: "/tutorials" }
    ]
  },
  {
    title: "社团运营",
    items: [
      { label: "社团管理", icon: BookOpen, href: "/club" },
      { label: "活动管理", icon: CalendarDays, href: "/events" },
      { label: "成员管理", icon: Users, href: "/members" },
      { label: "物资与财务", icon: Wallet, href: "/finance" },
      { label: "宣传与会议", icon: Megaphone, href: "/collaboration" }
    ]
  }
];

export default function Sidebar() {
  const pathname = usePathname();
  return (
    <aside className="sidebar">
      <Link href="/" className="brand">
        <div className="brand-mark">
          <Image src="/images/university-emblem.png" alt="学校校徽" width={42} height={42} />
        </div>
        <div>
          <div className="brand-name">ClubMind <span>AI</span></div>
          <div className="brand-caption">CLUB MANAGEMENT</div>
        </div>
      </Link>
      <button className="club-switcher">
        <div className="club-avatar">音</div>
        <div className="club-switch-text"><strong>音乐剧社</strong><span>当前社团空间</span></div>
        <ChevronDown size={16} />
      </button>
      <nav className="side-nav">
        {groups.map((group) => (
          <div className="nav-group" key={group.title}>
            <div className="nav-heading">{group.title}</div>
            {group.items.map(({ label, icon: Icon, href, dot }) => {
              const active = href === "/" ? pathname === "/" : pathname === href;
              return (
                <Link className={`nav-item ${active ? "active" : ""}`} href={href} key={label}>
                  <Icon size={18} strokeWidth={1.8} />
                  <span>{label}</span>
                  {dot && <span className="nav-dot" />}
                </Link>
              );
            })}
          </div>
        ))}
      </nav>
      <div className="sidebar-bottom">
        <div className="upgrade-card">
          <div className="upgrade-icon">✦</div>
          <strong>让社团运营更轻松</strong>
          <p>让 AI 帮你记住每一次活动与重要决定。</p>
          <button>了解 ClubMind AI <Plus size={14} /></button>
        </div>
        <Link href="/settings" className="nav-item settings-item"><Settings size={18} strokeWidth={1.8}/><span>设置与个性化</span></Link>
        <div className="profile">
          <div className="profile-avatar">M</div>
          <div className="profile-info"><strong>社团管理员</strong><span>管理员账户</span></div>
          <ChevronDown size={16}/>
        </div>
      </div>
    </aside>
  );
}
