{ lib, ... }:
let
  lingarrDbPassword = "lingarr-db-password";
in
{
  virtualisation.oci-containers.containers = {
    # Lingarr MariaDB database (from Lingarr README compose)
    lingarr-db = {
      image = "mariadb:latest";

      environment = {
        MYSQL_DATABASE = "lingarr";
        MYSQL_USER = "lingarr";
        MYSQL_PASSWORD = lingarrDbPassword;
        MYSQL_ROOT_PASSWORD = lingarrDbPassword;
      };

      volumes = [
        "/etc/lingarr-db:/var/lib/mysql"
      ];

      extraOptions = [
        "--network=lingarr"
        "--health-cmd=mariadb $MYSQL_DATABASE -u$MYSQL_USER -p$MYSQL_PASSWORD -e 'SELECT 1;'"
        "--health-interval=10s"
        "--health-timeout=5s"
        "--health-retries=5"
      ];

      autoStart = true;
    };

    # LibreTranslate local translation engine (from Lingarr README compose)
    libretranslate = {
      image = "libretranslate/libretranslate:latest";

      environment = {
        LT_LOAD_ONLY = "en,it";
        LT_DISABLE_WEB_UI = "true";
      };

      volumes = [
        "/etc/libretranslate-data:/home/libretranslate/.local/share/argos-translate"
      ];

      extraOptions = [
        "--network=lingarr"
        "--health-cmd=./venv/bin/python scripts/healthcheck.py"
      ];

      autoStart = true;
    };

    # Lingarr subtitle translation service (using local LibreTranslate)
    lingarr = {
      image = "ghcr.io/lingarr-translate/lingarr:latest";
      dependsOn = [ "lingarr-db" ];

      ports = [
        "127.0.0.1:9877:9876"
      ];

      environment = {
        TZ = "Europe/Rome";
        ASPNETCORE_URLS = "http://+:9876";
        DB_CONNECTION = "mysql";
        DB_HOST = "lingarr-db";
        DB_PORT = "3306";
        DB_DATABASE = "lingarr";
        DB_USERNAME = "lingarr";
        DB_PASSWORD = lingarrDbPassword;

        # Use local LibreTranslate container on the lingarr Docker network
        SERVICE_TYPE = "libretranslate";
        LIBRE_TRANSLATE_URL = "http://libretranslate:5000";
      };

      volumes = [
        "/home/radeox/Storage/Media:/media"
        "/etc/lingarr-config:/app/config"
      ];

      extraOptions = [
        "--network=lingarr"
        "--group-add=990"
      ];

      autoStart = true;
    };
  };

  # Proxy Lingarr on port 9876 so NetBird traffic hits host INPUT (avoiding Docker/NetBird FORWARD drops)
  services.nginx = {
    enable = true;
    virtualHosts."lingarr" = {
      listen = [
        {
          addr = "0.0.0.0";
          port = 9876;
        }
      ];
      locations."/" = {
        proxyPass = "http://127.0.0.1:9877";
        proxyWebsockets = true;
        extraConfig = ''
          proxy_read_timeout 600s;
        '';
      };
    };
  };

  networking.firewall.interfaces."nb-wt0".allowedTCPPorts = [
    9876 # Lingarr
  ];

  systemd = {
    tmpfiles.rules = [
      "d /etc/libretranslate-data 0777 root root -"
    ];

    services = {
      docker-network-lingarr = {
        serviceConfig = {
          Type = "oneshot";
          RemainAfterExit = true;
        };
        after = [ "docker.service" ];
        requires = [ "docker.service" ];
        script = ''
          /run/current-system/sw/bin/docker network inspect lingarr >/dev/null 2>&1 || \
            /run/current-system/sw/bin/docker network create lingarr
        '';
      };

      docker-lingarr-db = {
        after = [ "docker-network-lingarr.service" ];
        requires = [ "docker-network-lingarr.service" ];
      };

      docker-libretranslate = {
        after = [ "docker-network-lingarr.service" ];
        requires = [ "docker-network-lingarr.service" ];
      };

      docker-lingarr = {
        after = [
          "docker-network-lingarr.service"
          "docker-libretranslate.service"
        ];
        requires = [ "docker-network-lingarr.service" ];
        wants = [ "docker-libretranslate.service" ];
        preStart = lib.mkBefore ''
          healthy=0
          i=0
          while [ "$i" -lt 30 ]; do
            status=$(/run/current-system/sw/bin/docker inspect --format='{{.State.Health.Status}}' lingarr-db 2>/dev/null || echo "starting")
            if [ "$status" = "healthy" ]; then
              healthy=1
              break
            fi
            i=$((i + 1))
            sleep 2
          done
          if [ "$healthy" -ne 1 ]; then
            echo "lingarr-db did not become healthy in time" >&2
            exit 1
          fi
        '';
      };
    };
  };
}
