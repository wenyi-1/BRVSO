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
    # 计算该VNF当前的可靠性
    reliability = 1.0
    for node in f_i_prime.node_backup:
        reliability *= (1 - node.reliability)

    # 更新该VNF的可靠性
    R_i[f_i_prime.id] = 1 - reliability

    # 重新计算整个SFC的可靠性
    R_q = 1.0
    for r in R_i.values():
        R_q *= r

    return R_q


# 在线部署备份 - 修改后支持最大备份数量
def online_deploy_backup(nodes, sfc, backup_devices, G, max_backups):
    x, R_i = initialize_variables(sfc, nodes)
    R_q = 0
    R_q_target = sfc.reliability_requirement
    total_cost = 0
    total_delay = 0
    total_max_cost = 0
    object_value = 0

    # 跟踪每个VNF已部署的备份数量
    backup_counts = {vnf.id: 0 for vnf in sfc.vnfs}

    # 当前可继续部署备份的VNF
    deployable_vnfs = [vnf for vnf in sfc.vnfs if backup_counts[vnf.id] < max_backups]

    # 部署备份直到满足可靠性或达到备份上限
    while deployable_vnfs:
    # while R_q < R_q_target and deployable_vnfs:
        # 更新每个VNF的可用设备
        for vnf in deployable_vnfs:
            backup_devices[vnf.id] = [node for node in backup_devices[vnf.id]
                                      if node.compute_resources >= vnf.resource_constraints]

        # 选择当前可靠性最低的VNF
        candidate_vnfs = [vnf for vnf in deployable_vnfs if backup_devices[vnf.id]]
        if not candidate_vnfs:
            break  # 没有可部署备份的VNF了

        f_i_prime = min(candidate_vnfs, key=lambda v: R_i[v.id])

        # 选择最优备份节点
        n_prime, _, _, _ = complex_formula(x[f_i_prime.id], backup_devices[f_i_prime.id], f_i_prime, nodes)
        if not n_prime:
            deployable_vnfs.remove(f_i_prime)
            continue

        # 计算最大成本（用于目标函数）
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

        # 将节点添加到VNF的备份节点列表
        f_i_prime.node_backup.append(n_prime)

        # 更新网络状态
        R_q = update_network_resources(sfc, nodes, R_q, x, R_i, n_prime, f_i_prime)

        # 更新备份计数
        backup_counts[f_i_prime.id] += 1

        # 如果达到最大备份数量，从可部署列表中移除
        if backup_counts[f_i_prime.id] >= max_backups:
            deployable_vnfs.remove(f_i_prime)

    # 计算目标函数值
    if R_q >= R_q_target:
        object_value = R_q * total_max_cost
        success = True
    else:
        object_value = 0
        success = False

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
        vnf.node_backup = []  # 清空备份节点列表
    print(f"Resources released for SFC {sfc.id}")


# 主实验函数 - 修改后支持最大备份数量
def run_experiment(G, nodes, defer_rates, max_backups_list, file_name='experiment_results_1.csv'):
    # 生成50条SFC
    sfc_list = [generate_sfc(random.randint(3, 8)) for _ in range(50)]
    for i, sfc in enumerate(sfc_list):
        sfc.id = i  # 给每个SFC一个唯一ID

    # 创建CSV文件
    with open(file_name, mode='w', newline='') as file:
        writer = csv.writer(file)
        writer.writerow([
            'SFC_ID', 'Max_Backups', 'Defer_Rate', 'Success', 'Total_Cost',
            'Total_Delay', 'Reliability', 'Object', 'Backups_Deployed'
        ])

        # 保存原始节点资源状态
        original_resources = {node.id: node.compute_resources for node in nodes}
        original_backups = {node.id: list(node.vnf_backup) for node in nodes}

        # 测试不同的最大备份数量和延迟率
        for max_backups in max_backups_list:
            for rate in defer_rates:
                for sfc in sfc_list:
                    # 为当前SFC准备备份设备列表
                    backup_devices = {}
                    for vnf in sfc.vnfs:
                        backup_devices[vnf.id] = Optional_devices(nodes, vnf, sfc.reliability_requirement, G)

                    # 清空备份节点状态
                    for vnf in sfc.vnfs:
                        vnf.node_backup = []

                    # 随机跳过备份部署（根据延迟率）
                    if random.random() < rate:
                        #print(f"SFC {sfc.id} skipped due to defer rate {rate}")
                        success, cost, delay, reliability, object_value = False, 0, 0, 0, 0
                        backups_deployed = 0
                    else:
                        # 部署备份
                        success, cost, delay, reliability, object_value = online_deploy_backup(
                            nodes, sfc, backup_devices, G, max_backups
                        )
                        # 计算实际部署的备份数量
                        backups_deployed = sum(len(vnf.node_backup) for vnf in sfc.vnfs)

                        # 如果部署成功，选择路径
                        if success:
                            link_delay = online_link_selection(G, sfc, nodes)
                            delay += link_delay
                            #print(
                               # f"SFC {sfc.id} deployed successfully with {backups_deployed} backups (max {max_backups})")
                        else:
                            print(
                               f"SFC {sfc.id} deployment failed (insufficient backups, max={max_backups}, R={reliability:.4f} < R_target={sfc.reliability_requirement})")

                    # 记录结果
                    writer.writerow([
                        sfc.id, max_backups, rate, int(success), cost, delay, reliability, object_value,
                        backups_deployed
                    ])

                    # 释放资源
                    # release_resources(sfc, nodes)

                    # 恢复原始资源状态
                    for node in nodes:
                        node.compute_resources = original_resources[node.id]
                        node.vnf_backup = list(original_backups[node.id])

                #print(f"Completed Max_Backups={max_backups}, Defer_Rate={rate}")

    #print(f"Experiment complete. Results saved to {file_name}.")


# 初始化网络
with open("generation/data/graph.gpickle80_1", "rb") as f:
    G = pickle.load(f)

nodes = generate_nodes()
start_time = time.time()
# 运行实验 - 测试不同的最大备份数量
defer_rates = [0]  # 延迟率
max_backups_list = [3]  # 测试的最大备份数量
run_experiment(G, nodes, defer_rates, max_backups_list)
end_time = time.time()
print(f"Total experiment time: {end_time - start_time:.2f} seconds.")