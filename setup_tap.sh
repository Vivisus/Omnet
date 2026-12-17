#!/bin/bash
# Gercek video deneyleri icin Linux TAP arayuzlerini olusturur.
# Bilgisayar her yeniden basladiginda bir kez calistirilmali.
#   tapa = Laptop0 (video kaynagi)  10.1.100.2/24
#   tapb = Laptop1 (video alicisi)  10.2.100.2/24
set -e
U=${SUDO_USER:-$USER}

sudo ip tuntap add mode tap dev tapa user "$U"
sudo ip tuntap add mode tap dev tapb user "$U"

sudo ip addr add 10.1.100.2/24 dev tapa
sudo ip addr add 10.2.100.2/24 dev tapb

# IPv6 trafiginin (komsu kesfi vb.) simulasyona girmesini engelle
sudo sysctl -q -w net.ipv6.conf.tapa.disable_ipv6=1
sudo sysctl -q -w net.ipv6.conf.tapb.disable_ipv6=1

sudo ip link set dev tapa up
sudo ip link set dev tapb up

echo "TAP arayuzleri hazir:"
ip -brief addr show dev tapa
ip -brief addr show dev tapb
