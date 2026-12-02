{ lib, ... }:
{
  # Movies manager (port 7878)
  services.radarr = {
    enable = true;
    group = "media";
    openFirewall = false;
  };

  networking.firewall.interfaces."nb-wt0".allowedTCPPorts = [
    7878 # Radarr
  ];

  systemd.services.radarr.serviceConfig = {
    UMask = lib.mkForce "0002";
    # Keep /home isolated while exposing only /home/radeox/Storage read-write
    ProtectHome = lib.mkForce "tmpfs";
    BindPaths = [ "/home/radeox/Storage" ];
  };
}
