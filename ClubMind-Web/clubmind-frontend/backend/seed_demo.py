# -*- coding: utf-8 -*-
"""ClubMind 演示数据：音乐剧社成员/历史活动/长期记忆（可重复跑，清空重灌）"""
import json
import sqlite3
import sys
from datetime import datetime

DB = r"C:\Users\user\.dsh\dsh_wechat\clubmind\clubmind-frontend\backend\data\clubmind.db"


def now_iso():
    return datetime.now().isoformat(timespec="seconds")


def main():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    n = conn.execute("SELECT COUNT(*) c FROM members WHERE club_id=1").fetchone()["c"]
    if n and "--force" not in sys.argv:
        print(f"members already {n}, skip (use --force to reseed)")
        return
    for t in ("members", "events", "memories", "tasks", "records"):
        conn.execute(f"DELETE FROM {t} WHERE club_id=1")

    members = [
        ("林晓阳", "社长团", "社长", ["音乐剧", "即兴表演", "汉密尔顿"], ["声乐", "表演", "说唱"], "本人授权社团管理使用"),
        ("陈雨桐", "社长团", "副社长", ["编舞", "舞台调度"], ["舞蹈", "编舞", "舞台调度"], "本人授权社团管理使用"),
        ("周子墨", "声乐部", "部长", ["美声", "合唱"], ["美声", "合唱指挥", "钢琴"], "本人授权社团管理使用"),
        ("吴启豪", "表演部", "成员", ["说唱", "beatbox", "即兴"], ["说唱", "beatbox", " freestyle"], "本人授权社团管理使用"),
        ("罗一帆", "表演部", "成员", ["话剧", "主持"], ["表演", "主持", "台词功底"], "本人授权社团管理使用"),
        ("何欣然", "舞蹈部", "成员", ["爵士舞", "音乐剧"], ["爵士舞", "舞蹈", "形体"], "本人授权社团管理使用"),
        ("孙一诺", "舞蹈部", "成员", ["街舞", "编舞"], ["街舞", "编舞助理"], "本人授权社团管理使用"),
        ("许安琪", "声乐部", "成员", ["合唱", "钢琴"], ["声乐", "钢琴伴奏"], "本人授权社团管理使用"),
        ("苏昊", "宣传部", "部长", ["新媒体", "设计"], ["推文撰写", "海报设计", "视频剪辑"], "本人授权社团管理使用"),
        ("冯乐乐", "宣传部", "成员", ["摄影", "vlog"], ["摄影摄像", "场记"], "本人授权社团管理使用"),
        ("郑楠", "技术组", "成员", ["灯光", "音响"], ["灯光", "音控", "投影调试"], "本人授权社团管理使用"),
        ("高小满", "后勤组", "成员", ["组织协调"], ["后勤保障", "采购议价", "物资管理"], "本人授权社团管理使用"),
        ("王梓睿", "财务组", "成员", ["记账", "理财"], ["预算编制", "报销流程", "记账"], "本人授权社团管理使用"),
        ("李思颖", "剧务组", "成员", ["翻译", "剧本"], ["剧本围读", "字幕制作", "英译中"], "本人授权社团管理使用"),
        ("唐嘉禾", "表演部", "成员", ["弹唱", "吉他"], ["演唱", "吉他", "小提琴"], "本人授权社团管理使用"),
    ]
    for name, dept, role, interests, skills, consent in members:
        conn.execute(
            "INSERT INTO members(club_id,name,department,role,interests_json,skills_json,consent_scope,updated_at)"
            " VALUES(1,?,?,?,?,?,?,?)",
            (name, dept, role, json.dumps(interests, ensure_ascii=False),
             json.dumps([s.strip() for s in skills], ensure_ascii=False), consent, now_iso()))

    events = [
        ("《悲惨世界》选段分享会", "经典选段欣赏+片段演绎+社员交流", "2026-05-16", "多功能活动室", "已完成", 420),
        ("《猫》主题曲工作坊", "Memory 教唱+声乐技巧练习", "2026-03-21", "排练厅", "已完成", 260),
        ("招新开放日", "社团展示+现场互动+报名收集", "2026-09-12", "文化广场", "已完成", 300),
    ]
    for title, desc, date, venue, status, budget in events:
        conn.execute(
            "INSERT INTO events(club_id,title,description,event_date,venue,status,budget,created_at)"
            " VALUES(1,?,?,?,?,?,?,?)", (title, desc, date, venue, status, budget, now_iso()))

    memories = [
        ("2026-05-16T21:30:00", "活动反馈", "《悲惨世界》选段分享会反馈",
         "32人参加，吴启豪的说唱段全场最热，多位新社员表示想多办说唱类环节", "活动复盘记录", ["活动", "反馈", "说唱"]),
        ("2026-05-20T12:40:00", "成员反馈", "社长提议增加说唱环节",
         "林晓阳在群里提出下次活动加入 rap 段位环节，呼应新社员兴趣", "社员群讨论", ["反馈", "说唱", "社长"]),
        ("2026-03-21T20:10:00", "活动反馈", "《猫》主题曲工作坊小结",
         "18人参加，许安琪钢琴伴奏受好评，茶歇按预估刚好用完", "活动复盘记录", ["活动", "声乐", "工作坊"]),
        ("2026-04-02T19:00:00", "组织决策", "本学期主题定为当代音乐剧",
         "社委会决定活动主题偏向《汉密尔顿》《六皇后》等当代剧目，兼顾唱跳", "社委会会议纪要", ["决策", "选题"]),
        ("2026-09-12T17:00:00", "活动记录", "招新开放日战报",
         "新招8人，其中3人有说唱特长、2人有舞蹈基础，已分配部门", "招新统计", ["招新", "成员动态"]),
        ("2026-10-10T10:00:00", "财务制度", "本学期活动经费批复",
         "学校社团联批复本学期活动经费800元，需凭发票走报销流程", "社团联通知", ["经费", "财务", "审批"]),
        ("2026-10-15T14:30:00", "办事经验", "多功能活动室预约规则",
         "需提前至少一周在后勤系统预约，周五晚时段热门要先下手", "后勤备注（高小满）", ["场地", "经验"]),
        ("2026-10-22T18:00:00", "组织决策", "宣传渠道与分工确定",
         "宣传主渠道为公众号+社团群，朋友圈转发由各部长带动，推文需提前3天定稿", "宣传例会纪要", ["宣传", "决策"]),
        ("2026-11-01T21:00:00", "成员动态", "社员校外赛事捷报",
         "吴启豪、孙一诺晋级校园歌手大赛复赛，赛事 finals 在12月中旬", "社员群", ["成员动态", "说唱", "舞蹈"]),
        ("2026-11-05T20:30:00", "需求征集", "下月活动主题投票",
         "社长在群里发起征集，《汉密尔顿》主题呼声最高，多数人想要唱跳结合形式", "社团群投票", ["需求", "汉密尔顿"]),
        ("2026-11-08T16:00:00", "财务经验", "茶歇采购教训",
         "上学期茶歇曾超支，复盘结论：按人头8元/人预估，先定人数再下单", "财务复盘（王梓睿）", ["财务", "采购", "教训"]),
        ("2026-11-10T22:15:00", "成员动态", "何欣然档期说明",
         "何欣然11月底考试周，12月第一个周末起可全力投入排练", "社员群接龙", ["档期", "舞蹈", "成员动态"]),
    ]
    for ts, cat, title, summary, source, tags in memories:
        conn.execute(
            "INSERT INTO memories(club_id,occurred_at,category,title,summary,source,tags_json,related_type,related_id)"
            " VALUES(1,?,?,?,?,?,?,NULL,NULL)",
            (ts, cat, title, summary, source, json.dumps(tags, ensure_ascii=False)))

    records = [
        ("finance", "《悲惨世界》选段分享会｜决算", "实际支出 398 元 / 预算 420 元", "已归档", "2026-05-18", "王梓睿", "活动预算"),
        ("collaboration", "招新开放日｜推文", "阅读量 1024，报名 27 人", "已发布", "2026-09-10", "苏昊", "活动宣传"),
    ]
    for section, title, subtitle, status, date, owner, tag in records:
        conn.execute(
            "INSERT INTO records(club_id,section,title,subtitle,status,record_date,owner,tag,source,created_at)"
            " VALUES(1,?,?,?,?,?,?,?,?,?)", (section, title, subtitle, status, date, owner, tag, "演示数据", now_iso()))

    conn.commit()
    counts = {t: conn.execute(f"SELECT COUNT(*) c FROM {t} WHERE club_id=1").fetchone()["c"]
              for t in ("members", "events", "memories", "records")}
    print("seeded:", counts)
    conn.close()


if __name__ == "__main__":
    main()
