#!/bin/zsh
set -e
cd "$(dirname "$0")"
echo "영상 파이프라인 설치를 시작합니다. 최초 설치는 네트워크 상태에 따라 시간이 걸릴 수 있습니다."
node bootstrap.mjs
echo ""
echo "설치 완료. 이 창을 닫고 run.command를 더블클릭하세요."
read -k 1 "?계속하려면 아무 키나 누르세요..."
