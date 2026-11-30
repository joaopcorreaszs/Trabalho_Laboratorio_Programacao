"""Gera dist/agenda.exe (Windows) com o PyInstaller.

Uso:
    python ferramentas/gerar_exe.py

O executavel embute o codigo Python, prolog/agenda.pl e lisp/agenda.lisp.
ATENCAO: os interpretadores (swipl e sbcl) NAO entram no .exe -- eles sao
programas externos e precisam estar instalados na maquina. Sem eles, o
programa roda apenas com o modulo Python e avisa no terminal.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
NOME = "agenda"


def main() -> int:
    if shutil.which("pyinstaller") is None:
        try:
            subprocess.run(
                [sys.executable, "-m", "PyInstaller", "--version"],
                check=True,
                capture_output=True,
            )
        except (subprocess.CalledProcessError, FileNotFoundError):
            print("PyInstaller nao encontrado. Instale com:")
            print("  python -m pip install pyinstaller")
            return 2

    # Formato origem;destino -> pasta. O ";" separa no Windows.
    separador = ";"
    # Os arquivos vao para pastas com o mesmo nome usado no codigo:
    # RAIZ / "prolog" / "agenda.pl"
    adicionar = [
        f"{RAIZ / 'prolog' / 'agenda.pl'}{separador}prolog",
        f"{RAIZ / 'lisp' / 'agenda.lisp'}{separador}lisp",
        f"{RAIZ / 'dados' / 'entrada.json'}{separador}dados",
    ]

    comando = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--console",
        "--name",
        NOME,
        "--distpath",
        str(RAIZ / "dist"),
        "--workpath",
        str(RAIZ / "build"),
        "--specpath",
        str(RAIZ / "build"),
    ]
    for item in adicionar:
        comando += ["--add-data", item]
    comando.append(str(RAIZ / "main.py"))

    print("Executando:", " ".join(comando[:6]), "...")
    resultado = subprocess.run(comando)
    if resultado.returncode != 0:
        print("\nFalha ao gerar o executavel (veja as mensagens acima).")
        return resultado.returncode

    exe = RAIZ / "dist" / f"{NOME}.exe"
    print()
    print("=" * 60)
    if exe.exists():
        print(f"Pronto: {exe}")
        print(f"Tamanho: {exe.stat().st_size / (1024 * 1024):.1f} MB")
        print()
        print("Para usar: de duplo clique em agenda.exe, ou rode no terminal")
        print(f"  {exe.name} --comparar")
        print()
        print("O resultado e gravado em dist/dados/saida.json")
    else:
        print("O executavel nao foi encontrado em dist/.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
