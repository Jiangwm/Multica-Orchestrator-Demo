# 极简 MES 工单与质量追溯演示（纯标准库）
# 跑法：python demo.py
import hashlib

# 工单状态机：只允许下面这些流转，其余一律拦截
FLOW = {
    "created": {"dispatched"},
    "dispatched": {"in_progress"},
    "in_progress": {"completed"},
    "completed": {"scrapped"},
}

orders = {}   # 工单号 -> 工单
traces = []   # 追溯流水：(工单号, 流转, 说明)


def create(code, product, qty):
    if code in orders:
        return False, "工单号已存在：" + code
    orders[code] = {"code": code, "product": product, "qty": qty, "status": "created"}
    traces.append((code, "-> created", "创建工单 " + product + " x" + str(qty)))
    return True, "创建成功：" + code


def move(code, target, note=""):
    """状态流转：门禁就在这里，非法流转直接拒绝"""
    order = orders.get(code)
    if order is None:
        return False, "工单不存在：" + code

    current = order["status"]
    if target not in FLOW.get(current, set()):
        traces.append((code, current + " -> " + target, "拦截：非法流转 " + note))
        return False, "非法流转 " + current + " -> " + target

    order["status"] = target
    traces.append((code, current + " -> " + target, "放行 " + note))
    return True, current + " -> " + target + " 成功"


def trace_code(code):
    """追溯码：把这张工单的全链路流水压成一个可核验的短码"""
    steps = [t for t in traces if t[0] == code]
    raw = "|".join(t[1] for t in steps).encode("utf-8")
    digest = hashlib.md5(raw).hexdigest()[:8].upper()
    return "TR-" + digest, steps


def main():
    code = "WO-0001"
    print("== 1. 创建工单 ==")
    print(create(code, "轴承座", 20)[1])

    print("\n== 2. 正常流转 ==")
    for target, note in [
        ("dispatched", "派工给一号线"),
        ("in_progress", "工人开工"),
        ("completed", "报工完成"),
    ]:
        ok, msg = move(code, target, note)
        print(("[放行] " if ok else "[拒绝] ") + msg)

    print("\n== 3. 质量门禁拦截 ==")
    ok, msg = move(code, "created", "试图把已完工厂单退回创建")
    print(("[放行] " if ok else "[拒绝] ") + msg)

    print("\n== 4. 质检不合格，转入报废 ==")
    ok, msg = move(code, "scrapped", "首件检验不合格")
    print(("[放行] " if ok else "[拒绝] ") + msg)

    print("\n== 5. 追溯码与全链路 ==")
    code_value, steps = trace_code(code)
    for step in steps:
        print("  " + step[1].ljust(28) + " " + step[2])
    print("\n追溯码：" + code_value)
    print("当前状态：" + orders[code]["status"])


if __name__ == "__main__":
    main()
