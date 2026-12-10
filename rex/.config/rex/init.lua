-- Rex configuration, migrated from tmux, Herdr, Ghostty and WezTerm.

-- tmux (~/.config/tmux/tmux.conf), prefix ctrl+b
-- Send ctrl+b itself through to programs that use it.
rex.bind("ctrl+b>ctrl+b", "pane.send_key", { key = "ctrl+b" })

rex.bind("ctrl+b>h", "pane.focus", { direction = "left" })
rex.bind("ctrl+b>j", "pane.focus", { direction = "down" })
rex.bind("ctrl+b>k", "pane.focus", { direction = "up" })
rex.bind("ctrl+b>l", "pane.focus", { direction = "right" })
rex.bind("ctrl+b>r", "client.config.reload")
rex.bind("ctrl+b>s", "pane.split", { direction = "down" })
rex.bind("ctrl+b>v", "pane.split", { direction = "right" })
rex.bind("ctrl+b>x", "pane.close")
rex.unbind("cmd+w")

-- Repeat mode stands in for tmux's bind -r: ctrl+b then ctrl+r enters it,
-- enter or escape leaves it.
rex.mode("repeat", { exclusive = true })
rex.bind("ctrl+b>ctrl+r", "client.mode.enter", { name = "repeat" })
rex.bind("repeat/enter", "client.mode.exit")
rex.bind("repeat/escape", "client.mode.exit")
rex.bind("repeat/r", "client.config.reload")

-- WezTerm (~/.config/wezterm/wezterm.lua)
rex.bind("ctrl+shift+k", "com.superlogical.terminal.clear")
rex.bind("ctrl+shift+e", "client.tab.rename")
