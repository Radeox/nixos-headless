# Antigravity plugins/skills, shared across machines.
# Every subdirectory here is a plugin (plugin.json + skills/<name>/SKILL.md)
# and is linked to ~/.gemini/config/plugins/<dir>. Add a dir, it gets deployed.
# Note: flakes only see git-tracked files, so `git add` new plugins first.
{ lib, ... }:
let
  entries = builtins.readDir ./.;
  pluginNames = builtins.attrNames (lib.filterAttrs (_: type: type == "directory") entries);

  # Keep secrets and junk out of the (world-readable) nix store.
  excluded = [
    ".env"
    ".git"
    "__pycache__"
    ".pytest_cache"
  ];
  clean =
    path:
    lib.cleanSourceWith {
      src = path;
      filter = p: _type: !(builtins.elem (baseNameOf p) excluded);
    };
in
{
  home.file = lib.genAttrs' pluginNames (
    name: lib.nameValuePair ".gemini/config/plugins/${name}" { source = clean (./. + "/${name}"); }
  );
}
