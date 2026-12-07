#!/bin/zsh
# Real run for the post's GIF: Claude Code on Opus, subagents on model: auto, via the local auto router.
# It runs two short subagents (17 x 23, and a proof), not the two Part 4 tasks in examples/subagents.json.
H=${0:A:h}
LOG=${AUTO_ROUTER_LOG:?set to the auto router log}
B=$'\e[1m'; D=$'\e[2m'; C=$'\e[36m'; Y=$'\e[33m'; G=$'\e[32m'; M=$'\e[35m'; R=$'\e[0m'
type_line() { local s=$1; for ((i=1;i<=${#s};i++)); do printf '%s' "${s[i]}"; sleep 0.012; done; echo; }
clear
printf '\e[?25l'
echo "${D}# Claude Code: main conversation on ml-team/opus, subagents on model: auto (prompt abridged)${R}"
printf "${C}\$ ${R}"; type_line "CLAUDE_CODE_SUBAGENT_MODEL=auto claude -p \"Two subagents: A) 17 × 23?  B) prove finite integral domains are fields\""
echo
echo "${B}auto router${R} ${D}(in front of the gateway)${R}"
: > $LOG
cd $(mktemp -d)
env -u ANTHROPIC_API_KEY ANTHROPIC_BASE_URL=http://127.0.0.1:8787 ANTHROPIC_AUTH_TOKEN=local \
  ANTHROPIC_MODEL=ml-team/opus ANTHROPIC_DEFAULT_OPUS_MODEL=ml-team/opus ANTHROPIC_DEFAULT_SONNET_MODEL=ml-team/opus \
  ANTHROPIC_DEFAULT_HAIKU_MODEL=ml-team/mimo ANTHROPIC_SMALL_FAST_MODEL=ml-team/mimo CLAUDE_CODE_SUBAGENT_MODEL=auto \
  claude -p "Use the Agent tool to launch two general-purpose subagents in the foreground, one after the other, then report each answer in one short line. A's prompt: 'What is 17 times 23? Reply with the number only.' B's prompt: 'Prove that every finite integral domain is a field, and say which step fails for infinite ones. Under 60 words.'" \
  --allowedTools "Agent,Task" < /dev/null > out.txt 2>/dev/null &
pid=$!
tail -n +1 -f $LOG | while read -r line; do
  line=${line#*/v1/messages -> }
  case $line in
    *auto*mimo*|ml-team/mimo*auto*) echo "  ${G}→ ${line}${R}" ;;
    *auto*) echo "  ${M}→ ${line}${R}" ;;
    *) echo "  ${D}→ ${line}${R}" ;;
  esac
done &
tpid=$!
wait $pid; sleep 0.5; kill $tpid 2>/dev/null
echo
echo "${B}claude${R}"
python3 $H/fmt.py out.txt
sleep 3
