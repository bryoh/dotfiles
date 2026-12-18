return {
  "nvim-pack/nvim-spectre",
  event = "VeryLazy",
  opts = {
    is_insert_mode = true,
    mapping = {
      replace_all = {
        map = "<C-A-CR>",
        cmd = "<cmd>lua require('spectre.actions').run_replace()<CR>",
        desc = "Replace all (VS Code: Ctrl+Alt+Enter)",
      },
      replace_current = {
        map = "<C-CR>",
        cmd = "<cmd>lua require('spectre.actions').run_current_replace()<CR>",
        desc = "Replace selected result (VS Code: Ctrl+Enter)",
      },
    },
  },
}
