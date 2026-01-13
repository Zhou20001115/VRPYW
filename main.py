# main.py
import sys

from src.data_loader import load_solomon_data, prepare_cvrp_data # 建议使用能返回所有参数的函数
from src.solver import solve_cvrp_model, solve_vrptw_model
from src.utils import plot_locations, get_and_print_results, get_and_print_vrptw_results
import os

# 获取当前脚本 main.py 的绝对路径
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
print(f"当前文件夹{BASE_DIR}")
def main():
    # 1. 加载基础数据
    file_path = os.path.join(BASE_DIR, "data", "r105.txt")
    print(f"当前数据路径{file_path}")
    # sys.exit()  # 2. 告诉 Python：到此为止，立刻退出程序
    df = load_solomon_data(file_path, num_customers=25)
    print("✅ 数据加载成功")

    print(f"数据前几行{df.head()}")

    # 2. 准备所有参数 (包含时间窗)
    # 假设你的 prepare 函数现在返回 11 个参数
    params = prepare_cvrp_data(df)
    (nodes, customers, demands, dist_matrix, capacities, costs_per_km, vehicle_types,
     ready_times, due_dates, service_times, travel_times) = params

    # 可视化原始点位
    plot_locations(df)

    # ---------------------------------------------------------
    # 策略 A: 求解普通 CVRP (不考虑时间窗)
    # ---------------------------------------------------------
    print("\n" + " 运行普通 CVRP 模型 ".center(60, "*"))
    # 只传入 CVRP 需要的前 7 个参数
    model_c, x_c, f_c = solve_cvrp_model(
        nodes, customers, demands, dist_matrix, capacities, costs_per_km, vehicle_types
    )
    if model_c:
        get_and_print_results(model_c, x_c, nodes, customers, vehicle_types)

    # ---------------------------------------------------------
    # 策略 B: 求解带时间窗的 VRPTW
    # ---------------------------------------------------------
    print("\n" + " 运行带时间窗的 VRPTW 模型 ".center(60, "*"))
    # 传入所有参数
    model_t, x_t, y_t = solve_vrptw_model(
        nodes, customers, demands, dist_matrix, capacities, costs_per_km, vehicle_types,
        ready_times, due_dates, service_times, travel_times
    )
    if model_t:
        # 使用专门针对 VRPTW 的结果打印函数，传入 y 变量
        get_and_print_vrptw_results(model_t, x_t, y_t, nodes, customers, vehicle_types)

if __name__ == "__main__":
    main()