{ lib, ... }:
{
  # Subtitles manager (port 6767)
  services.bazarr = {
    enable = true;
    group = "media";
    settings = {
      general.port = 6767;
      translator = {
        translator_type = "lingarr";
        lingarr_url = "http://127.0.0.1:9877";
      };
    };
    openFirewall = false;
  };

  networking.firewall.interfaces."nb-wt0".allowedTCPPorts = [
    6767 # Bazarr
  ];

  systemd.services.bazarr.serviceConfig = {
    UMask = lib.mkForce "0002";
    # Keep /home isolated while exposing only /home/radeox/Storage read-write
    ProtectHome = lib.mkForce "tmpfs";
    BindPaths = [ "/home/radeox/Storage" ];
  };
}
