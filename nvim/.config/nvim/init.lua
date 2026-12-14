vim.opt.messagesopt:append { "maxheight:50", "timeout:4500" }

require("vim._core.ui2").enable {
  enable = true,
  msg = {
    targets = "cmd", -- options: cmd(classic), msg(similar to noice)
    pager = { height = 1 },
    msg = { height = 0.5 },
    dialog = { height = 0.5 },
  },
}

require "ajorgensen.core"
require "ajorgensen.pack"
require "theme"
