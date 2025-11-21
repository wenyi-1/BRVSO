import random
import pickle


class Node:
    def __init__(self, id, compute_resources, compute_resources_total, compute_power, startup_cost, full_load_cost,
                 reliability, vnf_backup,unit_cost):
        self.id = id
        self.compute_resources = compute_resources  # 剩余可用资源
        self.compute_resources_total = compute_resources_total  # 总的计算资源
        self.compute_power = compute_power  # 节点的处理能力
        self.startup_cost = startup_cost  # 设备开启成本
        self.full_load_cost = full_load_cost  # 满载计算成本
        self.reliability = reliability
        self.vnf_backup = vnf_backup
        self.unit_cost = unit_cost

    def calculate_final_cost(self, vnf_resource):
        """根据设备开启成本、资源利用率和满载计算成本，计算最终计算成本"""
        # 计算资源利用率
        resource_utilization = vnf_resource / self.compute_resources_total

        # 计算最终成本
        # final_cost = self.startup_cost + resource_utilization * (self.full_load_cost - self.startup_cost)
        final_cost = self.unit_cost * vnf_resource
        return final_cost


class Link:
    def __init__(self, source, destination, bandwidth, unit_cost_bandwidth, Vlink):
        self.source = source
        self.Vlink = Vlink
        self.destination = destination
        self.bandwidth = bandwidth
        self.unit_cost_bandwidth = unit_cost_bandwidth


def generate_nodes():
    with open("generation/data/graph.gpickle80_1", "rb") as f:
        G = pickle.load(f)
    nodes = []
    for i in G.nodes:
        compute_resources = G.nodes[i]['compute_resources']  # 剩余可用资源
        compute_resources_total = G.nodes[i]['compute_resources_total']  # 总资源
        compute_power = G.nodes[i]['compute_power']  # 计算能力
        startup_cost = G.nodes[i]['startup_cost']  # 设备开启成本
        full_load_cost = G.nodes[i]['full_load_cost']  # 满载计算成本
        reliability = G.nodes[i]['reliability']
        unit_cost = startup_cost
        vnf_backup = []

        nodes.append(Node(id=i, compute_resources=compute_resources, compute_resources_total=compute_resources_total,
                          compute_power=compute_power, startup_cost=startup_cost,
                          full_load_cost=full_load_cost, reliability=reliability,
                          vnf_backup=vnf_backup, unit_cost=unit_cost))
    return nodes


def generate_links(nodes):
    with open("generation/data/graph.gpickle80_1", "rb") as f:
        G = pickle.load(f)
    links = []
    node_ids = [node.id for node in nodes]
    seen_pairs = set()  # 集合（set）是一种数据结构，里面的元素是唯一的，没有重复项。

    for source in node_ids:
        for destination in node_ids:
            if source < destination and (source, destination) not in seen_pairs:
                if random.random() < 0.35:
                    bandwidth = random.randint(100, 1000)
                    unit_cost_bandwidth = random.randint(5, 10)
                    Vlink = []
                    links.append(Link(source=source, destination=destination, bandwidth=bandwidth,
                                      unit_cost_bandwidth=unit_cost_bandwidth, Vlink=Vlink))
                    seen_pairs.add((source, destination))
                    seen_pairs.add((destination, source))  # 标记（source, destination）和（destination, source）为已见
    return links


def find_all_paths(graph, start, end, links, vlink, path=None, paths=None):
    if path is None:
        path = []
    if paths is None:
        paths = []

    # 将当前节点加入路径
    path = path + [start]

    # 如果当前节点是目标节点，记录路径
    if start == end:
        paths.append(path)
        return paths

    # 遍历从 start 节点出发的所有链路
    for link in graph[start]:
        node = link.destination if link.source == start else link.source

        # 确保贷款约束（带宽限制）满足要求，并避免重复访问节点
        if node not in path and link.bandwidth >= vlink.bandwidth:
            find_all_paths(graph, node, end, links, vlink, path, paths)

    return paths



def min_path_bandwidth(path, links):
    min_bandwidth = float('inf')
    for i in range(len(path) - 1):
        for link in links:
            if (link.source == path[i] and link.destination == path[i + 1]) or (
                    link.destination == path[i] and link.source == path[i + 1]):
                min_bandwidth = min(min_bandwidth, link.bandwidth)
                break
    return min_bandwidth


def path_bandwidth(path, links):
    if len(path) < 2:
        return 0
    min_path_bandwidth = 0
    min_bandwidth = float('inf')
    for i in range(len(path) - 1):
        for link in links:
            if (link.source == path[i] and link.destination == path[i + 1]) or (
                    link.destination == path[i] and link.source == path[i + 1]):
                min_bandwidth = min(min_bandwidth, link.bandwidth)
                break
        min_path_bandwidth += min_bandwidth
    return min_path_bandwidth


def find_paths_and_sort_by_bandwidth(vlink, nodes, links, start, end):
    graph = {node.id: [] for node in nodes}
    # 找到每个节点相连的链路
    for link in links:
        graph[link.source].append(link)
        graph[link.destination].append(link)

    # 找到所有路径
    all_paths = find_all_paths(graph, start, end, links, vlink)

    # 计算每条路径的最小带宽
    paths_with_bandwidth = [(path, path_bandwidth(path, links)) for path in all_paths]

    # 按照带宽从小到大排序
    paths_with_bandwidth.sort(key=lambda x: x[1])

    return paths_with_bandwidth
