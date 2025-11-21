import networkx as nx
import random
import pickle

def generate_graph_and_save_to_gpickle(num_nodes=80, probability_of_connection=0.4):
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
        G.nodes[node]['cpu'] = random.randint(50, 80)  # 假设CPU的随机值范围为1到16核
        G.nodes[node]['reliability'] = random.uniform(0.99, 0.999)  # 假设内存的随机值范围为1到128GB
        G.nodes[node]['unit_cost'] = random.randint(1, 5)  # 假设带宽的随机值范围为1到1000Mbps

    # 为每条边添加delay属性
    for node1, node2 in G.edges():
        G[node1][node2]['bandwidth'] = random.uniform(50, 100)  # 假设延迟的随机值范围为0.1到50ms
        G[node1][node2]['delay'] = random.uniform(0.5, 1)  # 假设延迟的随机值范围为0.1到50ms


    with open("../generation/data/graph80_VNF.gpickle", "wb") as f:
        pickle.dump(G, f)

generate_graph_and_save_to_gpickle()

# 重新加载这个图，你可以使用read_gpickle函数：
# G_loaded = nx.read_gpickle("graph.gpickle")
