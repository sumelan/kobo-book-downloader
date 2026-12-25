{
  description = "kobodl: download (and strip DRM from) Kobo ebooks and audiobooks";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs = {
    self,
    nixpkgs,
    flake-utils,
  }:
    flake-utils.lib.eachDefaultSystem (system: let
      pkgs = import nixpkgs {inherit system;};
      python = pkgs.python3;

      kobodl = python.pkgs.buildPythonApplication {
        pname = "kobodl";
        version = "0.15.0";

        # Build the very checkout this flake lives in (no hash needed)
        src = self;

        pyproject = true;
        build-system = [python.pkgs.hatchling];

        dependencies = with python.pkgs; [
          click
          dataclasses-json
          flask
          mutagen
          pycryptodome
          requests
          tabulate
          setuptools
        ];

        # Upstream pins exact versions (flask == 3.1.3, tabulate < 0.9, ...).
        # nixpkgs ships newer ones, so drop the bounds instead of patching the file.
        pythonRelaxDeps = [
          "flask"
          "dataclasses-json"
          "pycryptodome" # nixpkgs ships 4.x, pyproject.toml says <4
          "tabulate"
          "setuptools"
        ];

        # `dataclasses` is the Python 3.6 backport; on 3.7+ the stdlib module is used.
        pythonRemoveDeps = ["dataclasses"];

        doCheck = false; # upstream ships no tests

        meta = {
          description = "Download and remove DRM from Kobo ebooks and audiobooks";
          homepage = "https://github.com/subdavis/kobo-book-downloader";
          license = pkgs.lib.licenses.unlicense;
          mainProgram = "kobodl";
        };
      };
    in {
      packages.default = kobodl;
      packages.kobodl = kobodl; # so `nix run .#kobodl` works too
      devShells.default = pkgs.mkShell {packages = [kobodl];};
    });
}
