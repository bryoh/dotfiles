# Selection is stored separately so cycling never replaces your config.
typeset -g _p10k_style=classic
if [[ -r "$HOME/.config/zsh/p10k-style" ]]; then
  case "$(<"$HOME/.config/zsh/p10k-style")" in
    lean) _p10k_style=lean ;;
    rainbow) _p10k_style=rainbow ;;
  esac
fi
source "$HOME/.config/zsh/p10k_profiles/$_p10k_style.p10k.zsh"
