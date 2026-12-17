#!/bin/bash
# Gonderici VLC: videoyu tapa (Laptop0) uzerinden Router0'in adresine yollar.
# Router0 NAT ile hedefi aliciya (10.2.100.2) cevirir.
# Video: INET'in kendi ornek videosu. Baska bir video kullanmak icin VIDEO degiskenini degistir.
VIDEO=${1:-$HOME/inet-4.7.0/showcases/emulation/videostreaming/OMNEST_PAYLOAD_VIDEO.mkv}
cvlc "$VIDEO" --loop \
  --sout "#transcode{vcodec=h264,acodec=mpga,vb=500k,ab=64k,deinterlace,scale=0.25,threads=2}:rtp{mux=ts,dst=10.1.100.1,port=5004}"
