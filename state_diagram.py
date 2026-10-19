import csv
import random
import networkx as nx
from datetime import datetime, timedelta
from collections import defaultdict, Counter
from pm4py.objects.log.obj import EventLog, Trace, Event
from pm4py.objects.log.util import sorting


# ---------------------- 辅助函数 ----------------------
def copy_event(event):
    new_event = Event()
    for key, value in event.items():
        new_event[key] = value
    return new_event


def parse_related_info(info_str):
    """解析related_info字段，提取关键信息"""
    info = {}
    if "规格：" in info_str:
        info["规格"] = info_str.split("规格：")[1].split("）")[0]
    if "物流单号：" in info_str:
        info["物流单号"] = info_str.split("物流单号：")[1].split("，")[0]
    if "批号：" in info_str:
        info["批号"] = info_str.split("批号：")[1].split("，")[0]
    if "数量：" in info_str:
        info["数量"] = info_str.split("数量：")[1].split("，")[0]
    return info


# ---------------------- 日志加载与预处理（修复核心部分） ----------------------
def csv_to_event_log(csv_path, is_gold_standard=False):
    log = EventLog()  # 使用pm4py的EventLog对象
    trace_dict = defaultdict(Trace)  # 使用pm4py的Trace对象

    # 医疗场景组织类型
    VALID_ORGS = {"Supplier", "Manufacture", "Logistics", "Retailer"}

    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            case_id = row['order_id']
            activity = row['activity']
            timestamp_str = row['timestamp']
            organization = row['organization']
            #related_info = row['related_info']

            if organization not in VALID_ORGS:
                continue

            try:
                timestamp = datetime.fromisoformat(timestamp_str.replace(' ', 'T'))
            except:
                timestamp = datetime.now()

            event = Event()
            event["concept:name"] = activity
            event["time:timestamp"] = timestamp
            event["organization"] = organization
            #event["related_info"] = related_info
           # event["parsed_info"] = parse_related_info(related_info)
          #  if not is_gold_standard:
           #     event["is_completed"] = row.get('is_completed', 'False').lower() == 'true'

            # 确保trace是pm4py的Trace对象并设置属性
            trace = trace_dict[case_id]
            trace.append(event)
            # 明确设置案例ID属性
            trace.attributes["concept:name"] = case_id

    # 将所有轨迹添加到日志
    for trace in trace_dict.values():
        if len(trace) > 0:
            # 按时间排序轨迹中的事件
            sorted_trace = Trace(sorted(trace, key=lambda x: x["time:timestamp"]))
            sorted_trace.attributes["concept:name"] = trace.attributes["concept:name"]
            log.append(sorted_trace)

    return log


def generate_incomplete_log(gold_log, missing_rate):
    incomplete_log = EventLog()
    for trace in gold_log:
        # 确保处理的是pm4py的Trace对象
        if not isinstance(trace, Trace):
            # 如果不是Trace对象，创建一个新的
            new_trace = Trace()
            new_trace.attributes["concept:name"] = f"auto-case-{id(trace)}"
            new_trace.extend(trace)
            trace = new_trace

        # 创建新轨迹并复制属性
        new_trace = Trace()
        case_id = trace.attributes.get("concept:name", f"case-{random.randint(1000, 9999)}")
        new_trace.attributes["concept:name"] = case_id

        events = list(trace)
        keep_count = max(1, int(len(events) * (1 - missing_rate)))

        # 医疗场景优化：确保保留关键节点
        critical_indices = []
        for idx, event in enumerate(events):
            act = event["concept:name"]
            if act in ["t1", "t2", "t3", "t4","t5","t6","t7","t8","t9","t10","t11","t12","t13","t14","t15","t16","t17","t18","t19","t20","t21","t22","t23","t24","t25","t26","t27","t28","t29","t30","t31","t32"]:
                critical_indices.append(idx)

        # 优先保留关键节点
        if len(critical_indices) > 0:
            keep_indices = set(critical_indices)
            if len(keep_indices) > keep_count:
                keep_indices = set(random.sample(critical_indices, keep_count))
            else:
                non_critical = [i for i in range(len(events)) if i not in critical_indices]
                needed = keep_count - len(keep_indices)
                if needed > 0 and len(non_critical) > 0:
                    add_indices = random.sample(non_critical, min(needed, len(non_critical)))
                    keep_indices.update(add_indices)
            keep_indices = sorted(keep_indices)
        else:
            keep_indices = sorted(random.sample(range(len(events)), keep_count))

        for idx in keep_indices:
            new_trace.append(copy_event(events[idx]))
        incomplete_log.append(new_trace)

    return incomplete_log


# ---------------------- 医疗场景状态图 ----------------------
def create_medical_state_graph():
    G = nx.DiGraph()

    activities = [
        "t1", "t2", "t3", "t4","t5","t6","t7",
        "t8","t9","t10","t11","t12","t13","t14",
        "t15","t16","t17","t18","t19","t20","t21",
        "t22","t23","t24","t25","t26","t27","t28","t29","t30","t31","t32"
    ]
    G.add_nodes_from(activities)

    typical_sequences = [
        ['t27', 't10', 't28', 't30', 't31', 't29', 't11', 't12', 't32', 't1', 't2', 't20', 't3', 't21', 't18', 't19',
         't22', 't23', 't24', 't25', 't26', 't4', 't5', 't8', 't6', 't7', 't9', 't13', 't16', 't17', 't14', 't15'],
        ['t27', 't10', 't28', 't11', 't30', 't31', 't29', 't12', 't32', 't1', 't2', 't20', 't3', 't21', 't18', 't19', 't22', 't23', 't24', 't25', 't26', 't4', 't5', 't8', 't6', 't7', 't9', 't13', 't16', 't17', 't14', 't15'],
        ['t27', 't10', 't28', 't30', 't31', 't29', 't11', 't12', 't32', 't1', 't2', 't20', 't3', 't21', 't18', 't19', 't22', 't23', 't24', 't25', 't26', 't4', 't5', 't8', 't6', 't7', 't13', 't9', 't16', 't17', 't14', 't15'],
        ['t27', 't10', 't28', 't30', 't31', 't11', 't29', 't12', 't32', 't1', 't2', 't20', 't3', 't21', 't18', 't19', 't22', 't23', 't24', 't25', 't26', 't4', 't5', 't8', 't6', 't7', 't9', 't13', 't16', 't17', 't14', 't15'],
        ['t27', 't10', 't28', 't30', 't11', 't31', 't29', 't12', 't32', 't1', 't2', 't20', 't3', 't21', 't18', 't19', 't22', 't23', 't24', 't25', 't26', 't4', 't5', 't8', 't6', 't7', 't9', 't13', 't16', 't17', 't14', 't15']
    ]

    for seq in typical_sequences:
        for i in range(len(seq) - 1):
            u, v = seq[i], seq[i + 1]
            if G.has_edge(u, v):
                G[u][v]['weight'] = G[u][v].get('weight', 1) + 2
            else:
                G.add_edge(u, v, weight=2)

   # additional_edges = [
    #    ("PrepareGoods", "Ship"), ("QualityCheck", "Transfer"),
    #    ("Inspect", "Return"), ("Stock", "Maintain"),
     #   ("Install", "Accept"), ("Use", "Stock")
    #]
   # for u, v in additional_edges:
    #    if not G.has_edge(u, v):
     #       G.add_edge(u, v, weight=1)

    return G


# ---------------------- 改进的本文方法 ----------------------
def our_method(incomplete_log, state_graph, gold_log=None):
    new_log = EventLog()

    org_activity_patterns = defaultdict(Counter)
    activity_sequences = defaultdict(Counter)
    info_activity_map = defaultdict(set)

    if gold_log:
        for trace in gold_log:
            events = sorted(trace, key=lambda x: x["time:timestamp"])
            for event in events:
                org = event["organization"]
                act = event["concept:name"]
                org_activity_patterns[org][act] += 1
                for key in event["parsed_info"]:
                    info_activity_map[key].add(act)

            for i in range(len(events) - 1):
                prev_act = events[i]["concept:name"]
                curr_act = events[i + 1]["concept:name"]
                activity_sequences[prev_act][curr_act] += 1

    org_medical_acts = {
        "Emergency": {"t12","t27", "t10", "t11", "t28", "t29","t32"},
        "Surgical": {"t1", "t2", "t3", "t4", "t5","t6","t7"},
        "Charge office": {"t18", "t19", "t30", "t31", "t16","t17"},
        "X_ray": {"t20", "t21", "t22", "t23", "t24","t25","t26"},
        "Cardiovascular": {"t8", "t9"},
        "Pharmacy":{"t13","t14","t15"}
    }

    for trace in incomplete_log:
        new_trace = Trace()
        case_id = trace.attributes.get("concept:name", f"new-case-{random.randint(1000, 9999)}")
        new_trace.attributes["concept:name"] = case_id

        original_events = sorted(trace, key=lambda x: x["time:timestamp"])
        if not original_events:
            new_log.append(new_trace)
            continue

        first_event = copy_event(original_events[0])
        first_event["is_completed"] = False
        new_trace.append(first_event)

        for i in range(len(original_events) - 1):
            current_event = original_events[i]
            next_event = original_events[i + 1]

            current_act = current_event["concept:name"]
            next_act = next_event["concept:name"]
            current_org = current_event["organization"]
            current_time = current_event["time:timestamp"]
            next_time = next_event["time:timestamp"]
            current_info = current_event["parsed_info"]

            if state_graph.has_edge(current_act, next_act):
                if new_trace[-1]["concept:name"] != next_act:
                    next_event_copy = copy_event(next_event)
                    next_event_copy["is_completed"] = False
                    new_trace.append(next_event_copy)
                continue

            try:
                complement_path = nx.shortest_path(
                    state_graph,
                    source=current_act,
                    target=next_act,
                    weight=lambda u, v, d: 1 / d.get('weight', 1)
                )

                if "QualityCheck" not in complement_path and \
                        current_act not in ["QualityCheck"] and \
                        next_act not in ["QualityCheck"]:
                    insert_pos = max(1, len(complement_path) // 2)
                    complement_path.insert(insert_pos, "QualityCheck")

                max_medical_path = 4
                if len(complement_path) > max_medical_path:
                    complement_path = complement_path[:max_medical_path]
                    complement_path[-1] = next_act

                time_diff = next_time - current_time
                num_complement_events = len(complement_path) - 2

                time_multipliers = {
                    "QualityCheck": 1.5,
                    "Install": 2.0,
                    "Inspect": 1.2
                }

                if time_diff.total_seconds() <= 0:
                    base_interval = timedelta(hours=1)
                else:
                    base_interval = time_diff / (num_complement_events + 1)

                current_step_time = current_time
                complement_times = []
                for act in complement_path[1:-1]:
                    multiplier = time_multipliers.get(act, 1.0)
                    current_step_time += base_interval * multiplier
                    complement_times.append(current_step_time)

                for step, act in enumerate(complement_path[1:-1]):
                    if gold_log and org_activity_patterns:
                        org_counts = {org: org_activity_patterns[org][act]
                                      for org in org_activity_patterns}
                        if org_counts:
                            act_org = max(org_counts.items(), key=lambda x: x[1])[0]
                        else:
                            act_org = current_org
                    else:
                        act_org = None
                        for org, acts in org_medical_acts.items():
                            if act in acts:
                                act_org = org
                                break
                        if not act_org:
                            act_org = current_org

                    complement_info = ""
                    if "物流单号" in current_info:
                        complement_info += f"物流单号：{current_info['物流单号']}，"
                    if act == "QualityCheck":
                        complement_info += "质检合格，符合医疗安全标准"
                    elif act == "Inspect":
                        complement_info += "检查外观及包装完好"
                    elif act == "Install":
                        complement_info += "设备安装调试完成"
                    else:
                        complement_info += f"医疗{act}操作完成"

                    complement_event = Event()
                    complement_event["concept:name"] = act
                    complement_event["time:timestamp"] = complement_times[step]
                    complement_event["organization"] = act_org
                    complement_event["related_info"] = complement_info
                    complement_event["is_completed"] = True
                    new_trace.append(complement_event)

                next_event_copy = copy_event(next_event)
                next_event_copy["is_completed"] = False
                new_trace.append(next_event_copy)

            except nx.NetworkXNoPath:
                if current_act in ["ReceiveOrder", "PrepareGoods"]:
                    default_path = [current_act, "QualityCheck", "Ship", next_act]
                elif current_act in ["Ship", "Transfer"]:
                    default_path = [current_act, "Receive", "Inspect", next_act]
                elif current_act in ["Receive", "Inspect"]:
                    default_path = [current_act, "QualityCheck", "Stock", next_act]
                elif current_act in ["Stock", "Install"]:
                    default_path = [current_act, "Accept", "Use", next_act]
                else:
                    default_path = [current_act, "QualityCheck", next_act]

                if next_act not in default_path:
                    default_path[-1] = next_act

                num_complement_events = len(default_path) - 2
                time_diff = next_time - current_time
                if time_diff.total_seconds() <= 0:
                    base_interval = timedelta(hours=1)
                else:
                    base_interval = time_diff / (num_complement_events + 1)

                current_step_time = current_time
                complement_times = []
                for act in default_path[1:-1]:
                    current_step_time += base_interval
                    complement_times.append(current_step_time)

                for step, act in enumerate(default_path[1:-1]):
                    act_org = None
                    for org, acts in org_medical_acts.items():
                        if act in acts:
                            act_org = org
                            break
                    if not act_org:
                        act_org = current_org

                    complement_event = Event()
                    complement_event["concept:name"] = act
                    complement_event["time:timestamp"] = complement_times[step]
                    complement_event["organization"] = act_org
                    complement_event["related_info"] = f"医疗{act}操作（默认补全）"
                    complement_event["is_completed"] = True
                    new_trace.append(complement_event)

                next_event_copy = copy_event(next_event)
                next_event_copy["is_completed"] = False
                new_trace.append(next_event_copy)

        new_log.append(new_trace)

    return new_log


# ---------------------- 评估指标 ----------------------
def calculate_ca(completed_log, gold_standard_log, time_tolerance=3600):
    gold_index = {trace.attributes["concept:name"]: trace for trace in gold_standard_log}

    n_correct = 0
    n_total = 0

    for completed_trace in completed_log:
        order_id = completed_trace.attributes["concept:name"]
        if order_id not in gold_index:
            continue

        gold_trace = gold_index[order_id]
        completed_events = sorted(completed_trace, key=lambda x: x["time:timestamp"])
        gold_events = sorted(gold_trace, key=lambda x: x["time:timestamp"])

        comp_events = [e for e in completed_events if e.get("is_completed", False)]
        n_total += len(comp_events)
        if not comp_events:
            continue

        for comp_event in comp_events:
            comp_act = comp_event["concept:name"]
            comp_org = comp_event["organization"]
            comp_ts = comp_event["time:timestamp"]
            comp_info = comp_event["related_info"]

            best_match_score = -1

            for gold_event in gold_events:
                gold_act = gold_event["concept:name"]
                gold_org = gold_event["organization"]
                gold_ts = gold_event["time:timestamp"]
                gold_info = gold_event["related_info"]

                score = 0
                if gold_act == comp_act:
                    score += 5
                if gold_org == comp_org:
                    score += 3

                time_diff = abs((gold_ts - comp_ts).total_seconds())
                if time_diff <= time_tolerance:
                    time_score = max(0, 2 - (time_diff / time_tolerance))
                    score += time_score

                info_match = 0
                for keyword in ["质检", "合格", "物流单号", "批号"]:
                    if keyword in comp_info and keyword in gold_info:
                        info_match += 0.5
                score += info_match

                if score > best_match_score:
                    best_match_score = score

            if best_match_score > 5:
                n_correct += 1

    return n_correct / n_total if n_total > 0 else 1.0


def calculate_rc(completed_log, state_graph):
    valid_sequences = 0
    total_sequences = 0
    valid_edges = set(state_graph.edges())

    for trace in completed_log:
        events = sorted(trace, key=lambda x: x["time:timestamp"])
        activities = [e["concept:name"] for e in events]

        for i in range(len(activities) - 1):
            src_act = activities[i]
            tgt_act = activities[i + 1]
            total_sequences += 1

            if (src_act, tgt_act) in valid_edges:
                valid_sequences += 1

    return valid_sequences / total_sequences if total_sequences > 0 else 1.0


# ---------------------- 其他补全方法和主函数保持不变 ----------------------
def random_completion(incomplete_log, state_graph):
    new_log = EventLog()
    all_activities = list(state_graph.nodes())
    org_list = ["Supplier", "Hospital", "Clinic", "Laboratory", "Logistics"]

    for trace in incomplete_log:
        new_trace = Trace()
        new_trace.attributes["concept:name"] = trace.attributes["concept:name"]
        original_events = sorted(trace, key=lambda x: x["time:timestamp"])
        if not original_events:
            new_log.append(new_trace)
            continue

        first_event = copy_event(original_events[0])
        first_event["is_completed"] = False
        new_trace.append(first_event)

        for i in range(len(original_events) - 1):
            current_event = original_events[i]
            next_event = original_events[i + 1]
            current_act = current_event["concept:name"]
            next_act = next_event["concept:name"]
            current_time = current_event["time:timestamp"]
            next_time = next_event["time:timestamp"]

            if state_graph.has_edge(current_act, next_act):
                if new_trace[-1]["concept:name"] != next_act:
                    next_event_copy = copy_event(next_event)
                    next_event_copy["is_completed"] = False
                    new_trace.append(next_event_copy)
                continue

            try:
                path_length = random.randint(1, 3)
                complement_path = [current_act] + \
                                  random.sample([a for a in all_activities if a not in [current_act, next_act]],
                                                path_length) + \
                                  [next_act]

                time_diff = next_time - current_time
                if time_diff.total_seconds() == 0:
                    time_diff = timedelta(seconds=1)
                time_delta = time_diff / len(complement_path)
                current_step_time = current_time

                for step, act in enumerate(complement_path[1:-1]):
                    current_step_time += time_delta
                    act_org = random.choice(org_list)

                    complement_event = Event()
                    complement_event["concept:name"] = act
                    complement_event["time:timestamp"] = current_step_time
                    complement_event["organization"] = act_org
                    complement_event["related_info"] = f"随机补全：{act}"
                    complement_event["is_completed"] = True
                    new_trace.append(complement_event)

                next_event_copy = copy_event(next_event)
                next_event_copy["is_completed"] = False
                new_trace.append(next_event_copy)

            except:
                next_event_copy = copy_event(next_event)
                next_event_copy["is_completed"] = False
                new_trace.append(next_event_copy)

        new_log.append(new_trace)
    return new_log


def frequency_based_completion(incomplete_log, state_graph, gold_log):
    new_log = EventLog()
    act_counter = Counter()
    for trace in gold_log:
        for event in trace:
            act_counter[event["concept:name"]] += 1
    sorted_activities = [act for act, _ in act_counter.most_common()]

    org_medical_acts = {
        "Supplier": {"ReceiveOrder", "CheckInventory", "PrepareGoods", "QualityCheck", "Ship"},
        "Hospital": {"Receive", "Inspect", "Stock", "Use", "Accept"},
        "Clinic": {"Receive", "Inspect", "Stock", "Use"},
        "Laboratory": {"Receive", "Inspect", "Stock", "Use", "QualityCheck"},
        "Logistics": {"Ship", "Transfer", "Receive", "Deliver"}
    }

    for trace in incomplete_log:
        new_trace = Trace()
        new_trace.attributes["concept:name"] = trace.attributes["concept:name"]
        original_events = sorted(trace, key=lambda x: x["time:timestamp"])
        if not original_events:
            new_log.append(new_trace)
            continue

        first_event = copy_event(original_events[0])
        first_event["is_completed"] = False
        new_trace.append(first_event)

        for i in range(len(original_events) - 1):
            current_event = original_events[i]
            next_event = original_events[i + 1]
            current_act = current_event["concept:name"]
            next_act = next_event["concept:name"]
            current_org = current_event["organization"]
            current_time = current_event["time:timestamp"]
            next_time = next_event["time:timestamp"]

            if state_graph.has_edge(current_act, next_act):
                if new_trace[-1]["concept:name"] != next_act:
                    next_event_copy = copy_event(next_event)
                    next_event_copy["is_completed"] = False
                    new_trace.append(next_event_copy)
                continue

            try:
                path_length = min(3, len(sorted_activities))
                candidate_acts = [a for a in sorted_activities if a not in [current_act, next_act]]
                complement_acts = candidate_acts[:path_length - 1]
                complement_path = [current_act] + complement_acts + [next_act]

                time_diff = next_time - current_time
                if time_diff.total_seconds() == 0:
                    time_diff = timedelta(seconds=1)
                time_delta = time_diff / len(complement_path)
                current_step_time = current_time

                for step, act in enumerate(complement_path[1:-1]):
                    current_step_time += time_delta
                    act_org = None
                    for org, acts in org_medical_acts.items():
                        if act in acts:
                            act_org = org
                            break
                    if not act_org:
                        act_org = current_org

                    complement_event = Event()
                    complement_event["concept:name"] = act
                    complement_event["time:timestamp"] = current_step_time
                    complement_event["organization"] = act_org
                    complement_event["related_info"] = f"频率补全：{act}"
                    complement_event["is_completed"] = True
                    new_trace.append(complement_event)

                next_event_copy = copy_event(next_event)
                next_event_copy["is_completed"] = False
                new_trace.append(next_event_copy)

            except:
                next_event_copy = copy_event(next_event)
                next_event_copy["is_completed"] = False
                new_trace.append(next_event_copy)

        new_log.append(new_trace)
    return new_log


def single_org_completion(incomplete_log, state_graph):
    new_log = EventLog()
    default_org = "Hospital"

    for trace in incomplete_log:
        new_trace = Trace()
        new_trace.attributes["concept:name"] = trace.attributes["concept:name"]
        original_events = sorted(trace, key=lambda x: x["time:timestamp"])
        if not original_events:
            new_log.append(new_trace)
            continue

        first_event = copy_event(original_events[0])
        first_event["organization"] = default_org
        first_event["is_completed"] = False
        new_trace.append(first_event)

        for i in range(len(original_events) - 1):
            current_event = original_events[i]
            next_event = original_events[i + 1]
            current_act = current_event["concept:name"]
            next_act = next_event["concept:name"]
            current_time = current_event["time:timestamp"]
            next_time = next_event["time:timestamp"]

            current_event["organization"] = default_org
            next_event["organization"] = default_org

            if state_graph.has_edge(current_act, next_act):
                if new_trace[-1]["concept:name"] != next_act:
                    next_event_copy = copy_event(next_event)
                    next_event_copy["organization"] = default_org
                    next_event_copy["is_completed"] = False
                    new_trace.append(next_event_copy)
                continue

            try:
                complement_path = nx.shortest_path(state_graph, current_act, next_act)
                time_diff = next_time - current_time
                if time_diff.total_seconds() == 0:
                    time_diff = timedelta(seconds=1)
                time_delta = time_diff / len(complement_path)
                current_step_time = current_time

                for step, act in enumerate(complement_path[1:-1]):
                    current_step_time += time_delta
                    act_org = default_org

                    complement_event = Event()
                    complement_event["concept:name"] = act
                    complement_event["time:timestamp"] = current_step_time
                    complement_event["organization"] = act_org
                    complement_event["related_info"] = f"单组织补全：{act}"
                    complement_event["is_completed"] = True
                    new_trace.append(complement_event)

                next_event_copy = copy_event(next_event)
                next_event_copy["organization"] = default_org
                next_event_copy["is_completed"] = False
                new_trace.append(next_event_copy)

            except nx.NetworkXNoPath:
                next_event_copy = copy_event(next_event)
                next_event_copy["organization"] = default_org
                next_event_copy["is_completed"] = False
                new_trace.append(next_event_copy)

        new_log.append(new_trace)
    return new_log


def run_medical_experiment(gold_log_path, missing_rates=[0.1, 0.2, 0.3, 0.4, 0.5], repeats=3):
    gold_log = csv_to_event_log(gold_log_path, is_gold_standard=True)
    state_graph = create_medical_state_graph()
    print(f"医疗日志加载完成：{len(gold_log)}个订单，{sum(len(t) for t in gold_log)}个事件")

    results = defaultdict(lambda: defaultdict(list))
    methods = {
        "本文方法(医疗优化)": lambda log, graph: our_method(log, graph, gold_log),
        "随机补全法": random_completion,
        "频率优先法": lambda log, graph: frequency_based_completion(log, graph, gold_log),
        "单组织流程补全法": single_org_completion
    }

    for rate in missing_rates:
        print(f"\n----- 缺失率: {rate * 100}% -----")
        for r in range(repeats):
            print(f"第{r + 1}/{repeats}次重复实验...")
            incomplete_log = generate_incomplete_log(gold_log, rate)

            for method_name, method_func in methods.items():
                print(f"运行方法: {method_name}")
                completed_log = method_func(incomplete_log, state_graph)
                completed_log = sorting.sort_timestamp(completed_log)

                ca = calculate_ca(completed_log, gold_log, time_tolerance=3600)
                rc = calculate_rc(completed_log, state_graph)

                results[method_name]["CA"].append((rate, ca))
                results[method_name]["RC"].append((rate, rc))

    final_results = defaultdict(lambda: defaultdict(dict))
    for method_name in methods:
        for metric in ["CA", "RC"]:
            rate_dict = defaultdict(list)
            for rate, value in results[method_name][metric]:
                rate_dict[rate].append(value)
            for rate in rate_dict:
                final_results[method_name][metric][rate] = sum(rate_dict[rate]) / len(rate_dict[rate])

    return final_results


if __name__ == "__main__":
    gold_log_path = "EM_Log.csv"
    missing_rates = [0.1, 0.2, 0.3, 0.4, 0.5]
    repeats = 3

    print("开始医疗供应链日志补全实验...")
    results = run_medical_experiment(gold_log_path, missing_rates, repeats)

    print("\n" + "=" * 80)
    print("医疗供应链日志补全实验结果")
    print("=" * 80)

    methods = list(results.keys())
    rates = sorted(results[methods[0]]["CA"].keys())

    print("补全准确率 (CA):")
    header = "方法名称".ljust(25)
    for rate in rates:
        header += f"  缺失率{rate * 100}%  "
    print(header)
    print("-" * 80)
    for method_name in methods:
        line = method_name.ljust(25)
        for rate in rates:
            line += f"  {results[method_name]['CA'][rate]:.4f}  "
        print(line)

    print("\n规则一致性 (RC):")
    header = "方法名称".ljust(25)
    for rate in rates:
        header += f"  缺失率{rate * 100}%  "
    print(header)
    print("-" * 80)
    for method_name in methods:
        line = method_name.ljust(25)
        for rate in rates:
            line += f"  {results[method_name]['RC'][rate]:.4f}  "
        print(line)
    print("=" * 80)