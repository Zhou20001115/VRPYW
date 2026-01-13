# 建议存放在 src/solver.py
import gurobipy as gp
from gurobipy import GRB

def solve_cvrp_model(nodes, customers, demands, dist_matrix, capacities, costs_per_km, vehicle_types):
    env = gp.Env()
    model = gp.Model(name='CVRP', env=env)

    # 1. 变量定义
    x = model.addVars(nodes, nodes, vehicle_types, vtype=GRB.BINARY, name="x")
    f = model.addVars(nodes, nodes, vehicle_types, vtype=GRB.CONTINUOUS, lb=0, name="f")

    # 3. 设置目标函数：最小化总运输成本
    obj_expr = gp.quicksum(
        costs_per_km[k] * dist_matrix[(i, j)] * x[i, j, k]
        for k in vehicle_types
        for i in nodes
        for j in nodes
        if i != j
    )
    model.setObjective(obj_expr, GRB.MINIMIZE)

    # 4. 添加约束条件 (此处粘贴你代码中的 addConstr 部分)

    # 每种车型至少一辆出发
    for k in vehicle_types:
        model.addConstr(
            gp.quicksum(x[0, j, k] for j in customers) >= 1,
            name=f"MinFleet_{k}"
        )

    # Each customer is visited exactly once by exactly one vehicle
    for j in customers:
        model.addConstr(
            gp.quicksum(x[i, j, k] for i in nodes for k in vehicle_types if i != j) == 1,
            name=f"Visit_{j}"
        )

    # Incoming correspond to outgoing vehicles at each customer location
    for i in nodes:
        for k in vehicle_types:
            model.addConstr(
                gp.quicksum(x[j, i, k] for j in nodes if j != i) ==
                gp.quicksum(x[i, j, k] for j in nodes if j != i),
                name=f"FlowCons_{i}_{k}"
            )

    # The demand of each customer is satisfied by the transport flow
    for i in customers:
        for k in vehicle_types:
            flow_in = gp.quicksum(f[j, i, k] for j in nodes if j != i)
            flow_out = gp.quicksum(f[i, j, k] for j in nodes if j != i)

            # Vehicle k visits node i implies sum(x[j, i, k] for j...) == 1
            is_visited = gp.quicksum(x[j, i, k] for j in nodes if j != i)

            model.addConstr(
                flow_in - flow_out == demands[i] * is_visited,
                name=f"Demand_{i}_{k}"
            )

    # # 提紧载重与流量约束
    for i in nodes:
        for j in nodes:
            if i != j:
                for k in vehicle_types:
                    # 基础逻辑：如果不走这条路，流量必为 0
                    # 如果走这条路，流量受限于车辆容量

                    # 计算该弧段最紧的上界 (Tightened Upper Bound)
                    if i == 0:
                        # 从仓库出发，最大载重即为车型容量
                        upper_bound_M = capacities[k]
                    else:
                        # 从客户 i 离开，最大载重不能超过 容量 - i的需求
                        upper_bound_M = capacities[k] - demands[i]

                    # 1. 提紧的上界约束
                    model.addConstr(
                        f[i, j, k] <= upper_bound_M * x[i, j, k],
                        name=f"CapUB_{i}_{j}_{k}"
                    )

                    # 2. 增加下界约束 (如果去往客户 j，流量至少为 demands[j])
                    if j != 0:
                        model.addConstr(
                            f[i, j, k] >= demands[j] * x[i, j, k],
                            name=f"CapLB_{i}_{j}_{k}"
                        )
                    else:
                        # 如果是回仓库的弧段，流量理论上应该为 0
                        model.addConstr(
                            f[i, j, k] == 0,
                            name=f"ReturnEmpty_{i}_{j}_{k}"
                        )
    # 流量平衡、货物平衡、以及你写的“提紧载重与流量约束”...
    # [此处省略你代码中剩下的 addConstr 逻辑，按原样粘贴即可]

    # 5. 设置求解参数
    model.setParam('MIPGap', 0.03)
    model.setParam('MIPFocus', 3)

    # 6. 执行求解
    model.optimize()

    # 7. 返回结果
    if model.status == GRB.OPTIMAL or model.status == GRB.SUBOPTIMAL:
        return model, x, f
    else:
        return None, None, None

def solve_vrptw_model(nodes, customers, demands, dist_matrix, capacities, costs_per_km, vehicle_types,
                      ready_times, due_dates, service_times, travel_times):
    """
    构建并求解带时间窗的车辆路径问题 (VRPTW)
    """
    env = gp.Env()
    model = gp.Model(name='VRPTW', env=env)

    # ==========================================
    # 1. 变量定义
    # ==========================================
    # x[i,j,k]: 二进制决策变量，表示路径选择
    x = model.addVars(nodes, nodes, vehicle_types, vtype=GRB.BINARY, name="x")
    # f[i,j,k]: 连续变量，表示货物流量（载重跟踪）
    f = model.addVars(nodes, nodes, vehicle_types, vtype=GRB.CONTINUOUS, lb=0, name="f")
    # y[i]: 连续变量，表示在节点 i 开始服务的时刻 (NEW)
    y = model.addVars(nodes, vtype=GRB.CONTINUOUS, lb=0, name="y")

    # ==========================================
    # 2. 目标函数：最小化总行驶成本 (与 CVRP 一致)
    # ==========================================
    obj_expr = gp.quicksum(
        costs_per_km[k] * dist_matrix[(i, j)] * x[i, j, k]
        for k in vehicle_types
        for i in nodes
        for j in nodes
        if i != j
    )
    model.setObjective(obj_expr, GRB.MINIMIZE)

    # ==========================================
    # 3. 基础 CVRP 约束 (继承逻辑)
    # ==========================================
    # 3.1 车型启动约束
    for k in vehicle_types:
        model.addConstr(gp.quicksum(x[0, j, k] for j in customers) >= 1, name=f"MinFleet_{k}")

    # 3.2 客户访问唯一性
    for j in customers:
        model.addConstr(gp.quicksum(x[i, j, k] for i in nodes for k in vehicle_types if i != j) == 1, name=f"Visit_{j}")

    # 3.3 路径连续性 (车辆流平衡)
    for i in nodes:
        for k in vehicle_types:
            model.addConstr(
                gp.quicksum(x[j, i, k] for j in nodes if j != i) ==
                gp.quicksum(x[i, j, k] for j in nodes if j != i),
                name=f"FlowCons_{i}_{k}"
            )

    # 3.4 货物需求平衡 (载重流)
    for i in customers:
        for k in vehicle_types:
            is_visited = gp.quicksum(x[j, i, k] for j in nodes if j != i)
            model.addConstr(
                gp.quicksum(f[j, i, k] for j in nodes if j != i) -
                gp.quicksum(f[i, j, k] for j in nodes if j != i) == demands[i] * is_visited,
                name=f"Demand_{i}_{k}"
            )

    # 3.5 载重容量与提紧约束
    for i in nodes:
        for j in nodes:
            if i != j:
                for k in vehicle_types:
                    # 计算提紧的 M (载重上界)
                    upper_M = capacities[k] if i == 0 else capacities[k] - demands[i]
                    # 载重上界约束
                    model.addConstr(f[i, j, k] <= upper_M * x[i, j, k], name=f"CapUB_{i}_{j}_{k}")
                    # 载重下界约束 (若去客户 j，则至少运送 demands[j])
                    if j != 0:
                        model.addConstr(f[i, j, k] >= demands[j] * x[i, j, k], name=f"CapLB_{i}_{j}_{k}")
                    else:
                        model.addConstr(f[i, j, k] == 0, name=f"ReturnEmpty_{i}_{j}_{k}")

    # ==========================================
    # 4. 时间窗约束 (NEW)
    # ==========================================
    # 4.1 时间推进约束 (Constraint 7): 确保服务时刻的逻辑连贯
    # y[j] >= y[i] + service_time[i] + travel_time[i,j] - M * (1 - x[i,j,k])
    for i in nodes:
        for j in customers:
            if i != j:
                for k in vehicle_types:
                    t_ij = travel_times[(i, j, k)]
                    s_i = service_times[i]
                    # 运筹优化提紧：计算针对弧 (i,j) 专属的最小 Big-M
                    tight_M = max(due_dates[i] + s_i + t_ij - ready_times[j], 0)

                    model.addConstr(
                        y[j] >= y[i] + s_i + t_ij - tight_M * (1 - x[i, j, k]),
                        name=f"TimeProp_{i}_{j}_{k}"
                    )

    # 4.2 时间窗口上下界 (Constraint 8)
    for i in nodes:
        model.addConstr(y[i] >= ready_times[i], name=f"TW_Start_{i}")
        model.addConstr(y[i] <= due_dates[i], name=f"TW_End_{i}")

    # ==========================================
    # 5. 参数设置与求解
    # ==========================================
    model.setParam('MIPGap', 0.03)
    model.setParam('MIPFocus', 3)
    # model.setParam('TimeLimit', 60) # 建议大型算例开启

    model.optimize()

    # 返回结果
    if model.SolCount > 0:
        return model, x, y
    else:
        return None, None, None