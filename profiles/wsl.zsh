# WSLg exposes a local X socket. Preserve explicit displays for other setups.
if [[ -n $WAYLAND_DISPLAY && -S /tmp/.X11-unix/X0 && ( -z $DISPLAY || $DISPLAY == *.mshome.net:0.0 ) ]]; then
  export DISPLAY=:0
elif [[ -z $DISPLAY ]] && grep -qi microsoft /proc/version 2>/dev/null; then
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

# Keep existing WSL workstations working. Other machines can opt in via local.zsh.
[[ ! -d $HOME/ax-livia ]] || source "$_dot_repo/work/domino.zsh"
