# Support Apple Silicon and Intel Homebrew without overriding the login shell.
for _brew_prefix in "${HOMEBREW_PREFIX:-/opt/homebrew}" /usr/local; do
  if [[ -x $_brew_prefix/bin/brew ]]; then
    path=("$_brew_prefix/bin" "$_brew_prefix/sbin" $path)
    fpath=("$_brew_prefix/share/zsh/site-functions" $fpath)
    break
  fi
done
unset _brew_prefix
path+=("$HOME/go/bin")
if [[ -z $JAVA_HOME && -x /usr/libexec/java_home ]]; then
  _jdk=$(/usr/libexec/java_home 2>/dev/null) && export JAVA_HOME="$_jdk"
  unset _jdk
fi

export PROJECT_HOME="${PROJECT_HOME:-$HOME/src}"
(( ! $+commands[python3] )) || alias python='python3'
(( ! $+commands[pip3] )) || alias pip='pip3'
