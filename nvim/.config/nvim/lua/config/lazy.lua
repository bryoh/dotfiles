-- Startup stays offline. The installer checks every plugin before activation.
local plugins = vim.fn.expand("~/.local/share/dotfiles/current/nvim")
if vim.fn.isdirectory(plugins) == 0 then
  plugins = vim.fn.expand("~/.local/share/nvim/manjaro-plugins")
end
local lazy = plugins .. "/lazy.nvim"
if not (vim.uv or vim.loop).fs_stat(lazy .. "/lua/lazy/init.lua") then
  vim.opt.number = true
  vim.opt.relativenumber = true
  vim.notify("Run ./stow-dotfiles in your dotfiles checkout to enable LazyVim.", vim.log.levels.WARN)
  return
end
vim.opt.rtp:prepend(lazy)
vim.g.lazyvim_picker = "snacks"
vim.g.lazyvim_explorer = "snacks"
vim.g.lazyvim_cmp = "blink.cmp"
vim.g.mapleader = " "
vim.g.maplocalleader = [[\]]
-- Don't import extras or lockfiles left behind by a different LazyVim setup.
vim.g.lazyvim_json = vim.fn.stdpath("state") .. "/dotfiles-lazyvim.json"
vim.g.obsidian_vault = vim.env.OBSIDIAN_VAULT or vim.fn.expand("~/Documents/vault/work")

require("lazy").setup({
  root = vim.fn.stdpath("data") .. "/dotfiles-lazy",
  lockfile = vim.fn.stdpath("state") .. "/dotfiles-lazy-lock.json",
  spec = {
    { "LazyVim/LazyVim", import = "lazyvim.plugins", opts = { colorscheme = "vscode", news = { lazyvim = false, neovim = false } } },
    { import = "lazyvim.plugins.extras.ai.copilot-chat" },
    { import = "lazyvim.plugins.extras.coding.mini-comment" },
    { import = "lazyvim.plugins.extras.test.core" },
    { import = "lazyvim.plugins.extras.util.mini-hipatterns" },
    -- A folded Stow directory can also contain old, unpinned plugin specs.
    { import = "plugins.aerial_nvim" },
    { import = "plugins.bufferline" },
    { import = "plugins.copilot" },
    { import = "plugins.dressing" },
    { import = "plugins.gitsigns" },
    { import = "plugins.init" },
    { import = "plugins.lsp.dap" },
    { import = "plugins.lsp.lspconfig" },
    { import = "plugins.markdown" },
    { import = "plugins.mini-files" },
    { import = "plugins.neo-tree" },
    { import = "plugins.nvim-cmp" },
    { import = "plugins.obsidian" },
    { import = "plugins.overseer" },
    { import = "plugins.spectre.spectre" },
    { import = "plugins.telescope" },
    { import = "plugins.tmux_nvim" },
    { import = "plugins.vscode_nvim" },
    { "chrisbra/csv.vim", ft = { "csv" } },

    -- No parsers, build tools or language servers are downloaded on first run.
    { "mason-org/mason.nvim", enabled = false },
    { "mason-org/mason-lspconfig.nvim", enabled = false },
    { "nvim-treesitter/nvim-treesitter", enabled = false },
    { "nvim-treesitter/nvim-treesitter-textobjects", enabled = false },
    { "windwp/nvim-ts-autotag", enabled = false },
    { "folke/tokyonight.nvim", enabled = false },
    { "catppuccin/nvim", name = "catppuccin", enabled = false },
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
