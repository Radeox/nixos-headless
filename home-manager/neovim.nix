{ pkgs, ... }:
{
  programs.neovim = {
    enable = true;
    defaultEditor = true;

    # Enable aliases
    viAlias = true;
    vimAlias = true;

    # Enable providers
    withNodeJs = true;
    withPython3 = true;

    # Nix-managed plugins (pinned to flake.lock)
    plugins = with pkgs.vimPlugins; [
      mini-base16
      snacks-nvim
      blink-cmp
      nvim-lspconfig
      conform-nvim
      bufferline-nvim
      lualine-nvim
      which-key-nvim
      gitsigns-nvim
      nvim-web-devicons
      (nvim-treesitter.withPlugins (
        p: with p; [
          bash
          css
          diff
          dockerfile
          git_rebase
          gitcommit
          html
          htmldjango
          javascript
          json
          lua
          luadoc
          markdown
          markdown_inline
          nix
          php
          phpdoc
          python
          query
          regex
          scss
          toml
          tsx
          typescript
          vim
          vimdoc
          yaml
        ]
      ))
    ];

    # LSP servers, formatters, and picker tools (replaces Mason)
    extraPackages = with pkgs; [
      # Picker / Explorer
      ripgrep
      fd

      # Python / Django
      pyright
      ruff
      djlint

      # PHP
      phpactor

      # JavaScript / TypeScript / Web
      deno
      prettier

      # Nix
      nil
      nixpkgs-fmt

      # Shell
      shfmt

      # Lua
      lua-language-server
      stylua
    ];

    initLua = ''
      require("mini.base16").setup({
        palette = {
          base00 = "#292828", base01 = "#32302f", base02 = "#504945", base03 = "#665c54",
          base04 = "#bdae93", base05 = "#ddc7a1", base06 = "#ebdbb2", base07 = "#fbf1c7",
          base08 = "#ea6962", base09 = "#e78a4e", base0A = "#d8a657", base0B = "#a9b665",
          base0C = "#89b482", base0D = "#7daea3", base0E = "#d3869b", base0F = "#bd6f3e",
        },
      })

      require("config.options")
      require("config.plugins")
      require("config.lsp")
      require("config.keymaps")
    '';
  };

  # Deploy Lua configuration modules to ~/.config/nvim/lua/config/
  xdg.configFile."nvim/lua/config".source = ./nvim;
}
