{ ... }:
{
  # Media request manager (port 5055)
  services.seerr = {
    enable = true;
    port = 5055;
    openFirewall = false;
  };

  networking.firewall.interfaces."nb-wt0".allowedTCPPorts = [
    5055 # Seerr
  ];
}
