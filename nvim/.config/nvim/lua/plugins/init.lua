return {
  { "nvim-lua/plenary.nvim", lazy = true },
  {
    "karb94/neoscroll.nvim",
    event = "VeryLazy",
    -- Leave Ctrl+f and Ctrl+b to LazyVim's Noice mappings for LSP popups.
    opts = { mappings = { "<C-u>", "<C-d>", "<C-y>", "<C-e>", "zt", "zz", "zb" } },
  },
}
