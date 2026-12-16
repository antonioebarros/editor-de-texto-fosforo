import ctypes as c
import re
from imagens import Anexos, LINK
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QPainter, QImage, QTextBlockUserData
from PyQt6.QtWidgets import QMessageBox
from functools import lru_cache
from pathlib import Path

from PyQt6.QtGui import (QColor, QFont, QSyntaxHighlighter, QTextCharFormat,
                         QTextCursor, QTextFormat)
from PyQt6.QtWidgets import QPlainTextEdit, QTextBrowser


class Dicionario:
    def __init__(self):
        pasta = Path(__file__).parent / 'dicionario'
        self.lib = lib = c.CDLL('libhunspell-1.7.so.0')
        p, s = c.c_void_p, c.c_char_p
        lista = c.POINTER(c.POINTER(s))
        lib.Hunspell_create.restype = p
        lib.Hunspell_create.argtypes = [s, s]
        lib.Hunspell_spell.argtypes = [p, s]
        lib.Hunspell_suggest.argtypes = [p, lista, s]
        lib.Hunspell_free_list.argtypes = [p, lista, c.c_int]
        lib.Hunspell_destroy.argtypes = [p]
        self.handle = lib.Hunspell_create(*(bytes(pasta / ('pt_BR.' + ext))
                                           for ext in ('aff', 'dic')))
        if not self.handle:
            raise OSError('Dicionário indisponível')

    def __del__(self):
        if getattr(self, 'handle', None):
            self.lib.Hunspell_destroy(self.handle)

    @lru_cache(8192)
    def aceita(self, palavra):
        return bool(self.lib.Hunspell_spell(self.handle, palavra.encode()))

    def sugerir(self, palavra):
        itens = c.POINTER(c.c_char_p)()
        n = self.lib.Hunspell_suggest(self.handle, c.byref(itens), palavra.encode())
        try:
            return [itens[i].decode() for i in range(min(n, 6))]
        finally:
            if n > 0:
                self.lib.Hunspell_free_list(self.handle, c.byref(itens), n)


DESTAQUE = re.compile(r'==([^=\n]+?)==')


def marca_texto(fmt):
    fmt.setBackground(QColor('#F1D581'))
    fmt.setForeground(QColor('#161616'))
    return fmt


class Markdown(QSyntaxHighlighter):
    def __init__(self, editor):
        self.editor = editor
        self.dinamico = True
        self.ativo = editor.textCursor().block()
        super().__init__(editor.document())
        editor.cursorPositionChanged.connect(self.mover)

    def ativar(self, ativo):
        self.dinamico = ativo
        self.rehighlight()

    def mover(self):
        atual = self.editor.textCursor().block()
        if atual == self.ativo:
            return
        anterior, self.ativo = self.ativo, atual
        if self.dinamico:
            if anterior.isValid():
                self.rehighlightBlock(anterior)
            self.rehighlightBlock(atual)

    def highlightBlock(self, texto):
        self.setCurrentBlockUserData(None)
        if len(texto) > 12000:
            return
        # Os índices do Qt contam unidades UTF-16, inclusive depois de emojis.
        pos = [0]
        for letra in texto:
            pos.append(pos[-1] + 1 + (ord(letra) > 65535))

        def aplicar(a, b, estilo):
            self.setFormat(pos[a], pos[b] - pos[a], estilo)

        cerca = texto.lstrip().startswith('```')
        dentro = self.previousBlockState() == 1
        self.setCurrentBlockState(int(dentro != cerca))
        codigo = QTextCharFormat()
        codigo.setFontFamilies(['monospace'])
        codigo.setForeground(QColor('#D9CBB4'))
        if cerca or dentro:
            aplicar(0, len(texto), codigo)
            return
        render = self.dinamico and self.currentBlock() != self.editor.textCursor().block()
        oculto = QTextCharFormat()
        oculto.setForeground(QColor(Qt.GlobalColor.transparent))
        oculto.setProperty(QTextFormat.Property.FontPixelSize, 1)
        imagem = LINK.fullmatch(texto)
        if imagem and render:
            foto = self.editor.anexos.miniatura(imagem[1])
            if not foto.isNull():
                aplicar(0,len(texto),oculto)
                # Reserva espaço na linha sem substituir o Markdown no documento.
                altura = QTextCharFormat(oculto)
                altura.setProperty(QTextFormat.Property.FontPixelSize,max(22,foto.height()))
                aplicar(0,1,altura)
                self.setCurrentBlockUserData(Foto(imagem[1]))
                return
        titulo = re.match(r'^(#{1,6})\s', texto)
        if titulo:
            fmt = QTextCharFormat()
            fmt.setFontWeight(QFont.Weight.DemiBold)
            fmt.setProperty(QTextFormat.Property.FontPixelSize,
                            self.editor.font().pixelSize() + 2 * max(1, 6-len(titulo[1])))
            aplicar(0, len(texto), fmt)
        marca = re.match(r'^\s*(?:#{1,6}|>|[-*+]|\d+\.)\s', texto)
        if marca:
            aplicar(0, marca.end(), oculto if titulo and render else QColor('#B3B3B6'))
            if texto.startswith('> '):
                citacao = QTextCharFormat()
                citacao.setForeground(QColor('#B3B3B6'))
                citacao.setFontItalic(True)
                aplicar(0,len(texto),citacao)
        for m in re.finditer(r'\*\*[^*]+\*\*|\*[^*]+\*', texto):
            fmt = self.format(pos[m.start()])
            if m[0].startswith('**'):
                fmt.setFontWeight(QFont.Weight.Bold)
            else:
                fmt.setFontItalic(True)
            aplicar(*m.span(), fmt)
            if render:
                n = 2 if m[0].startswith('**') else 1
                aplicar(m.start(),m.start()+n,oculto)
                aplicar(m.end()-n,m.end(),oculto)
        for m in re.finditer(r'`[^`]*`|https?://\S+|[^\W\d_]{2,}', texto):
            if m[0].startswith(('`', 'http:', 'https:')):
                aplicar(*m.span(), codigo)
                if render and m[0].startswith(chr(96)):
                    aplicar(m.start(),m.start()+1,oculto)
                    aplicar(m.end()-1,m.end(),oculto)
            elif (self.editor.corrigir and len(m[0]) <= 64
                  and not self.editor.dic.aceita(m[0])):
                fmt = self.format(pos[m.start()])
                fmt.setUnderlineStyle(QTextCharFormat.UnderlineStyle.SpellCheckUnderline)
                fmt.setUnderlineColor(QColor('#FF928C'))
                aplicar(*m.span(), fmt)

        for m in DESTAQUE.finditer(texto):
            for i in range(*m.span(1)):
                aplicar(i,i+1,marca_texto(self.format(pos[i])))
            if render:
                aplicar(m.start(),m.start()+2,oculto)
                aplicar(m.end()-2,m.end(),oculto)


class Foto(QTextBlockUserData):
    def __init__(self,nome):
        super().__init__()
        self.nome = nome


class Editor(QPlainTextEdit):
    marcar = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.anexos = Anexos()

    def paintEvent(self,event):
        super().paintEvent(event)
        p = QPainter(self.viewport())
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        bloco = self.firstVisibleBlock()
        while bloco.isValid():
            rect = self.blockBoundingGeometry(bloco).translated(self.contentOffset())
            if rect.top() > event.rect().bottom():
                break
            foto = bloco.userData()
            if isinstance(foto,Foto) and rect.bottom() >= event.rect().top():
                img = self.anexos.miniatura(foto.nome)
                alvo = img.rect()
                if alvo.width()>self.viewport().width()-8:
                    alvo.setSize(alvo.size().scaled(max(1,self.viewport().width()-8),img.height(),Qt.AspectRatioMode.KeepAspectRatio))
                alvo.moveTopLeft(rect.topLeft().toPoint())
                alvo.translate(4,max(0,int((rect.height()-alvo.height())/2)))
                p.drawImage(alvo,img)
            bloco = bloco.next()

    def inserir(self, imagens):
        try:
            links = [self.anexos.adicionar(i) for i in imagens]
        except ValueError as erro:
            QMessageBox.warning(self,'Inserir imagem',str(erro))
            return
        c = self.textCursor()
        prefixo = '' if c.atBlockStart() else '\n'
        c.insertText(prefixo+'\n'.join(links)+'\n')
        self.setTextCursor(c)
        self.setFocus()

    def dropEvent(self, event):
        dados = event.mimeData()
        if dados.hasImage() or any(url.isLocalFile() for url in dados.urls()):
            event.setDropAction(Qt.DropAction.CopyAction)
            self.setTextCursor(self.cursorForPosition(event.position().toPoint()))
            self.insertFromMimeData(dados)
            event.accept()
            return
        super().dropEvent(event)

    def canInsertFromMimeData(self, dados):
        return dados.hasImage() or dados.hasUrls() or dados.hasText()

    def insertFromMimeData(self, dados):
        arquivos = [u.toLocalFile() for u in dados.urls() if u.isLocalFile()
                    and Path(u.toLocalFile()).suffix.lower() in {'.png','.jpg','.jpeg','.gif','.webp','.bmp'}]
        if arquivos:
            self.inserir(arquivos)
        elif dados.hasImage():
            self.inserir([dados.imageData()])
        else:
            super().insertFromMimeData(dados)

    def keyPressEvent(self,event):
        if event.key() in (Qt.Key.Key_Return,Qt.Key.Key_Enter) and not event.modifiers():
            c = self.textCursor()
            m = re.fullmatch(r'(\s*)([-+*]|\d+\.|>) (.*)',c.block().text())
            if m and c.atBlockEnd() and not c.hasSelection() and c.block().userState()!=1:
                if not m[3]:
                    c.movePosition(QTextCursor.MoveOperation.StartOfBlock,QTextCursor.MoveMode.KeepAnchor)
                    c.removeSelectedText()
                else:
                    marcador = m[2]
                    if marcador.endswith('.') and len(marcador)<10:
                        marcador = str(int(marcador[:-1])+1)+'.'
                    c.insertText('\n'+m[1]+marcador+' ')
                self.setTextCursor(c)
                return
        super().keyPressEvent(event)


    def contextMenuEvent(self, event):
        menu = self.createStandardContextMenu()
        if self.textCursor().hasSelection():
            acao = menu.addAction('Marca-texto    Ctrl+Shift+H')
            acao.triggered.connect(lambda:self.marcar.emit())
            menu.insertAction(menu.actions()[0],acao)
        if self.corrigir and not self.textCursor().hasSelection():
            cursor = self.cursorForPosition(event.pos())
            cursor.select(QTextCursor.SelectionType.WordUnderCursor)
            palavra = cursor.selectedText()
            if palavra.isalpha() and len(palavra) <= 64 and not self.dic.aceita(palavra):
                inicio = menu.actions()[0]
                menu.insertSeparator(inicio)
                for opcao in reversed(self.dic.sugerir(palavra)):
                    acao = menu.addAction(opcao)
                    menu.insertAction(menu.actions()[0], acao)
                    acao.triggered.connect(lambda _, s=opcao: cursor.insertText(s))
        menu.exec(event.globalPos())
        menu.deleteLater()


class Leitura(QTextBrowser):
    def destacar(self):
        bloco = self.document().begin()
        while bloco.isValid():
            texto = bloco.text()
            for m in reversed(list(DESTAQUE.finditer(texto))):
                c = QTextCursor(bloco)
                inicio = bloco.position()+len(texto[:m.start()].encode('utf-16-le'))//2
                c.setPosition(inicio)
                c.setPosition(inicio+len(m[0].encode('utf-16-le'))//2,QTextCursor.MoveMode.KeepAnchor)
                c.insertText(m[1],marca_texto(c.charFormat()))
            bloco = bloco.next()


    def loadResource(self, tipo, url):
        return self.anexos.miniatura(url.toString()) if tipo == 2 else QImage()
