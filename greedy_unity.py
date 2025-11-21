import random
import pickle
import csv
import time
import math
import threading
from queue import Queue

import numpy as np

from networkset import Network
from network import generate_nodes, generate_sfc, find_paths_and_sort_by_bandwidth

network_instance = Network()

def find_best_path_by_delay(G, start_node, end_node):
    max_hops = 2

    def dfs(current_node, end_node, path, current_delay):
        if len(path) > max_hops + 1:
            return
        if current_node == end_node:
            valid_paths.append((path, current_delay))
            return
        for neighbor in G.neighbors(current_node):
            # if neighbor not in path and G[current_node][neighbor]['bandwidth'] >= bandwidth_constraint:
            new_delay = current_delay + G[current_node][neighbor]['delay']
            dfs(neighbor, end_node, path + [neighbor], new_delay)

    valid_paths = []
    dfs(start_node, end_node, [start_node], 0)

    while len(valid_paths) == 0:
        max_hops += 1
        valid_paths = []
        dfs(start_node, end_node, [start_node], 0)

    best_path, min_delay = min(valid_paths, key=lambda x: x[1])
    return best_path, min_delay

# 初始化SFC的可行设备并按可靠性/成本排序
def Optional_devices(nodes, vnf, sfc_delay_constraint, G):
    available_devices = []
    for node in nodes:
        if node.compute_resources >= vnf.resource_constraints:
            processing_delay = vnf.resource_constraints / node.compute_power
            if processing_delay <= sfc_delay_constraint:
                available_devices.append(node)
    sorted_devices = sorted(available_devices, key=lambda x: x.reliability / x.unit_cost)
    return sorted_devices

# 计算子模公式（保持原有逻辑不变）
def complex_formula(max_cost, n, f_i_prime, node):
    product = 0
    max_cost = max_cost

    max_node = 0
    max_formula = 0
    product_part_1_1 = 1
    product_part_1_2 = 1
    product_part_2_1 = 0
    product_part_2_2 = 0
    # 检查该VNF是否有备份

    if f_i_prime.node_backup:
        product_part_1_1 = 1
        for backup in f_i_prime.node_backup:
            product_part_1_1 = product_part_1_1 * (1 - backup.reliability)
            product_part_2_1 = product_part_2_1 + (
                    max_cost + 1 - backup.unit_cost) * f_i_prime.resource_constraints
        product_part_1_1 = product_part_1_1 * (1 - f_i_prime.reliability_requirement)
        product_part_1_2 = product_part_1_1 * (1 - node.reliability)
        product_part_2_2 = (max_cost - node.unit_cost) * f_i_prime.resource_constraints
        if product_part_2_1 == 0:
            print("product_part_1_1 is 1, cannot proceed with division.")
            return None
        product = math.log((1 - product_part_1_2) / (1 - product_part_1_1))  + math.log(
            1 + (product_part_2_2 / product_part_2_1))
        product_1 = math.log((1 - product_part_1_2) / (1 - product_part_1_1))
        product_2 = math.log(1 + (product_part_2_2 / product_part_2_1))
    else:
        product_part_1_2 = (1 - f_i_prime.reliability_requirement) * (1 - node.reliability)
        product_part_2_2 = (max_cost - node.unit_cost) * f_i_prime.resource_constraints
        product = math.log((1 - product_part_1_2) / (1 - f_i_prime.reliability_requirement)) + math.log(
            1 + product_part_2_2)
        product_1 = math.log((1 - product_part_1_2) / (1 - f_i_prime.reliability_requirement))
        product_2 = math.log(1 + product_part_2_2)
    # if product >= max_formula or max_formula == 0:
    #     max_formula = product
    #     max_node = vnf_backup
    # if max_formula == 0:
    #     print("cuowu")
    return product_2, product, product_1
# 初始化分配变量
def initialize_variables(sfc, nodes, links):
    x = {vnf.id: {node.id: 0 for node in nodes} for vnf in sfc.vnfs}
    R_i = {vnf.id: vnf.reliability_requirement for vnf in sfc.vnfs}
    return x, R_i

# 更新网络资源状态 (节点和链路)
def update_network_resources(sfc, nodes, R_q, x, R_i, n_prime, f_i_prime):
    R_q = 1
    reliability = 1
    n_prime.compute_resources -= f_i_prime.resource_constraints
    n_prime.vnf_backup.append(f_i_prime.vnf_type)
    f_i_prime.node_backup.append(n_prime)
    for node in f_i_prime.node_backup:
        reliability *= (1 - node.reliability)
    R_i[f_i_prime.id] = 1 - (1 - f_i_prime.reliability_requirement) * reliability
    for r_i in R_i:
        R_q *= R_i[r_i]
    return R_q

# 在线部署备份（保持原有逻辑不变）
def online_deploy_backup(nodes, links, sfc, backup_devices, budget, G, K):
    x, R_i = initialize_variables(sfc, nodes, links)
    R_q = 0
    R_q_target = sfc.reliability_requirement
    total_cost = 0
    total_delay = 0
    sub_sfc = sfc.vnfs
    total_utility = 0
    total_utility_1 = 0
    total_utility_2 = 0
    object = 0

    for vnf in sub_sfc:
        f_i_prime = vnf
        for i in range(K):
            # 选择符合资源和时延约束的设备
            backup_devices[vnf.id] = [node for node in backup_devices[vnf.id]
                                      if vnf.resource_constraints <= node.compute_resources]

            # while not backup_devices[f_i_prime.id]:
            #     sub_sfc.remove(f_i_prime)
            #     if not sub_sfc:
            #         return (False, float('inf'), float('inf'), float('inf'),0)
            #     f_i_prime = min(sub_sfc, key=lambda v: R_i[v.id] if backup_devices[v.id] else float('inf'))
            #
            # if not sub_sfc:
            #     return (False, float('inf'), float('inf'), float('inf'),0)

            # 选择设备并计算时延和成本
            # n_prime = complex_formula(x[f_i_prime.id], backup_devices[f_i_prime.id], f_i_prime, nodes, sfc)
            max_cost = max(nodes, key=lambda n: n.unit_cost)
            max_cost = max_cost.unit_cost
            n_prime = min(backup_devices[f_i_prime.id], key=lambda n: n.unit_cost)
            unity, unity_1, unity_2 = complex_formula(max_cost, backup_devices[f_i_prime.id], f_i_prime, n_prime)
            total_utility += unity
            total_utility_1 += unity_1
            total_utility_2 += unity_2
            # prime, processing_delay = backup_devices[f_i_prime.id]  # 获取第一个满足条件的设备
            if n_prime == 0:
                print("cuowu")
            total_delay += f_i_prime.resource_constraints/n_prime.compute_power  # 加上处理时延
    # 重新计算节点的单位成本，并加入到总成本中
            node_final_cost = n_prime.unit_cost
            total_cost += node_final_cost


    # 更新节点的计算资源
            n_prime.compute_resources -= f_i_prime.resource_constraints
            x[f_i_prime.id][n_prime.id] = 1
            backup_devices[f_i_prime.id].remove(n_prime)
        # 更新网络资源（包括更新单位成本）
            R_q = update_network_resources(sfc, nodes, R_q, x, R_i, n_prime, f_i_prime)
    object = R_q*total_cost

    return R_q>=R_q_target, total_cost, total_delay, R_q, total_utility, total_utility_1, total_utility_2, object  # 返回R_q（SFC的最终可靠性）

# 动态生成SFC线程
def sfc_generator(sfc_queue, arrival_rate, stop_event):
    sfc_counter = 0
    while not stop_event.is_set():
        # 每秒生成 arrival_rate 个 SFC
        for _ in range(arrival_rate):
            sfc = generate_sfc(random.randint(3, 6))  # 假设 SFC 有 3-5 个 VNF
            # sfc = generate_sfc(6)
            sfc_queue.put(sfc)
            # print(f"Generated new SFC {sfc_counter}.")
            sfc_counter += 1
        time.sleep(1)  # 每秒生成一次

def sfc_generator_bosong(sfc_queue, lambda_rate, stop_event):
    sfc_counter = 0
    while not stop_event.is_set():
        # 使用泊松分布生成一秒内到达的 SFC 数量
        sfc_arrivals = np.random.poisson(lambda_rate)
        for _ in range(sfc_arrivals):
            # sfc = generate_sfc(random.randint(3, 5))  # 假设 SFC 有 3-5 个 VNF
            sfc = generate_sfc(4)
            sfc_queue.put(sfc)
            # print(f"Generated new SFC {sfc_counter}.")
            sfc_counter += 1
        time.sleep(1)  # 每秒生成一次

# 在线服务功能链 (SFC) 处理
def online_sfc_processing(G, nodes, links, budget, sfc_queue, stop_event, defer_rate, csv_writer):
    max_sfc_count = 300  # 设置最大生成SFC的数量为30条
    sfc_counter = 0  # 计数已生成的SFC数量
    total_utility_all = 0  # 用于保存所有SFC的总效用
    total_utility_all_1 = 0
    total_utility_all_2 = 0
    successful_sfc_count = 0
    cost_all = 0
    q_object = 0
    K = 3
    R_Q = 0

    # while not stop_event.is_set() and sfc_counter < max_sfc_count:
    #     if sfc_counter >= max_sfc_count:
    #         print("Reached maximum SFC generation count, stopping the processing.")
    #         break

    # if not sfc_queue.empty():
    while True:
        sfc = generate_sfc(4)
        # sfc = sfc_queue.get()  # 从队列中取出一个SFC
        backup_devices = {vnf.id: Optional_devices(nodes, vnf, sfc.reliability_requirement, G) for vnf in sfc.vnfs}

        print(f"Processing SFC {sfc_counter + 1} out of {max_sfc_count}...")

        deployment_success, total_cost, total_delay, R_q, total_utility, total_utility_1, total_utility_2, object = online_deploy_backup(nodes, links, sfc, backup_devices, budget, G, K)

        total_utility_all += total_utility  # 累加效用增益
        total_utility_all_1 += total_utility_1
        total_utility_all_2 += total_utility_2
        cost_all += total_cost
        R_Q += R_q
        q_object += object


        if deployment_success:
            print(f"SFC {sfc_counter + 1} deployed successfully with total utility {total_utility}.")
            successful_sfc_count += 1




        sfc_counter += 1  # 增加计数

        # 将每次实验的总效用写入CSV文件

        if sfc_counter == 10:
            csv_writer.writerow([defer_rate, sfc_counter, total_utility_all, cost_all, R_Q, total_utility_all_1, total_utility_all_2, q_object])
            break
        print(f"Total SFCs processed: {sfc_counter}")



# 释放SFC占用的资源
def release_resources(sfc, nodes):
    """
    释放SFC占用的网络资源
    """
    for vnf in sfc.vnfs:
        for node_id in vnf.node_backup:
            node = nodes[node_id]
            node.compute_resources += vnf.resource_constraints  # 释放节点的计算资源
            node.vnf_backup.remove(vnf.vnf_type)  # 从备份中移除
        print(f"Resources released for VNF {vnf.id}")

# 运行实验并将结果保存到CSV文件中
def run_experiment(G, nodes, links, sfc_queue, stop_event, defer_rates, file_name='data/total_utilities/HU/sfc_2.csv'):
    # 创建CSV文件用于记录每个时隙部署的VNF数量
    with open(file_name, mode='a', newline='') as file:
        vnf_writer = csv.writer(file)
        vnf_writer.writerow(['Defer Rate', 'Successful SFC Count', 'Total Utility', 'total_cost', 'R_q', 'all Utility','cost Utility', 'object'])   # 写入表头

        # 运行不同的defer_rate实验
        for rate in defer_rates:
            print(f"Running experiment with defer rate: {rate}")
            online_sfc_processing(G, nodes, links, budget=1000, sfc_queue=sfc_queue, stop_event=stop_event, defer_rate=rate, csv_writer=vnf_writer)

    print(f"Experiment complete. Results saved to {file_name}.")
# 初始化网络
with open("generation/data/graph120.gpickle", "rb") as f:
    G = pickle.load(f)

nodes = generate_nodes()
links = G.edges

# 创建队列和停止事件
sfc_queue = Queue()
stop_event = threading.Event()

# 启动SFC生成线程，使用泊松分布生成SFC
lambda_rate = 5   # 泊松分布的到达率 λ=5
# sfc_generator_thread = threading.Thread(target=sfc_generator_bosong, args=(sfc_queue, lambda_rate, stop_event))
# sfc_generator_thread.start()

defer_rates = [0.5]
run_experiment(G, nodes, links, sfc_queue, stop_event, defer_rates)
# 运行实验并将结果保存到CSV文件中
# try:
#     defer_rates = [0.5]
#     run_experiment(G, nodes, links, sfc_queue, stop_event, defer_rates)
# finally:
#     stop_event.set()  # 停止生成SFC
#     sfc_generator_thread.join()  # 等待生成线程结束

