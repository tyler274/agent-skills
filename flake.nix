{
  description = "Canonical agent skills source with composable profiles and zero-IFD Home Manager module";

  inputs = { };

  outputs =
    { self }:
    let
      hmModule = import ./nix/home-manager-module.nix { inherit self; };
    in
    {
      homeManagerModules = {
        default = hmModule;
        agentSkills = hmModule;
      };
    };
}
