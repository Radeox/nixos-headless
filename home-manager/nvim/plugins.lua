-- Snacks.nvim (dashboard, picker, explorer, bufdelete, notifications)
require("snacks").setup({
  bigfile = { enabled = true },
  bufdelete = { enabled = true },
  explorer = { enabled = true },
  indent = { enabled = true },
  notifier = { enabled = true },
  picker = { enabled = true },
  quickfile = { enabled = true },
  dashboard = {
    enabled = true,
    sections = {
      { section = "header" },
      { section = "keys", gap = 1, padding = 1 },
    },
    preset = {
      keys = {
        { icon = " ", key = "f", desc = "Find File", action = ":lua Snacks.dashboard.pick('files')" },
        { icon = " ", key = "n", desc = "New File", action = ":ene | startinsert" },
        { icon = " ", key = "g", desc = "Find Text", action = ":lua Snacks.dashboard.pick('live_grep')" },
        { icon = " ", key = "r", desc = "Recent Files", action = ":lua Snacks.dashboard.pick('oldfiles')" },
        { icon = " ", key = "c", desc = "Config", action = ":lua Snacks.dashboard.pick('files', {cwd = '/etc/nixos/home-manager/nvim'})" },
        { icon = " ", key = "q", desc = "Quit", action = ":qa" },
      },
      header = table.concat({
        "⠀⠀⠀⠀⠀⠀⠀⠀⢀⣀⣀⡀⠀⠀⠀⠀⡶⠖⣶⠤⢀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀",
        "⠀⠀⠀⠀⢀⣠⡴⠚⡉⠡⢈⠙⢦⣴⠞⠛⠳⣦⡘⠛⢩⣿⣦⠀⠀⠀⠀⠀⠀⢀⣀⣀⠀⠀⠀⠀⢀⣀⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀",
        "⠀⠀⠀⠀⠛⠷⢤⣴⣀⣁⣂⣬⣼⣇⣤⡌⠐⢈⠻⡦⠘⠛⡛⣧⠀⠀⠀⠀⣰⠏⠀⠙⣧⣀⣀⣴⠋⠈⠙⣆⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀",
        "⠀⠀⠀⠀⡀⠀⣶⠶⠻⢧⡀⢹⣻⡟⣿⠃⣾⣧⠁⣰⣄⠙⣿⣛⠀⣀⣀⣰⠇⠀⠀⠀⠸⢻⠻⠃⠀⠀⠀⢘⣆⣀⡀⠀⠀⠀⠀⠀⠀⠀",
        "⠀⢀⣴⣾⡝⠛⠛⣀⣴⣾⠧⢼⣯⣧⣿⡷⠇⣻⣀⣯⢹⡀⢄⡿⠀⣉⣽⢿⠃⠠⡾⠆⢠⣷⠄⠰⡷⠀⠘⣿⡽⣧⣀⠀⠀⠀⠀⠀⠀⠀",
        "⢀⡤⠶⠖⠋⣐⣴⠟⠁⡀⠄⡂⠈⣿⣿⠶⠶⢦⣍⠉⠈⠙⠛⠁⠀⢠⠏⠀⠀⢀⣀⣀⣀⣀⡀⠀⠀⠀⠀⠀⠀⠘⣇⠀⠀⠀⠀⠀⠀⠀",
        "⡾⠷⢶⡌⠐⠈⡁⢄⣂⡰⢸⡿⣦⣿⣿⢀⠐⡀⠌⣧⠀⠀⠀⠀⢀⣾⣰⠖⠛⠉⠉⠈⢻⡿⣽⠷⣦⡀⠀⠀⠀⢰⣿⡆⠀⠀⠀⠀⠀⠀",
        "⢴⠛⠉⢰⡟⣧⠀⣸⡟⣇⢈⣷⢹⣿⣿⢦⣔⡀⢂⣿⠀⠀⠀⡴⢋⣿⣿⡆⠀⠀⠀⠀⠀⢷⣾⣿⠋⠁⠀⠀⠀⠀⠙⣻⡄⠀⠀⠀⠀⠀",
        "⠸⢦⣥⡾⠁⠿⣤⠼⠇⠛⠋⠀⠀⣿⣿⠀⠈⠉⠉⠁⠀⠀⠘⢷⡟⠮⣝⣇⠀⠀⠀⠀⢀⣀⡿⠁⠀⠀⠀⠀⠀⠀⠸⣿⣧⠀⠀⠀⠀⠀",
        "⠀⠀⠀⠀⠀⠀⠀⢸⡏⠉⠉⠉⠉⠉⠉⠉⠉⠉⠉⣻⠀⠀⠀⢸⠇⠀⠀⠻⠤⠶⠖⠛⠉⠁⠀⠀⠀⠀⠀⠀⠀⠀⠀⠉⢹⡀⠀⠀⠀⠀",
        "⠀⠀⠀⠀⠀⠀⠀⢸⡇⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⣹⠀⠀⠀⢸⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠘⡇⠀⠀⠀⠀",
        "⠀⠀⠀⠀⠀⠀⠀⠈⠓⣶⠶⠶⠶⠶⠶⠶⠶⠶⣶⠛⠀⠀⠀⢸⡄⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢘⡇⠀⣴⣿⣦",
        "⠀⠀⠀⠀⠀⠀⠀⠀⠀⢻⠀⠀⠀⠀⠀⠀⠀⢠⡇⠀⠀⠀⠀⠈⣧⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⣸⣤⣾⣅⣩⠏",
        "⠀⠀⠀⠀⠀⠀⠀⠀⠀⢸⡇⠀⠀⠀⠀⠀⠀⣸⠁⠀⠀⠀⠀⢠⡞⠳⡦⠀⠀⠀⠀⠀⠀⠀⣠⠦⣤⡀⠀⠀⠀⠀⠀⢠⣿⣇⣼⠿⠋⠀",
        "⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠓⠒⠒⠖⠲⠒⠒⠛⠀⠀⠀⠀⠀⠀⠙⠓⠒⠒⠒⠒⠒⠦⠶⠴⠿⠶⠶⠴⠖⠒⠒⠒⠚⠛⠉⠁⠀⠀⠀⠀",
      }, "\n"),
    },
  },
})

-- Completion (blink.cmp)
require("blink.cmp").setup({
  keymap = { preset = "enter" },
  appearance = {
    nerd_font_variant = "mono",
  },
  completion = {
    documentation = { auto_show = true },
  },
  sources = {
    default = { "lsp", "path", "snippets", "buffer" },
  },
})

-- Formatting (conform.nvim)
require("conform").setup({
  format_on_save = {
    timeout_ms = 1000,
    lsp_format = "fallback",
  },
  formatters_by_ft = {
    python = { "ruff_organize_imports", "ruff_format" },
    htmldjango = { "djlint" },
    lua = { "stylua" },
    nix = { "nixpkgs_fmt" },
    sh = { "shfmt" },
    bash = { "shfmt" },
    scss = { "prettier" },
    css = { "prettier" },
    html = { "prettier" },
    json = { "prettier" },
    yaml = { "prettier" },
    markdown = { "prettier" },
    javascript = { "deno_fmt" },
    typescript = { "deno_fmt" },
    javascriptreact = { "deno_fmt" },
    typescriptreact = { "deno_fmt" },
  },
})

-- Bufferline & Lualine (initialized on VimEnter so they pick up Stylix's MiniBase16 palette)
vim.api.nvim_create_autocmd("VimEnter", {
  group = vim.api.nvim_create_augroup("ThemeAwareUI", { clear = true }),
  callback = function()
    local p = _G.MiniBase16 and _G.MiniBase16.config and _G.MiniBase16.config.palette or nil

    local bl_highlights = nil
    local lualine_theme = "auto"

    if p then
      vim.api.nvim_set_hl(0, "WinSeparator", { fg = p.base02, bg = "NONE" })

      bl_highlights = {
        fill = { bg = p.base01 },
        background = { fg = p.base04, bg = p.base01 },
        buffer_visible = { fg = p.base05, bg = p.base01 },
        buffer_selected = { fg = p.base06, bg = p.base00, bold = true, italic = false },
        close_button = { fg = p.base03, bg = p.base01 },
        close_button_visible = { fg = p.base04, bg = p.base01 },
        close_button_selected = { fg = p.base05, bg = p.base00 },
        modified = { fg = p.base0A, bg = p.base01 },
        modified_visible = { fg = p.base0A, bg = p.base01 },
        modified_selected = { fg = p.base0A, bg = p.base00 },
        separator = { fg = p.base02, bg = p.base01 },
        separator_visible = { fg = p.base02, bg = p.base01 },
        separator_selected = { fg = p.base02, bg = p.base00 },
        indicator_selected = { fg = p.base0D, bg = p.base00 },
        indicator_visible = { fg = p.base02, bg = p.base01 },
        tab = { fg = p.base04, bg = p.base01 },
        tab_selected = { fg = p.base06, bg = p.base00, bold = true },
        tab_separator = { fg = p.base02, bg = p.base01 },
        tab_separator_selected = { fg = p.base02, bg = p.base00 },
        offset_separator = { fg = p.base02, bg = p.base01 },
        duplicate = { fg = p.base03, bg = p.base01, italic = true },
        duplicate_visible = { fg = p.base04, bg = p.base01, italic = true },
        duplicate_selected = { fg = p.base05, bg = p.base00, italic = true },
      }

      lualine_theme = {
        normal = {
          a = { bg = p.base0D, fg = p.base00, gui = "bold" },
          b = { bg = p.base02, fg = p.base05 },
          c = { bg = p.base01, fg = p.base04 },
        },
        insert = {
          a = { bg = p.base0B, fg = p.base00, gui = "bold" },
          b = { bg = p.base02, fg = p.base05 },
          c = { bg = p.base01, fg = p.base04 },
        },
        visual = {
          a = { bg = p.base0E, fg = p.base00, gui = "bold" },
          b = { bg = p.base02, fg = p.base05 },
          c = { bg = p.base01, fg = p.base04 },
        },
        replace = {
          a = { bg = p.base08, fg = p.base00, gui = "bold" },
          b = { bg = p.base02, fg = p.base05 },
          c = { bg = p.base01, fg = p.base04 },
        },
        command = {
          a = { bg = p.base0A, fg = p.base00, gui = "bold" },
          b = { bg = p.base02, fg = p.base05 },
          c = { bg = p.base01, fg = p.base04 },
        },
        inactive = {
          a = { bg = p.base01, fg = p.base03, gui = "bold" },
          b = { bg = p.base01, fg = p.base03 },
          c = { bg = p.base01, fg = p.base03 },
        },
      }
    end

    require("bufferline").setup({
      options = {
        themable = true,
        diagnostics = "nvim_lsp",
        separator_style = "thin",
        show_buffer_close_icons = true,
        show_close_icon = false,
        close_command = function(n)
          Snacks.bufdelete(n)
        end,
        right_mouse_command = function(n)
          Snacks.bufdelete(n)
        end,
        offsets = {
          {
            filetype = "snacks_layout_box",
            text = "",
            highlight = "BufferLineFill",
            separator = false,
          },
        },
      },
      highlights = bl_highlights,
    })

    require("lualine").setup({
      options = {
        theme = lualine_theme,
        globalstatus = true,
        component_separators = { left = "│", right = "│" },
        section_separators = { left = "", right = "" },
      },
    })
  end,
})

-- Which-key
local wk = require("which-key")
wk.setup({})
wk.add({
  { "<Leader>b", group = "Buffer" },
  { "<Leader>f", group = "Find" },
  { "<Leader>g", group = "Git" },
  { "<Leader>l", group = "LSP" },
})

-- Gitsigns
require("gitsigns").setup({
  on_attach = function(bufnr)
    local gs = require("gitsigns")
    local function gmap(mode, lhs, rhs, desc)
      vim.keymap.set(mode, lhs, rhs, { buffer = bufnr, desc = desc })
    end

    gmap("n", "]h", function()
      gs.nav_hunk("next")
    end, "Next git hunk")
    gmap("n", "[h", function()
      gs.nav_hunk("prev")
    end, "Previous git hunk")
    gmap("n", "<Leader>gp", gs.preview_hunk, "Preview hunk")
    gmap("n", "<Leader>gs", gs.stage_hunk, "Stage hunk")
    gmap("n", "<Leader>gr", gs.reset_hunk, "Reset hunk")
    gmap("n", "<Leader>gb", gs.blame_line, "Blame line")
  end,
})
