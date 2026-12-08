#!/usr/bin/env bash
# Install the stock Bend release for the native CI runner.
set -euo pipefail

case "$(uname -s)/$(uname -m)" in
  Linux/x86_64)   asset=linux-x64;    digest=c9ff8d67bd903fb6ad9a26b43d8a62c01021de82a44d55ce4a3dcd4732113d6b ;;
  Linux/aarch64)  asset=linux-arm64;  digest=2f42a6fa34ecdaa71ae105e5fa734f9a07e129d333e45448ab6d2ff03a837570 ;;
  Darwin/x86_64)  asset=darwin-x64;   digest=9229c8bdd0a93f63fa45cc5af5e9e56389ebb620d655920915daf966c6ca561c ;;
  Darwin/arm64)   asset=darwin-arm64; digest=b2be003b041eb6cfc65326be18f79eb2e0bae2189be79a18c507e661b4b6900b ;;
  *) echo "No Bend 2.0.40 release for $(uname -sm)" >&2; exit 1 ;;
esac
stage="$(mktemp -d)"
trap 'rm -rf -- "$stage"' EXIT
curl --proto '=https' --tlsv1.2 --retry 3 -fsSL \
  "https://github.com/bendlang/bend/releases/download/v2.0.40/bend-2.0.40-$asset.tar.gz" \
  -o "$stage/bend.tar.gz"
printf '%s  %s\n' "$digest" "$stage/bend.tar.gz" | shasum -a 256 -c -
tar -xzf "$stage/bend.tar.gz" -C "$stage"
mkdir -p "$HOME/.bend/bin"
cp -R "$stage/bend/bend2" "$stage/bend/guide" "$HOME/.bend/"
cp "$stage/bend/bin/bend" "$HOME/.bend/bin/bend"
test "$("$HOME/.bend/bin/bend" version)" = 'bend 2.0.40'
if [[ -n "${GITHUB_PATH:-}" ]]; then
    echo "$HOME/.bend/bin" >> "$GITHUB_PATH"
fi
