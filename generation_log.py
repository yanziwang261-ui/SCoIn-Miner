import csv
from datetime import datetime, timedelta


def generate_supply_chain_log():
    # 基础时间起点（2025-08-02）
    base_time = datetime(2025, 8, 2, 8, 0, 0)

    # 日志数据列表（每条记录包含：log_id, timestamp, organization, activity, order_id, related_info）
    log_data = []

    # 订单1：PO-2025-001（金属原材料）
    order1_time = base_time
    log_data.extend([
        [1, order1_time.strftime("%Y-%m-%d %H:%M:%S"), "Supplier", "ReceiveOrder",
         "PO-2025-001", "接收Manufacturer的金属原材料采购订单"],

        [2, (order1_time + timedelta(hours=1.5)).strftime("%Y-%m-%d %H:%M:%S"),
         "Supplier", "PrepareGoods", "PO-2025-001", "准备不锈钢板材（规格：1.2m×2.4m）"],

        [3, (order1_time + timedelta(hours=6)).strftime("%Y-%m-%d %H:%M:%S"),
         "Supplier", "Ship", "PO-2025-001", "物流单号：LOG-001，发往Manufacturer"],

        [4, (order1_time + timedelta(days=1, hours=1.25)).strftime("%Y-%m-%d %H:%M:%S"),
         "Manufacturer", "Receive", "PO-2025-001", "签收原材料（LOG-001）"],

        [5, (order1_time + timedelta(days=1, hours=2)).strftime("%Y-%m-%d %H:%M:%S"),
         "Manufacturer", "Produce", "PO-2025-001", "启动生产线A，加工金属部件"],

        #[6, (order1_time + timedelta(days=2, hours=8)).strftime("%Y-%m-%d %H:%M:%S"),
         #"Manufacturer", "Produce", "PO-2025-001", "完成80件半成品组装"],

        [7, (order1_time + timedelta(days=3, hours=0.5)).strftime("%Y-%m-%d %H:%M:%S"),
         "Logistics", "Pickup", "PO-2025-001", "从Manufacturer提取80件成品"],

        [8, (order1_time + timedelta(days=3, hours=5)).strftime("%Y-%m-%d %H:%M:%S"),
         "Logistics", "Deliver", "PO-2025-001", "配送至Retailer主仓库"],

        [9, (order1_time + timedelta(days=3, hours=7.5)).strftime("%Y-%m-%d %H:%M:%S"),
         "Retailer", "Stock", "PO-2025-001", "上架至3号货架（家电区）"]
    ])

    # 订单2：PO-2025-002（塑料配件）
    order2_time = base_time + timedelta(days=4)
    log_data.extend([
        [10, order2_time.strftime("%Y-%m-%d %H:%M:%S"), "Supplier", "ReceiveOrder",
         "PO-2025-002", "接收Manufacturer的塑料配件订单"],

        [11, (order2_time + timedelta(hours=1.75)).strftime("%Y-%m-%d %H:%M:%S"),
         "Supplier", "PrepareGoods", "PO-2025-002", "准备ABS塑料外壳（100个）"],

        [12, (order2_time + timedelta(hours=8.3)).strftime("%Y-%m-%d %H:%M:%S"),
         "Supplier", "Ship", "PO-2025-002", "物流单号：LOG-002，发往Manufacturer"],

        [13, (order2_time + timedelta(days=1, hours=2.5)).strftime("%Y-%m-%d %H:%M:%S"),
         "Manufacturer", "Receive", "PO-2025-002", "签收塑料配件（LOG-002）"],

        [14, (order2_time + timedelta(days=1, hours=5)).strftime("%Y-%m-%d %H:%M:%S"),
         "Manufacturer", "Produce", "PO-2025-002", "启动生产线B，组装小家电"],

        [15, (order2_time + timedelta(days=2, hours=7)).strftime("%Y-%m-%d %H:%M:%S"),
         "Manufacturer", "Produce", "PO-2025-002", "完成100件成品生产"],

        [16, (order2_time + timedelta(days=3, hours=1)).strftime("%Y-%m-%d %H:%M:%S"),
         "Logistics", "Pickup", "PO-2025-002", "从Manufacturer提取100件成品"],

        [17, (order2_time + timedelta(days=3, hours=6.7)).strftime("%Y-%m-%d %H:%M:%S"),
        "Logistics", "Deliver", "PO-2025-002", "配送至Retailer分店仓库"],

        [18, (order2_time + timedelta(days=3, hours=8.2)).strftime("%Y-%m-%d %H:%M:%S"),
         "Retailer", "Stock", "PO-2025-002", "上架至2号货架（日用品区）"]
    ])

    # 订单3：PO-2025-003（紧急补单）
    order3_time = base_time + timedelta(days=8)
    log_data.extend([
        # Supplier（供应商）流程
        [19, order3_time.strftime("%Y-%m-%d %H:%M:%S"),
         "Supplier", "ReceiveOrder",
         "PO-2025-003", "接收Manufacturer的紧急补单（高强度合金钢材，100kg）"],

        [20, (order3_time + timedelta(hours=2.7)).strftime("%Y-%m-%d %H:%M:%S"),
         "Supplier", "PrepareGoods",
         "PO-2025-003", "优先备货，完成合金钢材切割与质检，包装标记「紧急」"],

        #[21, (order3_time + timedelta(hours=3.5)).strftime("%Y-%m-%d %H:%M:%S"),
        # "Supplier", "Ship",
        # "PO-2025-003", "紧急发运，物流单号：LOG-003，安排专车直达"],

        # Manufacturer（制造商）流程
        [22, (order3_time + timedelta(hours=5)).strftime("%Y-%m-%d %H:%M:%S"),
         "Manufacturer", "Receive",
         "PO-2025-003", "签收紧急补单原材料（LOG-003），立即转入生产车间"],

        #[23, (order3_time + timedelta(hours=5.2)).strftime("%Y-%m-%d %H:%M:%S"),
         #"Manufacturer", "Produce",
         #"PO-2025-003", "启动加急生产线，优先加工合金钢材"],

        [24, (order3_time + timedelta(hours=9)).strftime("%Y-%m-%d %H:%M:%S"),
         "Manufacturer", "Produce",
         "PO-2025-003", "完成50件精密部件生产，等待Logistics提货"],

        # Logistics（物流）流程
        [25, (order3_time + timedelta(hours=9.5)).strftime("%Y-%m-%d %H:%M:%S"),
         "Logistics", "Pickup",
         "PO-2025-003", "从Manufacturer仓库提取50件紧急订单部件"],

        [26, (order3_time + timedelta(hours=11)).strftime("%Y-%m-%d %H:%M:%S"),
         "Logistics", "Deliver",
         "PO-2025-003", "紧急配送至Retailer应急仓库（提前2小时送达）"],

        # Retailer（零售商）流程
        [27, (order3_time + timedelta(hours=11.2)).strftime("%Y-%m-%d %H:%M:%S"),
         "Retailer", "Stock",
         "PO-2025-003", "50件紧急补单产品直接上架至「应急专区」货架"],
    ])
    # 订单4:PO-2025-004（塑料配件）
    order4_time = base_time + timedelta(days=8)
    log_data.extend([
        [28, order4_time.strftime("%Y-%m-%d %H:%M:%S"), "Supplier", "ReceiveOrder",
         "PO-2025-004", "接收Manufacturer的塑料配件订单"],

        [29, (order4_time + timedelta(hours=1.75)).strftime("%Y-%m-%d %H:%M:%S"),
         "Supplier", "PrepareGoods", "PO-2025-004", "准备ABS塑料外壳（100个）"],

        [30, (order4_time + timedelta(hours=8.3)).strftime("%Y-%m-%d %H:%M:%S"),
         "Supplier", "Ship", "PO-2025-004", "物流单号：LOG-002，发往Manufacturer"],

        [31, (order4_time + timedelta(days=1, hours=2.5)).strftime("%Y-%m-%d %H:%M:%S"),
         "Manufacturer", "Receive", "PO-2025-004", "签收塑料配件（LOG-002）"],

        [32, (order4_time + timedelta(days=1, hours=5)).strftime("%Y-%m-%d %H:%M:%S"),
         "Manufacturer", "Produce", "PO-2025-004", "启动生产线B，组装小家电"],

        [33, (order4_time + timedelta(days=2, hours=7)).strftime("%Y-%m-%d %H:%M:%S"),
         "Manufacturer", "Produce", "PO-2025-004", "完成100件成品生产"],

        [34, (order4_time + timedelta(days=3, hours=1)).strftime("%Y-%m-%d %H:%M:%S"),
         "Logistics", "Pickup", "PO-2025-004", "从Manufacturer提取100件成品"],

        [35, (order2_time + timedelta(days=3, hours=6.7)).strftime("%Y-%m-%d %H:%M:%S"),
         "Logistics", "Deliver", "PO-2025-004", "配送至Retailer分店仓库"],

        [36, (order2_time + timedelta(days=3, hours=8.2)).strftime("%Y-%m-%d %H:%M:%S"),
         "Retailer", "Stock", "PO-2025-004", "上架至2号货架（日用品区）"]
    ])

    # 写入CSV文件
    with open('lack.supply_chain_log.csv', 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        # 写入表头
        writer.writerow(["log_id", "timestamp", "organization", "activity", "order_id", "related_info"])
        # 写入日志数据
        writer.writerows(log_data)

    print("日志文件已生成：lack.supply_chain_log.csv")


if __name__ == "__main__":
    generate_supply_chain_log()