import base64
import hashlib
import re
from functools import lru_cache
from pathlib import Path
from PyQt6.QtCore import QBuffer, QIODevice, Qt
from PyQt6.QtGui import QImage, QImageReader

LINK = re.compile(r'!\[[^\]\n]*\]\((imagens/[0-9a-f]{32}\.(?:png|jpg))\)')


EMBUTIDA = re.compile(
    r'(!\[[^\]\n]*\]\()data:image/(png|jpeg);base64,([A-Za-z0-9+/=]+) "notas-([0-9a-f]{32})"\)'
)


def codificar(imagem, formato, qualidade=-1):
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not imagem.save(buffer, formato, qualidade):
        raise ValueError('Falha ao converter a imagem.')
    return bytes(buffer.data())


class Anexos:
    def __init__(self):
        self.abrir(None)

    def abrir(self, arquivo):
        self.base = arquivo.parent if arquivo else None
        self.pendentes = {}
        self.miniatura.cache_clear()

    def adicionar(self, imagem):
        if isinstance(imagem, str):
            leitor = QImageReader(imagem)
            tamanho = leitor.size()
            if not tamanho.isValid() or tamanho.width()*tamanho.height() > 40000000:
                raise ValueError('Imagem inválida ou maior que 40 megapixels.')
            leitor.setAutoTransform(True)
            imagem = leitor.read()
        if imagem.isNull():
            raise ValueError('Não foi possível ler a imagem.')
        if imagem.width()>1920 or imagem.height()>1920:
            imagem = imagem.scaled(1920,1920,Qt.AspectRatioMode.KeepAspectRatio,
                                   Qt.TransformationMode.SmoothTransformation)
        dados = codificar(imagem,'PNG')
        extensao = '.png'
        if not imagem.hasAlphaChannel() and len(dados)>80000:
            jpg = codificar(imagem,'JPEG',86)
            if len(jpg)<len(dados)*0.8:
                dados,extensao = jpg,'.jpg'
        nome = 'imagens/' + hashlib.sha256(dados).hexdigest()[:32] + extensao
        self.pendentes[nome] = dados
        self.miniatura.cache_clear()
        return f'![Imagem]({nome})'

    def dados(self, nome):
        if nome in self.pendentes:
            return self.pendentes[nome]
        if self.base and re.fullmatch(r'imagens/[0-9a-f]{32}\.(?:png|jpg)', nome):
            caminho = self.base / nome
            if caminho.resolve() == caminho and caminho.is_file():
                return caminho.read_bytes()
        return None

    @lru_cache(32)
    def miniatura(self, nome):
        try:
            dados = self.dados(nome)
        except OSError:
            return QImage()
        if not dados or not dados.startswith((b'\x89PNG\r\n\x1a\n',b'\xff\xd8\xff')):
            return QImage()
        buffer = QBuffer()
        buffer.setData(dados)
        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        leitor = QImageReader(buffer)
        if bytes(leitor.format()) not in (b'png',b'jpeg'):
            return QImage()
        tamanho = leitor.size()
        if not tamanho.isValid() or tamanho.width()*tamanho.height()>40000000:
            return QImage()
        img = leitor.read()
        if img.width()>620 or img.height()>300:
            return img.scaled(620,300,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
        return img

    def verificar(self, texto):
        falhas = ['Imagem incorporada inválida: '+m[4] for m in EMBUTIDA.finditer(texto)]
        self.miniatura.cache_clear()
        for nome in set(LINK.findall(texto)):
            try:
                dados = self.dados(nome)
                if not dados or hashlib.sha256(dados).hexdigest()[:32] != Path(nome).stem or self.miniatura(nome).isNull():
                    falhas.append(nome)
            except OSError:
                falhas.append(nome)
        return falhas

    def extrair(self, texto):
        # Mantém a base64 fora do documento Qt, inclusive no histórico de edição.
        def reduzir(m):
            ext = 'jpg' if m[2]=='jpeg' else 'png'
            nome = f'imagens/{m[4]}.{ext}'
            try:
                dados = base64.b64decode(m[3],validate=True)
            except ValueError:
                return m[0]
            if hashlib.sha256(dados).hexdigest()[:32] != m[4]:
                return m[0]
            self.pendentes[nome] = dados
            return m[1]+nome+')'
        return EMBUTIDA.sub(reduzir,texto)

    def incorporar(self, texto):
        antigos = {}
        def expandir(m):
            nome = m[1]
            dados = self.dados(nome)
            if not dados or hashlib.sha256(dados).hexdigest()[:32] != Path(nome).stem:
                raise OSError('Imagem ausente ou alterada. Confira o anexo '+nome)
            if nome not in self.pendentes:
                antigos[nome] = dados
            formato = 'png' if nome.endswith('.png') else 'jpeg'
            conteudo = base64.b64encode(dados).decode('ascii')
            return m[0][:-len(nome)-1]+f'data:image/{formato};base64,{conteudo} "notas-{Path(nome).stem}")'
        resultado = LINK.sub(expandir,texto)
        self.pendentes.update(antigos)
        return resultado
