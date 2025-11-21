from network import generate_nodes, generate_sfc, find_paths_and_sort_by_bandwidth
import math
from collections import deque
import pickle
from networkset import Network

network_instance = Network()
# 获取每个VNF的可行设备，并将设备按照x.reliability / x.unit_cost的大小顺序排序
def Optional_devices(nodes, vnf):
    available_devices = [node for node in nodes if node.compute_resources >= vnf.resource_constraints]
    sorted_devices = sorted(available_devices, key=lambda x: x.reliability / x.unit_cost)
    return sorted_devices


# 初始化参数
def initialize_variables(sfc, nodes, links):
    x = {vnf.id: {node.id: 0 for node in nodes} for vnf in sfc.vnfs}
    # y = {(link.source, link.destination): 0 for link in links}
    R_i = {vnf.id: vnf.reliability_requirement for vnf in sfc.vnfs}
    # return x, y, R_i
    return x, R_i


def calculate_function(sfc, n=None, e=None):
    return 1  # Example value, replace with actual calculation logic


def calculate_sfc_reliability(sfc, R_i):
    total_reliability = 1.0
    for vnf in sfc.vnfs:
        total_reliability *= R_i[vnf.id]
    return 1 - (1 - total_reliability)


def update_network_resources(sfc, nodes, R_q, x, R_i, n_prime, f_i_prime):
    # R_i = （1-vnf的可靠性）
    R_q = 1
    reliability = 1
    # 更新网络资源
    nodes[n_prime.id].computing_resources = nodes[n_prime.id].computing_resources - f_i_prime.resource_constraints
    nodes[n_prime.id].vnf_backup.append(f_i_prime.vnf_type)
    # 更新VNF备份情况
    f_i_prime.node_backup.append(n_prime.id)
    # sfc.vnfs[f_i_prime.id].node_backup.append(n_prime.id)
    for node in f_i_prime.node_backup:
        reliability = reliability * (1 - nodes[node].reliability)
    R_i[f_i_prime.id] = 1 - (1 - f_i_prime.reliability_requirement) * reliability
    for r_i in R_i:
        if R_q == 0:
            R_q = 1
            R_q = R_i[r_i] * R_q
        else:
            R_q = R_i[r_i] * R_q
    return R_q


def all_conditions_met(vnf, next_vnf, n, n_prime, link, x):
    return x[vnf.id][n] == 1 and x[next_vnf.id][n_prime] == 1 and link.bandwidth >= next_vnf.resource_constraints


def update_bandwidth_resources(links, y):
    for link in links:
        if y[(link.source, link.destination)] == 1 or y[(link.destination, link.source)] == 1:
            link.bandwidth -= 1

# 计算子模公式
def complex_formula(sfc, x, n, f_i_prime, nodes):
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
    # 更新参数


def optimize_backup_deployment(nodes, links, sfc, backup_devices, budget):
    x, R_i = initialize_variables(sfc, nodes, links)
    R_q = 0
    R_q_target = sfc.reliability_requirement

    while R_q < R_q_target:
        for vnf in sfc.vnfs:
            backup_devices[vnf.id] = [node for node in backup_devices[vnf.id]
                                      if vnf.resource_constraints <= node.compute_resources]
        # 找到最小的可靠性的VNF
        f_i_prime = min(sfc.vnfs, key=lambda v: R_i[v.id])

        while not backup_devices[f_i_prime.id]:
            sfc.vnfs.remove(f_i_prime)
            if not sfc.vnfs:
                break
            f_i_prime = min(sfc.vnfs, key=lambda v: R_i[v.id] if backup_devices[v.id] else float('inf'))

        if not sfc.vnfs:
            break

        n_prime = complex_formula(sfc, x[f_i_prime.id], backup_devices[f_i_prime.id], f_i_prime, nodes)

        x[f_i_prime.id][n_prime.id] = 1
        if n_prime in backup_devices[f_i_prime.id]:
            backup_devices[f_i_prime.id].remove(n_prime)
        # 更新网络资源情况 更新SFC的可靠性情况
        R_q = update_network_resources(sfc, nodes, R_q, x, R_i, n_prime, f_i_prime)
    # 链路选择
    if R_q >= R_q_target:
        link_set = []
        # for vnf, next_vnf in zip(sfc.vnfs[:-1], sfc.vnfs[1:]):
        for v, vlink in enumerate(sfc.structure):
            link_set = []
            min_delay = 999
            if v == 0:
                source_set = sfc.vnfs[vlink.source].node_backup
            else:
                source_set = [sfc.structure[v-1].link[-1]]
            des_set = sfc.vnfs[vlink.destination].node_backup
            bandwidth = vlink.bandwidth
            for s in source_set:
                for d in des_set:
                    network_instance = Network()
                    min_link = network_instance.find_best_path_by_delay(G, s, d, bandwidth)
                    link_set.append(min_link)

            for link_1 in link_set:
                delay_link = 0
                for l in link_1:
                    for i in range(len(l) - 1):
                        delay_link = delay_link+G[l[i]][l[i+1]]['delay']
                    if min_delay > delay_link:
                        min_delay = delay_link
                        vlink.link = l
            # 更新链路资源 虚拟链路部署情况
            # for i in range(len(vlink.link)-1):
            #     G[vlink.link[i]][vlink.link[i+1]]['bandwidth'] = G[vlink.link[i]][vlink.link[i+1]]['bandwidth']-bandwidth






            # if link.source in sfc.vnfs[vlink.source].node_backup and link.destination in sfc.vnfs[vlink.destination].node_backup:
            #     n = link.source
            #     n_prime = link.destination
            #     if all_conditions_met(vnf, next_vnf, n, n_prime, link, x) or all_conditions_met(vnf, next_vnf, n_prime, n, link, x):
            #         y[(link.source, link.destination)] = 1
            #         update_bandwidth_resources(links, y)


def min_bandwith(vlink, link, nodes, vnfs):
    source_set = vnfs[vlink.source].node_backup
    destination_set = vnfs[vlink.destination].node_backup
    bandwidth_set = []
    min_bandwith = 999
    for s in source_set:
        for d in destination_set:
            bandwidth = find_paths_and_sort_by_bandwidth(vlink, nodes, link, s, d)
            bandwidth_set.append(bandwidth)
    return bandwidth_set


def bfs_shortest_path(graph, src, dest):
    # 存储已访问的节点
    visited = set()
    queue = deque([(src, [src])])

    while queue:
        current_node, path = queue.popleft()

        if current_node == dest:
            return path

        for neighbor in graph[current_node]:
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append((neighbor, path + [neighbor]))

    return None  # 如果没有找到路径


# 设备和服务请求初始化
with open("generation/data/graph.gpickle250_1", "rb") as f:
    G = pickle.load(f)
nodes = generate_nodes()
links = G.edges
sfc = generate_sfc(4)

# 计算可用备选设备
backup_devices = {vnf.id: Optional_devices(nodes, vnf) for vnf in sfc.vnfs}

# Optimize backup deployment
optimize_backup_deployment(nodes, links, sfc, backup_devices, budget=1000)

# Output the generated data
# for node in nodes:
#     print(
#         f"Node {node.id}: Resources={node.computing_resources}, Cost={node.unit_cost}, Reliability={node.reliability}")
#
# for link in links:
#     print(f"Link from {link.source} to {link.destination}: Bandwidth={link.bandwidth}")
#
# print(f"SFC Reliability Requirement: {sfc.reliability_requirement}")
for vnf in sfc.vnfs:
    print(
        f"VNF {vnf.id}: backup={vnf.node_backup}, Reliability Requirement={vnf.reliability_requirement}")

# Output the deployment information
# print("\nDeployment Information:")
# for vnf_id, node_dict in deployment_info.items():
#     for node_id, deployed in node_dict.items():
#         if deployed:
#             print(f"VNF {vnf_id} is deployed on Node {node_id}")
#
# # Output the link usage information
# print("\nLink Usage Information:")
# for link, used in link_usage.items():
#     if used:
#         print(f"Link from {link[0]} to {link[1]} is used")
