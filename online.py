import random
import pickle
import csv
import time
import math
from networkset import Network
from network import generate_nodes, generate_sfc, find_paths_and_sort_by_bandwidth

network_instance = Network()

# 初始化SFC的可行设备并按可靠性/成本排序
def Optional_devices(nodes, vnf, sfc_delay_constraint, G):
    available_devices = []

    for node in nodes:
        if node.compute_resources >= vnf.resource_constraints:
            # 计算VNF在该节点上的处理时延
            processing_delay = vnf.resource_constraints / node.compute_power  # 使用compute_power计算处理时延
            # 检查是否满足SFC的时延约束
            if processing_delay <= sfc_delay_constraint:
                available_devices.append(node)

    # 按照单位成本/可靠性排序

    sorted_devices = sorted(available_devices, key=lambda x: x.reliability / x.unit_cost)
    return sorted_devices

# 计算子模公式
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
    # 检查该VNF是否有备份

    if f_i_prime.node_backup:
        product_part_1_1 = 1
        for backup in f_i_prime.node_backup:
            product_part_1_1 = product_part_1_1 * (1 - nodes[backup].reliability)
            product_part_1_1 = product_part_1_1 * (1 - f_i_prime.reliability_requirement)
            product_part_2_1 = product_part_2_1 + (max_cost - nodes[backup].unit_cost) * f_i_prime.resource_constraints
    for vnf_backup in n:  # 可行的备份节点
        if x[vnf_backup.id] == 0:
            if f_i_prime.node_backup:
                product_part_1_2 = (1 - f_i_prime.reliability_requirement) * (1 - vnf_backup.reliability)
                product_part_2_2 = (max_cost - vnf_backup.unit_cost) * f_i_prime.resource_constraints
                product = math.log((1 - product_part_1_1 * product_part_1_2) / (1 - product_part_1_1)) + math.log(
                    1 + product_part_2_2 / product_part_2_1)

            else:
                product_part_1_2 = (1 - f_i_prime.reliability_requirement) * (1 - vnf_backup.reliability)
                product_part_2_2 = (max_cost - vnf_backup.unit_cost) * f_i_prime.resource_constraints
                product = math.log((1 - product_part_1_2) / (1 - product_part_1_1)) + math.log(1 + product_part_2_2)
        if product > max_formula:
            max_formula = product
            max_node = vnf_backup
    return max_node

# 初始化分配变量
def initialize_variables(sfc, nodes, links):
    x = {vnf.id: {node.id: 0 for node in nodes} for vnf in sfc.vnfs}
    R_i = {vnf.id: vnf.reliability_requirement for vnf in sfc.vnfs}
    return x, R_i

# 更新网络资源状态 (节点和链路)
def update_network_resources(sfc, nodes, R_q, x, R_i, n_prime, f_i_prime):
    R_q = 1
    reliability = 1
    n_prime.compute_resources -= f_i_prime.resource_constraints  # 减少节点的可用计算资源
    n_prime.vnf_backup.append(f_i_prime.vnf_type)
    f_i_prime.node_backup.append(n_prime.id)

    # 更新单位成本（根据当前资源利用率重新计算）
    # n_prime.unit_cost = n_prime.calculate_final_cost(n_prime.compute_resources)

    for node in f_i_prime.node_backup:
        reliability *= (1 - nodes[node].reliability)
    R_i[f_i_prime.id] = 1 - (1 - f_i_prime.reliability_requirement) * reliability

    for r_i in R_i:
        R_q *= R_i[r_i]
    return R_q

# 在线实时选择路径，最小化时延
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

# 在线部署备份
def online_deploy_backup(nodes, links, sfc, backup_devices, budget, G):
    x, R_i = initialize_variables(sfc, nodes, links)
    R_q = 0
    R_q_target = sfc.reliability_requirement
    total_cost = 0
    total_delay = 0

    while R_q < R_q_target:
        for vnf in sfc.vnfs:
            # 选择符合资源和时延约束的设备
            backup_devices[vnf.id] = [node for node in backup_devices[vnf.id]
                                      if vnf.resource_constraints <= node.compute_resources]

        f_i_prime = min(sfc.vnfs, key=lambda v: R_i[v.id])
        if not backup_devices[f_i_prime.id]:
            sfc.vnfs.remove(f_i_prime)
            if not sfc.vnfs:
                break
            continue

        # 选择设备并计算时延和成本
        n_prime = complex_formula(x[f_i_prime.id], backup_devices[f_i_prime.id], f_i_prime, nodes)
        # prime, processing_delay = backup_devices[f_i_prime.id]  # 获取第一个满足条件的设备

        total_delay += f_i_prime.resource_constraints/n_prime.compute_power  # 加上处理时延
        # 重新计算节点的单位成本，并加入到总成本中
        node_final_cost = n_prime.calculate_final_cost(f_i_prime.resource_constraints)
        total_cost += node_final_cost

        # 更新节点的计算资源
        n_prime.compute_resources -= f_i_prime.resource_constraints

        x[f_i_prime.id][n_prime.id] = 1
        backup_devices[f_i_prime.id].remove(n_prime)

        # 更新网络资源（包括更新单位成本）
        R_q = update_network_resources(sfc, nodes, R_q, x, R_i, n_prime, f_i_prime)

    return R_q >= R_q_target, total_cost, total_delay, R_q  # 返回R_q（SFC的最终可靠性）


# 实时路径选择和链路更新
# 实时路径选择和链路更新
def online_link_selection(G, sfc, nodes, links):
    total_link_delay = 0
    for v, vlink in enumerate(sfc.structure):
        min_delay = float('inf')
        link_set = []

        if v == 0:
            source_set = sfc.vnfs[vlink.source].node_backup
        else:
            source_set = [sfc.structure[v - 1].link[-1]]

        des_set = sfc.vnfs[vlink.destination].node_backup

        for s in source_set:
            for d in des_set:
                min_link, link_delay = find_best_path_by_delay(G, s, d)
                link_set.append((min_link, link_delay))

        best_link, best_delay = min(link_set, key=lambda x: x[1])
        vlink.link = best_link
        total_link_delay += best_delay  # 累加链路时延

    return total_link_delay


    # 更新链路带宽
        # for i in range(len(best_link) - 1):
        #     G[best_link[i]][best_link[i+1]]['bandwidth'] -= bandwidth

# 在线服务功能链 (SFC) 处理
def online_sfc_processing(G, nodes, links, budget):
    time_limit = 30  # 处理时间设为30秒
    start_time = time.time()
    sfc_counter = 0
    failed_attempts = 0
    max_failed_attempts = 10

    with open('sfc_deployment_results.csv', mode='w', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(['SFC_ID', 'Backup_Nodes', 'Link_Path', 'Deployment_Status', 'Failure_Reason', 'Total_Cost', 'Total_Reliability'])

        while True:
            current_time = time.time()
            if current_time - start_time >= time_limit:
                print("Time limit reached, stopping the processing of SFCs.")
                break

            sfc = generate_sfc(random.randint(3, 5))
            backup_devices = {vnf.id: Optional_devices(nodes, vnf, sfc.reliability_requirement, G) for vnf in sfc.vnfs}

            print(f"Processing SFC {sfc_counter}...")

            # 在线部署备份
            deployment_success, total_cost, total_delay, R_q = online_deploy_backup(nodes, links, sfc, backup_devices, budget, G)

            if deployment_success:
                # 链路选择，计算总链路时延
                total_link_delay = online_link_selection(G, sfc, nodes, links)
                total_delay += total_link_delay

                if total_delay <= sfc.delay_constraint:
                    print(f"SFC {sfc_counter} deployed successfully with total delay {total_delay}.")

                    backup_nodes = {vnf.id: vnf.node_backup for vnf in sfc.vnfs}
                    link_paths = {vlink.source: vlink.link for vlink in sfc.structure}

                    # 输出成功部署的SFC，包括总成本和最终可靠性
                    writer.writerow([sfc_counter, str(backup_nodes), str(link_paths), 'Success', '', total_cost, R_q])

                else:
                    print(f"SFC {sfc_counter} deployment failed due to time constraint.")
                    writer.writerow([sfc_counter, '', '', 'Failed', 'Time Constraint', total_cost, R_q])

            else:
                print(f"SFC {sfc_counter} deployment failed due to insufficient resources.")
                writer.writerow([sfc_counter, '', '', 'Failed', 'Insufficient resources', '', ''])

            sfc_counter += 1
            if failed_attempts >= max_failed_attempts:
                print("Stopping due to too many failed attempts.")
                break

    print(f"Processed {sfc_counter} SFC requests within the time limit.")


# 初始化网络
with open("generation/data/graph1.gpickle", "rb") as f:
    G = pickle.load(f)

nodes = generate_nodes()
links = G.edges

# 在线处理SFC请求
online_sfc_processing(G, nodes, links, budget=1000)
