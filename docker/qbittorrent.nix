{ lib, ... }:
{
  # Headless BitTorrent client with WebUI (port 8080)
  services.qbittorrent = {
    enable = true;
    group = "media";
    webuiPort = 8080;
    torrentingPort = 6881;
    openFirewall = false;
    serverConfig = {
      LegalNotice.Accepted = true;
      Preferences.WebUI = {
        Username = "admin";
        Password_PBKDF2 = ''"@ByteArray(rQsaq2Y9tOnG0EW2/EQHUQ==:BEpyYGVvMv95ciMQugBbJhvxw5oNbbAFVg8ZX9I1RJ2HCb/IPytB4m3Yp1e0l7wIGiBoqhODaePEktejaXsRJA==)"'';
        AuthSubnetWhitelistEnabled = true;
        AuthSubnetWhitelist = "100.105.0.0/16"; # Bypass auth for NetBird peers
      };
      BitTorrent.Session = {
        DefaultSavePath = "/home/radeox/Storage/Downloads";
        GlobalMaxRatio = 2; # Stop at 2.0 ratio
        GlobalMaxSeedingMinutes = 10080; # Or after 7 days of seeding
        GlobalMaxInactiveSeedingMinutes = 2880; # Or after 48 hours of inactivity
        ShareLimitAction = "Stop"; # Stop torrent when limit is reached (Sonarr/Radarr handle removal after import)
      };
    };
  };

  # BitTorrent peers open globally (LAN + NetBird); WebUI only on NetBird
  networking.firewall = {
    allowedTCPPorts = [ 6881 ];
    allowedUDPPorts = [ 6881 ];
    interfaces."nb-wt0".allowedTCPPorts = [
      8080 # qBittorrent WebUI
    ];
  };

  systemd.services.qbittorrent.serviceConfig = {
    UMask = lib.mkForce "0002";
    # Keep /home isolated while exposing only /home/radeox/Storage read-write
    ProtectHome = lib.mkForce "tmpfs";
    BindPaths = [ "/home/radeox/Storage" ];
  };
}
