# 四态记忆查询小演示
memories = {"轴承异响": "夜班巡检时亲耳听到", "规程第5条": "严禁带电作业"}
q = input("想查什么？")
if q in memories:
print("found 找到：", memories[q])
elif any(q in k or k in q for k in memories):
print("suspected 疑似相关，需进一步核验")
else:
print("absent 查无此事")
