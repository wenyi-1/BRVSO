import networkx as nx
import random
import pickle
import os  # 用于创建文件夹

def generate_graph_and_save_to_gpickle(num_nodes=100, probability_of_connection=0.4):
    G = nx.Graph()

    # 生成所有可能的坐标位置并进行随机化
    all_positions = [(x, y) for x in range(300) for y in range(300)]
    random.shuffle(all_positions)

    # 添加节点并设置位置属性
    for i in range(num_nodes):
        position = all_positions.pop()
        G.add_node(i, pos=position)

    # 为节点随机创建连接
    for node1 in G.nodes():
        for node2 in G.nodes():
            if node1 < node2 and random.random() < probability_of_connection:
                G.add_edge(node1, node2)

    # 为每个节点添加属性
    for node in G.nodes():
        G.nodes[node]['compute_power'] = random.randint(50, 100)  # 计算能力 (如 50~100 单位的处理能力)
        G.nodes[node]['compute_resources'] = random.randint(50, 100)  # 剩余计算资源 (剩余资源, 可部署 VNF)
        G.nodes[node]['compute_resources_total'] = G.nodes[node]['compute_resources']  # 总资源 (用于计算资源利用率)
        G.nodes[node]['reliability'] = random.uniform(0.9, 0.99)  # 可靠性 (0.9~1.0)
        G.nodes[node]['startup_cost'] = random.uniform(1, 3)  # 设备开启成本
        G.nodes[node]['full_load_cost'] = random.uniform(20, 100)  # 满载计算成本

    # 为每条边添加 delay 属性
    for node1, node2 in G.edges():
        G[node1][node2]['delay'] = random.uniform(0.5, 1)  # 链路延迟范围为0.5到1

    # 检查并创建data文件夹
    output_dir = "data"
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    # 保存图结构到 gpickle 文件
    with open(os.path.join(output_dir, "generation/data/VNF.gpickle100"), 'wb') as f:
        pickle.dump(G, f)

generate_graph_and_save_to_gpickle()
