return {
  "nvim-mini/mini.files",
  opts = {
    options = { use_as_default_explorer = false },
    mappings = {
      go_in_plus = "L",
      go_out_plus = "H",
      scroll_preview_down = "<C-d>",
      scroll_preview_up = "<C-u>",
    },
    windows = {
      preview = true,
      width_preview = 90,
    },
  },
  keys = {
    { "<leader>fm", function() require("mini.files").open(vim.api.nvim_buf_get_name(0) ~= "" and vim.api.nvim_buf_get_name(0) or vim.uv.cwd(), true) end, desc = "Open mini.files (Directory of Current File)" },
    { "<leader>fM", function() require("mini.files").open(vim.uv.cwd(), true) end, desc = "Open mini.files (CWD)" },
    { "<leader>fd", function() require("mini.files").open(vim.fn.isdirectory(vim.fn.expand("~/dotfiles")) == 1 and vim.fn.expand("~/dotfiles") or vim.fn.stdpath("config"), true) end, desc = "Open mini.files at ~/dotfiles" },
    { "<leader>ft", function() require("mini.files").open(vim.fn.isdirectory(vim.fn.expand("~/ax-livia/test")) == 1 and vim.fn.expand("~/ax-livia/test") or vim.uv.cwd(), true) end, desc = "Open mini.files at ~/ax-livia/test" },
  },
}
