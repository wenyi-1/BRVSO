import networkx as nx
import random
import pickle


def generate_graph_and_save_to_gpickle(num_nodes=80, probability_of_connection=0.5):
    G = nx.Graph()

    all_positions = [(x, y) for x in range(300) for y in range(300)]
    random.shuffle(all_positions)

    for i in range(num_nodes):
        position = all_positions.pop()
        G.add_node(i, pos=position)

    for node1 in G.nodes():
        for node2 in G.nodes():
            if node1 < node2 and random.random() < probability_of_connection:
                G.add_edge(node1, node2)

    # 为每个节点添加cpu、memory、bandwidth属性
    for node in G.nodes():
        unit_cost = random.randint(1, 5)  # 假设带宽的随机值范围为3到30
        G.nodes[node]['unit_cost'] = unit_cost

        # 根据成本设置可靠性
        if unit_cost <= 3:
            reliability = random.uniform(0.9, 0.99)
        else:
            reliability = random.uniform(0.99, 0.99)  # 成本越高，可靠性越高
        G.nodes[node]['reliability'] = min(reliability, 0.999)  # 最大不超过0.9
        #G.nodes[node]['reliability'] = random.uniform(0.9, 0.99)
        G.nodes[node]['compute_resources'] = random.randint(50, 100)  # 假设CPU的随机值范围为50到80
        G.nodes[node]['compute_power'] = random.randint(50, 100)  # 计算能力 (如 50~100 单位的处理能力)
        G.nodes[node]['startup_cost'] = random.uniform(1, 3)  # 设备开启成本
        G.nodes[node]['full_load_cost'] = random.uniform(20, 100)  # 满载计算成本
        G.nodes[node]['compute_resources_total'] = G.nodes[node]['compute_resources']  # 总资源 (用于计算资源利用率)


    # 为每条边添加delay属性
    for node1, node2 in G.edges():
        G[node1][node2]['bandwidth'] = random.uniform(80, 100)  # 假设带宽的随机值范围为50到100
        G[node1][node2]['delay'] = random.uniform(0.5, 1)  # 假设延迟的随机值范围为0.5到1

    with open("../generation/data/graph.gpickle80_1", "wb") as f:
        pickle.dump(G, f)


generate_graph_and_save_to_gpickle()

# 重新加载这个图，你可以使用read_gpickle函数：
# G_loaded = nx.read_gpickle("graph.gpickle")
