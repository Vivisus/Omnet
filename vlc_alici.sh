#!/bin/bash
# Alici VLC: tapb'ye (Laptop1) gelen RTP/MPEG-TS videoyu oynatir.
# network-caching: VLC'nin tampon suresi (ms). Kucuk deger -> kesinti daha net gorunur.
vlc --network-caching=300 rtp://10.2.100.2:5004
