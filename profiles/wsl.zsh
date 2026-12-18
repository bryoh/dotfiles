# Display
# export DISPLAY=$(awk '/nameserver / {print $2; exit}' /etc/resolv.conf 2>/dev/null):0
if [[ -z $DISPLAY ]] && grep -qi microsoft /proc/version 2>/dev/null; then
  export DISPLAY="$(hostname).mshome.net:0.0"
fi

# Allow either existing Windows account and a per-machine override in local.zsh.
if [[ -z $WSL_WINDOWS_HOME ]]; then
  for _win_user in "$USER" nyamu B_Nyamu; do
    if [[ -n $_win_user && -d /mnt/c/Users/$_win_user ]]; then
      export WSL_WINDOWS_HOME="/mnt/c/Users/$_win_user"
      break
    fi
  done
  unset _win_user
fi
alias downloads='cd "${WSL_WINDOWS_HOME:-$HOME}/Downloads"'
alias documents='cd "${WSL_WINDOWS_HOME:-$HOME}/Documents"'
alias nyamu='cd "${WSL_WINDOWS_HOME:-$HOME}"'

alias domino_docker_bash_local='docker container exec --workdir=/home/brian/ax-livia/test -u root -it $(docker ps -q -f name=regression-local-run)'
alias domino_docker_bash='docker container exec --workdir=/home/brian/ax-livia/test -u root -it $(docker ps -q -f name=regression-run)'

RIG_MAC_OR_IPADDR=""
rig_lookup() {
    local query="${1:-}"
    [[ -n "$query" ]] || {
      printf 'usage: %s <query>\n' "${funcstack[2]}"
      return 1
    }
    command -v curl >/dev/null 2>&1 || return 1
    curl -fsSL "https://rig-server.domino-printing.org/" |
      grep -i -- "$query" |
      cut -d',' -f3 |
      head -n1
}

get_mac() {
    RIG_MAC_OR_IPADDR="$(rig_lookup "$1")" || return
    printf '%s\n' "$RIG_MAC_OR_IPADDR"
}
get_ath_logs() {
    local target="${1:-}"
    [[ -n "$target" ]] || {
      printf 'usage: get_ath_logs <url>\n'
      return 1
    }
    watch -n 2 "curl -fsSL '$target' | tac | sed 's/CMD:/\\nCMD:/g' | tail"
}
get_picard_ath_logs() {
    local host="${1:-}"
    local old_result=""
    local ath_logs_file="/tmp/ath_logs.txt"
    [[ -n "$host" ]] || {
      printf 'usage: get_picard_ath_logs <host>\n'
      return 1
    }
    : > "$ath_logs_file"
    while true; do
      local result
      result=$(curl -fsSL "http://$host:8001/Picard_ATH/log" |
          sed 's/CMD:/\nCMD:/g' |
          sed '/{.*/d' |
          sed 's/,/,\t/g' |
          head -n 5) || return
      if [ "$result" != "$old_result" ]; then
        old_result=$result
        printf '%s\n' "$result" | tac >> "$ath_logs_file"
        printf '%s\n' "$result"
      fi
      sleep 0.05
    done

    #watch -n 2 "curl -fsSL http://$host:8001/picard_ath/log | tac |sed 's/CMD:/\nCMD:/g'| head"
}
vnc_get_mac() {
    local host
    host="$(rig_lookup "$1")" || return
    nohup xtigervncviewer "$host" > /dev/null 2>&1 &
}

ssh_get_mac() {
    local host
    host="$(rig_lookup "$1")" || return
    ssh "root@$host"

}
