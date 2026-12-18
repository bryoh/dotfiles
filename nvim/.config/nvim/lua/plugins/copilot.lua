local node = vim.fn.expand("~/.local/share/dotfiles/current/bin/copilot-node")

return {
  "zbirenbaum/copilot.lua",
  cmd = "Copilot",
  event = "VeryLazy",
  opts = {
    copilot_node_command = vim.fn.executable(node) == 1 and node or "node",
    suggestion = { auto_trigger = true },
  },
}
