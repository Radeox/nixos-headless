{ inputs, pkgs, ... }:
{
  programs = {
    # Bat configuration
    bat = {
      enable = true;
      extraPackages = with pkgs.bat-extras; [
        batdiff
        batgrep
        batman
        batwatch
        prettybat
      ];
    };
  };

  # Add agy & herdr
  home.packages = [
    pkgs.herdr-core
    inputs.antigravity-nix.packages.x86_64-linux.google-antigravity-cli
  ];
}
