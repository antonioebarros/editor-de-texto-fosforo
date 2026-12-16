"""Rascunhos por sessão e histórico local de texto."""
import hashlib
import os
import tempfile
import time
import uuid
import zipfile
from pathlib import Path
from imagens import LINK


def gravar(caminho, escrever):
    caminho.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=caminho.parent, delete=False) as f:
        try:
            escrever(f)
            f.flush()
            os.fsync(f.fileno())
            f.close()
            os.replace(f.name, caminho)
        finally:
            Path(f.name).unlink(missing_ok=True)


class Memoria:
    def __init__(self):
        self.raiz = Path(os.getenv('XDG_DATA_HOME') or Path.home()/'.local/share')/'fosforo-notas'
        self.rascunho = self.raiz/f'{os.getpid()}-{uuid.uuid4().hex}.zip'

    def recuperar_disponiveis(self):
        for p in self.raiz.glob('*-*.zip'):
            pid = p.name.split('-')[0]
            if pid.isdecimal() and not Path('/proc',pid).exists():
                yield p

    def registrar(self, texto, anexos):
        def escrever(f):
            with zipfile.ZipFile(f,'w') as z:
                z.writestr('nota.md',texto.encode())
                for nome in set(LINK.findall(texto)):
                    dados = anexos.dados(nome)
                    if dados:
                        z.writestr(nome,dados)
        gravar(self.rascunho,escrever)

    @staticmethod
    def ler(caminho):
        with zipfile.ZipFile(caminho) as z:
            texto = z.read('nota.md').decode()
            fotos = {n:z.read(n) for n in set(LINK.findall(texto)) if n in z.namelist()}
            return texto,fotos

    def pasta(self,arquivo):
        return self.raiz/'historico'/hashlib.sha256(bytes(arquivo)).hexdigest()

    def versoes(self,arquivo):
        return sorted(self.pasta(arquivo).glob('*.md'),reverse=True)

    def guardar(self,arquivo,dados):
        caminho = self.pasta(arquivo)/f'{time.time_ns()}.md'
        gravar(caminho,lambda f:f.write(dados))
        for velho in self.versoes(arquivo)[20:]:
            velho.unlink()
