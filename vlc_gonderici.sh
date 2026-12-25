cd "$(dirname "$0")"
KEYINT=${KEYINT:-25}
GECIKME=${GECIKME:-0}
if [ "$GECIKME" != "0" ]; then
    echo "$GECIKME s sonra gonderim baslayacak (simulasyonu simdi baslat)..."
    for ((i=GECIKME; i>0; i--)); do printf "\r  %2d " "$i"; sleep 1; done; echo
fi
if [ -z "$1" ] && [ -f video_hazir.ts ]; then
    echo "video_hazir.ts gonderiliyor (kodlamasiz)"
    cvlc video_hazir.ts --sout "#rtp{mux=ts,dst=10.1.100.1,port=5004}"
else
    VIDEO=${1:-$HOME/inet-4.7.0/showcases/emulation/videostreaming/OMNEST_PAYLOAD_VIDEO.mkv}
    echo "$VIDEO anlik kodlanarak gonderiliyor (anahtar kare araligi: $KEYINT kare)"
    cvlc "$VIDEO" --loop \
      --sout "#transcode{vcodec=h264,venc=x264{keyint=$KEYINT,min-keyint=$KEYINT},acodec=mpga,vb=500k,ab=64k,deinterlace,scale=0.25,threads=2}:rtp{mux=ts,dst=10.1.100.1,port=5004}"
fi
