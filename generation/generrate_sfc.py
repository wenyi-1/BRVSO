import random

class SFC:
    def __init__(self, vnf_list, cpu, bandwidth, memory):

        self.vnfs = vnf_list
        self.cpu = cpu
        self.bandwidth = bandwidth
        self.memory = memory
def generate_sfc(vnf_types):
    num_vnfs = random.randint(2, 5)
    vnf_list = random.sample(vnf_types, num_vnfs)
    cpu_requirement = random.uniform(1, 20)
    bandwidth_requirement = random.uniform(1, 20)
    memory_requirement = random.uniform(1, 20)
    return SFC(vnf_list, cpu_requirement, bandwidth_requirement, memory_requirement)


def generate_random_points(num_points, x_range, y_range):
    points = []
    grid = [[0 for _ in range(y_range)] for _ in range(x_range)]  # 创建一个二维网格，初始化为 0

    while len(points) < num_points:
        x = random.randint(0, x_range - 1)
        y = random.randint(0, y_range - 1)

        if grid[x][y] == 0:
            grid[x][y] = 1
            points.append((x, y))

    return points




class result:
    def __init__(self, vnf_list, service_d, path_d, vnf_new_deploy):

        self.vnf_d = vnf_list
        self.service_d = service_d
        self.path_d = path_d
        self.vnf_new_deploy = vnf_new_deploy

def zero():
    vnf_d = []
    # bandwidth_d = None
    vnf_new_deploy = []
    path_d = []
    service_d = []
    return result(vnf_d, service_d, path_d, vnf_new_deploy)
'''
users = []

for _ in range(num_users):
    user_sfcs = []
    for _ in range(num_sfcs_per_user):
        sfc = generate_sfc(vnf_types)
        user_sfcs.append(sfc)
    users.append(user_sfcs)

# Save SFC data to a text file
with open("sfc_data.txt", "w") as file:
    for user_sfcs in users:
        for sfc in user_sfcs:
            sfc_data = {
                "vnfs": [vnf.type for vnf in sfc.vnfs],
                "cpu": sfc.cpu,
                "bandwidth": sfc.bandwidth,
                "storage": sfc.storage
            }
            file.write(str(sfc_data) + "\n")

# Display user information (optional)
for user_idx, user_sfcs in enumerate(users, start=1):
    print(f"User {user_idx} - SFCs:")
    for sfc_idx, sfc in enumerate(user_sfcs, start=1):
        print(f"SFC {sfc_idx} - VNF Composition:")
        for vnf in sfc.vnfs:
            print(f"- Type: {vnf.type}")
        print(f"Resource Requirements - CPU: {sfc.cpu:.2f}, Bandwidth: {sfc.bandwidth:.2f}, Storage: {sfc.storage:.2f}\n")
'''



