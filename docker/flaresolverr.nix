{ ... }:
{
  # FlareSolverr (internal only, port 8191)
  services.flaresolverr = {
    enable = true;
    port = 8191;
    openFirewall = false;
  };
}
