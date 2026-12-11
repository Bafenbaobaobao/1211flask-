# -*- coding: utf-8 -*-
"""补充模拟社员信息（追加模式，按姓名查重，不破坏已有档案）"""
import json
import sqlite3
from datetime import datetime

DB = r"C:\Users\user\.dsh\dsh_wechat\clubmind\clubmind-frontend\backend\data\clubmind.db"

MEMBERS = [
    # 声乐部
    ("李昕怡", "声乐部", "成员", ["流行演唱", "音乐剧"], ["声乐", "合唱"], "本人授权社团管理使用"),
    ("张牧原", "声乐部", "成员", ["美声", "歌剧欣赏"], ["美声", "视唱练耳"], "本人授权社团管理使用"),
    ("周芷晴", "声乐部", "成员", ["K歌", "音乐剧"], ["声乐", "和声编排"], "本人授权社团管理使用"),
    ("徐子谦", "声乐部", "成员", ["说唱", "编曲"], ["说唱", "编曲", "采样制作"], "本人授权社团管理使用"),
    ("宋知夏", "声乐部", "成员", ["民谣", "弹唱"], ["演唱", "尤克里里"], "本人授权社团管理使用"),
    # 舞蹈部
    ("刘婉清", "舞蹈部", "成员", ["民族舞", "舞台表演"], ["民族舞", "舞蹈", "水袖"], "本人授权社团管理使用"),
    ("孙梦洁", "舞蹈部", "成员", ["爵士舞", "韩舞"], ["爵士舞", "舞蹈", "镜面教学"], "本人授权社团管理使用"),
    ("马思远", "舞蹈部", "成员", ["breaking", "街舞"], ["街舞", "地板动作"], "本人授权社团管理使用"),
    ("郑楚楚", "舞蹈部", "成员", ["现代舞", "编舞"], ["现代舞", "编舞助理", "形体"], "本人授权社团管理使用"),
    ("董芊芊", "舞蹈部", "成员", ["拉丁舞", "音乐剧"], ["拉丁舞", "舞蹈"], "本人授权社团管理使用"),
    # 表演部
    ("陈嘉树", "表演部", "成员", ["话剧", "影视配乐"], ["表演", "台词功底", "配音"], "本人授权社团管理使用"),
    ("杨馥羽", "表演部", "成员", ["音乐剧", "京剧"], ["表演", "唱段演绎", "身段"], "本人授权社团管理使用"),
    ("黄启铭", "表演部", "成员", ["相声", "主持"], ["主持", "即兴喜剧", "捧哏"], "本人授权社团管理使用"),
    ("胡欣悦", "表演部", "成员", ["配音", "广播剧"], ["配音", "台词", "情感演绎"], "本人授权社团管理使用"),
    ("薛皓文", "表演部", "成员", ["音乐剧", "吉他"], ["演唱", "吉他", "弹唱伴奏"], "本人授权社团管理使用"),
    # 宣传部
    ("王子衿", "宣传部", "成员", ["画画", "新媒体运营"], ["海报设计", "推文撰写", "排版"], "本人授权社团管理使用"),
    ("郭天佑", "宣传部", "成员", ["摄影", "短视频"], ["摄影摄像", "视频剪辑", "调色"], "本人授权社团管理使用"),
    ("林方好", "宣传部", "成员", ["文案", "追星"], ["文案策划", "推文撰写", "粉丝运营"], "本人授权社团管理使用"),
    ("罗云舟", "宣传部", "成员", ["平面设计", "摄影"], ["PS修图", "海报设计"], "本人授权社团管理使用"),
    # 技术组
    ("赵一鸣", "技术组", "成员", ["音响调试", "电音"], ["音控", "现场调音"], "本人授权社团管理使用"),
    ("何雨泽", "技术组", "成员", ["灯光设计", "舞台剧"], ["灯光", "灯控台操作"], "本人授权社团管理使用"),
    ("梁书豪", "技术组", "成员", ["直播技术", "剪辑"], ["导播", "直播推流", "视频剪辑"], "本人授权社团管理使用"),
    # 后勤/剧务/财务
    ("朱晓东", "后勤组", "成员", ["动手能力", "木工"], ["道具制作", "后勤保障", "搬运协调"], "本人授权社团管理使用"),
    ("高静姝", "剧务组", "成员", ["缝纫", "汉服"], ["服装管理", "化妆造型", "道具"], "本人授权社团管理使用"),
    ("谢承宇", "财务组", "成员", ["理财", "Excel"], ["记账", "预算核对", "报销整理"], "本人授权社团管理使用"),
]

def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    added = skipped = 0
    for name, dept, role, interests, skills, consent in MEMBERS:
        dup = conn.execute("SELECT id FROM members WHERE club_id=1 AND name=?", (name,)).fetchone()
        if dup:
            skipped += 1
            continue
        conn.execute(
            "INSERT INTO members(club_id,name,department,role,interests_json,skills_json,consent_scope,updated_at)"
            " VALUES(1,?,?,?,?,?,?,?)",
            (name, dept, role, json.dumps(interests, ensure_ascii=False),
             json.dumps(skills, ensure_ascii=False), consent,
             datetime.now().isoformat(timespec="seconds")))
        added += 1
    conn.commit()
    total = conn.execute("SELECT COUNT(*) c FROM members WHERE club_id=1").fetchone()["c"]
    dist = conn.execute("SELECT department, COUNT(*) c FROM members WHERE club_id=1 GROUP BY department ORDER BY c DESC").fetchall()
    print(f"added={added} skipped={skipped} total={total}")
    for r in dist:
        print(f"  {r['department']}: {r['c']}")
    conn.close()

if __name__ == "__main__":
    main()
