{ lib, ... }:
{
  # TV Shows manager (port 8989)
  services.sonarr = {
    enable = true;
    group = "media";
    openFirewall = false;
  };

  networking.firewall.interfaces."nb-wt0".allowedTCPPorts = [
    8989 # Sonarr
  ];

  systemd.services.sonarr.serviceConfig = {
    UMask = lib.mkForce "0002";
    # Keep /home isolated while exposing only /home/radeox/Storage read-write
    ProtectHome = lib.mkForce "tmpfs";
    BindPaths = [ "/home/radeox/Storage" ];
  };
}
