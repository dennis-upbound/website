#!/bin/zsh
printf '\e[?25l'; clear
echo $'\e[2m# Ten requests with model: auto, routed by the auto router on poc-2 (max_tokens 1)\e[0m'
cd ~/work/mp-blog-routing/bench/auto-mode/examples && uv run -q smoke.py "OTel 26B=http://127.0.0.1:8787" "karpo 4B=http://127.0.0.1:8788"
sleep 3
