{ ... }:
{
  # Indexer manager (port 9696)
  services.prowlarr = {
    enable = true;
    openFirewall = false;
  };

  networking.firewall.interfaces."nb-wt0".allowedTCPPorts = [
    9696 # Prowlarr
  ];
}
