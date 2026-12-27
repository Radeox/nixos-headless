{ ... }:
{
  # FlareSolverr (internal only, port 8191)
  services.flaresolverr = {
    enable = true;
    port = 8191;
    openFirewall = false;
  };

  # FlareSolverr passes LANG to Chromium via --accept-lang and only matches
  # English page titles (e.g. "Just a moment..."), so override the system it_IT.UTF-8 locale.
  systemd.services.flaresolverr.environment = {
    LANG = "en_US.UTF-8";
  };
}
