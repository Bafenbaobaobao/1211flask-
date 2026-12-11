import type { Metadata } from "next";
import "./globals.css";
import MobileNav from "@/components/MobileNav";

export const metadata: Metadata = {
  title: "ClubMind AI | 社团智能管理平台",
  description: "高校社团多智能体智能管理与协作平台"
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="zh-CN">
      <body>
        <MobileNav />
        {children}
      </body>
    </html>
  );
}
