package omnetprojesi.simulations;

import inet.common.scenario.ScenarioManager;
import inet.networklayer.configurator.ipv4.Ipv4NetworkConfigurator;
import inet.node.inet.Router;
import inet.node.inet.StandardHost;
import ned.DatarateChannel;
import inet.node.ethernet.Eth100M;

network LargeTopology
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

        // ---------------- AS65001 (kaynak) ----------------
        Laptop0: StandardHost { @display("p=100,420;i=device/laptop"); }   // video kaynagi
        R1: Router { hasOspf = true; @display("p=220,360"); }
        R2: Router { hasOspf = true; @display("p=340,300"); }
        R3: Router { hasOspf = true; hasBgp = true; @display("p=470,280"); }  // sinir
        R4: Router { hasOspf = true; hasBgp = true; @display("p=440,480"); }  // sinir

        // ---------------- AS65002 (alici) ----------------
        R5: Router { hasOspf = true; hasBgp = true; @display("p=680,200"); }  // sinir
        R6: Router { hasOspf = true; @display("p=860,140"); }
        R7: Router { hasOspf = true; @display("p=900,290"); }
        R8: Router { hasOspf = true; hasBgp = true; @display("p=860,400"); }  // sinir
        Laptop1: StandardHost { @display("p=1040,140;i=device/laptop"); } // video alicisi

        // ---------------- AS65003 (transit) ----------------
        R9: Router { hasOspf = true; hasBgp = true; @display("p=560,580"); }  // sinir
        R10: Router { hasOspf = true; @display("p=660,640"); }
        R11: Router { hasOspf = true; @display("p=760,580"); }
        R12: Router { hasOspf = true; @display("p=820,720"); }
        R13: Router { hasOspf = true; @display("p=900,620"); }
        R14: Router { hasOspf = true; hasBgp = true; @display("p=820,480"); } // sinir

    connections:
        // Erisim linkleri
        Laptop0.ethg++ <--> Eth100M <--> R1.ethg++;
		R6.ethg++ <--> Eth100M <--> Laptop1.ethg++;

        // AS65001 ici (OSPF)
        R1.pppg++ <--> IntraLink <--> R2.pppg++;
        R2.pppg++ <--> IntraLink <--> R3.pppg++;
        R1.pppg++ <--> IntraLink <--> R4.pppg++;
        R3.pppg++ <--> IntraLink <--> R4.pppg++;

        // AS65002 ici (OSPF)
        R5.pppg++ <--> IntraLink <--> R6.pppg++;
        R5.pppg++ <--> IntraLink <--> R7.pppg++;
        R6.pppg++ <--> IntraLink <--> R7.pppg++;
        R7.pppg++ <--> IntraLink <--> R8.pppg++;

        // AS65003 ici (OSPF)
        R9.pppg++ <--> IntraLink <--> R10.pppg++;
        R10.pppg++ <--> IntraLink <--> R11.pppg++;
        R10.pppg++ <--> IntraLink <--> R12.pppg++;
        R11.pppg++ <--> IntraLink <--> R13.pppg++;
        R12.pppg++ <--> IntraLink <--> R13.pppg++;
        R13.pppg++ <--> IntraLink <--> R14.pppg++;

        // AS'ler arasi (eBGP)
        R3.pppg++ <--> InterLink <--> R5.pppg++;
        R4.pppg++ <--> InterLink <--> R5.pppg++;
        R4.pppg++ <--> InterLink <--> R9.pppg++;
        R8.pppg++ <--> InterLink <--> R14.pppg++;
}
