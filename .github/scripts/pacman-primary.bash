# Sourced only for termux-docker's pacman generator. Keep the upstream source
# intact and limit fallback to the two Termux-Pacman primary HTTPS origins:
# https://termux-pacman.dev/mirrors/
curl() {
    local url="${!#}" prefix='https://sync.termux-pacman.dev/main/'
    if [[ $url != "$prefix"* ]]; then
        command curl "$@"
        return
    fi
    local path="${url#"$prefix"}" arch file base dest='' expected='' tmp='' rc=1
    if [[ ! $path =~ ^(aarch64|arm|i686|x86_64)/([a-zA-Z0-9_+.:@~-]+)$ ]]; then
        echo "Unexpected Termux-Pacman path" >&2
        return 1
    fi
    arch="${BASH_REMATCH[1]}"
    file="${BASH_REMATCH[2]}"
    if [[ $# == 5 && $1 == --fail && $2 == --location && $3 == --output ]]; then
        dest="$4"
        if [[ $file != main.json ]]; then
            # Do not accept a different package when the origins are out of sync.
            expected="$(jq -er --arg f "$file" '
                [.[] | select(.FILENAME == $f) | .SHA256SUM]
                | select(length == 1) | .[0] | select(test("^[0-9a-f]{64}$"))
            ' "${TERMUX_DOCKER__TMPDIR}/main_${arch}.json")" || return 1
        fi
        tmp="$(mktemp "$dest.part.XXXXXXXX")" || return 1
    elif [[ $# != 2 || $1 != -sSf ]]; then
        echo "Unexpected pacman curl arguments; review the new upstream generator" >&2
        return 1
    fi
    local -a options=(--fail --silent --show-error --location --proto '=https'
        --proto-redir '=https' --connect-timeout 12 --max-time 90)
    for base in https://service.termux-pacman.dev/main https://sync.termux-pacman.dev/main; do
        if [[ -z $dest ]]; then
            # The availability probe in pull_package_pacman discards its body.
            if command curl "${options[@]}" -o /dev/null "$base/$path"; then
                return 0
            else
                rc=$?
            fi
        elif command curl "${options[@]}" -o "$tmp" "$base/$path"; then
            if [[ $file == main.json ]]; then
                if ! jq -e 'type == "object" and has("aosp-utils") and has("libandroid-stub")' "$tmp" >/dev/null; then
                    echo "Invalid pacman index from $base" >&2
                    rc=1
                    continue
                fi
            elif [[ $(sha256sum < "$tmp" | cut -d' ' -f1) != "$expected" ]]; then
                echo "SHA-256 mismatch for $file at $base" >&2
                rc=1
                continue
            fi
            mv -- "$tmp" "$dest" || return 1
            echo "Fetched $path from $base" >&2
            return 0
        else
            rc=$?
        fi
        echo "Termux-Pacman request failed at $base ($rc)" >&2
    done
    if [[ -n $tmp ]]; then rm -f -- "$tmp"; fi
    return "$rc"
}
export -f curl
