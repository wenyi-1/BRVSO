import random
import pickle
import csv
import math
import numpy as np
from network import generate_nodes, generate_sfc  # 确保从network模块导入
import time

def find_best_path_by_delay(G, start_node, end_node):
    max_hops = 2

    def dfs(current_node, end_node, path, current_delay):
        if len(path) > max_hops + 1:
            return
        if current_node == end_node:
            valid_paths.append((path, current_delay))
            return
        for neighbor in G.neighbors(current_node.id):
            new_delay = current_delay + G[current_node.id][neighbor]['delay']
            dfs(nodes[neighbor], end_node, path + [neighbor], new_delay)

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
            processing_delay = vnf.resource_constraints / node.compute_power
            if processing_delay <= sfc_delay_constraint:
                available_devices.append(node)
    sorted_devices = sorted(available_devices, key=lambda x: x.reliability / x.unit_cost)
    return sorted_devices


# 计算子模公式
def complex_formula(x, n, f_i_prime, nodes):
    max_cost = max(nodes, key=lambda n: n.unit_cost).unit_cost
    max_node = 0
    max_formula = 0
    utility = 0
    cost_utility = 0

    for vnf_backup in n:
        if f_i_prime.node_backup:
            product_part_1_1 = 1
            product_part_2_1 = 0
            for backup in f_i_prime.node_backup:
                product_part_1_1 *= (1 - backup.reliability)
                product_part_2_1 += (max_cost + 0.00000001 - backup.unit_cost) * f_i_prime.resource_constraints

            product_part_1_2 = product_part_1_1 * (1 - vnf_backup.reliability) * (1 - f_i_prime.reliability_requirement)
            product_part_2_2 = (max_cost - vnf_backup.unit_cost) * f_i_prime.resource_constraints

            if product_part_2_1 == 0:
                product_1 = math.log(1 - product_part_1_2)
                product_2 = math.log(1 + product_part_2_2)
            else:
                product_1 = math.log((1 - product_part_1_2) / (1 - product_part_1_1))
                product_2 = math.log(1 + (product_part_2_2 / product_part_2_1))
        else:
            product_part_1_2 = (1 - f_i_prime.reliability_requirement) * (1 - vnf_backup.reliability)
            product_part_2_2 = (max_cost - vnf_backup.unit_cost) * f_i_prime.resource_constraints
            product_1 = math.log(1 - product_part_1_2)
            product_2 = math.log(1 + product_part_2_2)

        product = product_1 + product_2
        if product > max_formula:
            max_formula = product
            max_node = vnf_backup
            utility = product_1
            cost_utility = product_2
    return max_node, max_formula, utility, cost_utility


# 初始化分配变量
def initialize_variables(sfc, nodes):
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

    for r_i in R_i.values():
        R_q *= r_i

    return R_q


# 在线部署备份
def online_deploy_backup(nodes, sfc, backup_devices, G):
    x, R_i = initialize_variables(sfc, nodes)
    R_q = 0
    R_q_target = sfc.reliability_requirement
    total_cost = 0
    total_delay = 0
    total_max_cost = 0
    object_value = 0
    sub_sfc = sfc.vnfs.copy()

    while R_q < R_q_target and sub_sfc:
        # 更新可用设备
        for vnf in sub_sfc:
            backup_devices[vnf.id] = [node for node in backup_devices[vnf.id]
                                      if node.compute_resources >= vnf.resource_constraints]

        # 选择最小可靠性的VNF
        f_i_prime = min(sub_sfc, key=lambda v: R_i[v.id])

        # 如果没有可用设备，则跳过
        if not backup_devices[f_i_prime.id]:
            sub_sfc.remove(f_i_prime)
            continue

        # 选择设备
        n_prime, _, _, _ = complex_formula(x[f_i_prime.id], backup_devices[f_i_prime.id], f_i_prime, nodes)
        if not n_prime:
            sub_sfc.remove(f_i_prime)
            continue

        max_cost = max(nodes, key=lambda n: n.unit_cost).unit_cost

        # 更新时延和成本
        processing_delay = f_i_prime.resource_constraints / n_prime.compute_power
        total_delay += processing_delay
        node_cost = n_prime.unit_cost * f_i_prime.resource_constraints
        total_cost += node_cost

        # 更新资源
        n_prime.compute_resources -= f_i_prime.resource_constraints
        total_max_cost += (max_cost - n_prime.unit_cost) * f_i_prime.resource_constraints
        x[f_i_prime.id][n_prime.id] = 1
        backup_devices[f_i_prime.id].remove(n_prime)

        # 更新网络状态
        R_q = update_network_resources(sfc, nodes, R_q, x, R_i, n_prime, f_i_prime)

    object_value = R_q * total_max_cost if R_q >= R_q_target else 0
    success = R_q >= R_q_target
    return success, total_cost, total_delay, R_q, object_value


# 实时路径选择和链路更新
def online_link_selection(G, sfc, nodes):
    total_link_delay = 0

    for vlink in sfc.structure:
        if vlink.source >= len(sfc.vnfs) or vlink.destination >= len(sfc.vnfs):
            continue

        source_set = sfc.vnfs[vlink.source].node_backup
        des_set = sfc.vnfs[vlink.destination].node_backup
        best_delay = float('inf')
        best_path = []

        for s_node in source_set:
            for d_node in des_set:
                path, delay = find_best_path_by_delay(G, s_node, d_node)
                if delay < best_delay:
                    best_delay = delay
                    best_path = path

        vlink.link = best_path
        total_link_delay += best_delay

    return total_link_delay


# 释放SFC占用的资源
def release_resources(sfc, nodes):
    for vnf in sfc.vnfs:
        for node in vnf.node_backup:
            node.compute_resources += vnf.resource_constraints
            if vnf.vnf_type in node.vnf_backup:
                node.vnf_backup.remove(vnf.vnf_type)
        vnf.node_backup = []
    print(f"Resources released for SFC {sfc.id}")


# 主实验函数
def run_experiment(G, nodes, defer_rates, file_name='experiment_results.csv'):
    # 生成50条SFC
    sfc_list = [generate_sfc(random.randint(3, 6)) for _ in range(50)]
    for i, sfc in enumerate(sfc_list):
        sfc.id = i  # 给每个SFC一个唯一ID

    # 创建CSV文件
    with open(file_name, mode='w', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(['SFC_ID', 'Defer_Rate', 'Success', 'Total_Cost', 'Total_Delay', 'Reliability', 'Object'])

        # 保存原始节点资源状态
        original_resources = {node.id: node.compute_resources for node in nodes}
        original_backups = {node.id: list(node.vnf_backup) for node in nodes}

        for rate in defer_rates:
            successful_count = 0
            total_cost = 0
            total_delay = 0
            total_reliability = 0
            total_object = 0

            for sfc in sfc_list:
                # 为当前SFC准备备份设备列表
                backup_devices = {}
                for vnf in sfc.vnfs:
                    backup_devices[vnf.id] = Optional_devices(nodes, vnf, sfc.reliability_requirement, G)

                # 随机跳过备份
                if random.random() < rate:
                    success, cost, delay, reliability, object_value = False, 0, 0, 0, 0
                else:
                    # 部署备份
                    success, cost, delay, reliability, object_value = online_deploy_backup(nodes, sfc, backup_devices,
                                                                                           G)

                    # 如果部署成功，选择路径
                    if success:
                        link_delay = online_link_selection(G, sfc, nodes)
                        delay += link_delay

                # 记录结果
                writer.writerow([
                    sfc.id, rate, success, cost, delay, reliability, object_value
                ])

                # 统计信息
                if success:
                    successful_count += 1
                    total_cost += cost
                    total_delay += delay
                    total_reliability += reliability
                    total_object += object_value

                # 释放资源以便下一个SFC
                # release_resources(sfc, nodes)

                # 恢复原始资源状态
                for node in nodes:
                    node.compute_resources = original_resources[node.id]
                    node.vnf_backup = list(original_backups[node.id])

            print(f"Defer Rate {rate}: {successful_count}/50 SFCs deployed successfully.")

    print(f"Experiment complete. Results saved to {file_name}.")


# 初始化网络
with open("generation/data/graph.gpickle80_1", "rb") as f:
    G = pickle.load(f)

nodes = generate_nodes()

start_time = time.time()

# 记录结束时间并打印总耗时

# 运行实验
defer_rates = [0]  # 可以测试不同的延迟率
run_experiment(G, nodes, defer_rates)

end_time = time.time()
print(f"Total experiment time: {end_time - start_time:.2f} seconds.")