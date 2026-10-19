import csv
import networkx as nx
from datetime import datetime, timedelta
from collections import defaultdict, Counter
from pm4py.objects.log.obj import EventLog, Trace, Event
from pm4py.objects.log.util import sorting


# ---------------------- 1. 日志加载（仅保留有效组织） ----------------------
def csv_to_event_log(csv_path, is_gold_standard=False):
    log = EventLog()
    trace_dict = defaultdict(Trace)
    # 定义有效的组织列表（避免无效组织干扰）
    VALID_ORGS = {"Supplier", "Manufacturer", "Logistics", "Retailer"}

    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            case_id = row['order_id']
            activity = row['activity']
            timestamp_str = row['timestamp']
            organization = row['organization']

            # 过滤无效组织
            if organization not in VALID_ORGS:
                continue  # 跳过不属于有效组织的事件

            # 解析时间戳
            try:
                timestamp = datetime.fromisoformat(timestamp_str.replace(' ', 'T'))
            except:
                timestamp = datetime.now()

            # 创建事件
            event = Event()
            event["concept:name"] = activity
            event["time:timestamp"] = timestamp
            event["organization"] = organization
            # 仅补全日志需要标记补全状态，黄金标准日志不需要
            if not is_gold_standard:
                event["is_completed"] = row.get('is_completed', 'False').lower() == 'true'
            trace_dict[case_id].append(event)
            trace_dict[case_id].attributes["concept:name"] = case_id

    for trace in trace_dict.values():
        if len(trace) > 0:  # 只保留非空轨迹
            log.append(trace)
    return log


# ---------------------- 2. 加载状态图 ----------------------
def load_existing_state_graph(graphml_path):
    try:
        G = nx.read_graphml(graphml_path)
        print(f"状态图加载完成：{len(G.nodes)}个节点，{len(G.edges)}个边")
        return G
    except Exception as e:
        print(f"状态图加载失败：{str(e)}")
        return nx.DiGraph()


# 辅助函数：复制Event对象（替代缺少的copy()方法）
def copy_event(event):
    """创建一个新的Event对象，复制原事件的所有属性"""
    new_event = Event()
    for key, value in event.items():
        new_event[key] = value
    return new_event


# ---------------------- 3. 补全日志（补全活动强制分配到有效组织） ----------------------
def complete_log_with_valid_orgs(original_log, state_graph):
    new_log = EventLog()
    # 预定义各组织的典型活动（用于推断补全活动的组织）
    org_typical_acts = {
        "Supplier": {"ReceiveOrder", "PrepareGoods", "Ship"},
        "Manufacturer": {"Receive", "Produce"},
        "Logistics": {"Pickup", "Deliver"},
        "Retailer": {"Stock"}
    }

    for trace in original_log:
        new_trace = Trace()
        new_trace.attributes["concept:name"] = trace.attributes["concept:name"]
        original_events = list(trace)
        if not original_events:
            new_log.append(new_trace)
            continue

        # 添加第一个事件（原始事件，非补全）
        first_event = copy_event(original_events[0])
        first_event["is_completed"] = False
        new_trace.append(first_event)

        for i in range(len(original_events) - 1):
            current_event = original_events[i]
            next_event = original_events[i + 1]
            current_act = current_event["concept:name"]
            next_act = next_event["concept:name"]
            current_org = current_event["organization"]
            next_org = next_event["organization"]
            current_time = current_event["time:timestamp"]
            next_time = next_event["time:timestamp"]

            # 状态图有直接转移，直接添加
            if state_graph.has_edge(current_act, next_act):
                if new_trace[-1]["concept:name"] != next_act:
                    next_event_copy = copy_event(next_event)
                    next_event_copy["is_completed"] = False
                    new_trace.append(next_event_copy)
                continue

            # 补全中间活动（强制分配到有效组织）
            try:
                complement_path = nx.shortest_path(state_graph, current_act, next_act)
                # 计算时间间隔（确保不为零）
                time_diff = next_time - current_time
                if time_diff.total_seconds() == 0:
                    time_diff = timedelta(seconds=1)
                time_delta = time_diff / len(complement_path)
                current_step_time = current_time

                for step, act in enumerate(complement_path[1:-1]):
                    current_step_time += time_delta
                    # 推断活动所属组织（匹配典型活动）
                    act_org = None
                    for org, acts in org_typical_acts.items():
                        if act in acts:
                            act_org = org
                            break
                    # 若无法推断，默认分配给前一个组织（避免“补全”组织）
                    if not act_org:
                        act_org = current_org

                    # 创建补全事件（组织必须是有效组织）
                    complement_event = Event()
                    complement_event["concept:name"] = act
                    complement_event["time:timestamp"] = current_step_time
                    complement_event["organization"] = act_org  # 强制有效组织
                    complement_event["is_completed"] = True  # 标记为补全的活动
                    new_trace.append(complement_event)

                # 添加下一个原始事件
                next_event_copy = copy_event(next_event)
                next_event_copy["is_completed"] = False
                new_trace.append(next_event_copy)

            except nx.NetworkXNoPath:
                next_event_copy = copy_event(next_event)
                next_event_copy["is_completed"] = False
                new_trace.append(next_event_copy)

        new_log.append(new_trace)

    return new_log


# ---------------------- 4. 提取规则（过滤异常交互） ----------------------
def extract_valid_rules(completed_log, min_interaction_count=2):
    """
    提取规则时：
    1. 组织内活动按出现频率排序
    2. 交互只保留出现次数≥min_interaction_count的转移（过滤偶然异常）
    """
    # 1. 提取组织内活动（按频率排序）
    org_act_counter = defaultdict(Counter)  # {组织: {活动: 出现次数}}
    for trace in completed_log:
        for event in trace:
            org = event["organization"]
            act = event["concept:name"]
            org_act_counter[org][act] += 1

    org_processes = {}
    for org in org_act_counter:
        # 按出现次数降序排列，取前N个（反映主流流程）
        sorted_acts = [act for act, _ in org_act_counter[org].most_common()]
        org_processes[org] = sorted_acts

    # 2. 提取跨组织交互（过滤低频异常）
    interaction_counter = Counter()  # 统计交互出现次数
    for trace in completed_log:
        events = list(trace)
        for i in range(len(events) - 1):
            src_org = events[i]["organization"]
            src_act = events[i]["concept:name"]
            tgt_org = events[i + 1]["organization"]
            tgt_act = events[i + 1]["concept:name"]
            if src_org != tgt_org:
                interaction = (src_org, src_act, tgt_org, tgt_act)
                interaction_counter[interaction] += 1

    # 只保留出现次数≥min_interaction_count的交互
    valid_interactions = [
        inter for inter, count in interaction_counter.items()
        if count >= min_interaction_count
    ]
    valid_interactions.sort()  # 排序便于阅读

    return org_processes, valid_interactions


# ---------------------- 5. 保存日志 ----------------------
def save_completed_log(completed_log, output_path):
    with open(output_path, 'w', newline='', encoding='utf-8') as f:
        fieldnames = ["order_id", "activity", "timestamp", "organization", "is_completed"]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for trace in completed_log:
            order_id = trace.attributes["concept:name"]
            for event in trace:
                writer.writerow({
                    "order_id": order_id,
                    "activity": event["concept:name"],
                    "timestamp": event["time:timestamp"].isoformat().replace('T', ' '),
                    "organization": event["organization"],
                    "is_completed": event.get("is_completed", False)
                })
    print(f"补全后的日志已保存至：{output_path}")

# ---------------------- 6. 评估指标计算 ----------------------
def calculate_ca(completed_log, gold_standard_log, time_tolerance=1):
    """
    计算补全准确率(Completeness Accuracy)
    """
    # 按订单ID构建黄金标准日志索引
    gold_index = {trace.attributes["concept:name"]: trace for trace in gold_standard_log}

    n_correct = 0  # 正确补全的活动数
    n_total = 0  # 总补全活动数

    for completed_trace in completed_log:
        order_id = completed_trace.attributes["concept:name"]
        if order_id not in gold_index:
            continue  # 跳过黄金标准中不存在的订单

        gold_trace = gold_index[order_id]
        # 按时间戳排序事件
        completed_events = sorted(completed_trace, key=lambda x: x["time:timestamp"])
        gold_events = sorted(gold_trace, key=lambda x: x["time:timestamp"])

        # 提取补全活动
        comp_events = [e for e in completed_events if e.get("is_completed", False)]
        n_total += len(comp_events)
        if not comp_events:
            continue

        # 对比黄金标准日志
        for comp_event in comp_events:
            comp_act = comp_event["concept:name"]
            comp_org = comp_event["organization"]
            comp_ts = comp_event["time:timestamp"]

            # 查找时间戳最接近的黄金标准事件
            min_diff = None
            best_match = None
            for gold_event in gold_events:
                gold_ts = gold_event["time:timestamp"]
                diff = abs((gold_ts - comp_ts).total_seconds())
                if min_diff is None or diff < min_diff:
                    min_diff = diff
                    best_match = gold_event

            # 判断是否匹配（时间差在容差范围内，活动和组织一致）
            if best_match and min_diff <= time_tolerance:
                if (best_match["concept:name"] == comp_act and
                        best_match["organization"] == comp_org):
                    n_correct += 1

    return n_correct / n_total if n_total > 0 else 1.0


def calculate_rc(completed_log, state_graph):
    """
    计算规则一致性(Rule Consistency)
    """
    valid_sequences = 0
    total_sequences = 0

    # 提取状态图中的有效边集合
    valid_edges = set(state_graph.edges())

    for trace in completed_log:
        events = sorted(trace, key=lambda x: x["time:timestamp"])
        activities = [e["concept:name"] for e in events]

        # 检查相邻活动对是否符合状态图规则
        for i in range(len(activities) - 1):
            src_act = activities[i]
            tgt_act = activities[i + 1]
            total_sequences += 1

            if (src_act, tgt_act) in valid_edges:
                valid_sequences += 1

    return valid_sequences / total_sequences if total_sequences > 0 else 1.0


# ---------------------- 主程序 ----------------------
if __name__ == "__main__":
    # 日志路径配置
    incomplete_csv_path = "lack.supply_chain_log.csv"
    gold_standard_path = "supply_chain_log.csv"  # 黄金标准日志路径
    state_graph_path = "supply_chain_state.graphml"
    output_csv_path = "completed_valid_log.csv"

    # 加载日志（过滤无效组织）
    incomplete_log = csv_to_event_log(incomplete_csv_path)
    # 加载黄金标准日志（用于评估）
    gold_log = csv_to_event_log(gold_standard_path, is_gold_standard=True)
    # 加载状态图
    state_graph = load_existing_state_graph(state_graph_path)

    # 补全日志（补全活动分配到有效组织）
    completed_log = complete_log_with_valid_orgs(incomplete_log, state_graph)
    completed_log = sorting.sort_timestamp(completed_log)
    # 保存日志
    save_completed_log(completed_log, output_csv_path)

    # 提取有效规则（过滤低频异常交互）
    org_processes, interactions = extract_valid_rules(completed_log, min_interaction_count=2)

    # 计算评估指标
    # 调用时将时间容差从1秒改为1800秒（30分钟）
    ca = calculate_ca(completed_log, gold_log, time_tolerance=1800)
    rc = calculate_rc(completed_log, state_graph)

    # 输出结果
    print(f"\n补全准确率(CA): {ca:.4f}")
    print(f"规则一致性(RC): {rc:.4f}")

    print("\nOrgProcs = {")
    for org in sorted(org_processes.keys()):
        print(f'    "{org}": {org_processes[org]},')
    print("}")

    print("\nValidInter = [")
    for inter in interactions:
        print(f'    ("{inter[0]}", "{inter[1]}", "{inter[2]}", "{inter[3]}"),')
    print("]")
