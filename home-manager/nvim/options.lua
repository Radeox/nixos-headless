-- Leader keys (must be set before plugins/keymaps)
vim.g.mapleader = " "
vim.g.maplocalleader = "\\"

local opt = vim.opt

-- UI & Display
opt.number = true
opt.relativenumber = false
opt.signcolumn = "yes"
opt.wrap = false
opt.cursorline = true
opt.termguicolors = true
opt.scrolloff = 4
opt.sidescrolloff = 8
opt.laststatus = 3

-- Behavior
opt.mouse = "a"
opt.mousescroll = "ver:1,hor:4"
opt.clipboard = "unnamedplus"
opt.spell = false
opt.undofile = true
opt.splitright = true
opt.splitbelow = true
opt.updatetime = 250
opt.timeoutlen = 300

-- Search
opt.ignorecase = true
opt.smartcase = true

-- Indentation defaults
opt.expandtab = true
opt.shiftwidth = 2
opt.tabstop = 2
opt.smartindent = true

-- Diagnostics
vim.diagnostic.config({
  virtual_text = true,
  underline = true,
  severity_sort = true,
})

-- Native Treesitter highlighting (Neovim 0.12+)
vim.api.nvim_create_autocmd("FileType", {
  group = vim.api.nvim_create_augroup("TreesitterStart", { clear = true }),
  callback = function(args)
    if pcall(vim.treesitter.start, args.buf) then
      vim.bo[args.buf].indentexpr = "v:lua.require'nvim-treesitter'.indentexpr()"
    end
  end,
})

-- Exclude GVFS network mounts from oldfiles so pickers never block on stale shares
vim.api.nvim_create_autocmd("VimEnter", {
  group = vim.api.nvim_create_augroup("FilterGvfsOldfiles", { clear = true }),
  callback = function()
    vim.v.oldfiles = vim.tbl_filter(function(f)
      return not f:match("^/run/user/%d+/gvfs/")
    end, vim.v.oldfiles)
  end,
})
