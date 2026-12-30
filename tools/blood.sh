#!/usr/bin/env bash
# Compile against a disposable copy. The installed SDK and its workspace stay untouched.
set -euo pipefail
: "${MARROW_SDK:?Point MARROW_SDK to the Marrow 0.3.26 SDK}"
root="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/mod"
cp -R "$root/mod"/{src,tests,*.blood} "$tmp/mod/"
sed -i 's@"marrow.blood"@"mod/marrow.blood"@' "$tmp/mod/package.blood"
cd "$tmp"
{
    echo 'Workspace { members: ['
    for member in core/{abi_vtable,bcfg,math,nbt,pack,prim,wire} engine/theme game/{ai,combat,component,content,resource} sdk; do
        mkdir -p "packages/$(dirname "$member")"
        cp -R "$MARROW_SDK/packages/$member" "packages/$member"
        printf '    "packages/%s",\n' "$member"
    done
    echo '    "mod"'
    echo '] }'
} > workspace.blood
blood check veinmining --db "$tmp/db"
blood lint veinmining --db "$tmp/db"
blood test veinmining --db "$tmp/db" "$@"
