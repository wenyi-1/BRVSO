import random
import networkx as nx
import random
import pandas as pd

def generate_servers(num_servers, grid_size):
    servers = set()  # 使用集合来保存服务器位置，确保不重复

    while len(servers) < num_servers:
        x = random.randint(0, grid_size - 1)
        y = random.randint(0, grid_size - 1)
        servers.add((x, y))

    with open("../server_locations.txt", "w") as file:
        for server in servers:
            file.write(f"{server[0]},{server[1]}\n")

num_servers = 100
grid_size = 300
generate_servers(num_servers, grid_size)

G = nx.Graph()

# 添加50个节点到图中
num_nodes = 50
for i in range(num_nodes):
    G.add_node(i)

# 添加边以40%的概率连接节点
probability_of_connection = 0.4
for node1 in G.nodes():
    for node2 in G.nodes():
        if node1 < node2 and random.random() < probability_of_connection:
            G.add_edge(node1, node2)

# 创建节点和边的DataFrame
# nodes_df = pd.DataFrame(list(G.nodes()), columns=["Node"])
edges_df = pd.DataFrame(list(G.edges()), columns=["Node1", "Node2"])

# 将DataFrame保存为CSV文件
# nodes_df.to_csv("nodes.csv", index=False)
edges_df.to_csv("edges.csv", index=False)

# 绘制网络拓扑图
'''
import matplotlib.pyplot as plt
pos = nx.spring_layout(G)  # 定义节点位置
nx.draw(G, pos, with_labels=True, node_size=100, node_color='skyblue')
plt.title("Random Network Topology")
plt.show()
'''