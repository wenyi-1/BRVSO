import networkx as nx


class Network:
    def __init__(self):
        self.nodes = None

    def calculate_delay_for_path(self, G, path):
        """计算给定路径上的总时延，包括链路时延和节点处理时延"""
        total_delay = 0
        # 计算链路时延
        for i in range(len(path) - 1):
            total_delay += G[path[i]][path[i + 1]]['delay']
        return total_delay

    def calculate_processing_delay(self, G, node_id, vnf_resource):
        """根据节点的计算能力，计算VNF部署的处理时延"""
        compute_power = G.nodes[node_id]['compute_power']
        processing_delay = vnf_resource / compute_power  # 处理时延 = VNF资源需求 / 节点计算能力
        return processing_delay

    def calculate_final_cost(self, G, node_id, vnf_resource):
        """根据设备开启成本、资源利用率和满载计算成本，计算最终计算成本"""
        startup_cost = G.nodes[node_id]['startup_cost']
        full_load_cost = G.nodes[node_id]['full_load_cost']
        total_resources = G.nodes[node_id]['compute_resources_total']

        # 计算资源利用率
        resource_utilization = vnf_resource / total_resources

        # 计算最终成本
        # final_cost = startup_cost + resource_utilization * (full_load_cost - startup_cost)
        final_cost = startup_cost * resource_utilization
        return final_cost

    def find_best_path_by_delay(self, G, start_node, end_node, vnf_resource, bandwidth_constraint=None):
        """查找从start_node到end_node的最佳路径，考虑链路时延和节点处理时延"""
        max_hops = 2

        def dfs(current_node, end_node, path, current_delay):
            if len(path) > max_hops + 1:  # +1 因为路径包含起点
                return
            if current_node == end_node:
                # 对路径上的每个节点计算时延，包括链路时延和处理时延
                total_delay = current_delay
                for node in path:
                    total_delay += self.calculate_processing_delay(G, node, vnf_resource)
                valid_paths.append((path, total_delay))
                return
            for neighbor in G.neighbors(current_node):
                if neighbor not in path:  # 避免循环
                    new_delay = current_delay + G[current_node][neighbor]['delay']
                    dfs(neighbor, end_node, path + [neighbor], new_delay)

        valid_paths = []
        dfs(start_node, end_node, [start_node], 0)

        while len(valid_paths) == 0:
            max_hops += 1
            valid_paths = []
            dfs(start_node, end_node, [start_node], 0)

        # 返回具有最小时延的路径
        best_path, min_delay = min(valid_paths, key=lambda x: x[1])
        return best_path, min_delay

    def find_all_best_path(self, G):
        """计算所有节点间的最短路径"""
        node_path = []
        all_path = []
        for node1 in G.nodes:
            for node2 in G.nodes:
                if node1 != node2:
                    node_path.append(nx.shortest_path(G, source=node1, target=node2, weight='delay'))
                else:
                    node_path.append([0])
            all_path.append(node_path)
            node_path = []
        return all_path

    def calculate_delay(self, G, a_path):
        """计算给定路径的时延"""
        delay_list = []
        for _, path in enumerate(a_path):
            if len(path) >= 1:
                total_delay = sum(G[path[i]][path[i + 1]]['delay'] for i in range(len(path) - 1))
            else:
                total_delay = 0
            delay_list.append(total_delay)
        return delay_list
