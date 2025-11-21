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
        for neighbor in G.neighbors(current_node.id):  # 使用 id 代替节点对象
            new_delay = current_delay + G[current_node.id][neighbor]['delay']
            dfs(nodes[neighbor], end_node, path + [neighbor], new_delay)  # 使用 id 继续递归

    valid_paths = []
    dfs(start_node, end_node, [start_node.id], 0)

    while len(valid_paths) == 0:
        max_hops += 1
        valid_paths = []
        dfs(start_node, end_node, [start_node.id], 0)

    best_path, min_delay = min(valid_paths, key=lambda x: x[1])
    return best_path, min_delay


# 初始化SFC的可行设备并按可靠性/成本排序
def Optional_devices(nodes, vnf, sfc_delay_constraint, G):
    available_devices = []
    for node in nodes:
        if node.compute_resources >= vnf.resource_constraints:
            # processing_delay = vnf.resource_constraints / node.compute_power
            # if processing_delay <= sfc_delay_constraint:
            available_devices.append(node)
    # sorted_devices = sorted(available_devices, key=lambda x: x.reliability / x.unit_cost)
    return available_devices

# 计算子模公式（保持原有逻辑不变）
def complex_formula(x, n, f_i_prime, nodes):
    global product
    max_cost = max(nodes, key=lambda n: n.unit_cost)
    max_cost = max_cost.unit_cost
    max_node = 0
    max_formula = 0
    product_part_1_1 = 0
    product_part_1_2 = 1
    product_part_2_1 = 0
    product_part_2_2 = 0
    utility = 0
    cost_utility = 0
    # 检查该VNF是否有备份

    for vnf_backup in n:  # 可行的备份节点
        # if x[vnf_backup.id] == 0:
        if f_i_prime.node_backup:
            product_part_1_1 = 1
            for backup in f_i_prime.node_backup:
                product_part_1_1 = product_part_1_1 * (1 - backup.reliability)
                product_part_2_1 = product_part_2_1 + (
                        max_cost + 0.00000001 - backup.unit_cost) * f_i_prime.resource_constraints
            product_part_1_1 = product_part_1_1 * (1 - f_i_prime.reliability_requirement)
            product_part_1_2 = product_part_1_1 * (1 - vnf_backup.reliability)
            product_part_2_2 = (max_cost - vnf_backup.unit_cost) * f_i_prime.resource_constraints
            if product_part_2_1 == 0:
                print("product_part_1_1 is 1, cannot proceed with division.")
                return None
            product = math.log((1 - product_part_1_2) / (1 - product_part_1_1)) + math.log(
                1 + (product_part_2_2 / product_part_2_1))
            product_1 = math.log((1 - product_part_1_2) / (1 - product_part_1_1))
            product_2 = math.log(1 + (product_part_2_2 / product_part_2_1))
        else:
            product_part_1_2 = (1 - f_i_prime.reliability_requirement) * (1 - vnf_backup.reliability)
            product_part_2_2 = (max_cost - vnf_backup.unit_cost) * f_i_prime.resource_constraints
            product = math.log((1 - product_part_1_2) / (1 - f_i_prime.reliability_requirement)) + math.log(
                1 + product_part_2_2)
            product_1 = math.log((1 - product_part_1_2) / (1 - f_i_prime.reliability_requirement))
            product_2 = math.log(1 + product_part_2_2)

        if product_1 > max_formula:
            max_formula = product  # 记录最大效用增益
            max_node = vnf_backup
            utility = product_1
            cost_utility = product_2
    return max_node, max_formula, utility, cost_utility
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
def online_deploy_backup(nodes, links, sfc, backup_devices, budget, G):
    x, R_i = initialize_variables(sfc, nodes, links)
    R_q = 0
    R_q_target = sfc.reliability_requirement
    total_cost = 0
    total_delay = 0
    total_max_cost = 0
    object = 0
    sub_sfc = sfc.vnfs

    while R_q < R_q_target:
        for vnf in sub_sfc:
            # 选择符合资源和时延约束的设备
            backup_devices[vnf.id] = [node for node in backup_devices[vnf.id]
                                      if vnf.resource_constraints <= node.compute_resources]

        f_i_prime = min(sub_sfc, key=lambda v: R_i[v.id])
        while not backup_devices[f_i_prime.id]:
            sub_sfc.remove(f_i_prime)
            if not sub_sfc:
                return (False, float('inf'), float('inf'), float('inf'), float('inf'),)
            f_i_prime = min(sub_sfc, key=lambda v: R_i[v.id] if backup_devices[v.id] else float('inf'))

        if not sub_sfc:
            return (False, float('inf'), float('inf'), float('inf'), float('inf'),)

        # 选择设备并计算时延和成本
        # n_prime,all_utility, reliability_utility, cost_utility = complex_formula(x[f_i_prime.id], backup_devices[f_i_prime.id], f_i_prime, nodes)
        n_prime = max(backup_devices[f_i_prime.id], key=lambda n: n.reliability)
        # prime, processing_delay = backup_devices[f_i_prime.id]  # 获取第一个满足条件的设备
        if n_prime == 0:
            print("cuowu")
        max_cost = max(nodes, key=lambda n: n.unit_cost)
        max_cost = max_cost.unit_cost

        total_delay += f_i_prime.resource_constraints/n_prime.compute_power  # 加上处理时延
        # 重新计算节点的单位成本，并加入到总成本中
        node_final_cost = n_prime.unit_cost*f_i_prime.resource_constraints
        total_cost += node_final_cost

        # 更新节点的计算资源
        n_prime.compute_resources -= f_i_prime.resource_constraints
        total_max_cost += (max_cost - n_prime.unit_cost) * f_i_prime.resource_constraints

        x[f_i_prime.id][n_prime.id] = 1
        backup_devices[f_i_prime.id].remove(n_prime)

        # 更新网络资源（包括更新单位成本）
        R_q = update_network_resources(sfc, nodes, R_q, x, R_i, n_prime, f_i_prime)

    object = R_q * total_max_cost
    return R_q >= R_q_target, total_cost, total_delay, R_q, object  # 返回R_q（SFC的最终可靠性）

# 实时路径选择和链路更新（保持原有逻辑不变）
def online_link_selection(G, sfc, nodes, links):
    total_link_delay = 0
    for v, vlink in enumerate(sfc.structure):
        min_delay = float('inf')
        link_set = []

        # if v == 0:
        source_set = sfc.vnfs[vlink.source].node_backup
        # else:
        #     source_set = [sfc.structure[v].link[-1]]

        if vlink.destination < len(sfc.vnfs):
            des_set = sfc.vnfs[vlink.destination].node_backup
        else:
            print(f"Warning: vlink.destination {vlink.destination} is out of range.")
            return total_link_delay

        for s in source_set:
            for d in des_set:
                min_link, link_delay = find_best_path_by_delay(G, s, d)
                link_set.append((min_link, link_delay))

        best_link, best_delay = min(link_set, key=lambda x: x[1])
        vlink.link = best_link
        total_link_delay += best_delay  # 累加链路时延

    return total_link_delay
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
            sfc = generate_sfc(random.randint(3, 5))  # 假设 SFC 有 3-5 个 VNF
            # sfc = generate_sfc(6)
            sfc_queue.put(sfc)
            # print(f"Generated new SFC {sfc_counter}.")
            sfc_counter += 1
        time.sleep(1)  # 每秒生成一次

# 在线服务功能链 (SFC) 处理
def online_sfc_processing(G, nodes, links, budget, sfc_queue, stop_event, defer_rate, vnf_writer):
    time_limit = 50  # 处理时间设为30秒
    start_time = time.time()
    successful_sfc_count = 0  # 成功实现的SFC数量
    time_slot = 0  # 用于记录当前的时隙
    total_R_q = 0
    total_object = 0
    fail_sfc_count = 0
    total_cost = 0
    running_sfcs = []  # 用于跟踪运行中的SFC及其结束时间

    while not stop_event.is_set():
        current_time = time.time()
        if successful_sfc_count >= 50:
            print(f"已成功部署50个SFC，停止实验")
            stop_event.set()  # 通知生成线程停止
            remaining_sfc_count = sfc_queue.qsize()  # 获取队列 sfc_queue 中当前剩余的 SFC 任务数量

            # 计算接收率 = 成功实现的SFC数量 / (成功实现的SFC数量 + 队列中剩余的SFC数量)
            total_processed_sfc = successful_sfc_count + remaining_sfc_count + fail_sfc_count
            receive_rate = successful_sfc_count / total_processed_sfc if total_processed_sfc > 0 else 0
            vnf_writer.writerow([successful_sfc_count, receive_rate, total_R_q, total_cost, total_object])
            print("Time limit reached, stopping the processing of SFCs.")
            break


        # 如果超过预设的运行时间则停止
        if current_time - start_time >= time_limit:
            remaining_sfc_count = sfc_queue.qsize()   # 获取队列 sfc_queue 中当前剩余的 SFC 任务数量

            # 计算接收率 = 成功实现的SFC数量 / (成功实现的SFC数量 + 队列中剩余的SFC数量)
            total_processed_sfc = successful_sfc_count + remaining_sfc_count + fail_sfc_count
            receive_rate = successful_sfc_count / total_processed_sfc if total_processed_sfc > 0 else 0
            vnf_writer.writerow([successful_sfc_count, receive_rate, total_R_q, total_cost, total_object])
            print("Time limit reached, stopping the processing of SFCs.")
            break


        if not sfc_queue.empty():
            sfc = sfc_queue.get()  # 从队列中取出一个SFC
            # 构造字典 backup_devices
            backup_devices = {vnf.id: Optional_devices(nodes, vnf, sfc.reliability_requirement, G) for vnf in sfc.vnfs}

            print(f"Processing SFC {sfc_queue.qsize()}...")

            deployment_success, cost, total_delay, R_q, object = online_deploy_backup(nodes, links, sfc, backup_devices,
                                                                                    budget, G)

            if deployment_success:
                total_link_delay = online_link_selection(G, sfc, nodes, links)
                total_delay += total_link_delay
                total_R_q += R_q
                total_object += object
                total_cost += cost

                successful_sfc_count += 1  # 成功实现SFC计数

                    # 记录SFC的结束时间
                sfc_end_time = current_time + max(vnf.runtime for vnf in sfc.vnfs)
                running_sfcs.append((sfc, sfc_end_time))

            else:
                fail_sfc_count += 1
                print(f"SFC deployment failed due to insufficient resources.")


# 释放SFC占用的资源
def release_resources(sfc, nodes):
    """
    释放SFC占用的网络资源
    """
    for vnf in sfc.vnfs:
        for node_id in vnf.node_backup:
            node = nodes[node_id.id]
            node.compute_resources += vnf.resource_constraints  # 释放节点的计算资源
            node.vnf_backup.remove(vnf.vnf_type)  # 从备份中移除
        print(f"Resources released for VNF {vnf.id}")

# 运行实验并将结果保存到CSV文件中
def run_experiment(G, nodes, links, sfc_queue, stop_event, defer_rates, file_name='data/RA/A1/reliability/0.9999/device_R.csv'):
    # 创建CSV文件用于记录每个时隙部署的VNF数量
    with open(file_name, mode='a', newline='') as file:
        vnf_writer = csv.writer(file)
        # vnf_writer.writerow(['successful_sfc_count', 'receive_rate', 'total_R_q', 'total_cost', 'total_object'])  # 写入表头

        # 运行不同的defer_rate实验
        # for rate in defer_rates:
            # print(f"Running experiment with defer rate: {rate}")
        rate = 1
        online_sfc_processing(G, nodes, links, budget=1000, sfc_queue=sfc_queue, stop_event=stop_event, defer_rate=rate, vnf_writer=vnf_writer)

    print(f"Experiment complete. Results saved to {file_name}.")
# 初始化网络
with open("generation/data/graph.gpickle50", "rb") as f:
    G = pickle.load(f)

nodes = generate_nodes()  # network.py
links = G.edges

# 创建队列和停止事件
sfc_queue = Queue()
stop_event = threading.Event()

# 启动SFC生成线程，使用泊松分布生成SFC
lambda_rate = 10   # 泊松分布的到达率 λ=5
sfc_generator_thread = threading.Thread(target=sfc_generator_bosong, args=(sfc_queue, lambda_rate, stop_event))
sfc_generator_thread.start()

# 运行实验并将结果保存到CSV文件中
try:
    defer_rates = [0.5]
    run_experiment(G, nodes, links, sfc_queue, stop_event, defer_rates)
finally:
    stop_event.set()  # 停止生成SFC
    sfc_generator_thread.join()  # 等待生成线程结束

