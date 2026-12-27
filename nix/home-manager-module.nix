{ self }:
{
  config,
  lib,
  ...
}:
let
  cfg = config.programs.agentSkills;
  profilesData = builtins.fromJSON (builtins.readFile (self + "/profiles.json"));
  availableProfiles = builtins.attrNames profilesData;
  profileSkills = lib.concatMap (p: profilesData.${p}) cfg.profiles;
  selectedSkills = lib.unique (profileSkills ++ cfg.extraSkills);
  validSkillName = s: builtins.match "^[a-z0-9][a-z0-9-]*$" s != null;
in
{
  options.programs.agentSkills = {
    enable = lib.mkEnableOption "managed per-skill links from tyler274/agent-skills";

    profiles = lib.mkOption {
      type = lib.types.listOf (lib.types.enum availableProfiles);
      default = [ "shared" ];
      description = "Profile names from profiles.json to link into ~/.agents/skills/<skill>/SKILL.md.";
    };

    extraSkills = lib.mkOption {
      type = lib.types.listOf lib.types.str;
      default = [ ];
      description = "Additional skill names from .agents/skills/<skill>/SKILL.md to link individually.";
    };
  };

  config = lib.mkIf cfg.enable {
    assertions = [
      {
        assertion = builtins.all validSkillName cfg.extraSkills;
        message = "programs.agentSkills.extraSkills entries must be lowercase alphanumeric/hyphen skill names.";
      }
      {
        assertion = builtins.all (
          s: builtins.pathExists (self + "/.agents/skills/${s}/SKILL.md")
        ) selectedSkills;
        message = "programs.agentSkills: every selected skill must exist under .agents/skills/<skill>/SKILL.md.";
      }
    ];

    # Emit per-skill SKILL.md links only; never replace ~/.agents/skills/ as a whole
    # so sibling user skills (for example hf-cli or orca-*) remain untouched.
    home.file = lib.listToAttrs (
      map (skill: {
        name = ".agents/skills/${skill}/SKILL.md";
        value = {
          source = "${self}/.agents/skills/${skill}/SKILL.md";
        };
      }) selectedSkills
    );
  };
}
