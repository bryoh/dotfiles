-- Options are automatically loaded before lazy.nvim startup
-- Default options that are always set: https://github.com/LazyVim/LazyVim/blob/main/lua/lazyvim/config/options.lua
-- Add any additional options here
local opt = vim.opt
local opt_global = vim.opt_global
local fn = vim.fn -- invoke vim-functions in lua

-- vim.g.editorconfig = false
-- vim.g.mapleader = [[ ]]
vim.g.maplocalleader = [[\]]
-- vim.g.codeium_chat_embedded = true
-- vim.g.codeium_chat_in_editor = true

-- WSL exposes the Windows clipboard through these commands. Prefer them over
-- xclip/xsel because DISPLAY can point to an unavailable WSLg X server.
vim.g.clipboard = {
  name = "WslClipboard",
  copy = {
    ["+"] = { "clip.exe" },
    ["*"] = { "clip.exe" },
  },
  paste = {
    ["+"] = { "powershell.exe", "-NoProfile", "-Command", "Get-Clipboard" },
    ["*"] = { "powershell.exe", "-NoProfile", "-Command", "Get-Clipboard" },
  },
  cache_enabled = 0,
}
