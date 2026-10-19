from pm4py.objects.log.importer.xes import importer as xes_importer
from pm4py.objects.log.util import sorting
from pm4py.objects.log.obj import EventLog, Trace, Event
from pm4py.visualization.petri_net import visualizer as pn_visualizer
from pm4py.algo.evaluation.replay_fitness import algorithm as replay_fitness
from pm4py.algo.evaluation.precision import algorithm as precision_eval
# 启发式挖掘器
from pm4py.algo.discovery.heuristics.variants import classic as heuristics_miner
# 启发式网转为 Petri 网
from pm4py.objects.conversion.heuristics_net.variants import to_petri_net as hn_converter
import networkx as nx
from pm4py.algo.evaluation.generalization import algorithm as generalization_eval
'''这个代码是构建状态图，然后融合状态图补全不完整日志'''
# 1. 加载 XES 日志
log = xes_importer.apply("synthetic_order_log.xes")
log1 = xes_importer.apply("repaired_order_log.xes")
# 2. 构建状态图（每两个连续事件为边）
G = nx.DiGraph()
for trace in log1:
    events = [event["concept:name"] for event in trace]
    for i in range(len(events) - 1):
        G.add_edge(events[i], events[i+1])

# 3. 自动补全 trace（融合状态图路径）
new_log = EventLog()

for trace in log:
    new_trace = Trace()
    events = [event["concept:name"] for event in trace]
    timestamps = [event["time:timestamp"] for event in trace]

    i = 0
    while i < len(events) - 1:
        src = events[i]
        tgt = events[i + 1]

        # 找 src -> tgt 之间的最短路径（不包括src和tgt）
        if G.has_edge(src, tgt):
            path = [src, tgt]
        else:
            try:
                path = nx.shortest_path(G, source=src, target=tgt)
            except:
                path = [src, tgt]

        # 添加路径中的事件（不重复添加已有）
        for j, act in enumerate(path[:-1]):
            ev = Event()
            ev["concept:name"] = act
            ev["time:timestamp"] = timestamps[i] if i < len(timestamps) else None
            if j == 0:
                new_trace.append(ev)
            elif act != new_trace[-1]["concept:name"]:
                new_trace.append(ev)

        i += 1

    # 添加最后一个事件
    last_event = Event()
    last_event["concept:name"] = events[-1]
    last_event["time:timestamp"] = timestamps[-1] if timestamps else None
    new_trace.append(last_event)

    # 添加新 trace
    new_trace.attributes["concept:name"] = trace.attributes["concept:name"]
    new_log.append(new_trace)

# 4. 排序（可选）
new_log = sorting.sort_timestamp(new_log)
print("输出原来的trace结构")
for trace in log:
    print([e["concept:name"] for e in trace])
# 5. 输出补全后的 trace 结构
print("输出补全之后的trace结构")
for trace in new_log:
    print([e["concept:name"] for e in trace])

heu_net = heuristics_miner.apply_heu(new_log)
# 2. 转换为 Petri 网
net, im, fm = hn_converter.apply(heu_net)
# 3. 可视化
gviz = pn_visualizer.apply(net, im, fm)
output_path = "repair_order.png"
pn_visualizer.save(gviz, output_path)
print(f"Petri 网可视化结果已保存为 {output_path}")
#检验挖掘出的petri网的性能
fitness = replay_fitness.apply(log, net, im, fm, variant=replay_fitness.Variants.TOKEN_BASED)
print(f"拟合度: {fitness['log_fitness']:.2%}")
precision = precision_eval.apply(log, net, im, fm)
print(f"精确度: {precision:.2%}")
generalization = generalization_eval.apply(log, net, im, fm)
print(f"泛化性: {generalization:.2%}")