#!/bin/sh
# Downloads Bloodstat into this folder, and checks that it arrived whole. It needs no administrator.
#   curl -fsSL https://raw.githubusercontent.com/ExcuseMeBro/bloodhogobserve/main/install.sh | sh
set -eu
repo=ExcuseMeBro/bloodhogobserve
case "$(uname -s) $(uname -m)" in
  "Darwin arm64") name=bloodstat-macos-arm64 ;;
  "Linux x86_64") name=bloodstat-linux-x64 ;;
  "Linux aarch64" | "Linux arm64") name=bloodstat-linux-arm64 ;;
  *) echo "There is no ready-made Bloodstat for $(uname -s) on $(uname -m). You can build it: https://github.com/$repo/blob/main/docs/build.md" >&2; exit 1 ;;
esac
from="https://github.com/$repo/releases/${BLOODSTAT_VERSION:+download/v}${BLOODSTAT_VERSION:-latest/download}"
temp=$(mktemp -d); trap 'rm -rf "$temp"' EXIT
curl -fsSL "$from/$name.tar.gz" -o "$temp/$name.tar.gz" || { echo "There is nothing to download yet. You can build it: https://github.com/$repo#start" >&2; exit 1; }
curl -fsSL "$from/SHA256SUMS" -o "$temp/SHA256SUMS"
want=$(grep " $name.tar.gz\$" "$temp/SHA256SUMS" | cut -d' ' -f1)
if command -v sha256sum >/dev/null 2>&1; then got=$(sha256sum "$temp/$name.tar.gz"); else got=$(shasum -a 256 "$temp/$name.tar.gz"); fi
[ -n "$want" ] && [ "${got%% *}" = "$want" ] || { echo "The download is damaged. Try again." >&2; exit 1; }
tar xzf "$temp/$name.tar.gz" -C "$temp"
mv "$temp/$name/bloodstat" ./bloodstat
echo "Here is $(./bloodstat --version). Look around first:

  ./bloodstat demo

Or start with your own app:

  ./bloodstat"
