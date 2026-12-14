#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
root=$(mktemp -d)
trap 'rm -rf -- "$root"' EXIT
export TERMUX_DOCKER__TMPDIR=$root PATH="$root:$PATH"
cat > "$root/curl" <<'SH'
#!/usr/bin/env bash
set -eu
echo "${!#}" >> "$TERMUX_DOCKER__TMPDIR/calls"
if [[ $1 == --version ]]; then echo passthrough; exit; fi
[[ " $* " == *" --connect-timeout 12 "* ]]
[[ " $* " == *" --max-time 90 "* ]]
[[ " $* " == *" --proto-redir =https "* ]]
while [[ $1 != -o ]]; do shift; done
dest=$2
case "$MODE" in
    offline) echo partial > "$dest"; exit 28 ;;
    fallback) if [[ $3 == https://service.* ]]; then echo partial > "$dest"; exit 28; fi ;;
    bad) echo wrong > "$dest"; exit ;;
esac
if [[ $3 == */main.json ]]; then
    echo '{"aosp-utils":{"FILENAME":"aosp-utils.pkg.tar.xz","SHA256SUM":"'"$(printf pkg | sha256sum | cut -d' ' -f1)"'"},"libandroid-stub":{}}' > "$dest"
else
    printf pkg > "$dest"
fi
SH
chmod +x "$root/curl"
source ./pacman-primary.bash
base=https://sync.termux-pacman.dev/main/i686
index=$root/main_i686.json
export MODE=fallback
bash -eu -c 'curl --fail --location --output "$1" "$2"' sh "$index" "$base/main.json"
[[ $(wc -l < "$root/calls") -eq 2 ]]
[[ $(head -n1 "$root/calls") == https://service.termux-pacman.dev/main/i686/main.json ]]
[[ $(tail -n1 "$root/calls") == "$base/main.json" ]]
curl -sSf "$base/aosp-utils.pkg.tar.xz"
curl --fail --location --output "$root/pkg" "$base/aosp-utils.pkg.tar.xz"
[[ $(cat "$root/pkg") == pkg ]]
MODE=bad
if curl --fail --location --output "$root/pkg2" "$base/aosp-utils.pkg.tar.xz"; then exit 1; fi
if curl --fail --location --output "$root/pkg2" "$base/main.json"; then exit 1; fi
MODE=offline
if curl --fail --location --output "$root/pkg2" "$base/main.json"; then exit 1; fi
[[ ! -e "$root/pkg2" ]] && ! compgen -G "$root/pkg2.part.*" >/dev/null || exit 1
[[ $(curl --version) == passthrough ]]
echo "Pacman fallback, integrity, all-down and passthrough checks passed."
