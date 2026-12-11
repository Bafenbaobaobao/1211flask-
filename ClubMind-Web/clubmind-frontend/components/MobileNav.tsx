"use client";

import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { Menu, X } from "lucide-react";

/** 移动端导航：≤860px 时显示汉堡按钮，抽屉式开合侧边栏（小程序体验落在网页端） */
export default function MobileNav() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);

  useEffect(() => {
    document.body.classList.remove("sidebar-open");
    setOpen(false);
  }, [pathname]);

  const toggle = () => {
    const next = !open;
    setOpen(next);
    document.body.classList.toggle("sidebar-open", next);
  };

  return (
    <>
      <button className="mobile-menu-btn" aria-label="打开导航" onClick={toggle}>
        {open ? <X size={20}/> : <Menu size={20}/>}
      </button>
      {open && <div className="mobile-scrim" onClick={toggle}/>}
    </>
  );
}
