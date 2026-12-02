{ ... }:
{
  # Shared group for Jellyfin and the *arr stack (read/write & hardlinks)
  users.groups.media.gid = 990;
  users.users.radeox.extraGroups = [ "media" ];

  # Ensure shared directories exist on the same filesystem with setgid + group write
  systemd.tmpfiles.rules = [
    "d /home/radeox/Storage/Media 2775 radeox media -"
    "d /home/radeox/Storage/Downloads 2775 radeox media -"
  ];
}
