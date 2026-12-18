-- Local snapshots keep first startup offline on Manjaro ARM.
local plugins = vim.fn.expand("~/.local/share/nvim/manjaro-plugins")
local lazy = plugins .. "/lazy.nvim"
if not vim.uv.fs_stat(lazy .. "/lua/lazy/init.lua") then
  vim.opt.number = true
  vim.opt.relativenumber = true
  vim.notify("Restore ~/.local/share/nvim/manjaro-plugins to enable LazyVim.", vim.log.levels.WARN)
  return
end
vim.opt.rtp:prepend(lazy)
vim.g.lazyvim_picker = "snacks"
vim.g.lazyvim_explorer = "snacks"
vim.g.lazyvim_cmp = "blink.cmp"
vim.g.mapleader = " "
vim.g.maplocalleader = [[\]]
vim.g.manjaro_vault = vim.env.OBSIDIAN_VAULT or vim.fn.expand("~/Documents/vault/work")

require("lazy").setup({
  spec = {
    { "LazyVim/LazyVim", import = "lazyvim.plugins", opts = { colorscheme = "vscode", news = { lazyvim = false, neovim = false } } },
    { import = "lazyvim.plugins.extras.coding.mini-comment" },
    { import = "lazyvim.plugins.extras.test.core" },
    { import = "lazyvim.plugins.extras.util.mini-hipatterns" },
    { import = "plugins" },
    { import = "plugins.lsp" },
    { import = "plugins.spectre" },
    { "chrisbra/csv.vim", ft = { "csv" } },

    -- No parsers, build tools or language servers are downloaded on first run.
    { "mason-org/mason.nvim", enabled = false },
    { "mason-org/mason-lspconfig.nvim", enabled = false },
    { "nvim-treesitter/nvim-treesitter", enabled = false },
    { "nvim-treesitter/nvim-treesitter-textobjects", enabled = false },
    { "windwp/nvim-ts-autotag", enabled = false },
    { "folke/tokyonight.nvim", enabled = false },
    { "catppuccin/nvim", name = "catppuccin", enabled = false },
    { "folke/noice.nvim", enabled = false },
    { "folke/snacks.nvim", opts = { animate = { enabled = false }, explorer = { replace_netrw = false } } },
    { "nvim-mini/mini.comment", opts = { options = { custom_commentstring = function() return vim.bo.commentstring end } } },
  },
  dev = { path = plugins, patterns = { "" }, fallback = false },
  install = { missing = false, colorscheme = { "vscode" } },
  checker = { enabled = false },
  rocks = { enabled = false },
  pkg = { enabled = false },
  local_spec = false,
  performance = { rtp = { disabled_plugins = { "gzip", "tarPlugin", "tohtml", "tutor", "zipPlugin" } } },
})
