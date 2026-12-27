{
  description = "Paper plane — a WebGPU flight through a photoreal city";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs = { self, nixpkgs, flake-utils }:
    flake-utils.lib.eachDefaultSystem (system:
      let
        pkgs = import nixpkgs { inherit system; };
      in {
        devShells.default = pkgs.mkShell {
          packages = with pkgs; [
            nodejs_22
            pnpm
            ktx-tools      # toktx / ktx: KTX2 + Basis texture compression
            osmium-tool    # OSM extract processing
            uv             # runs scripts/*.py with their pinned wheels (nixpkgs' GEOS fails its tests on macOS 27)
          ];
          shellHook = ''
            export BLENDER="/Applications/Blender.app/Contents/MacOS/Blender"
          '';
        };
      });
}
