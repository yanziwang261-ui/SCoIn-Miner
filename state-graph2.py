import csv
from collections import Counter
import networkx as nx
import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

# 基础配置（解决中文显示）
plt.rcParams["font.family"] = ["SimHei", "Microsoft YaHei", ]
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['figure.dpi'] = 300


# 读取CSV日志并记录活动与组织的对应关系
def read_csv_log_and_org_mapping(csv_path):
    trace_dict = {}
    activity_org_map = {}  # 记录活动所属组织: {活动: 组织}

    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            order_id = row['order_id']
            org = row['organization']
            activity = row['activity']

            # 记录活动与组织的对应关系
            if activity not in activity_org_map:
                activity_org_map[activity] = org

            # 按订单分组记录活动轨迹
            if order_id not in trace_dict:
                trace_dict[order_id] = []
            trace_dict[order_id].append(activity)

    # 返回日志轨迹和活动-组织映射（过滤短轨迹）
    return [trace for trace in trace_dict.values() if len(trace) >= 2], activity_org_map


# 挖掘最频繁的业务路径（输出为列表格式）
def find_most_frequent_paths(log, top_n=10, min_path_length=2):  # 改1：默认top_n改为10
    """
    返回格式：[(路径列表, 频次, 占比), ...]
    示例：(["急诊问诊", "血常规检测"], 1250, 25.00)
    """
    # 过滤过短轨迹
    valid_traces = [trace for trace in log if len(trace) >= min_path_length]
    if not valid_traces:
        print("无有效业务轨迹（最小长度：{}）".format(min_path_length))
        return []

    # 统计轨迹频次
    trace_tuples = [tuple(trace) for trace in valid_traces]
    trace_counter = Counter(trace_tuples)
    total_traces = len(valid_traces)

    # 转换为列表格式并计算占比
    top_paths = []
    for path_tuple, freq in trace_counter.most_common(top_n):  # 这里会按top_n取前N个
        path_list = list(path_tuple)  # 核心：将元组转为列表
        ratio = (freq / total_traces) * 100
        top_paths.append((path_list, freq, round(ratio, 2)))

    return top_paths


# 生成带组织标注的状态转移图（含列表格式路径输出）
def generate_state_graph_with_org(log, activity_org_map, min_weight=1, top_n_paths=5):  # 改2：默认top_n_paths改为10
    # 提取状态转移关系
    transitions = []
    for trace in log:
        for i in range(len(trace) - 1):
            transitions.append((trace[i], trace[i + 1]))
    transition_counts = Counter(transitions)
    if not transition_counts:
        print("无有效状态转移数据")
        return

    # 过滤权重少于1000的边
    filtered_transitions = {k: v for k, v in transition_counts.items() if v >= min_weight}
    if not filtered_transitions:
        print(f"过滤后无有效状态转移数据（最小权重设置为{min_weight}）")
        return
    print(f"过滤前边数量：{len(transition_counts)} | 过滤后边数量：{len(filtered_transitions)}")

    # 创建有向图
    G = nx.DiGraph()
    for (src, tgt), count in filtered_transitions.items():
        G.add_edge(src, tgt, weight=count, label=str(count))

    # 移除孤立节点
    isolated_nodes = [node for node in G.nodes if G.degree(node) == 0]
    G.remove_nodes_from(isolated_nodes)
    if isolated_nodes:
        print(f"移除孤立节点数量：{len(isolated_nodes)}")

    # ========== 输出列表格式的最频繁路径 ==========
    top_paths = find_most_frequent_paths(log, top_n=top_n_paths, min_path_length=2)
    print("\n=== 最频繁的业务路径（Top {}）===".format(top_n_paths))  # 动态显示Top数量
    if top_paths:
        # 方式1：易读的格式化输出
        for i, (path_list, freq, ratio) in enumerate(top_paths, 1):
            print(f"{i}. 路径：{path_list} | 出现频次：{freq} | 占比：{ratio}%")

        # 方式2：纯列表结果（可直接赋值给变量用于后续分析）
        pure_path_lists = [path for path, _, _ in top_paths]
        print("\n=== 纯路径列表（可直接使用）===")
        print(pure_path_lists)
    else:
        print("未挖掘到有效业务路径")

    # 计算节点度数
    degrees = dict(G.degree())
    max_degree = max(degrees.values()) if degrees else 1

    # 计算每个节点的总关联权重
    node_total_weight = {node: 0 for node in G.nodes}
    for u, v, d in G.edges(data=True):
        weight = d['weight']
        node_total_weight[u] += weight
        node_total_weight[v] += weight
    max_node_weight = max(node_total_weight.values()) if node_total_weight else 1
    node_border_widths = {
        node: 2 + 8 * (node_total_weight[node] / max_node_weight)
        for node in G.nodes
    }

    # 选择布局
    if len(G.nodes) < 15:
        pos = nx.circular_layout(G)
    else:
        pos = nx.spring_layout(G, seed=42, k=1.0, iterations=50)

    # 绘制图形
    plt.figure(figsize=(20, 14), facecolor='white')

    # 节点样式配置
    org_colors = {
        "Supplier": "#a8d1ff",
        "Manufacture": "#ffd6a8",
        "Logistics": "#c6f6d5",
        "Retailer": "#fed7e2",
       # "Cardiovascular": "#e9d8fd",
       # "Pharmacy": "#f6e6cb"
    }
    node_colors = [org_colors.get(activity_org_map[node], "#e2e8f0") for node in G.nodes]
    node_sizes = [500 + 100 * degrees[node] for node in G.nodes]

    # 绘制节点
    for node in G.nodes:
        nx.draw_networkx_nodes(
            G, pos,
            nodelist=[node],
            node_size=node_sizes[list(G.nodes).index(node)],
            node_color=node_colors[list(G.nodes).index(node)],
            alpha=0.8,
            edgecolors='darkgray',
            linewidths=node_border_widths[node]
        )

    # 绘制边
    edges = G.edges()
    if edges:
        max_weight = max(G[u][v]['weight'] for u, v in edges)
        weights = [max(3, 4 * (G[u][v]['weight'] / max_weight)) for u, v in edges]
    else:
        weights = []

    nx.draw_networkx_edges(
        G, pos,
        edgelist=edges,
        width=weights,
        arrowstyle='-|>',
        arrowsize=15,
        edge_color='#333333',
        alpha=0.8,
        node_size=max(node_sizes) if node_sizes else 2000,
        connectionstyle='arc3,rad=0.1'
    )

    # 节点标签
    nx.draw_networkx_labels(
        G, pos,
        font_size=12,
        font_weight='bold',
        font_color='black'
    )

    # 组织标签
    org_labels = {node: f"[{activity_org_map[node]}]" for node in G.nodes}
    org_pos = {k: (v[0], v[1] - 0.12) for k, v in pos.items()}
    for node, label in org_labels.items():
        plt.text(
            org_pos[node][0], org_pos[node][1],
            label,
            fontsize=9,
            color='darkblue',
            style='italic',
            ha='center',
            va='center'
        )

    # 边标签
    edge_labels = nx.get_edge_attributes(G, 'label')
    nx.draw_networkx_edge_labels(
        G, pos,
        edge_labels=edge_labels,
        font_size=7,
        font_color='#222222',
        bbox=dict(facecolor='white', edgecolor='none', alpha=0.9, pad=0.2)
    )

    # 图例
    legend_elements = [plt.Rectangle((0, 0), 1, 1, facecolor=color, edgecolor='darkgray', label=org)
                       for org, color in org_colors.items()]
    plt.legend(handles=legend_elements, title="org", loc='upper right', fontsize=11)

    # 保存文件
    nx.write_graphml(G, "state_final.graphml")
    plt.title(f"EM_state transition graph (min weight = {min_weight})", fontsize=20, pad=25)
    plt.axis('off')
    plt.tight_layout()
    plt.savefig("state_final.png", bbox_inches='tight')
    print(f"\n最终优化的状态图已保存为：state_final.png")


# 主程序
if __name__ == "__main__":
    try:
        # 读取日志
        log, activity_org_map = read_csv_log_and_org_mapping("supply_chain_log.csv")
        print(f"原始有效轨迹数量：{len(log)}")
        # 生成状态图+挖掘Top10最频繁路径（显式指定top_n_paths=10，确保生效）
        generate_state_graph_with_org(log, activity_org_map, min_weight=1000, top_n_paths=10)
    except Exception as e:
        print(f"运行出错：{str(e)}")