local node = vim.fn.expand("~/.local/share/dotfiles/current/bin/copilot-node")

return {
  "zbirenbaum/copilot.lua",
  lazy = false,
  opts = {
    copilot_node_command = vim.fn.executable(node) == 1 and node or "node",
    filetypes = { markdown = true, yaml = true },
    suggestion = {
      enabled = false,
      auto_trigger = false,
      keymap = { accept = false }, -- Blink handles Tab after snippet jumps.
    },
  },
  config = function(_, opts)
    require("copilot").setup(opts)
    local suggestion = require("copilot.suggestion")
    LazyVim.cmp.actions.ai_accept = function()
      if require("copilot.config").suggestion.enabled and suggestion.is_visible() then
        LazyVim.create_undo()
        suggestion.accept()
        return true
      end
    end
  end,
}
