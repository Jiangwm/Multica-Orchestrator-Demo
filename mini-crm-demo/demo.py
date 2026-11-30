# 极简 CRM 客户台账演示（纯标准库，无第三方依赖）
# 跑法：python demo.py
#
# 演示一条最小业务链：客户 -> 商机 -> 工单，三张表靠外键串起来，
# 每一步都带一条数据门禁，违规操作当场拦截并打印原因。
import sqlite3

# 三张表：客户是根，商机和工单都挂在客户上
DDL = """
CREATE TABLE customer (
    id       INTEGER PRIMARY KEY,
    name     TEXT NOT NULL UNIQUE,   -- 客户名唯一，重复录入直接被拦
    industry TEXT NOT NULL
);
CREATE TABLE opportunity (
    id          INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customer(id),
    title       TEXT NOT NULL,
    amount      INTEGER NOT NULL,    -- 预计金额，单位：元
    stage       TEXT NOT NULL
);
CREATE TABLE ticket (
    id          INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customer(id),
    subject     TEXT NOT NULL,
    status      TEXT NOT NULL
);
"""

# 商机漏斗：只允许往前走，不允许跳级
STAGES = ["线索", "跟进", "报价", "成交"]

# 工单状态机：只允许下面这些流转，其余一律拦截
TICKET_FLOW = {
    "新建": {"处理中"},
    "处理中": {"已解决"},
    "已解决": {"已关闭"},
}


def init_db():
    """建内存库，退出即清空，方便反复重跑"""
    conn = sqlite3.connect(":memory:")
    conn.executescript(DDL)
    return conn


def add_customer(conn, name, industry):
    """录客户：同名客户视为重复录入，挡在唯一约束这一层"""
    try:
        conn.execute("INSERT INTO customer(name, industry) VALUES (?, ?)", (name, industry))
        return True, "客户已录入：" + name
    except sqlite3.IntegrityError:
        return False, "拦截：客户已存在 " + name


def add_opportunity(conn, customer_name, title, amount):
    """建商机：必须先有客户，否则外键查不到，直接拒绝"""
    cur = conn.execute("SELECT id FROM customer WHERE name = ?", (customer_name,))
    row = cur.fetchone()
    if row is None:
        return False, "拦截：客户不存在 " + customer_name
    conn.execute(
        "INSERT INTO opportunity(customer_id, title, amount, stage) VALUES (?, ?, ?, ?)",
        (row[0], title, amount, STAGES[0]),
    )
    return True, "商机已创建：" + customer_name + " / " + title + " / " + str(amount) + " 元"


def add_ticket(conn, customer_name, subject):
    """报工单：同样必须挂到已有客户上"""
    cur = conn.execute("SELECT id FROM customer WHERE name = ?", (customer_name,))
    row = cur.fetchone()
    if row is None:
        return False, "拦截：客户不存在 " + customer_name
    conn.execute(
        "INSERT INTO ticket(customer_id, subject, status) VALUES (?, ?, ?)",
        (row[0], subject, "新建"),
    )
    return True, "工单已创建：" + subject


def advance_ticket(conn, subject, target):
    """工单流转：门禁就在这里，非法流转直接拒绝"""
    cur = conn.execute("SELECT id, status FROM ticket WHERE subject = ?", (subject,))
    row = cur.fetchone()
    if row is None:
        return False, "工单不存在：" + subject
    current = row[1]
    if target not in TICKET_FLOW.get(current, set()):
        return False, "非法流转 " + current + " -> " + target
    conn.execute("UPDATE ticket SET status = ? WHERE id = ?", (target, row[0]))
    return True, current + " -> " + target + " 成功"


def move_opportunity(conn, title, target):
    """商机推进：只能按漏斗顺序往前走，跳级和倒退都拦掉"""
    cur = conn.execute("SELECT id, stage FROM opportunity WHERE title = ?", (title,))
    row = cur.fetchone()
    if row is None:
        return False, "商机不存在：" + title
    current = row[1]
    if STAGES.index(target) != STAGES.index(current) + 1:
        return False, "非法推进 " + current + " -> " + target + "（只允许逐级往前）"
    conn.execute("UPDATE opportunity SET stage = ? WHERE id = ?", (target, row[0]))
    return True, current + " -> " + target + " 成功"


def show(conn, title, sql):
    """按 SQL 打一张小表，列名从游标描述里取"""
    cur = conn.execute(sql)
    rows = cur.fetchall()
    print("  [" + title + "]")
    if not rows:
        print("    （空）")
        return
    print("    " + " | ".join(d[0] for d in cur.description))
    for r in rows:
        print("    " + " | ".join(str(v) for v in r))


def board(conn):
    """看板：一张表看懂客户数、商机漏斗、工单状态"""
    print("\n== 5. 看板汇总 ==")
    cur = conn.execute("SELECT COUNT(*) FROM customer")
    print("  客户总数：" + str(cur.fetchone()[0])
          + "    商机总数：" + str(conn.execute("SELECT COUNT(*) FROM opportunity").fetchone()[0])
          + "    工单总数：" + str(conn.execute("SELECT COUNT(*) FROM ticket").fetchone()[0]))
    show(conn, "商机漏斗", "SELECT stage, COUNT(*) AS n, SUM(amount) AS total FROM opportunity GROUP BY stage ORDER BY MIN(id)")
    show(conn, "工单状态", "SELECT status, COUNT(*) AS n FROM ticket GROUP BY status ORDER BY MIN(id)")


def main():
    print("== 1. 建库建表（内存库，退出即清空）==")
    conn = init_db()
    print("  已创建 3 张表：customer / opportunity / ticket")

    print("\n== 2. 录入客户 ==")
    for name, industry in [("江南精工", "装备制造"), ("恒晟汽配", "汽车零部件"), ("海川化工", "流程工业")]:
        ok, msg = add_customer(conn, name, industry)
        print(("[放行] " if ok else "[拒绝] ") + msg)
    ok, msg = add_customer(conn, "江南精工", "装备制造")
    print(("[放行] " if ok else "[拒绝] ") + msg)

    print("\n== 3. 建商机（必须挂在已有客户上）==")
    for args in [("江南精工", "产线改造一期", 1800000),
                 ("恒晟汽配", "刀具管理模块", 320000)]:
        ok, msg = add_opportunity(conn, *args)
        print(("[放行] " if ok else "[拒绝] ") + msg)
    ok, msg = add_opportunity(conn, "不存在的客户", "试点项目", 50000)
    print(("[放行] " if ok else "[拒绝] ") + msg)

    print("\n== 4. 商机推进与工单流转（门禁拦截）==")
    for title, target in [("产线改造一期", "跟进"), ("产线改造一期", "报价"),
                          ("产线改造一期", "成交"), ("产线改造一期", "成交")]:
        ok, msg = move_opportunity(conn, title, target)
        print(("[放行] " if ok else "[拒绝] ") + msg)

    ok, msg = add_ticket(conn, "江南精工", "设备台账导入异常")
    print(("[放行] " if ok else "[拒绝] ") + msg)
    for target in ["处理中", "已关闭", "已解决", "已关闭"]:
        ok, msg = advance_ticket(conn, "设备台账导入异常", target)
        print(("[放行] " if ok else "[拒绝] ") + msg)

    board(conn)


if __name__ == "__main__":
    main()
