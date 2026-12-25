package omnetprojesi.simulations;

import inet.common.scenario.ScenarioManager;
import inet.networklayer.configurator.ipv4.Ipv4NetworkConfigurator;
import inet.node.inet.Router;
import inet.node.inet.StandardHost;
import ned.DatarateChannel;
import inet.visualizer.canvas.integrated.IntegratedCanvasVisualizer;
import inet.node.ethernet.Eth100M;

network SmallTopology
{
    types:
        // AS ici linkler
        channel IntraLink extends DatarateChannel
        {
            datarate = 100Mbps;
            delay = 1ms;
        }
        // AS'ler arasi (eBGP) linkler
        channel InterLink extends DatarateChannel
        {
            datarate = 100Mbps;
            delay = 5ms;
        }
        // Host - router erisim linkleri
        channel AccessLink extends DatarateChannel
        {
            datarate = 1Gbps;
            delay = 0.1ms;
        }

    submodules:
        configurator: Ipv4NetworkConfigurator {
            @display("p=60,40");
        }
        scenarioManager: ScenarioManager {
            @display("p=60,110");
        }
        visualizer: IntegratedCanvasVisualizer {
            @display("p=60,180");
        }

        // ---------------- AS65001 (kaynak) ----------------
        Laptop0: StandardHost { @display("p=100,300;i=device/laptop"); } // video kaynagi
        Router0: Router { hasOspf = true; @display("p=220,220"); }
        Router1: Router { hasOspf = true; @display("p=400,190"); }
        Router8: Router { hasOspf = true; @display("p=260,320"); }
        Router9: Router { hasOspf = true; @display("p=380,370"); }
        Router2: Router { hasOspf = true; hasBgp = true; @display("p=540,160"); } // sinir
        Router5: Router { hasOspf = true; hasBgp = true; @display("p=520,370"); } // sinir

        // ---------------- AS65002 (alici) ----------------
        Router3: Router { hasOspf = true; hasBgp = true; @display("p=860,220"); } // sinir
        Router7: Router { hasOspf = true; hasBgp = true; @display("p=860,370"); } // sinir
        Router6: Router { hasOspf = true; @display("p=1100,240"); }
        Router4: Router { hasOspf = true; @display("p=1300,280"); }
        Laptop1: StandardHost { @display("p=1440,300;i=device/laptop"); } // video alicisi

    connections:
        // Erisim linkleri
        Laptop0.ethg++ <--> Eth100M <--> Router0.ethg++;
		Router4.ethg++ <--> Eth100M <--> Laptop1.ethg++;

        // AS65001 ici (OSPF)
        Router0.pppg++ <--> IntraLink <--> Router1.pppg++;
        Router1.pppg++ <--> IntraLink <--> Router2.pppg++;
        Router0.pppg++ <--> IntraLink <--> Router8.pppg++;
        Router8.pppg++ <--> IntraLink <--> Router9.pppg++;
        Router9.pppg++ <--> IntraLink <--> Router5.pppg++;
        Router2.pppg++ <--> IntraLink <--> Router5.pppg++;

        // AS65002 ici (OSPF)
        Router3.pppg++ <--> IntraLink <--> Router6.pppg++;
        Router6.pppg++ <--> IntraLink <--> Router4.pppg++;
        Router7.pppg++ <--> IntraLink <--> Router6.pppg++;
        Router7.pppg++ <--> IntraLink <--> Router4.pppg++;

        // AS'ler arasi (eBGP)
        Router2.pppg++ <--> InterLink <--> Router3.pppg++;
        Router5.pppg++ <--> InterLink <--> Router3.pppg++;
        Router5.pppg++ <--> InterLink <--> Router7.pppg++;
}
