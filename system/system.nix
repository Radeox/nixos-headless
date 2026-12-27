{ pkgs, ... }:
{
  nix = {
    # Enable flakes
    settings.experimental-features = [
      "nix-command"
      "flakes"
    ];

    # Enable auto-optimisation of the store
    optimise.automatic = true;
    settings.auto-optimise-store = true;

    # Enable automatic garbage collection
    gc = {
      automatic = true;
      dates = "daily";
      options = "--delete-older-than 7d";
    };
  };

  # Allow unfree packages
  nixpkgs.config.allowUnfree = true;

  # KO: Workaround for broken python3.14-3.14.11-doc build in nixpkgs (Sphinx 9.2.0)
  documentation.doc.enable = false;

  system = {
    stateVersion = "24.05";

    # Pretty rebuild messages
    activationScripts.diff = {
      supportsDryActivation = true;
      text = ''
        ${pkgs.nvd}/bin/nvd --nix-bin-dir=${pkgs.nix}/bin diff /run/current-system "$systemConfig"
      '';
    };
  };
}
