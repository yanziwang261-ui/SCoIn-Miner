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


# ---------------------- 日志加载与预处理 ----------------------
def csv_to_event_log(csv_path, is_gold_standard=False):
    log = EventLog()  # 使用pm4py的EventLog对象
    trace_dict = defaultdict(Trace)  # 使用pm4py的Trace对象

    # 医疗场景组织类型
    VALID_ORGS = {"Emergency", "Surgical", "X_ray", "Charge office", "Cardiovascular", "Pharmacy"}

    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            case_id = row['order_id']
            activity = row['activity']  # CSV中活动名称为t1-t32
            timestamp_str = row['timestamp']
            organization = row['organization']

            # 过滤无效组织
            if organization not in VALID_ORGS:
                continue

            # 时间格式转换
            try:
                timestamp = datetime.fromisoformat(timestamp_str.replace(' ', 'T'))
            except:
                timestamp = datetime.now()

            # 构建pm4py Event对象
            event = Event()
            event["concept:name"] = activity  # 直接使用t1-t32
            event["time:timestamp"] = timestamp
            event["organization"] = organization
            # 可选：启用related_info解析（根据CSV是否有该字段决定）
            # event["related_info"] = row.get('related_info', '')
            # event["parsed_info"] = parse_related_info(event["related_info"])
            # if not is_gold_standard:
            #     event["is_completed"] = row.get('is_completed', 'False').lower() == 'true'

            # 按case_id分组轨迹
            trace = trace_dict[case_id]
            trace.append(event)
            trace.attributes["concept:name"] = case_id

    # 轨迹按时间排序并加入日志
    for trace in trace_dict.values():
        if len(trace) > 0:
            sorted_trace = Trace(sorted(trace, key=lambda x: x["time:timestamp"]))
            sorted_trace.attributes["concept:name"] = trace.attributes["concept:name"]
            log.append(sorted_trace)

    return log


def generate_incomplete_log(gold_log, missing_rate):
    incomplete_log = EventLog()
    for trace in gold_log:
        # 确保是pm4py Trace对象
        if not isinstance(trace, Trace):
            new_trace = Trace()
            new_trace.attributes["concept:name"] = f"auto-case-{id(trace)}"
            new_trace.extend(trace)
            trace = new_trace

        new_trace = Trace()
        case_id = trace.attributes.get("concept:name", f"case-{random.randint(1000, 9999)}")
        new_trace.attributes["concept:name"] = case_id

        events = list(trace)
        keep_count = max(1, int(len(events) * (1 - missing_rate)))

        # 优先保留t1-t32核心活动（全部t系列活动都是关键）
        critical_activities = [f"t{i}" for i in range(1, 33)]
        critical_indices = [idx for idx, event in enumerate(events) if event["concept:name"] in critical_activities]

        # 筛选保留的事件索引
        if len(critical_indices) > 0:
            keep_indices = set(critical_indices)
            if len(keep_indices) > keep_count:
                keep_indices = set(random.sample(critical_indices, keep_count))
            else:
                non_critical = [i for i in range(len(events)) if i not in critical_indices]
                needed = keep_count - len(keep_indices)
                if needed > 0 and len(non_critical) > 0:
                    keep_indices.update(random.sample(non_critical, min(needed, len(non_critical))))
            keep_indices = sorted(keep_indices)
        else:
            keep_indices = sorted(random.sample(range(len(events)), keep_count))

        # 构建不完整轨迹
        for idx in keep_indices:
            new_trace.append(copy_event(events[idx]))
        incomplete_log.append(new_trace)

    return incomplete_log


# ---------------------- 医疗场景状态图（统一使用t1-t32） ----------------------
def create_medical_state_graph():
    G = nx.DiGraph()

    # 定义t1-t32所有活动节点
    activities = [f"t{i}" for i in range(1, 33)]
    G.add_nodes_from(activities)

    # 典型业务序列（基于t1-t32的医疗流程）
    typical_sequences = [
        ['t27', 't10', 't28', 't30', 't31', 't29', 't11', 't12', 't32', 't1', 't2', 't20', 't3', 't21', 't18', 't19', 't22', 't23', 't24', 't25', 't26', 't4', 't5', 't8', 't6', 't7', 't9', 't13', 't16', 't17', 't14', 't15'],
        ['t27', 't10', 't28', 't11', 't30', 't31', 't29', 't12', 't32', 't1', 't2', 't20', 't3', 't21', 't18', 't19', 't22', 't23', 't24', 't25', 't26', 't4', 't5', 't8', 't6', 't7', 't9', 't13', 't16', 't17', 't14', 't15'],
        ['t27', 't10', 't28', 't30', 't31', 't29', 't11', 't12', 't32', 't1', 't2', 't20', 't3', 't21', 't18', 't19', 't22', 't23', 't24', 't25', 't26', 't4', 't5', 't8', 't6', 't7', 't13', 't9', 't16', 't17', 't14', 't15'],
        ['t27', 't10', 't28', 't30', 't31', 't11', 't29', 't12', 't32', 't1', 't2', 't20', 't3', 't21', 't18', 't19', 't22', 't23', 't24', 't25', 't26', 't4', 't5', 't8', 't6', 't7', 't9', 't13', 't16', 't17', 't14', 't15'],
        ['t27', 't10', 't28', 't30', 't11', 't31', 't29', 't12', 't32', 't1', 't2', 't20', 't3', 't21', 't18', 't19', 't22', 't23', 't24', 't25', 't26', 't4', 't5', 't8', 't6', 't7', 't9', 't13', 't16', 't17', 't14', 't15'],
        ['t27', 't10', 't11', 't28', 't30', 't31', 't29', 't12', 't32', 't1', 't2', 't20', 't3', 't21', 't18', 't19',
         't22', 't23', 't24', 't25', 't26', 't4', 't5', 't8', 't6', 't7', 't9', 't13', 't16', 't17', 't14', 't15'],
        ['t27', 't10', 't28', 't30', 't31', 't29', 't11', 't12', 't1', 't32', 't2', 't20', 't3', 't21', 't18', 't19',
         't22', 't23', 't24', 't25', 't26', 't4', 't5', 't8', 't6', 't7', 't9', 't13', 't16', 't17', 't14', 't15'],
        ['t27', 't10', 't28', 't30', 't11', 't12', 't31', 't29', 't32', 't1', 't2', 't20', 't3', 't21', 't18', 't19',
         't22', 't23', 't24', 't25', 't26', 't4', 't5', 't8', 't6', 't7', 't9', 't13', 't16', 't17', 't14', 't15'],
        ['t27', 't10', 't11', 't28', 't30', 't31', 't12', 't29', 't32', 't1', 't2', 't20', 't3', 't21', 't18', 't19',
         't22', 't23', 't24', 't25', 't26', 't4', 't5', 't8', 't6', 't7', 't9', 't13', 't16', 't17', 't14', 't15'],
        ['t27', 't10', 't11', 't12', 't28', 't30', 't31', 't29', 't32', 't1', 't2', 't20', 't3', 't21', 't18', 't19',
         't22', 't23', 't24', 't25', 't26', 't4', 't5', 't8', 't6', 't7', 't9', 't13', 't16', 't17', 't14', 't15']
    ]

    # 添加序列边并设置权重
    for seq in typical_sequences:
        for i in range(len(seq) - 1):
            u, v = seq[i], seq[i + 1]
            if G.has_edge(u, v):
                G[u][v]['weight'] = G[u][v].get('weight', 1) + 2
            else:
                G.add_edge(u, v, weight=2)

    return G


# ---------------------- 改进的本文方法（核心优化+BUG修复） ----------------------
def our_method(incomplete_log, state_graph, gold_log=None):
    new_log = EventLog()

    org_activity_patterns = defaultdict(Counter)
    activity_sequences = defaultdict(Counter)


    if gold_log:
        for trace in gold_log:
            events = sorted(trace, key=lambda x: x["time:timestamp"])
            for event in events:
                org = event["organization"]
                act = event["concept:name"]
                org_activity_patterns[org][act] += 1

            # 学习活动转移序列
            for i in range(len(events) - 1):
                prev_act = events[i]["concept:name"]
                curr_act = events[i + 1]["concept:name"]
                activity_sequences[prev_act][curr_act] += 1


    org_medical_acts = {
        "Emergency": {"t12", "t27", "t10", "t11", "t28", "t29", "t32"},
        "Surgical": {"t1", "t2", "t3", "t4", "t5", "t6", "t7"},
        "Charge office": {"t18", "t19", "t30", "t31", "t16", "t17"},
        "X_ray": {"t20", "t21", "t22", "t23", "t24", "t25", "t26"},
        "Cardiovascular": {"t8", "t9"},
        "Pharmacy": {"t13", "t14", "t15"}
    }

    # 补全每条不完整轨迹
    for trace in incomplete_log:
        new_trace = Trace()
        case_id = trace.attributes.get("concept:name", f"new-case-{random.randint(1000, 9999)}")
        new_trace.attributes["concept:name"] = case_id

        original_events = sorted(trace, key=lambda x: x["time:timestamp"])
        if not original_events:
            new_log.append(new_trace)
            continue

        # 添加第一个事件
        first_event = copy_event(original_events[0])
        first_event["is_completed"] = False
        new_trace.append(first_event)

        # 补全中间缺失事件
        for i in range(len(original_events) - 1):
            current_event = original_events[i]
            next_event = original_events[i + 1]

            current_act = current_event["concept:name"]
            next_act = next_event["concept:name"]
            current_org = current_event["organization"]
            current_time = current_event["time:timestamp"]
            next_time = next_event["time:timestamp"]

            # 如果已有直接边，无需补全
            if state_graph.has_edge(current_act, next_act):
                if new_trace[-1]["concept:name"] != next_act:
                    next_event_copy = copy_event(next_event)
                    next_event_copy["is_completed"] = False
                    new_trace.append(next_event_copy)
                continue

            try:
                # 修复：自定义权重函数，过滤非法组织的活动（替代错误的edges参数）
                def custom_weight(u, v, d):
                    # 如果目标节点是next_act，权重正常
                    if v == next_act:
                        return 1 / d.get('weight', 1)
                    # 如果目标节点属于当前组织的合法活动，权重正常
                    if v in org_medical_acts.get(current_org, set()):
                        return 1 / d.get('weight', 1)
                    # 非法组织的活动，设置极大权重（避免被选中）
                    return 1000000

                # 优化1：优先选择当前组织的合法活动作为补全路径
                complement_path = nx.shortest_path(
                    state_graph,
                    source=current_act,
                    target=next_act,
                    weight=custom_weight  # 使用自定义权重过滤非法活动
                )

                # 优化2：限制补全路径长度为2-3（避免过长路径）
                max_medical_path = 3
                if len(complement_path) > max_medical_path:
                    complement_path = [complement_path[0], complement_path[1], complement_path[-1]]

                # 优化3：更贴近真实医疗流程的时间间隔（30分钟为基础）
                time_diff = next_time - current_time
                num_complement_events = len(complement_path) - 2
                if time_diff.total_seconds() <= 0:
                    base_interval = timedelta(minutes=30)
                else:
                    base_interval = time_diff / (num_complement_events + 1)

                current_step_time = current_time
                complement_times = []
                for act in complement_path[1:-1]:
                    current_step_time += base_interval
                    complement_times.append(current_step_time)

                # 补全事件生成（强制组织合法）
                for step, act in enumerate(complement_path[1:-1]):
                    # 强制act属于当前组织的合法活动
                    act_org = current_org
                    # 验证act是否属于当前组织（避免错误）
                    if act not in org_medical_acts.get(current_org, set()):
                        # 若不属于，选择最相关的组织
                        for org, acts in org_medical_acts.items():
                            if act in acts:
                                act_org = org
                                break

                    # 构建补全事件
                    complement_event = Event()
                    complement_event["concept:name"] = act
                    complement_event["time:timestamp"] = complement_times[step]
                    complement_event["organization"] = act_org
                    complement_event["related_info"] = f"医疗{act}操作完成"
                    complement_event["is_completed"] = True
                    new_trace.append(complement_event)

                # 添加下一个原始事件
                next_event_copy = copy_event(next_event)
                next_event_copy["is_completed"] = False
                new_trace.append(next_event_copy)

            # 无路径时的降级策略：选择当前组织的高频活动
            except nx.NetworkXNoPath:
                if gold_log and current_org in org_activity_patterns:
                    # 选择当前组织的前2个高频活动作为补全
                    top_acts = [act for act, _ in org_activity_patterns[current_org].most_common(2)]
                    complement_path = [current_act] + top_acts + [next_act]
                else:
                    complement_path = [current_act, next_act]

                # 时间计算
                time_diff = next_time - current_time
                if time_diff.total_seconds() <= 0:
                    base_interval = timedelta(minutes=30)
                else:
                    base_interval = time_diff / (len(complement_path) - 1)

                current_step_time = current_time
                for step, act in enumerate(complement_path[1:-1]):
                    current_step_time += base_interval
                    # 生成降级补全事件
                    complement_event = Event()
                    complement_event["concept:name"] = act
                    complement_event["time:timestamp"] = current_step_time
                    complement_event["organization"] = current_org
                    complement_event["related_info"] = f"医疗{act}操作（降级补全）"
                    complement_event["is_completed"] = True
                    new_trace.append(complement_event)

                next_event_copy = copy_event(next_event)
                next_event_copy["is_completed"] = False
                new_trace.append(next_event_copy)

        new_log.append(new_trace)

    return new_log


# ---------------------- 评估指标（优化匹配逻辑） ----------------------
def calculate_ca(completed_log, gold_standard_log, time_tolerance=1800):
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
        if not comp_events or not gold_events:
            continue

        # 提取黄金日志的“活动序列+组织”，用于上下文匹配
        gold_act_org_seq = [ (e["concept:name"], e["organization"]) for e in gold_events ]
        gold_act_seq = [ e["concept:name"] for e in gold_events ]

        for comp_event in comp_events:
            comp_act = comp_event["concept:name"]
            comp_org = comp_event["organization"]
            comp_ts = comp_event["time:timestamp"]
            # 找到补全事件在完成轨迹中的位置
            comp_pos = completed_events.index(comp_event)
            # 获取补全事件的前后活动（上下文）
            prev_comp_act = completed_events[comp_pos-1]["concept:name"] if comp_pos > 0 else None
            next_comp_act = completed_events[comp_pos+1]["concept:name"] if comp_pos < len(completed_events)-1 else None

            match_found = False
            # 遍历黄金日志，寻找“活动+组织+上下文”都匹配的事件
            for gold_pos, (gold_act, gold_org) in enumerate(gold_act_org_seq):
                if gold_act == comp_act and gold_org == comp_org:
                    # 检查时间差
                    time_diff = abs((gold_events[gold_pos]["time:timestamp"] - comp_ts).total_seconds())
                    if time_diff > time_tolerance:
                        continue
                    # 检查上下文（前后活动是否匹配）
                    prev_gold_act = gold_act_seq[gold_pos-1] if gold_pos > 0 else None
                    next_gold_act = gold_act_seq[gold_pos+1] if gold_pos < len(gold_act_seq)-1 else None
                    if (prev_comp_act == prev_gold_act or prev_comp_act is None or prev_gold_act is None) and \
                       (next_comp_act == next_gold_act or next_comp_act is None or next_gold_act is None):
                        n_correct += 1
                        match_found = True
                        break
            if match_found:
                continue

            # 次优匹配：仅“活动+组织”匹配（但上下文不匹配，得分减半）
            for gold_act, gold_org in gold_act_org_seq:
                if gold_act == comp_act and gold_org == comp_org:
                    time_diff = abs((gold_events[gold_act_org_seq.index((gold_act, gold_org))]["time:timestamp"] - comp_ts).total_seconds())
                    if time_diff <= time_tolerance * 2:
                        n_correct += 0.5
                        break

    return n_correct / n_total if n_total > 0 else 0.0


def calculate_rc(completed_log, state_graph):
    """计算规则一致性（Rule Consistency）"""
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


# ---------------------- 其他补全方法（修复频率优先法BUG） ----------------------
def random_completion(incomplete_log, state_graph):
    new_log = EventLog()
    all_activities = list(state_graph.nodes())
    org_list = ["Emergency", "Surgical", "X_ray", "Charge office", "Cardiovascular", "Pharmacy"]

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
                    new_trace.append(copy_event(next_event))
                continue

            try:
                path_length = random.randint(1, 3)
                complement_path = [current_act] + random.sample(
                    [a for a in all_activities if a not in [current_act, next_act]], path_length) + [next_act]
                time_diff = next_time - current_time
                time_delta = timedelta(seconds=1) if time_diff.total_seconds() == 0 else time_diff / len(
                    complement_path)
                current_step_time = current_time

                for step, act in enumerate(complement_path[1:-1]):
                    current_step_time += time_delta
                    complement_event = Event()
                    complement_event["concept:name"] = act
                    complement_event["time:timestamp"] = current_step_time
                    complement_event["organization"] = random.choice(org_list)
                    complement_event["related_info"] = f"随机补全：{act}"
                    complement_event["is_completed"] = True
                    new_trace.append(complement_event)

                new_trace.append(copy_event(next_event))
            except:
                new_trace.append(copy_event(next_event))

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
        "Emergency": {"t12", "t27", "t10", "t11", "t28", "t29", "t32"},
        "Surgical": {"t1", "t2", "t3", "t4", "t5", "t6", "t7"},
        "Charge office": {"t18", "t19", "t30", "t31", "t16", "t17"},
        "X_ray": {"t20", "t21", "t22", "t23", "t24", "t25", "t26"},
        "Cardiovascular": {"t8", "t9"},
        "Pharmacy": {"t13", "t14", "t15"}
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
                    next_event_copy["is_completed"] = False  # 修复：标记为未补全事件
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

                    # 修复：补全事件必须标记为is_completed=True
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
    default_org = "Emergency"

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
                    new_trace.append(copy_event(next_event))
                continue

            try:
                complement_path = nx.shortest_path(state_graph, current_act, next_act)
                time_diff = next_time - current_time
                time_delta = timedelta(seconds=1) if time_diff.total_seconds() == 0 else time_diff / len(
                    complement_path)
                current_step_time = current_time

                for step, act in enumerate(complement_path[1:-1]):
                    current_step_time += time_delta
                    complement_event = Event()
                    complement_event["concept:name"] = act
                    complement_event["time:timestamp"] = current_step_time
                    complement_event["organization"] = default_org
                    complement_event["related_info"] = f"单组织补全：{act}"
                    complement_event["is_completed"] = True
                    new_trace.append(complement_event)

                new_trace.append(copy_event(next_event))
            except nx.NetworkXNoPath:
                new_trace.append(copy_event(next_event))

        new_log.append(new_trace)
    return new_log


# ---------------------- 实验主函数 ----------------------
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

                ca = calculate_ca(completed_log, gold_log, time_tolerance=1800)
                rc = calculate_rc(completed_log, state_graph)

                results[method_name]["CA"].append((rate, ca))
                results[method_name]["RC"].append((rate, rc))

    # 计算平均结果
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

    # 打印补全准确率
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

    # 打印规则一致性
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