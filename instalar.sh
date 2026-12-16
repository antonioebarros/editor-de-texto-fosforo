#!/bin/sh
set -eu

cd "$(dirname "$0")"
pasta=$(pwd -P)
destino="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
atalho="$destino/fosforo-notas.desktop"

if [ "$(id -u)" = 0 ]; then
    echo "Execute ./instalar.sh na sua conta, sem sudo." >&2
    exit 1
fi

if ! /usr/bin/python3 -B -c 'import notas'; then
    echo "Confira as dependências indicadas no README.md." >&2
    exit 1
fi

mkdir -p "$destino"
temporario=$(mktemp -d "$destino/.notas.XXXXXX")
trap 'rm -f "$temporario/fosforo-notas.desktop"; rmdir "$temporario"' EXIT
arquivo="$temporario/fosforo-notas.desktop"
# Exec usa regras próprias de escape, inclusive para % e aspas no caminho.
executavel=$(printf '%s' "$pasta" | sed 's/\\/\\\\\\\\/g; s/["$`]/\\\\&/g; s/%/%%/g')
icone=$(printf '%s' "$pasta" | sed 's/\\/\\\\/g')
cat > "$arquivo" <<DESKTOP
[Desktop Entry]
Version=1.0
Type=Application
Name=Notas
GenericName=Editor de texto
Comment=Escrever e estudar com texto e Markdown
Exec=/usr/bin/python3 "$executavel/notas.py" %f
Icon=$icone/notas.svg
Terminal=false
Categories=Utility;TextEditor;
Keywords=Notas;Markdown;Texto;Anotações;Estudos;
MimeType=text/plain;text/markdown;text/x-markdown;
DESKTOP

if command -v desktop-file-validate >/dev/null; then
    desktop-file-validate "$arquivo"
fi
chmod 644 "$arquivo"
mv -f "$arquivo" "$atalho"

if command -v update-desktop-database >/dev/null; then
    update-desktop-database "$destino"
fi
for cache in kbuildsycoca6 kbuildsycoca5; do
    if command -v "$cache" >/dev/null; then
        QT_QPA_PLATFORM=offscreen "$cache" --noincremental || echo "Reinicie a sessão do KDE para atualizar o menu." >&2
        break
    fi
done
echo "Notas instalado em $atalho"
echo "No Dolphin, clique com o botão direito em um arquivo .md ou .txt e escolha Abrir com → Notas."
