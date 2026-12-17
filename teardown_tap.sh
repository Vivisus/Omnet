#!/bin/bash
# TAP arayuzlerini siler (deneyler bittiginde ya da sifirlamak icin).
sudo ip tuntap del mode tap dev tapa
sudo ip tuntap del mode tap dev tapb
echo "TAP arayuzleri silindi."
