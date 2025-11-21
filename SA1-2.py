import random
import pickle
import csv
import time
import math
import threading
from queue import Queue

import numpy as np

from networkset import Network
from network import generate_nodes
from network.sfc_SA import generate_sfc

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
    sorted_devices = sorted(available_devices, key=lambda x: x.unit_cost)
    return sorted_devices

# 初始化分配变量
def initialize_variables(sfc, nodes, links):
    x = {vnf.id: {node.id: 0 for node in nodes} for vnf in sfc.vnfs}
    R_i = {vnf.id: vnf.reliability_requirement for vnf in sfc.vnfs}
    return R_i

# 更新网络资源状态 (节点和链路)
def update_network_resources(R_i, n_prime, f_i_prime):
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

def initialize_solution(sfc, nodes):
    x = {vnf.id: random.choice(Optional_devices(nodes[vnf.id], vnf, float('inf'), network_instance)) for vnf in sfc.vnfs}
    return x

def calculate_cost(solution, vnfs, G, budget):
    total_cost = sum(node.calculate_final_cost(vnf.resource_constraints) for vnf_id, node in solution.items() if node for vnf in vnfs if vnf.id == vnf_id)
    return total_cost if total_cost <= budget else float('inf')

def perturb_solution(solution, nodes, sfc):
    vnf_id = random.choice(list(solution.keys()))
    # 使用当前节点而不是重新生成
    new_node = random.choice(Optional_devices(nodes, sfc.vnfs[vnf_id], float('inf'), network_instance))
    solution[vnf_id] = new_node
    return solution

def accept_solution(current_cost, new_cost, temperature):
    if new_cost < current_cost:
        return True
    else:
        acceptance_probability = math.exp((current_cost - new_cost) / temperature)
        return random.random() < acceptance_probability

def initialize_backup(f_i_prime, nodes):
    # id = random.randint(0, len(sfc.vnfs) - 1)
    # f_i_prime = min(sfc, key=lambda v: R_i[v.id])
    x = {f_i_prime.id: random.choice(Optional_devices(nodes[f_i_prime.id], f_i_prime, float('inf'), network_instance))}
    return x, f_i_prime.id

# 在线部署备份（保持原有逻辑不变）
def simulated_annealing(backup_devices, G, sfc, nodes, links, budget, max_iterations=500, initial_temp=500, cooling_rate=0.9):
    all_cost_1 = 0
    all_cost_2 = 0
    R_q = 0
    R_1 = 0
    most_cost = 0
    R_i = initialize_variables(sfc, nodes, links)
    sub_sfc = sfc.vnfs
    vnf_number = 0
    for i in backup_devices:
        if not backup_devices[i]:
            return (False, float('inf'), float('inf'),float('inf'))


   #  current_solution = initialize_solution(sfc, backup_devices)
   #  current_cost = calculate_cost(current_solution, sfc.vnfs, G, budget)  # 传递 VNF 列表
   #  best_solution = current_solution
   #  best_cost = current_cost
    max_cost = max(nodes, key=lambda n: n.unit_cost)
    max_cost = max_cost.unit_cost
    max_all_cost_1 = 0
    max_all_cost_2 = 0
    temperature_1 = initial_temp
    temperature_2 = initial_temp

   #
   #  for iteration in range(max_iterations):
   #      new_solution = perturb_solution(current_solution.copy(), nodes, sfc)
   #      new_cost = calculate_cost(new_solution, sfc.vnfs, G, budget)  # 传递 VNF 列表
   #
   #      if accept_solution(current_cost, new_cost, temperature_1):
   #         current_solution = new_solution
   #         current_cost = new_cost
   #
   #      if current_cost < best_cost:
   #          best_solution = current_solution
   #          best_cost = current_cost
   #      temperature_1 *= cooling_rate
   #  all_cost_1 = all_cost_1 + best_cost
   # # ax_all_cost_1 = max_cost*len(sfc.vnfs) - all_cost_1
   #  for i, vnf_id in enumerate(best_solution):
   #      node = best_solution[vnf_id]  # 获取对应的节点对象
   #      node.compute_resources = node.compute_resources - sfc.vnfs[i].resource_constraints
   #      backup_devices[i].remove(node)
   #      sfc.vnfs[i].node_backup.append(node)
   #      max_all_cost_1 += (max_cost-node.unit_cost) * sfc.vnfs[i].resource_constraints
   #      vnf_number += 1
   #      R_q = update_network_resources(R_i, node, sfc.vnfs[i])

    # 备份算法
    # for vnf in sfc.vnfs:
    #     # 更新部署结果
    #    vnf.node_backup.append(best_solution[vnf.id].id)
    #    R_q *= 1- (1-best_solution[vnf.id].reliability) * (1-vnf.reliability_requirement)
    while R_q < sfc.reliability_requirement:
        for vnf in sfc.vnfs:
            # 选择符合资源和时延约束的设备
            backup_devices[vnf.id] = [node for node in backup_devices[vnf.id]
                                      if vnf.resource_constraints <= node.compute_resources]

        # R_q = 1

        # f_i_prime = min(sfc.vnfs, key=lambda v: R_i[v.id])
        f_i_prime = min(sub_sfc, key=lambda v: R_i[v.id])
        while not backup_devices[f_i_prime.id]:
            sub_sfc.remove(f_i_prime)
            if not sub_sfc:
                return (False, float('inf'), float('inf'), float('inf'))
            f_i_prime = min(sub_sfc, key=lambda v: R_i[v.id] if backup_devices[v.id] else float('inf'))

        if not sub_sfc:
            return (False, float('inf'), float('inf'), float('inf'))


        current_solution, id_1 = initialize_backup(f_i_prime, backup_devices)
        current_cost = current_solution[f_i_prime.id].unit_cost * f_i_prime.resource_constraints  # 传递 VNF 列表
        best_solution = current_solution
        best_cost = current_cost
        # vnf = sfc.vnfs[f_i_prime.id]
        # 计算加入进来新的备份之后的可靠性

        for iteration in range(max_iterations):
            new_solution, id_2 = initialize_backup(f_i_prime, backup_devices)
            new_cost = new_solution[f_i_prime.id].unit_cost * f_i_prime.resource_constraints
            # 传递 VNF 列表

            if accept_solution(current_cost, new_cost, temperature_2):
                current_solution = new_solution
                current_cost = new_cost
                # vnf_1 = sfc.vnfs[id_2]

            if current_cost < best_cost:
                best_solution = current_solution
                best_cost = current_cost
                # vnf = sfc.vnfs[id_2]
            temperature_2 *= cooling_rate

        # for i, vnf_id in enumerate(best_solution):
        node = best_solution[f_i_prime.id]  # 获取对应的节点对象
        backup_devices[f_i_prime.id].remove(node)
        # vnf.node_backup.append(best_solution[vnf.id])
        all_cost_2 += best_cost
        max_all_cost_2 += (max_cost-node.unit_cost) * f_i_prime.resource_constraints

        # for vnf in sfc.vnfs:
        #     for node in vnf.node_backup:
        #         R_1 *= (1 - nodes[node].reliability)
        # # 更新部署结果
        #     R_q *= 1 - R_1 * (1 - vnf.reliability_requirement)
        R_q = update_network_resources(R_i, node, f_i_prime)
        vnf_number += 1
    most_cost += max_all_cost_2
    object = R_q * most_cost
    return R_q >= sfc.reliability_requirement, all_cost_1+all_cost_2, object, vnf_number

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
            sfc = generate_sfc(random.randint(4, 6))  # 假设 SFC 有 3-5 个 VNF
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
def online_sfc_processing(G, nodes, links, budget, sfc_queue, stop_event, defer_rate, csv_writer):
    max_sfc_count = 80  # 设置最大生成SFC的数量为30条
    sfc_counter = 0  # 计数已生成的SFC数量
    total_cost = 0  # 用于保存所有SFC的总效用
    successful_sfc_count = 0
    total_vnf_number = 0
    start_time = time.time()*1000
    running_sfcs = []

    # while not stop_event.is_set() and sfc_counter < max_sfc_count:
    #     if sfc_counter >= max_sfc_count:
    #         print("Reached maximum SFC generation count, stopping the processing.")
    #         break

    # if not sfc_queue.empty():
    while True:
        current_time = time.time() * 1000
        for sfc, end_time in list(running_sfcs):  # 使用list复制一份，避免在遍历时修改原列表
            if current_time >= end_time:
                release_resources(sfc, nodes)
                running_sfcs.remove((sfc, end_time))
                print(f"SFC {sfc.vnfs[0].id} has finished its runtime and resources have been released.")
        # sfc = sfc_queue.get()  # 从队列中取出一个SFC
        sfc = generate_sfc(random.randint(3, 6))
        backup_devices = {vnf.id: Optional_devices(nodes, vnf, sfc.reliability_requirement, G) for vnf in sfc.vnfs}

        print(f"Processing SFC {sfc_counter + 1} out of {max_sfc_count}...")

        deployment_success, cost,  object, vnf_number = simulated_annealing(backup_devices, G, sfc, nodes, links, budget=1000)
        # total_utility_all += total_utility  # 累加效用增益

        if deployment_success:
            print(f"SFC {sfc_counter + 1} deployed successfully with total utility {total_cost}.")
            successful_sfc_count += 1
            total_cost += cost
            total_vnf_number += vnf_number

            sfc_end_time = current_time + max(vnf.runtime for vnf in sfc.vnfs)
            running_sfcs.append((sfc, sfc_end_time))

        sfc_counter += 1  # 增加计数

        # 将每次实验的总效用写入CSV文件
        if sfc_counter == 500:
            end_time = time.time()*1000
            total_runtime = end_time - start_time
            csv_writer.writerow([defer_rate, successful_sfc_count, total_cost, total_vnf_number, total_runtime])
            print(f"Total SFCs processed: {sfc_counter}")
            break


# 释放SFC占用的资源
def release_resources(sfc, nodes):
    """
    释放SFC占用的网络资源
    """
    for vnf in sfc.vnfs:
        for node in vnf.node_backup:
            # node = nodes[node_id]
            node.compute_resources += vnf.resource_constraints  # 释放节点的计算资源
            node.vnf_backup.remove(vnf.vnf_type)  # 从备份中移除
        print(f"Resources released for VNF {vnf.id}")

# 运行实验并将结果保存到CSV文件中
def run_experiment(G, nodes, links, sfc_queue, stop_event, defer_rates, file_name='data\RA\SA\sfc30.csv'):
    # 创建CSV文件用于记录实验结果
    with open(file_name, mode='a', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(['Defer Rate', 'Successful SFC Count', 'Total cost', 'total_vnf_number', 'total_runtime'])  # 写入表头

        # 运行不同的defer_rate实验
        for rate in defer_rates:
            print(f"Running experiment with defer rate: {rate}")
            online_sfc_processing(G, nodes, links, budget=1000, sfc_queue=sfc_queue, stop_event=stop_event, defer_rate=rate, csv_writer=writer)

    print(f"Experiment complete. Results saved to {file_name}.")

# 初始化网络
with open("generation/data/graph60.gpickle", "rb") as f:
    G = pickle.load(f)

nodes = generate_nodes()
links = G.edges

# 创建队列和停止事件
sfc_queue = Queue()
stop_event = threading.Event()

# 启动SFC生成线程，使用泊松分布生成SFC
lambda_rate = 0.7   # 泊松分布的到达率 λ=5
sfc_generator_thread = threading.Thread(target=sfc_generator_bosong, args=(sfc_queue, lambda_rate, stop_event))
sfc_generator_thread.start()

# 运行实验并将结果保存到CSV文件中
try:
    defer_rates = [0.5]
    run_experiment(G, nodes, links, sfc_queue, stop_event, defer_rates)
finally:
    stop_event.set()  # 停止生成SFC
    sfc_generator_thread.join()  # 等待生成线程结束

