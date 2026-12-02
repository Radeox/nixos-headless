{ pkgs, ... }:
let
  mkLocalCf =
    name: spec:
    pkgs.writeText "${name}.json" (builtins.toJSON spec);

  # Shared language & release-title Custom Formats (Sonarr v4 & Radarr v5 use the same Language IDs:
  # -2 = Original, 1 = English, 2 = French, 3 = Spanish, 4 = German, 5 = Italian, 8 = Japanese, 11 = Russian)
  commonLocalCfs = {
    "language-italian.json" = mkLocalCf "language-italian" {
      trash_id = "local-language-italian";
      name = "Language: Italian";
      includeCustomFormatWhenRenaming = false;
      specifications = [
        {
          name = "Italian Language";
          implementation = "LanguageSpecification";
          negate = false;
          required = false;
          fields.value = 5;
        }
        {
          name = "Italian Release Tag";
          implementation = "ReleaseTitleSpecification";
          negate = false;
          required = false;
          fields.value = "\\b(ITA|iTA|ITALIAN|iTALiAN)\\b";
        }
      ];
    };

    "language-english-or-original.json" = mkLocalCf "language-english-or-original" {
      trash_id = "local-language-english-or-original";
      name = "Language: English or Original";
      includeCustomFormatWhenRenaming = false;
      specifications = [
        {
          name = "English Language";
          implementation = "LanguageSpecification";
          negate = false;
          required = false;
          fields.value = 1;
        }
        {
          name = "Original Language";
          implementation = "LanguageSpecification";
          negate = false;
          required = false;
          fields.value = -2;
        }
      ];
    };

    "ita-release-groups.json" = mkLocalCf "ita-release-groups" {
      trash_id = "local-ita-release-groups";
      name = "ITA Release Groups";
      includeCustomFormatWhenRenaming = false;
      specifications = [
        {
          name = "Known ITA Release Groups";
          implementation = "ReleaseGroupSpecification";
          negate = false;
          required = true;
          fields.value = "^(MIRCrew|iDN_CreW|Licdom|TRiM|SiC|MeM|NovaRip|C0P|H264-ITA|BHD|iTA|D3US|G66|UAG)$";
        }
      ];
    };

    # Block releases that have neither Italian, English, nor Original language
    "language-not-ita-eng-orig.json" = mkLocalCf "language-not-ita-eng-orig" {
      trash_id = "local-language-not-ita-eng-orig";
      name = "Language: Not Italian, English or Original";
      includeCustomFormatWhenRenaming = false;
      specifications = [
        {
          name = "Not Italian";
          implementation = "LanguageSpecification";
          negate = true;
          required = true;
          fields.value = 5;
        }
        {
          name = "Not English";
          implementation = "LanguageSpecification";
          negate = true;
          required = true;
          fields.value = 1;
        }
        {
          name = "Not Original";
          implementation = "LanguageSpecification";
          negate = true;
          required = true;
          fields.value = -2;
        }
      ];
    };

    # Strict block on French releases (including MULTi.TRUEFRENCH / VFF / VFQ / VOSTFR) unless Italian is present
    "language-french-block.json" = mkLocalCf "language-french-block" {
      trash_id = "local-language-french-block";
      name = "Language: French / VFF / VFQ / VOSTFR";
      includeCustomFormatWhenRenaming = false;
      specifications = [
        {
          name = "French Language";
          implementation = "LanguageSpecification";
          negate = false;
          required = false;
          fields.value = 2;
        }
        {
          name = "French Release Tags";
          implementation = "ReleaseTitleSpecification";
          negate = false;
          required = false;
          fields.value = "\\b(FRENCH|TRUEFRENCH|VFF|VFQ|VFI|VF2|VOF|VOSTFR|SUBFRENCH)\\b";
        }
        {
          name = "Not Italian Language";
          implementation = "LanguageSpecification";
          negate = true;
          required = true;
          fields.value = 5;
        }
        {
          name = "Not Italian Tag";
          implementation = "ReleaseTitleSpecification";
          negate = true;
          required = true;
          fields.value = "\\b(ITA|iTA|ITALIAN|iTALiAN)\\b";
        }
      ];
    };

    # Strict block on German releases unless Italian is present
    "language-german-block.json" = mkLocalCf "language-german-block" {
      trash_id = "local-language-german-block";
      name = "Language: German (Not Italian)";
      includeCustomFormatWhenRenaming = false;
      specifications = [
        {
          name = "German Language";
          implementation = "LanguageSpecification";
          negate = false;
          required = false;
          fields.value = 4;
        }
        {
          name = "German Release Tags";
          implementation = "ReleaseTitleSpecification";
          negate = false;
          required = false;
          fields.value = "\\b(GERMAN|DEUTSCH|DL\\.GERMAN|GER)\\b";
        }
        {
          name = "Not Italian Language";
          implementation = "LanguageSpecification";
          negate = true;
          required = true;
          fields.value = 5;
        }
        {
          name = "Not Italian Tag";
          implementation = "ReleaseTitleSpecification";
          negate = true;
          required = true;
          fields.value = "\\b(ITA|iTA|ITALIAN|iTALiAN)\\b";
        }
      ];
    };

    # Strict block on Spanish / Latino releases unless Italian is present
    "language-spanish-block.json" = mkLocalCf "language-spanish-block" {
      trash_id = "local-language-spanish-block";
      name = "Language: Spanish (Not Italian)";
      includeCustomFormatWhenRenaming = false;
      specifications = [
        {
          name = "Spanish Language";
          implementation = "LanguageSpecification";
          negate = false;
          required = false;
          fields.value = 3;
        }
        {
          name = "Spanish Release Tags";
          implementation = "ReleaseTitleSpecification";
          negate = false;
          required = false;
          fields.value = "\\b(SPANISH|CASTELLANO|ESPANOL|LATINO|LATiNO|ESP)\\b";
        }
        {
          name = "Not Italian Language";
          implementation = "LanguageSpecification";
          negate = true;
          required = true;
          fields.value = 5;
        }
        {
          name = "Not Italian Tag";
          implementation = "ReleaseTitleSpecification";
          negate = true;
          required = true;
          fields.value = "\\b(ITA|iTA|ITALIAN|iTALiAN)\\b";
        }
      ];
    };

    # Block non-original Japanese or Russian dubs unless Italian is present
    "language-jpn-rus-non-orig-block.json" = mkLocalCf "language-jpn-rus-non-orig-block" {
      trash_id = "local-language-jpn-rus-non-orig-block";
      name = "Language: Non-Original Japanese or Russian";
      includeCustomFormatWhenRenaming = false;
      specifications = [
        {
          name = "Japanese Language";
          implementation = "LanguageSpecification";
          negate = false;
          required = false;
          fields.value = 8;
        }
        {
          name = "Russian Language";
          implementation = "LanguageSpecification";
          negate = false;
          required = false;
          fields.value = 11;
        }
        {
          name = "Japanese or Russian Tags";
          implementation = "ReleaseTitleSpecification";
          negate = false;
          required = false;
          fields.value = "\\b(RUS|RUSSIAN|JPN|JAPANESE)\\b";
        }
        {
          name = "Not Original Language";
          implementation = "LanguageSpecification";
          negate = true;
          required = true;
          fields.value = -2;
        }
        {
          name = "Not Italian Language";
          implementation = "LanguageSpecification";
          negate = true;
          required = true;
          fields.value = 5;
        }
        {
          name = "Not Italian Tag";
          implementation = "ReleaseTitleSpecification";
          negate = true;
          required = true;
          fields.value = "\\b(ITA|iTA|ITALIAN|iTALiAN)\\b";
        }
      ];
    };
  };

  localCfDir = pkgs.linkFarm "recyclarr-local-cfs" (
    builtins.attrValues (
      builtins.mapAttrs (name: path: { inherit name path; }) commonLocalCfs
    )
  );

  recyclarrSettings = pkgs.writeText "recyclarr-settings.yml" ''
    resource_providers:
      - name: local-sonarr-cfs
        type: custom-formats
        path: ${localCfDir}
        service: sonarr
      - name: local-radarr-cfs
        type: custom-formats
        path: ${localCfDir}
        service: radarr
  '';
in
{
  services.recyclarr = {
    enable = true;
    schedule = "daily";

    configuration = {
      sonarr.sonarr-main = {
        base_url = "http://127.0.0.1:8989";
        api_key._secret = "/run/recyclarr-secrets/sonarr-api-key";
        delete_old_custom_formats = true;

        quality_definition.type = "series";

        quality_profiles = [
          {
            name = "ITA-ENG";
            reset_unmatched_scores.enabled = true;
            min_format_score = 0;
            min_upgrade_format_score = 1;
            upgrade = {
              allowed = true;
              until_quality = "WEB 1080p";
              until_score = 10000;
            };
            qualities = [
              {
                name = "WEB 1080p";
                qualities = [
                  "WEBDL-1080p"
                  "WEBRip-1080p"
                ];
              }
              { name = "Bluray-1080p"; }
              {
                name = "WEB 720p";
                qualities = [
                  "WEBDL-720p"
                  "WEBRip-720p"
                ];
              }
              { name = "Bluray-720p"; }
            ];
          }
        ];

        custom_formats = [
          # Dominant Italian priority (+2000)
          {
            trash_ids = [
              "local-language-italian"
            ];
            assign_scores_to = [
              {
                name = "ITA-ENG";
                score = 2000;
              }
            ];
          }
          # Known ITA release groups bonus (+100)
          {
            trash_ids = [
              "local-ita-release-groups"
            ];
            assign_scores_to = [
              {
                name = "ITA-ENG";
                score = 100;
              }
            ];
          }
          # English / Original fallback (+500) -> grabbed immediately, upgraded once ITA is available
          {
            trash_ids = [
              "local-language-english-or-original"
            ];
            assign_scores_to = [
              {
                name = "ITA-ENG";
                score = 500;
              }
            ];
          }
          # TRaSH WEB Tiers & Repacks (kept <= 300 so English Tier 01 never outscores Italian)
          {
            trash_ids = [
              "e6258996055b9fbab7e9cb2f75819294" # WEB Tier 01
            ];
            assign_scores_to = [
              {
                name = "ITA-ENG";
                score = 300;
              }
            ];
          }
          {
            trash_ids = [
              "58790d4e2fdcd9733aa7ae68ba2bb503" # WEB Tier 02
            ];
            assign_scores_to = [
              {
                name = "ITA-ENG";
                score = 200;
              }
            ];
          }
          {
            trash_ids = [
              "d84935abd3f8556dcd51d4f27e22d0a6" # WEB Tier 03
            ];
            assign_scores_to = [
              {
                name = "ITA-ENG";
                score = 100;
              }
            ];
          }
          {
            trash_ids = [
              "ec8fa7296b64e8cd390a1600981f3923" # Repack/Proper
              "eb3d5cc0a2be0db205fb823640db6a3c" # Repack2
              "44e7c4de10ae50265753082e5dc76047" # Repack3
            ];
            assign_scores_to = [
              {
                name = "ITA-ENG";
                score = 5;
              }
            ];
          }
          # Strict block (-10000) on unwanted languages & dirty/low-quality releases
          {
            trash_ids = [
              "local-language-not-ita-eng-orig"
              "local-language-french-block"
              "local-language-german-block"
              "local-language-spanish-block"
              "local-language-jpn-rus-non-orig-block"
              "2c29a39a4fdfd6d258799bc4c09731b9" # VFF
              "7a7f4e4f58bd1058440236d033a90b67" # VFQ
              "07a32f77690263bb9fda1842db7e273f" # VOSTFR
              "3ba797e5dc13af4b8d9bb25e83d90de2" # FR LQ
              "32b367365729d530ca1c124a0b180c64" # Bad Dual Groups
              "85c61753df5da1fb2aab6f2a47426b09" # BR-DISK
              "9c11cd3f07101cdba90a2d81cf0e56b4" # LQ
              "e2315f990da2e2cbfc9fa5b7a6fcfe48" # LQ (Release Title)
              "fbcb31d8dabd2a319072b84fc0b7249c" # Extras
              "23297a736ca77c0fc8e70f8edd7ee56c" # Upscaled
            ];
            assign_scores_to = [
              {
                name = "ITA-ENG";
                score = -10000;
              }
            ];
          }
        ];
      };

      radarr.radarr-main = {
        base_url = "http://127.0.0.1:7878";
        api_key._secret = "/run/recyclarr-secrets/radarr-api-key";
        delete_old_custom_formats = true;

        quality_definition.type = "movie";

        quality_profiles = [
          {
            name = "ITA-ENG";
            reset_unmatched_scores.enabled = true;
            min_format_score = 0;
            min_upgrade_format_score = 1;
            upgrade = {
              allowed = true;
              until_quality = "Bluray-1080p";
              until_score = 10000;
            };
            qualities = [
              { name = "Bluray-1080p"; }
              {
                name = "WEB 1080p";
                qualities = [
                  "WEBDL-1080p"
                  "WEBRip-1080p"
                ];
              }
              { name = "Bluray-720p"; }
              {
                name = "WEB 720p";
                qualities = [
                  "WEBDL-720p"
                  "WEBRip-720p"
                ];
              }
            ];
          }
        ];

        custom_formats = [
          # Dominant Italian priority (+2000)
          {
            trash_ids = [
              "local-language-italian"
            ];
            assign_scores_to = [
              {
                name = "ITA-ENG";
                score = 2000;
              }
            ];
          }
          # Known ITA release groups bonus (+100)
          {
            trash_ids = [
              "local-ita-release-groups"
            ];
            assign_scores_to = [
              {
                name = "ITA-ENG";
                score = 100;
              }
            ];
          }
          # English / Original fallback (+500) -> grabbed immediately, upgraded once ITA is available
          {
            trash_ids = [
              "local-language-english-or-original"
            ];
            assign_scores_to = [
              {
                name = "ITA-ENG";
                score = 500;
              }
            ];
          }
          # TRaSH Bluray/WEB Tiers & Repacks (kept <= 300 so English Tier 01 never outscores Italian)
          {
            trash_ids = [
              "ed27ebfef2f323e964fb1f61391bcb35" # HD Bluray Tier 01
              "c20f169ef63c5f40c2def54abaf4438e" # WEB Tier 01
            ];
            assign_scores_to = [
              {
                name = "ITA-ENG";
                score = 300;
              }
            ];
          }
          {
            trash_ids = [
              "c20c8647f2746a1f4c4262b0fbbeeeae" # HD Bluray Tier 02
              "403816d65392c79236dcb6dd591aeda4" # WEB Tier 02
            ];
            assign_scores_to = [
              {
                name = "ITA-ENG";
                score = 200;
              }
            ];
          }
          {
            trash_ids = [
              "5608c71bcebba0a5e666223bae8c9227" # HD Bluray Tier 03
              "af94e0fe497124d1f9ce732069ec8c3b" # WEB Tier 03
            ];
            assign_scores_to = [
              {
                name = "ITA-ENG";
                score = 100;
              }
            ];
          }
          {
            trash_ids = [
              "e7718d7a3ce595f289bfee26adc178f5" # Repack/Proper
              "ae43b294509409a6a13919dedd4764c4" # Repack2
              "5caaaa1c08c1742aa4342d8c4cc463f2" # Repack3
            ];
            assign_scores_to = [
              {
                name = "ITA-ENG";
                score = 5;
              }
            ];
          }
          # Strict block (-10000) on unwanted languages & dirty/low-quality releases
          {
            trash_ids = [
              "local-language-not-ita-eng-orig"
              "local-language-french-block"
              "local-language-german-block"
              "local-language-spanish-block"
              "local-language-jpn-rus-non-orig-block"
              "404c08fd0bd67f39b4d8e5709319094e" # VFF
              "b6ace47331a1d3b77942fc18156f6df6" # VFQ
              "9172b2f683f6223e3a1846427b417a3d" # VOSTFR
              "48f031e76111f17ea94898f4cdc34fdc" # FR LQ
              "b6832f586342ef70d9c128d40c07b872" # Bad Dual Groups
              "ed38b889b31be83fda192888e2286d83" # BR-DISK
              "90a6f9a284dff5103f6346090e6280c8" # LQ
              "e204b80c87be9497a8a6eaff48f72905" # LQ (Release Title)
              "0a3f082873eb454bde444150b70253cc" # Extras
              "bfd8eb01832d646a0a89c4deb46f8564" # Upscaled
              "b8cd450cbfa689c0259a01d9e29ba3d6" # 3D
              "c465ccc73923871b3eb1802042331306" # Line/Mic Dubbed
            ];
            assign_scores_to = [
              {
                name = "ITA-ENG";
                score = -10000;
              }
            ];
          }
        ];
      };
    };
  };

  # Declaratively symlink settings.yml (local custom format providers) into Recyclarr's config dir
  systemd.tmpfiles.rules = [
    "L+ /var/lib/recyclarr/settings.yml - - - - ${recyclarrSettings}"
  ];

  # Extract live API keys at runtime into tmpfs (/run/recyclarr-secrets) so they never enter /nix/store
  systemd.services.recyclarr-secrets = {
    description = "Extract Sonarr and Radarr API keys for Recyclarr";
    after = [
      "sonarr.service"
      "radarr.service"
    ];
    before = [ "recyclarr.service" ];
    serviceConfig = {
      Type = "oneshot";
      UMask = "0077";
    };
    script = ''
      install -d -m 0700 /run/recyclarr-secrets
      ${pkgs.libxml2}/bin/xmllint --xpath 'string(//Config/ApiKey)' \
        /var/lib/sonarr/.config/NzbDrone/config.xml > /run/recyclarr-secrets/sonarr-api-key
      ${pkgs.libxml2}/bin/xmllint --xpath 'string(//Config/ApiKey)' \
        /var/lib/radarr/.config/Radarr/config.xml > /run/recyclarr-secrets/radarr-api-key
      chmod 0400 /run/recyclarr-secrets/sonarr-api-key /run/recyclarr-secrets/radarr-api-key
    '';
  };

  systemd.services.recyclarr = {
    requires = [ "recyclarr-secrets.service" ];
    wants = [
      "sonarr.service"
      "radarr.service"
    ];
    after = [
      "recyclarr-secrets.service"
      "sonarr.service"
      "radarr.service"
    ];
    serviceConfig.UMask = "0077";
  };
}
