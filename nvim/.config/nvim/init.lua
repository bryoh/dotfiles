-- Direct launches outside Zsh should find the same optional tools.
local bin = vim.fn.expand("~/.local/share/dotfiles/development/current/bin")
if vim.fn.isdirectory(bin) == 1 then
  if not vim.tbl_contains(vim.split(vim.env.PATH, ":", { plain = true }), bin) then
    vim.env.PATH = bin .. ":" .. vim.env.PATH
  end
  if vim.fn.executable(bin .. "/debugpy-python") == 1 then
    vim.env.DEBUGPY_PYTHON = vim.env.DEBUGPY_PYTHON or (bin .. "/debugpy-python")
  end
end

-- Use the same modules for whole-directory and individual Stow links.
require("config.lazy")
