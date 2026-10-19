import networkx as nx
import matplotlib.pyplot as plt
from collections import defaultdict

# 设置中文字体支持
plt.rcParams["font.family"] = ["SimHei", "WenQuanYi Micro Hei", "Heiti TC"]
plt.rcParams["axes.unicode_minus"] = False  # 解决负号显示问题


class PetriNetGenerator:
    def __init__(self, log_data):
        """初始化Petri网生成器"""
        self.log_data = log_data
        self.organizations = set(item[0] for item in log_data)
        self.activities = set(item[1] for item in log_data)
        self.traces = self._group_by_order()

        # 组织颜色映射
        self.org_colors = {
            "Supplier": "#4CAF50",  # 绿色
            "Manufacturer": "#2196F3",  # 蓝色
            "Logistics": "#FF9800",  # 橙色
            "Retailer": "#9C27B0"  # 紫色
        }

    def _group_by_order(self):
        """将日志按订单分组"""
        traces = defaultdict(list)
        for org, act, order_id in self.log_data:
            traces[order_id].append((org, act))
        return list(traces.values())

    def generate_petri_net(self):
        """生成Petri网模型"""
        # Petri网包含库所(place)、变迁(transition)和弧(arc)
        # 这里使用不同类型的节点表示库所和变迁
        net = nx.DiGraph(name="供应链流程Petri网")

        # 1. 提取活动(变迁)和库所
        transitions = self.activities  # 活动作为变迁
        places = set()

        # 2. 识别库所（活动之间的状态）
        # 为每个活动对之间创建库所
        for trace in self.traces:
            for i in range(len(trace) + 1):
                if i == 0:
                    # 起始库所
                    place = f"p_start"
                elif i == len(trace):
                    # 结束库所
                    place = f"p_end"
                else:
                    # 中间库所：前一个活动到当前活动
                    prev_act = trace[i - 1][1]
                    curr_act = trace[i][1]
                    place = f"p_{prev_act}_to_{curr_act}"
                places.add(place)

        # 3. 添加节点：变迁(活动)为矩形，库所为圆形
        for t in transitions:
            # 确定活动所属组织
            org = self._get_organization(t)
            net.add_node(t, type="transition", organization=org)

        for p in places:
            net.add_node(p, type="place")

        # 4. 添加弧：库所→变迁 或 变迁→库所
        for trace in self.traces:
            # 连接起始库所到第一个活动
            first_act = trace[0][1]
            net.add_edge("p_start", first_act)

            # 连接中间库所
            for i in range(len(trace)):
                curr_act = trace[i][1]
                if i < len(trace) - 1:
                    next_act = trace[i + 1][1]
                    place = f"p_{curr_act}_to_{next_act}"
                    net.add_edge(curr_act, place)
                    net.add_edge(place, next_act)
                else:
                    # 连接最后一个活动到结束库所
                    net.add_edge(curr_act, "p_end")

        return net

    def generate_optimized_workflow(self):
        """生成优化的工作流图"""
        G = nx.DiGraph(name="优化的供应链工作流图")

        # 添加活动节点
        for act in self.activities:
            org = self._get_organization(act)
            G.add_node(act, organization=org)

        # 添加边
        for trace in self.traces:
            for i in range(len(trace) - 1):
                curr_act = trace[i][1]
                next_act = trace[i + 1][1]
                if not G.has_edge(curr_act, next_act):
                    G.add_edge(curr_act, next_act)

        return G

    def _get_organization(self, activity):
        """获取活动主要所属的组织"""
        org_counts = defaultdict(int)
        for org, act, _ in self.log_data:
            if act == activity:
                org_counts[org] += 1
        return max(org_counts.items(), key=lambda x: x[1])[0] if org_counts else "Unknown"

    def visualize_petri_net(self, net, output_path=None):
        """可视化Petri网"""
        plt.figure(figsize=(16, 10))

        # 分离库所和变迁
        places = [n for n, attr in net.nodes(data=True) if attr.get('type') == 'place']
        transitions = [n for n, attr in net.nodes(data=True) if attr.get('type') == 'transition']

        # 布局
        pos = nx.spring_layout(net, k=0.8, iterations=200)

        # 绘制库所（圆形）
        nx.draw_networkx_nodes(net, pos, nodelist=places,
                               node_shape='o', node_size=800,
                               node_color='lightgray', edgecolors='black')

        # 绘制变迁（矩形），按组织着色
        transition_colors = []
        for t in transitions:
            org = net.nodes[t]['organization']
            transition_colors.append(self.org_colors.get(org, "#607D8B"))

        nx.draw_networkx_nodes(net, pos, nodelist=transitions,
                               node_shape='s', node_size=1200,
                               node_color=transition_colors, edgecolors='black')

        # 绘制边
        nx.draw_networkx_edges(net, pos, edgelist=net.edges(),
                               arrowstyle='->', arrowsize=20,
                               edge_color='gray', width=1.5)

        # 绘制标签
        nx.draw_networkx_labels(net, pos, font_size=10, font_family='sans-serif')

        # 添加图例
        legend_elements = []
        for org, color in self.org_colors.items():
            legend_elements.append(plt.Line2D([0], [0], marker='s', color='w',
                                              label=org, markerfacecolor=color,
                                              markersize=10, markeredgecolor='black'))

        # 添加库所图例
        legend_elements.append(plt.Line2D([0], [0], marker='o', color='w',
                                          label='库所(状态)', markerfacecolor='lightgray',
                                          markersize=10, markeredgecolor='black'))

        plt.legend(handles=legend_elements, loc='upper right', fontsize=10)
        plt.title("供应链流程Petri网模型", fontsize=16)
        plt.axis('off')

        if output_path:
            plt.savefig(output_path, dpi=300, bbox_inches='tight')
            print(f"Petri网模型已保存至: {output_path}")
        else:
            plt.show()
        plt.close()

    def visualize_workflow(self, G, output_path=None):
        """可视化优化的工作流图"""
        plt.figure(figsize=(14, 10))

        # 节点颜色按组织区分
        node_colors = []
        for node in G.nodes:
            org = G.nodes[node]['organization']
            node_colors.append(self.org_colors.get(org, "#607D8B"))

        # 布局
        pos = nx.spring_layout(G, k=0.6, iterations=200)

        # 绘制节点和边
        nx.draw_networkx_nodes(G, pos, node_size=1500, node_color=node_colors,
                               edgecolors='black', linewidths=1.5, node_shape='o')
        nx.draw_networkx_edges(G, pos, arrowstyle='->', arrowsize=20,
                               edge_color='gray', width=1.5)
        nx.draw_networkx_labels(G, pos, font_size=12, font_family='sans-serif')

        # 添加图例
        legend_elements = []
        for org, color in self.org_colors.items():
            legend_elements.append(plt.Line2D([0], [0], marker='o', color='w',
                                              label=org, markerfacecolor=color,
                                              markersize=10, markeredgecolor='black'))

        plt.legend(handles=legend_elements, loc='upper right', fontsize=10)
        plt.title("优化的供应链工作流图", fontsize=16)
        plt.axis('off')

        if output_path:
            plt.savefig(output_path, dpi=300, bbox_inches='tight')
            print(f"工作流图已保存至: {output_path}")
        else:
            plt.show()
        plt.close()


# 使用示例
if __name__ == "__main__":
    # 供应链日志数据
    supply_chain_log = [
        ("Supplier", "ReceiveOrder", "PO-2025-001"),
        ("Supplier", "PrepareGoods", "PO-2025-001"),
        ("Supplier", "Ship", "PO-2025-001"),
        ("Manufacturer", "Receive", "PO-2025-001"),
        ("Manufacturer", "Produce", "PO-2025-001"),
        ("Manufacturer", "Produce", "PO-2025-001"),
        ("Logistics", "Pickup", "PO-2025-001"),
        ("Logistics", "Deliver", "PO-2025-001"),
        ("Retailer", "Stock", "PO-2025-001"),
        ("Supplier", "ReceiveOrder", "PO-2025-002"),
        ("Supplier", "PrepareGoods", "PO-2025-002"),
        ("Supplier", "Ship", "PO-2025-002"),
        ("Manufacturer", "Receive", "PO-2025-002"),
        ("Manufacturer", "Produce", "PO-2025-002"),
        ("Manufacturer", "Produce", "PO-2025-002"),
        ("Logistics", "Pickup", "PO-2025-002"),
        ("Logistics", "Deliver", "PO-2025-002"),
        ("Retailer", "Stock", "PO-2025-002"),
        ("Supplier", "ReceiveOrder", "PO-2025-003"),
        ("Supplier", "PrepareGoods", "PO-2025-003"),
        ("Supplier", "Ship", "PO-2025-003"),
        ("Manufacturer", "Receive", "PO-2025-003"),
        ("Manufacturer", "Produce", "PO-2025-003"),
        ("Manufacturer", "Produce", "PO-2025-003"),
        ("Logistics", "Pickup", "PO-2025-003"),
        ("Logistics", "Deliver", "PO-2025-003"),
        ("Retailer", "Stock", "PO-2025-003"),
        ("Supplier", "ReceiveOrder", "PO-2025-004"),
        ("Supplier", "PrepareGoods", "PO-2025-004"),
        ("Supplier", "Ship", "PO-2025-004"),
        ("Manufacturer", "Receive", "PO-2025-004"),
        ("Manufacturer", "Produce", "PO-2025-004"),
        ("Manufacturer", "Produce", "PO-2025-004"),
        ("Logistics", "Pickup", "PO-2025-004"),
        ("Logistics", "Deliver", "PO-2025-004"),
        ("Retailer", "Stock", "PO-2025-004")
    ]

    generator = PetriNetGenerator(supply_chain_log)

    # 生成并可视化Petri网
    petri_net = generator.generate_petri_net()
    generator.visualize_petri_net(petri_net, "supply_chain_petri_net.png")

    # 生成并可视化优化的工作流图
    workflow_graph = generator.generate_optimized_workflow()
    generator.visualize_workflow(workflow_graph, "optimized_supply_chain_workflow.png")
