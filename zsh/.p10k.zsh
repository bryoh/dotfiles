# Selection is stored separately so cycling never replaces your config.
typeset -g _p10k_style=classic
if [[ -r "$HOME/.config/zsh/p10k-style" ]]; then
  case "$(<"$HOME/.config/zsh/p10k-style")" in
    lean) _p10k_style=lean ;;
    rainbow) _p10k_style=rainbow ;;
  esac
elif [[ -L "$HOME/.p10k.zsh" ]]; then
  case "${${:-$HOME/.p10k.zsh}:A:t}" in
    lean.p10k.zsh) _p10k_style=lean ;;
    rainbow.p10k.zsh) _p10k_style=rainbow ;;
  esac
fi
# Older Stow users may have only the original repository links.
source "$_dot_repo/zsh/p10k_profiles/$_p10k_style.p10k.zsh"
