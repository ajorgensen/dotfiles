if [[ -n "$ZSH_DEBUGRC" ]]; then
    zmodload zsh/zprof
fi

source "$HOME/.zsh/env.zsh"
source "$HOME/.zsh/options.zsh"
source "$HOME/.zsh/tools.zsh"
source "$HOME/.zsh/completion.zsh"
source "$HOME/.zsh/prompt.zsh"
source "$HOME/.zsh/keybindings.zsh"
source "$HOME/.zsh/aliases.zsh"
source "$HOME/.zsh/functions.zsh"

# Direnv
eval "$(direnv hook zsh)"

# Machine-specific overrides
[[ -f "$HOME/.local.zshrc" ]] && source "$HOME/.local.zshrc"

# Keep personal script wrappers ahead of Homebrew, version managers, and local overrides.
addToPathFront "$HOME/scripts"

if command -v zoxide >/dev/null 2>&1; then
    eval "$(zoxide init zsh)"
fi

if command -v workmux >/dev/null 2>&1; then
  eval "$(workmux completions zsh)"
fi

if [[ -n "$ZSH_DEBUGRC" ]]; then
    zprof
fi

if command -v wt >/dev/null 2>&1; then eval "$(command wt config shell init zsh)"; fi

# Attach to or create a tmux session named after the current directory
alias t='tmux new -A -s "$(basename "$PWD" | tr . _)"'
