// BIL4045 Ag Benzetimi Projesi - Kucuk topoloji (10 router, 2 AS)
//
// AS65001 (kaynak) : Router0 (Laptop0 bagli), Router1, Router8, Router9 (ic),
//                    Router2 ve Router5 (sinir)
// AS65002 (alici)  : Router3 ve Router7 (sinir), Router6 (ic),
//                    Router4 (Laptop1 bagli)
//
// Linkler:
//   AS65001 ici : Router0-Router1, Router1-Router2          (kisa yol, 2 adim)
//                 Router0-Router8, Router8-Router9, Router9-Router5 (uzun yol, 3 adim)
//                 Router2-Router5
//   AS65002 ici : Router3-Router6, Router6-Router4, Router7-Router6, Router7-Router4
//                 (Router3'un AS2 icindeki tek linki Router3-Router6: bilincli tercih)
//   eBGP        : Router2-Router3 (ana), Router5-Router3, Router5-Router7
//   Erisim      : Laptop0-Router0 (video kaynagi), Router4-Laptop1 (video alicisi)
//
// Ana yol (planlanan):
//   Laptop0 -> Router0 -> Router1 -> Router2 => Router3 -> Router6 -> Router4 -> Laptop1
//
// Senaryo eslesmesi:
//   S2  OSPF link failure            : Router1-Router2 kopar
//                                      -> Router0-8-9-5-2 => Router3 (cikis ayni)
//   S2b OSPF link failure (BGP etkili): Router3-Router6 kopar
//                                      -> cikis Router5 => Router7 olur (BGP yakinsamasi)
//   S4  OSPF node failure            : Router1 coker -> S2 ile ayni alternatif yol
//   S3  eBGP link failure            : Router2-Router3 kopar -> Router5 => Router3
//   S5a eBGP node failure (AS1)      : Router2 coker -> Router0-8-9-5 => Router3
//   S5b eBGP node failure (AS2)      : Router3 coker -> Router5 => Router7 -> Router4
//
// iBGP oturumlari (BGP XML'de tanimlanacak):
//   AS65001: Router2-Router5   AS65002: Router3-Router7 (dogrudan link yok, OSPF uzerinden)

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
