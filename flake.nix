{
  description = "kobodl: download (and strip DRM from) Kobo ebooks and audiobooks";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs = {
    self,
    nixpkgs,
  }: let
    inherit (nixpkgs) lib;
    forAllSystems = f:
      lib.genAttrs lib.systems.flakeExposed (system: f nixpkgs.legacyPackages.${system});
  in {
    packages = forAllSystems (pkgs: {
      default = pkgs.python3.pkgs.buildPythonApplication {
        pname = "kobodl";
        inherit ((lib.importTOML ./pyproject.toml).project) version;
        pyproject = true;

        # only rebuild when files relevant to the package change
        src = lib.fileset.toSource {
          root = ./.;
          fileset = lib.fileset.unions [
            ./pyproject.toml
            ./README.md
            ./kobodl
          ];
        };

        build-system = [pkgs.python3Packages.hatchling];

        dependencies = with pkgs.python3Packages; [
          click
          dataclasses-json
          flask
          mutagen
          pycryptodome
          requests
          tabulate
        ];

        pythonRelaxDeps = true;

        # dataclasses is stdlib; setuptools appears unused at runtime
        pythonRemoveDeps = ["dataclasses" "setuptools"];

        pythonImportsCheck = ["kobodl"];
        doCheck = false;

        meta = {
          description = "Kobo book downloader";
          homepage = "https://github.com/sumelan/kobo-book-downloader";
          license = lib.licenses.unlicense;
          mainProgram = "kobodl";
        };
      };
    });

    devShells = forAllSystems (pkgs: {
      default = pkgs.mkShell {
        inputsFrom = [self.packages.${pkgs.stdenv.hostPlatform.system}.default];
      };
    });
  };
}
