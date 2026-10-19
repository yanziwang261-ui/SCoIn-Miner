import pm4py

def check_pm4py_log(file_path):
    try:
        if file_path.endswith('.xes'):
            log = pm4py.read_xes(file_path)
        else:
            log = pm4py.read_csv(file_path)
        print("文件是有效的事件日志，包含案例数:", len(log))
        return True
    except Exception as e:
        print("文件不是有效的事件日志:", str(e))
        return False

check_pm4py_log("example.xes")
