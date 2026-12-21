-- Options are automatically loaded before lazy.nvim startup
-- Default options that are always set: https://github.com/LazyVim/LazyVim/blob/main/lua/lazyvim/config/options.lua
-- Add any additional options here
local opt = vim.opt
local opt_global = vim.opt_global
local fn = vim.fn -- invoke vim-functions in lua

-- vim.g.editorconfig = false
-- vim.g.mapleader = [[ ]]
vim.g.maplocalleader = [[\]]
-- Copilot draws inline suggestions. Blink still provides the completion menu.
vim.g.ai_cmp = false

-- Prefer the host clipboard in local tmux sessions, including WSL without X11.
local wsl = vim.fn.has("wsl") == 1 or (vim.env.WSL_INTEROP or "") ~= "" or (vim.env.WSL_DISTRO_NAME or "") ~= ""
local desktop = vim.env.DISPLAY or vim.env.WAYLAND_DISPLAY or vim.fn.has("macunix") == 1 or wsl
if vim.env.SSH_TTY or vim.env.SSH_CONNECTION or (vim.env.TMUX and not desktop) then
  vim.opt.clipboard = "unnamedplus"

  local function copy(lines, _)
    local s = table.concat(lines, "\n")
    local b64 = vim.base64.encode(s)
    local osc = "\x1b]52;c;" .. b64 .. "\x07"
    if vim.env.TMUX then
      osc = "\x1bPtmux;\x1b" .. osc .. "\x1b\\"
    end
    io.stdout:write(osc)
  end

  local function paste()
    return { vim.fn.split(vim.fn.getreg(""), "\n"), vim.fn.getregtype("") }
  end

  vim.g.clipboard = {
    name = "OSC 52",
    copy = { ["+"] = copy, ["*"] = copy },
    paste = { ["+"] = paste, ["*"] = paste },
  }
elseif wsl and vim.fn.executable("dot-clipboard") == 1 then
  vim.g.clipboard = {
    name = "Windows clipboard",
    copy = { ["+"] = "dot-clipboard copy", ["*"] = "dot-clipboard copy" },
    paste = { ["+"] = "dot-clipboard paste", ["*"] = "dot-clipboard paste" },
    cache_enabled = 0,
  }
end
