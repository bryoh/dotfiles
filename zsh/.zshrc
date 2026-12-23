# All supported hosts use the same shell, plugins and shortcuts.
[[ -o interactive ]] || return
typeset -g _dot_runtime="$HOME/.local/share/dotfiles/current"
typeset -g _dot_repo="${${(%):-%x}:A:h:h}"
# A login shell may be supplied by the OS. Switch once, preserving login mode.
if [[ -x $_dot_runtime/bin/zsh && -t 0 && -z $ZSH_EXECUTION_STRING &&
      -r $_dot_runtime/.zsh-version && $ZSH_NAME == zsh &&
      $ZSH_VERSION != "$(<"$_dot_runtime/.zsh-version")" ]]; then
  if [[ -o login ]]; then exec "$_dot_runtime/bin/zsh" -l
  else exec "$_dot_runtime/bin/zsh"; fi
fi
typeset -U path PATH fpath FPATH
if [[ $OSTYPE == darwin* ]]; then
  source "$_dot_repo/profiles/macos.zsh"
fi
path=("$_dot_runtime/bin" "$HOME/.local/share/dotfiles/development/current/bin" "$HOME/.local/bin" "$HOME/.cargo/bin" "$HOME/.yarn/bin"
      "$HOME/.config/yarn/global/node_modules/.bin" /usr/local/go/bin /usr/local/bin $path)
[[ -n $TERM && $TERM != dumb ]] || return
if [[ -z $JAVA_HOME ]] && (( $+commands[java] )); then
  export JAVA_HOME="${commands[java]:A:h:h}"
  path=("$JAVA_HOME/bin" $path)
fi
if [[ -t 1 && -r $HOME/.cache/wal/sequences ]]; then
  print -rn -- "$(<"$HOME/.cache/wal/sequences")"
fi
[[ ! -r $HOME/.cache/wal/colors.sh ]] || source "$HOME/.cache/wal/colors.sh"

typeset -g ZSH_CACHE_DIR="${XDG_CACHE_HOME:-$HOME/.cache}/zsh"
typeset -g _local_plugins="$_dot_runtime/zsh"
[[ -d $_local_plugins ]] || _local_plugins="$HOME/.local/share/zsh/plugins"
[[ -d $ZSH_CACHE_DIR ]] || mkdir -p -m 700 -- "$ZSH_CACHE_DIR"
typeset -g GITSTATUS_AUTO_INSTALL=0 POWERLEVEL9K_DISABLE_CONFIGURATION_WIZARD=true
if [[ -r "$_local_plugins/powerlevel10k/powerlevel10k.zsh-theme" ]]; then
  if [[ -o monitor ]]; then
    source "$_local_plugins/powerlevel10k/powerlevel10k.zsh-theme"
  else
    # A cached terminal prompt starts gitstatus with job control. Zsh -ic
    # without a terminal (for example, dot keys) cannot enable job control.
    XDG_CACHE_HOME="$ZSH_CACHE_DIR" source "$_local_plugins/powerlevel10k/powerlevel10k.zsh-theme"
  fi
fi
source "$_dot_repo/zsh/.p10k.zsh"

# Include extra completion definitions before building the daily cache.
fpath=("$_local_plugins/zsh-completions/src" "$_local_plugins/forgit/completions" $fpath)
autoload -Uz compinit
() {
  local dump="$ZSH_CACHE_DIR/.zcompdump-$ZSH_VERSION"
  local -a fresh=("$dump"(N.m-1))
  if (( $#fresh )); then compinit -C -d "$dump"
  else compinit -i -d "$dump"; fi
}
zstyle :compinstall filename "$HOME/.zshrc"
zstyle ':completion:*:*:docker:*' option-stacking yes
zstyle ':completion:*:*:docker-*:*' option-stacking yes
zstyle ':omz:alpha:lib:git' async-prompt no
HIST_STAMPS='%d%m%Y'
HISTFILE="$HOME/.histfile"
[[ ! -r "$_local_plugins/ohmyzsh/lib/completion.zsh" ]] || source "$_local_plugins/ohmyzsh/lib/completion.zsh"
[[ ! -r "$_local_plugins/ohmyzsh/lib/history.zsh" ]] || source "$_local_plugins/ohmyzsh/lib/history.zsh"
[[ ! -r "$_local_plugins/ohmyzsh/lib/clipboard.zsh" ]] || source "$_local_plugins/ohmyzsh/lib/clipboard.zsh"
HISTSIZE=1000
SAVEHIST=1000
setopt hist_ignore_dups share_history extended_history
unsetopt beep
export FZF_DEFAULT_OPTS='--extended --cycle --bind=alt-j:preview-down --bind=alt-k:preview-up'
if (( $+commands[fzf] )); then
  if [[ ! -x $_dot_runtime/bin/fzf && -r /usr/share/fzf/key-bindings.zsh ]]; then
    [[ ! -r /usr/share/fzf/completion.zsh ]] || source /usr/share/fzf/completion.zsh
    source /usr/share/fzf/key-bindings.zsh
  elif [[ -t 0 && -o zle ]]; then
    source <(fzf --zsh)
  fi
  [[ ! -r "$_local_plugins/forgit/forgit.plugin.zsh" ]] || source "$_local_plugins/forgit/forgit.plugin.zsh"
  path+=("$_local_plugins/forgit/bin")
fi
[[ ! -r "$_local_plugins/ohmyzsh/lib/git.zsh" ]] || source "$_local_plugins/ohmyzsh/lib/git.zsh"
[[ ! -r "$_local_plugins/ohmyzsh/plugins/git/git.plugin.zsh" ]] || source "$_local_plugins/ohmyzsh/plugins/git/git.plugin.zsh"
(( ! $+commands[pip] )) || [[ ! -r "$_local_plugins/ohmyzsh/plugins/pip/pip.plugin.zsh" ]] || source "$_local_plugins/ohmyzsh/plugins/pip/pip.plugin.zsh"
(( ! $+commands[heroku] )) || [[ ! -r "$_local_plugins/ohmyzsh/plugins/heroku/heroku.plugin.zsh" ]] || source "$_local_plugins/ohmyzsh/plugins/heroku/heroku.plugin.zsh"
if (( $+commands[docker] || $+commands[docker-compose] )); then
  [[ ! -r "$_local_plugins/ohmyzsh/plugins/docker-compose/docker-compose.plugin.zsh" ]] || source "$_local_plugins/ohmyzsh/plugins/docker-compose/docker-compose.plugin.zsh"
  alias dps='docker ps' dstart='docker start' dstop='docker stop' drm='docker rm'
  alias dexit='docker exec -it' dlogs='docker logs -f'
fi

# Lazy initialization applies only to locally installed runtimes.
export WORKON_HOME="$HOME/.virtualenvs"
export VIRTUALENVWRAPPER_PYTHON="${commands[python3]:-/usr/bin/python3}"
typeset -g _venv_loader="${commands[virtualenvwrapper.sh]:-/usr/share/virtualenvwrapper/virtualenvwrapper.sh}"
if [[ -r $_venv_loader ]]; then
  function workon mkvirtualenv {
    local requested=$0
    unfunction workon mkvirtualenv
    source "$_venv_loader" || return
    "$requested" "$@"
  }
fi
export NVM_DIR="$HOME/.nvm"
if [[ -s "$NVM_DIR/nvm.sh" ]]; then
  function nvm node npm npx corepack yarn pnpm {
    local requested=$0
    unfunction nvm node npm npx corepack yarn pnpm
    source "$NVM_DIR/nvm.sh" || return
    "$requested" "$@"
  }
fi

# Shell navigation, editors, and the host clipboard.
if (( $+commands[nvim] )); then export EDITOR=nvim
elif (( $+commands[vim] )); then export EDITOR=vim
else export EDITOR=vi; fi
alias zshconfig='$EDITOR ~/.zshrc'
alias nw='tmux new-window' bb='alias | fzf'
copy() { dot-clipboard copy }
paste() { dot-clipboard paste }
[[ $OSTYPE != linux* ]] || alias xclip='xclip -selection clipboard'
alias downloads='cd "$HOME/Downloads"' documents='cd "$HOME/Documents"' nyamu='cd "$HOME"'
dotfiles() { cd "$_dot_repo" }

# Ranger sends a private key sequence to idle Zsh panes. Paths stay out of the input buffer.
if [[ -n $TMUX && -n $TMUX_PANE && -o zle &&
      $(tmux display-message -pt "$TMUX_PANE" '#{pane_pid}' 2>/dev/null) == $$ ]]; then
  ranger-sync-directory() {
    [[ $CONTEXT == start && -z $BUFFER && -z $PREBUFFER ]] || return 0
    local directory
    directory=$(tmux show-options -pqv -t "$TMUX_PANE" @ranger-directory) || return
    if [[ $directory == /* && -d $directory && ! $directory -ef . ]]; then
      builtin cd -- "$directory" && zle .accept-line
    fi
  }
  zle -N ranger-sync-directory
  bindkey '^[[99~' ranger-sync-directory
  tmux set-option -pq -t "$TMUX_PANE" @ranger-zsh "$$"
fi

dot() {
  case "$1" in
    keys) DOT_ALIASES="${(Fok)aliases}" "$_dot_repo/dot" "$@" ;;
    doctor|status|update|rollback|install|plugin|clean|edit|--help|-h|"") "$_dot_repo/dot" "$@" ;;
    *) # Preserve Graphviz commands such as dot -Tsvg.
      if (( $+commands[dot] )); then command dot "$@"
      else "$_dot_repo/dot" "$@"; fi ;;
  esac
}
fungua_notes() { cd "${OBSIDIAN_VAULT:-$HOME/Documents/vault/work}" }
if [[ -n $WSL_DISTRO_NAME || -n $WSL_INTEROP ]] || grep -qi microsoft /proc/version 2>/dev/null; then
  source "$_dot_repo/profiles/wsl.zsh"
fi
walset() { "$HOME/.local/bin/wal-set" "$@" }
alias grep='grep --color=auto' egrep='grep -E --color=auto' fgrep='grep -F --color=auto'
if (( $+commands[eza] )); then
  alias ls='eza' ll='eza -lh --icons --git' la='eza -a --icons'
  alias lsd='eza -lhD --icons' l='eza -l --icons'
elif (( $+commands[exa] )); then
  alias ls='exa --icons' ll='exa -lh --icons --git' la='exa -a --icons'
  alias lsd='exa -lhD --icons' l='exa -l --icons'
else
  if [[ $OSTYPE == darwin* ]]; then alias ls='ls -G'
  else alias ls='ls --color=auto'; fi
  alias ll='ls -lh' la='ls -A' lsd='ls -d */' l='ls -CF'
fi
alias treee='tree -L' treel='tree | less'
alias sgl='git log --oneline --pretty=format:"%an %s"'
alias gll='git log --pretty=format:"%Creset%s %C(yellow)%an %C(red)%cr%Creset" --decorate --date=short'
alias glv='nvim -c "lua Snacks.picker.git_log()"'
alias grim='nvim -c "lua Snacks.picker.grep()"'
if (( $+commands[cdiff] )); then
  alias gld='git log --ext-diff -p . | cdiff -s'
  alias compare_develop='git diff "$(git_develop_branch)...$(git_current_branch)" | cdiff -s'
else
  alias gld='git log --ext-diff -p .'
  alias compare_develop='git diff "$(git_develop_branch)...$(git_current_branch)"'
fi
# Use Git itself in fzf subprocesses. Shell functions are local to this process.
glNoGraph() {
  git log --color=always --format="%C(auto)%h%d %s %C(blue)%cr %C(auto)%an" "$@"
}
git_log_line_to_hash() { sed -E 's/^[^a-f0-9]*([a-f0-9]{7,40}).*/\1/' }
view_git_log_line() {
  local commit_hash
  commit_hash="$(print -r -- "$1" | git_log_line_to_hash)"
  [[ -n "$commit_hash" ]] || return 1
  if (( $+commands[diff-so-fancy] )); then
    git show --ext-diff --color=always "$commit_hash" | diff-so-fancy
  else
    git show --ext-diff --color=always "$commit_hash"
  fi
}
fcoc_preview() {
  local commit
  commit=$(glNoGraph | fzf --no-sort --reverse --tiebreak=index --no-multi \
    --ansi --preview 'git show --color=always {1}') || return
  git switch --detach "${commit%% *}"
}
fshow_preview() {
  glNoGraph | fzf --no-sort --reverse --tiebreak=index --no-multi --ansi \
    --preview 'git show --color=always {1}' --header 'Enter to view, Alt+Y to copy hash' \
    --bind 'enter:execute(git show {1}),alt-y:execute-silent(printf %s {1} | dot-clipboard copy)'
}
fshow_commits() {
  glNoGraph | fzf --no-sort --reverse --tiebreak=index --no-multi --ansi \
    --preview 'git show --color=always {1}' \
    --header 'Enter to view, Alt+J/K to scroll, Ctrl+F/B to page, q to abort' \
    --bind 'ctrl-f:preview-page-down,ctrl-b:preview-page-up,pgup:preview-page-up,pgdn:preview-page-down,q:abort,enter:execute(git show {1})'
}
fbr() {
  local branch
  branch=$(git branch --format='%(refname:short) %(objectname:short) %(contents:subject)' |
    fzf +m --preview 'git log -10 --oneline --color=always {1}') || return
  git switch "${branch%% *}"
}
fsh() {
  local stash
  stash=$(git stash list | fzf +m --delimiter=':' --preview 'git stash show --color=always {1}') || return
  git stash apply "${stash%%:*}"
}
findstring() {
  local search='rg --color=always --line-number --no-heading --smart-case -- {q} . || true'
  fzf --ansi --disabled --query "${1:-}" --prompt 'rg> ' --delimiter ':' \
    --bind "start:reload($search),change:reload($search)" \
    --preview 'bat --style=numbers --color=always --highlight-line {2} -- {1} 2>/dev/null || head -n 80 -- {1}' \
    --bind 'enter:execute("$EDITOR" +{2} -- {1})'
}
if (( $+commands[sk] )); then alias skim="sk --ansi -i -c 'rg --color=always --line-number {}'"
else alias skim='findstring'; fi

# Cycle the three checked-in profiles. Keep the selection across logins.
cycle-p10k() {
  local next
  case $_p10k_style in
    lean) next=classic ;;
    classic) next=rainbow ;;
    *) next=lean ;;
  esac
  [[ -r "$HOME/.config/zsh/p10k_profiles/$next.p10k.zsh" ]] || return 1
  print -r -- "$next" >| "$HOME/.config/zsh/p10k-style" || return
  source "$_dot_repo/zsh/.p10k.zsh"
  (( ! $+functions[p10k] )) || p10k reload
  if zle; then zle -M "Prompt style $next"; zle reset-prompt
  else print -r -- "Prompt style $next"; fi
}
zle -N cycle-p10k
bindkey '^[s' cycle-p10k
bindkey '^Xs' cycle-p10k
[[ ! -r "$_local_plugins/zsh-autosuggestions/zsh-autosuggestions.zsh" ]] || source "$_local_plugins/zsh-autosuggestions/zsh-autosuggestions.zsh"
[[ ! -r "$_local_plugins/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh" ]] || source "$_local_plugins/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh"
(( ! $+functions[p10k] )) || p10k finalize

[[ ! -r ~/.config/dotfiles/local.zsh ]] || source ~/.config/dotfiles/local.zsh
