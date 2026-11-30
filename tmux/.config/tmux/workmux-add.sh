#!/usr/bin/env bash

printf 'Branch: '
IFS= read -r branch || exit 0
[[ -z "$branch" ]] && exit 0

if workmux add -- "$branch"; then
  exit 0
fi

printf '\nCould not create worktree. Press Enter to close.'
read -r
exit 1
