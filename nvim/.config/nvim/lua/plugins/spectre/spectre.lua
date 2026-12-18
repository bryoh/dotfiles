return {
  "nvim-pack/nvim-spectre",
  dependencies = {
    "nvim-lua/plenary.nvim",
    "MunifTanjim/nui.nvim",
    { "grapp-dev/nui-components.nvim", dependencies = { "MunifTanjim/nui.nvim" } },
  },
  opts = {},
  config = function(_, opts)
    require("spectre").setup(opts)
    vim.api.nvim_create_user_command("SearchReplace", function(command)
      local scope = command.args
      if scope == "toggle" then
        require("search_replace").toggle()
        return
      end
      require("search_replace").open({
        file = scope == "file",
        word = scope == "word",
        selection = scope == "selection",
      })
    end, {
      nargs = "?",
      desc = "Open the Spectre search and replace sidebar",
      complete = function()
        return { "file", "word", "selection", "toggle" }
      end,
    })
  end,
}
