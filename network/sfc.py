import random

class VNF:
    def __init__(self, id, resource_constraints, reliability_requirement, vnf_type, node_backup, delay_constraint, runtime):
        self.id = id
        self.resource_constraints = resource_constraints  # VNF的资源需求
        self.reliability_requirement = reliability_requirement  # VNF对可靠性的需求
        self.vnf_type = vnf_type  # VNF的类型
        self.node_backup = node_backup  # 备份节点
        self.delay_constraint = delay_constraint  # 添加时延约束
        self.runtime = runtime  # 添加VNF的运行时间


class SFC:
    def __init__(self, vnfs, structure, reliability_requirement, delay_constraint):
        self.vnfs = vnfs  # 包含的VNF列表
        self.structure = structure  # SFC的结构，包括虚拟链路
        self.reliability_requirement = reliability_requirement  # SFC的总可靠性需求
        self.delay_constraint = delay_constraint  # SFC的总时延约束

class Vlink:
    def __init__(self, source, destination, bandwidth, link, delay):
        self.source = source
        self.destination = destination
        self.bandwidth = bandwidth  # 链路带宽
        self.link = link  # 链路信息
        self.delay = delay  # 添加链路的时延属性

# 生成虚拟网络功能 (VNFs)，每个VNF包含时延约束和资源需求
def generate_vnfs(num_vnfs):
    vnfs = []
    for i in range(num_vnfs):
        vnf_type = random.randint(0, 6)  # 随机生成VNF的类型
        resource_constraints = random.randint(1, 4)  # 资源需求随机范围
        # resource_constraints = 2
        reliability_requirement = random.uniform(0.99, 0.999)  # 可靠性范围
        # reliability_requirement = 0.70
        node_backup = []
        # delay_constraint = random.randint(10, 30)  # 为VNF添加时延约束
        delay_constraint = 15
        runtime = random.randint(10, 50)  # 为VNF指定运行时间 (ms)
        # runtime = 2
        vnfs.append(VNF(id=i, resource_constraints=resource_constraints, reliability_requirement=reliability_requirement,
                        vnf_type=vnf_type, node_backup=node_backup, delay_constraint=delay_constraint, runtime=runtime))
    return vnfs

# 生成虚拟链路 (Vlinks)，为每条链路添加带宽和时延属性
def generate_Vlinks(sfc):
    Vlinks = []
    vnf_id = [vnf.id for vnf in sfc.vnfs]
    for source in vnf_id:
        destination = source + 1
        if destination < len(vnf_id):
            bandwidth = random.randint(2, 5)  # 随机生成链路带宽
            delay = random.randint(5, 20)  # 为链路添加随机时延
            link = []
            Vlinks.append(Vlink(source=source, destination=destination, bandwidth=bandwidth, link=link, delay=delay))
    return Vlinks

# 生成服务功能链 (SFC)，包含VNF和Vlink的时延属性
def generate_sfc(num_vnfs):
    vnfs = generate_vnfs(num_vnfs)  # 生成VNF列表
    # sfc = SFC(vnfs=vnfs, structure=[], reliability_requirement=random.uniform(0.95, 0.99),
              # delay_constraint=random.randint(50, 100))  # 添加SFC的时延约束
    # sfc = SFC(vnfs=vnfs, structure=[], reliability_requirement=random.uniform(0.95, 0.99),
    #           delay_constraint=1000)  # 添加SFC的时延约束
    sfc = SFC(vnfs=vnfs, structure=[], reliability_requirement=0.999,
              delay_constraint=1000)  # 添加SFC的时延约束
    Vlinks = generate_Vlinks(sfc)  # 生成虚拟链路并包含时延
    sfc.structure = Vlinks  # 将生成的虚拟链路赋值给SFC结构
    return sfc
