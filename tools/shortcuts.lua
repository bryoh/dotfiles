-- Read the installed mappings after LazyVim loads the user keymaps.
vim.api.nvim_exec_autocmds("User", { pattern = "VeryLazy" })
for _, mode in ipairs({ "n", "x", "i", "t" }) do
  for _, map in ipairs(vim.api.nvim_get_keymap(mode)) do
    if map.desc and map.desc ~= "" and not map.lhs:match("^<Plug>") then
      local lhs = map.lhs:gsub("^ ", "<Space>")
      io.write(mode .. "  " .. lhs .. "  " .. map.desc:gsub("%s+", " ") .. "\n")
    end
  end
end
