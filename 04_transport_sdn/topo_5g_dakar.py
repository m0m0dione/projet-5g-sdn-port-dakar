from mininet.topo import Topo
from mininet.net import Mininet
from mininet.node import RemoteController, OVSKernelSwitch
from mininet.link import TCLink
from mininet.cli import CLI

class PortDakar5GTopo(Topo):
    def build(self):
        s_agg1 = self.addSwitch('s1', protocols='OpenFlow13')
        s_agg2 = self.addSwitch('s2', protocols='OpenFlow13')
        s_core = self.addSwitch('s3', protocols='OpenFlow13')

        # Coeur 5G (UPF / MEC Port de Dakar)
        upf = self.addHost('upf', ip='10.0.0.100/24')
        self.addLink(s_core, upf, cls=TCLink, bw=1000, delay='0.01ms')

        # Liens optiques 10 km (49 us issus d'OptiSystem) + lien de secours
        self.addLink(s_agg1, s_core, cls=TCLink, bw=1000, delay='0.049ms')
        self.addLink(s_agg2, s_core, cls=TCLink, bw=1000, delay='0.049ms')
        self.addLink(s_agg1, s_agg2, cls=TCLink, bw=1000, delay='0.02ms')

        # 6 sites radio (Site0 a Site5)
        for i in range(6):
            gnb = self.addHost(f'gnb{i}', ip=f'10.0.0.{i+1}/24')
            sw = s_agg1 if i < 3 else s_agg2
            self.addLink(gnb, sw, cls=TCLink, bw=500, delay='0.01ms')

if __name__ == '__main__':
    net = Mininet(
        topo=PortDakar5GTopo(),
        controller=lambda name: RemoteController(name, ip='127.0.0.1', port=6633),
        switch=OVSKernelSwitch
    )
    net.start()
    CLI(net)
    net.stop()
