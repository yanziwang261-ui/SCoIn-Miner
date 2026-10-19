import pm4py
from pm4py.objects.log.obj import Event, Trace
from pm4py.objects.conversion.log import converter as log_converter
import pandas as pd
from copy import deepcopy
'''这个是修复代码，修复不完整日志中的事件'''

def repair_timestamp(trace):
    for i in range(len(trace)):
        if trace[i]['time:timestamp'] is None:
            if i > 0:
                # 默认在前一事件后1秒
                trace[i]['time:timestamp'] = trace[i - 1]['time:timestamp'] + pd.Timedelta(seconds=1)
            else: # 如果是第一个事件，设置为当前时间
                trace[i]['time:timestamp'] = trace.attributes.get('start_time')  # 从案例属性获取
    repaired = deepcopy(trace)
    events = [e for e in repaired if e['time:timestamp'] is not None]

    for i in range(1, len(events)):
        prev_time = events[i - 1]['time:timestamp']
        next_time = events[i]['time:timestamp']
        missing_events = [e for e in repaired
                          if prev_time < e['time:timestamp'] < next_time
                          and e['time:timestamp'] is None]

        # 均匀分配时间间隔
        interval = (next_time - prev_time) / (len(missing_events) + 1)
        for j, e in enumerate(missing_events, 1):
            e['time:timestamp'] = prev_time + j * interval

    return repaired
def repair_log(log, net, im, fm):
    # 1. 计算对齐结果
    alignments = pm4py.conformance_diagnostics_alignments(log, net, im, fm)

    # 2. 创建修复后的日志
    repaired_log = pm4py.objects.log.obj.EventLog()

    for idx, alignment in enumerate(alignments):
        original_trace = log[idx]
        repaired_trace = Trace(attributes=original_trace.attributes)  # 保留原属性

        # 3. 遍历对齐步骤
        for step in alignment['alignment']:
            log_move, model_move = step

            # 情况1：同步移动（保留日志事件）
            if log_move != '>>' and model_move != '>>':
                event = next(e for e in original_trace if e['concept:name'] == log_move)
                repaired_trace.append(event)

            # 情况2：日志缺失事件（插入模型期望的事件）
            elif log_move == '>>':
                new_event = Event()
                new_event['concept:name'] = model_move
                new_event['time:timestamp'] = None  # 时间戳需根据上下文补充
                repaired_trace.append(new_event)

            # 情况3：多余事件（跳过不添加到修复日志）
        repaired_trace= repair_timestamp(repaired_trace)  # 线性插值
        repaired_log.append(repaired_trace)

    return repaired_log



# 使用示例
log1 = pm4py.read_xes("missing_events_log.xes")
log = log_converter.apply(log1, variant=log_converter.Variants.TO_EVENT_LOG)
net, im, fm = pm4py.discover_petri_net_alpha(log)
repaired_log = repair_log(log, net, im, fm)

# 保存修复后的日志
pm4py.write_xes(repaired_log, "repaired_order_log.xes")