#!/usr/bin/env python3
import os
import sys
import re
import subprocess
import zipfile
from datetime import datetime
from pathlib import Path
from importlib.util import find_spec

BASE = Path(__file__).resolve().parent
if find_spec("PyQt6") is None:
    sys.path.append(str(BASE / ".qt6"))

from PyQt6.QtCore import (Qt, QSettings, QSaveFile, QIODevice, QTranslator,
                          QLibraryInfo, QThread, pyqtSignal)
from PyQt6.QtGui import QFont, QTextCursor, QTextDocument, QIcon, QShortcut
from PyQt6.QtWidgets import (QApplication, QHBoxLayout, QVBoxLayout, QLabel,
    QPushButton, QMenu, QDialog, QFontComboBox, QSlider, QSpinBox, QStackedWidget,
    QFileDialog, QMessageBox as Msg, QLineEdit, QSizePolicy, QWidget)
from seletor import Seletor
from memoria import Memoria
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QInputDialog
from escrita import Editor, Leitura, Markdown, Dicionario
from tema import Moldura, CORES, estilo, icone_foco

class Atualizar(QThread):
    resultado = pyqtSignal(str)

    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=BASE, text=True,
            stderr=subprocess.PIPE, timeout=90, env=dict(os.environ, GIT_TERMINAL_PROMPT='0')).strip()

    def run(self):
        try:
            if not ((BASE/'.git/HEAD').is_file() or (BASE/'.git').is_file()) or not re.fullmatch(
                    r'https://github\.com/[\w.-]+/[\w.-]+/?', self.git('remote','get-url','origin')):
                aviso = 'Instale a partir de um clone HTTPS do GitHub para ativar as atualizações.'
            elif self.git('status','--porcelain') or self.git('branch','--show-current') != 'main':
                aviso = 'A atualização requer a branch main sem alterações locais.'
            else:
                antes = self.git('rev-parse','HEAD')
                self.git('fetch','--no-tags','origin','refs/heads/main')
                destino = self.git('rev-parse','FETCH_HEAD')
                self.git('merge','--ff-only',destino)
                aviso = ('Programa atualizado. Reabra o Notas para usar a nova versão.'
                         if antes != self.git('rev-parse','HEAD') else 'Você já tem a versão atual.')
        except (OSError, subprocess.SubprocessError):
            aviso = 'Falha ao atualizar. Confira o Git, a conexão e o histórico da branch main.'
        self.resultado.emit(aviso)


def botao(texto, acao=None, nome=''):
    b = QPushButton(texto)
    b.setObjectName(nome)
    b.setAutoDefault(False)
    b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if acao:
        b.clicked.connect(lambda: acao())
    return b


class Notas(Moldura):
    def __init__(self):
        super().__init__()
        self.foco = False
        self.cfg = QSettings('Fosforo','Notas')
        self.arquivo = None
        self.original = b''
        self.worker = Atualizar(self)
        self.worker.finished.connect(self.status)
        self.worker.resultado.connect(lambda msg: Msg.information(self,'Atualizar programa',msg))
        self.resize(940,720)
        layout = QVBoxLayout(self)
        layout.setSizeConstraint(QVBoxLayout.SizeConstraint.SetNoConstraint)
        self.setMinimumSize(420,240)
        layout.setSpacing(6)
        self.topo = QWidget()
        topo = QHBoxLayout(self.topo)
        topo.setContentsMargins(4,6,0,6)
        layout.addWidget(self.topo)
        self.logo = QLabel('▂▅▇▅▂')
        topo.addWidget(self.logo)
        self.marca = QLabel('Notas',objectName='nome')
        topo.addWidget(self.marca)
        self.titulo = QLabel(objectName='documento')
        self.titulo.setTextFormat(Qt.TextFormat.PlainText)
        self.titulo.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
        topo.addWidget(self.titulo,1)
        topo.setSpacing(8)
        controles = QHBoxLayout()
        controles.setSpacing(2)

        for simbolo, dica, func in [('−','Minimizar',self.showMinimized),('□','Maximizar ou restaurar',self.ampliar),('×','Fechar',self.close)]:
            b = botao(simbolo,func,'janela')
            b.setFixedSize(28,28)
            b.setAccessibleName(dica)
            b.setToolTip(dica)
            controles.addWidget(b)

        self.previa = botao('Prévia',self.alternar)
        self.previa.setCheckable(True)
        self.salvar_btn = botao('Salvar',self.salvar,'salvar')
        self.salvar_btn.setToolTip('Salvar (Ctrl+S)')
        self.previa.setToolTip('Alternar prévia (Ctrl+R)')
        self.foco_btn = botao('',self.modo_foco,'foco')
        self.foco_btn.setIcon(icone_foco())
        self.foco_btn.setAccessibleName('Modo foco')
        self.foco_btn.setToolTip('Modo foco (F11)')
        mais = botao('•••',nome='mais')
        mais.setAccessibleName('Mais ações')
        mais.setToolTip('Mais ações')
        for b in (self.foco_btn, self.previa, self.salvar_btn, mais):
            b.setFixedHeight(32)
            if b in (mais, self.foco_btn):
                b.setFixedWidth(34)
            topo.addWidget(b)
        topo.addSpacing(4)
        topo.addLayout(controles)
        menu = QMenu(self)
        mais.setMenu(menu)
        self.busca = QLineEdit()
        self.busca.setPlaceholderText('Buscar no texto   ·   Enter para avançar   ·   Esc para fechar')
        self.busca.setAccessibleName('Buscar no texto')
        self.busca.returnPressed.connect(self.buscar)
        layout.addWidget(self.busca)
        self.busca.hide()
        self.pilha = QStackedWidget()
        layout.addWidget(self.pilha,1)
        self.ed = Editor()
        self.ed.marcar.connect(self.destacar)
        self.ed.setPlaceholderText('Comece a escrever…')
        self.ed.setTabChangesFocus(True)
        self.leitura = Leitura()
        self.leitura.anexos = self.ed.anexos
        self.leitura.setOpenLinks(False)
        self.pilha.addWidget(self.ed)
        self.pilha.addWidget(self.leitura)
        self.rodape = QWidget()
        rodape = QHBoxLayout(self.rodape)
        layout.addWidget(self.rodape)
        self.pos = QLabel(objectName='meta')
        self.estado = QLabel(objectName='meta')
        rodape.setContentsMargins(6,3,6,2)
        rodape.addWidget(self.pos)
        rodape.addStretch()
        rodape.addWidget(self.estado)

        try:
            self.ed.dic = Dicionario()
        except OSError:
            self.ed.dic = None
        self.ed.corrigir = bool(self.ed.dic) and self.cfg.value('corretor',True,type=bool)
        self.md = Markdown(self.ed)
        formato = QMenu('Formatação',menu)
        for nome, tecla, func in [
            ('Modo foco','F11',self.modo_foco),
            ('Nova nota','Ctrl+N',self.nova),('Abrir…','Ctrl+O',self.abrir),
            ('Salvar','Ctrl+S',self.salvar),('Salvar como…','Ctrl+Shift+S',lambda:self.salvar(True)),
            ('Inserir imagem…','Ctrl+Shift+I',self.inserir_imagem),
            ('Buscar','Ctrl+F',self.mostrar_busca),('Alternar prévia','Ctrl+R',self.previa.click),
            ('Marca-texto','Ctrl+Shift+H',self.destacar),
            ('Negrito','Ctrl+B',lambda:self.marcar('**')),('Itálico','Ctrl+I',lambda:self.marcar('*')),
            ('Código','Ctrl+K',lambda:self.marcar('`'))]:
            if tecla in ('Ctrl+N','Ctrl+Shift+I'):
                menu.addSeparator()
            if tecla == 'Ctrl+Shift+H':
                menu.addMenu(formato)
            a = (formato if tecla in ('Ctrl+Shift+H','Ctrl+B','Ctrl+I','Ctrl+K') else menu).addAction(nome)
            a.setShortcut(tecla)
            a.triggered.connect(lambda _,f=func:f())
            self.addAction(a)
        QShortcut('Esc',self,activated=self.escapar)
        menu.addSeparator()
        menu.addAction('Aparência',self.aparencia)
        preferencias = menu.addMenu('Preferências')
        dinamico = preferencias.addAction('Markdown dinâmico')
        dinamico.setCheckable(True)
        dinamico.setChecked(True)
        dinamico.toggled.connect(self.md.ativar)
        ort = preferencias.addAction('Ortografia pt-BR' if self.ed.dic else 'Instale libhunspell 1.7')
        ort.setEnabled(bool(self.ed.dic))
        ort.setCheckable(True)
        ort.setChecked(self.ed.corrigir)
        ort.toggled.connect(self.corrigir)
        menu.addSeparator()
        self.memoria = Memoria()
        self.auto = preferencias.addAction('Salvar automaticamente')
        self.auto.setCheckable(True)
        self.auto.setChecked(self.cfg.value('auto',True,type=bool))
        self.auto.toggled.connect(lambda ativo:self.cfg.setValue('auto',ativo))
        arquivos = menu.addMenu('Histórico e recuperação')
        arquivos.addAction('Histórico desta nota…',self.historico)
        arquivos.addAction('Limpar histórico desta nota…',self.limpar_historico)
        arquivos.addAction('Recuperar rascunhos…',lambda:self.recuperar())
        menu.addAction('Verificar imagens',lambda:self.verificar())
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.automatico)
        self.ed.textChanged.connect(self.programar)
        self.ed.document().modificationChanged.connect(self.programar)
        menu.addAction('Atualizar programa',self.atualizar)
        self.ed.cursorPositionChanged.connect(self.status)
        self.ed.document().modificationChanged.connect(self.status)
        self.tema()
        self.status()
        self.ed.setFocus()

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.previa.setVisible(self.width() >= 590)
        self.foco_btn.setVisible(self.width() >= 510)
        self.marca.setVisible(self.width() >= 480)

    def inserir_imagem(self):
        seletor = Seletor(self)
        if seletor.exec():
            if self.previa.isChecked():
                self.previa.click()
            self.ed.inserir(seletor.selectedFiles())
        seletor.miniaturas.pool.clear()
        seletor.deleteLater()

    def atualizar(self):
        if not self.worker.isRunning():
            self.estado.setText('Atualizando…')
            self.worker.start()

    def corrigir(self, ativo):
        self.cfg.setValue('corretor',ativo)
        self.ed.corrigir = ativo
        self.md.rehighlight()

    def numero(self,chave,padrao,minimo,maximo):
        try:
            valor = int(self.cfg.value(chave,padrao))
            if minimo <= valor <= maximo:
                return valor
        except (TypeError,ValueError):
            pass
        return padrao

    def tema(self):
        self.nome = self.cfg.value('cor','Menta')
        if self.nome not in CORES:
            self.nome = 'Menta'
        self.cor = CORES[self.nome]
        self.luz = self.numero('brilho',50,0,100)
        self.vidro = self.numero('vidro',17,0,30)
        self.vidro_foco = self.numero('vidro_foco',68 if self.vidro else 0,0,75)
        QApplication.instance().setStyleSheet(estilo(self.cor))
        self.logo.setStyleSheet('color:'+self.cor+';font:11px monospace')
        self.fonte()
        self.ajustar()

    def fonte(self):
        f = QFont(self.cfg.value('fonte',QApplication.font().family()))
        f.setPixelSize(self.numero('tamanho',18,12,40))
        for campo in (self.ed,self.leitura):
            campo.setStyleSheet('font-family:"'+f.family().replace('"','')+'";font-size:%dpx'%f.pixelSize())
            campo.document().setDefaultFont(f)
        self.md.rehighlight()
        if self.previa.isChecked():
            self.alternar()

    def aparencia(self):
        janela = QDialog(self)
        janela.setWindowTitle('Aparência')
        v = QVBoxLayout(janela)
        v.setContentsMargins(24,24,24,24)
        v.setSpacing(16)
        label = QLabel()
        v.addWidget(label)
        cores = QHBoxLayout()
        v.addLayout(cores)
        amostras = {}
        def selecionar(nome):
            self.cfg.setValue('cor',nome)
            self.tema()
            exibir()
        def exibir():
            label.setText('Destaque  ·  '+self.nome)
            for nome,b in amostras.items():
                b.setText('✓' if nome==self.nome else '')
        for nome,cor in CORES.items():
            b = botao('',lambda n=nome:selecionar(n))
            b.setToolTip(nome)
            b.setAccessibleName(nome)
            b.setFixedSize(36,36)
            b.setStyleSheet('QPushButton{background:'+cor+';color:#111315;padding:0} QPushButton:focus{border:3px solid white}')
            cores.addWidget(b)
            amostras[nome] = b
        exibir()
        def faixa(chave,nome,valor,maximo):
            info = QLabel()
            v.addWidget(info)
            s = QSlider(Qt.Orientation.Horizontal)
            s.setRange(0,maximo)
            s.setValue(valor)
            s.setAccessibleName(nome)
            v.addWidget(s)
            def mudar(n):
                info.setText(f'{nome}  ·  {n}%')
                self.cfg.setValue(chave,n)
                if chave=='brilho':
                    self.luz=n
                    self.update()
                else:
                    if chave == 'vidro_foco':
                        self.vidro_foco = n
                    else:
                        self.vidro = n
                    self.ajustar()
            mudar(valor)
            s.valueChanged.connect(mudar)
        faixa('brilho','Brilho ambiente',self.luz,100)
        faixa('vidro','Transparência do vidro',self.vidro,30)
        faixa('vidro_foco','Transparência no modo foco',self.vidro_foco,75)
        if not self.blur:
            v.addWidget(QLabel('Sem desfoque. Fundo normal sólido e foco limitado a 45%.'))
        v.addWidget(QLabel('Fonte e tamanho da escrita'))
        linha = QHBoxLayout()
        v.addLayout(linha)
        fontes = QFontComboBox()
        fontes.setAccessibleName('Fonte')
        fontes.setCurrentFont(self.ed.font())
        fontes.setMaximumWidth(240)
        linha.addWidget(fontes)
        tamanho = QSpinBox()
        tamanho.setAccessibleName('Tamanho da fonte')
        tamanho.setRange(12,40)
        tamanho.setSuffix(' px')
        tamanho.setValue(self.ed.font().pixelSize())
        linha.addWidget(tamanho)
        def mudar_fonte():
            self.cfg.setValue('fonte',fontes.currentFont().family())
            self.cfg.setValue('tamanho',tamanho.value())
            self.fonte()
        fontes.currentFontChanged.connect(mudar_fonte)
        tamanho.valueChanged.connect(mudar_fonte)
        v.addWidget(botao('Concluir',janela.accept,'salvar'))
        janela.exec()
        janela.deleteLater()

    def status(self):
        c = self.ed.textCursor()
        self.pos.setText(f'Linha {c.blockNumber()+1}  ·  Coluna {c.columnNumber()+1}')
        alterado = self.ed.document().isModified()
        nome = self.arquivo.name if self.arquivo else 'Sem título'
        self.titulo.setText(('●  ' if alterado else '')+nome)
        self.titulo.setToolTip(str(self.arquivo or nome))
        self.setWindowTitle(self.titulo.text()+' — Notas')
        self.estado.setText('Não salvo' if alterado else 'Salvo' if self.arquivo else 'Nova nota')

    def escapar(self):
        if self.busca.isVisible():
            self.sair_busca()
        elif self.foco:
            self.modo_foco()

    def modo_foco(self):
        self.foco = not self.foco
        self.pilha.setStyleSheet(
            'QPlainTextEdit,QTextBrowser {background:transparent; border:none; padding:12px}'
            if self.foco else '')
        self.topo.setVisible(not self.foco)
        self.rodape.setVisible(not self.foco)
        self.sair_busca()
        self.ajustar()

    def mostrar_busca(self):
        self.busca.show()
        self.busca.selectAll()
        self.busca.setFocus()

    def sair_busca(self):
        self.busca.hide()
        self.pilha.currentWidget().setFocus()

    def buscar(self):
        campo = self.pilha.currentWidget()
        if not campo.find(self.busca.text()):
            campo.moveCursor(QTextCursor.MoveOperation.Start)
            if not campo.find(self.busca.text()):
                self.estado.setText('Sem resultados')

    def destacar(self):
        if self.previa.isChecked():
            return
        c = self.ed.textCursor()
        if not c.hasSelection():
            c.select(QTextCursor.SelectionType.WordUnderCursor)
        texto = c.selectedText()
        if not texto or '\u2029' in texto:
            self.estado.setText('Selecione um trecho da linha')
            return
        a,b = c.selectionStart(),c.selectionEnd()
        if texto.startswith('==') and texto.endswith('==') and len(texto)>4:
            texto = texto[2:-2]
        elif a>=2 and b+2 < self.ed.document().characterCount():
            teste = QTextCursor(c)
            teste.setPosition(a-2)
            teste.setPosition(b+2,QTextCursor.MoveMode.KeepAnchor)
            if teste.selectedText() == '=='+texto+'==':
                c = teste
            else:
                self.ed.setTextCursor(c)
                return self.marcar('==')
        else:
            self.ed.setTextCursor(c)
            return self.marcar('==')
        inicio = c.selectionStart()
        c.insertText(texto)
        c.setPosition(inicio,QTextCursor.MoveMode.KeepAnchor)
        self.ed.setTextCursor(c)
        self.ed.setFocus()

    def marcar(self,marca):
        if self.previa.isChecked():
            return
        c = self.ed.textCursor()
        inicio = c.selectionStart()
        c.insertText(marca+c.selectedText()+marca)
        fim = c.position()-len(marca)
        c.setPosition(inicio+len(marca))
        c.setPosition(fim,QTextCursor.MoveMode.KeepAnchor)
        self.ed.setTextCursor(c)
        self.ed.setFocus()

    def alternar(self):
        ler = self.previa.isChecked()
        if ler:
            texto = re.sub(r'(?m)^(!\[[^\]\n]*\]\(imagens/[0-9a-f]{32}\.(?:png|jpg)\))$',r'\n\1\n',self.ed.toPlainText())
            self.leitura.document().setMarkdown(texto,
                QTextDocument.MarkdownFeature.MarkdownDialectGitHub | QTextDocument.MarkdownFeature.MarkdownNoHTML)
            self.leitura.destacar()
        self.previa.setText('Editar' if ler else 'Prévia')
        self.pilha.setCurrentIndex(int(ler))
        self.sair_busca()

    def programar(self):
        if self.ed.document().isModified() and not self.timer.isActive():
            self.timer.start(3000)

    def esquecer(self):
        self.timer.stop()
        try:
            self.memoria.rascunho.unlink(missing_ok=True)
        except OSError as erro:
            Msg.warning(self,'Rascunho local',str(erro))

    def automatico(self):
        self.timer.stop()
        if QApplication.activeModalWidget():
            self.timer.start(3000)
            return
        if not self.ed.document().isModified():
            self.esquecer()
            return
        try:
            if self.arquivo and self.auto.isChecked() and self.arquivo.is_file():
                if self.salvar(auto=True):
                    return
            self.memoria.registrar(self.texto(),self.ed.anexos)
            self.estado.setText('Original não salvo · Rascunho local' if self.arquivo and self.auto.isChecked() else 'Rascunho local')
        except OSError as erro:
            self.estado.setText('Falha ao salvar')
            self.estado.setToolTip(str(erro))
            self.timer.start(15000)

    def recuperar(self, inicio=False):
        arquivos = sorted(self.memoria.recuperar_disponiveis(),key=lambda p:p.stat().st_mtime,reverse=True)
        if not arquivos and not inicio:
            Msg.information(self,'Recuperação','Nenhum rascunho interrompido.')
        for caminho in arquivos:
            try:
                texto,fotos = self.memoria.ler(caminho)
                data = datetime.fromtimestamp(caminho.stat().st_mtime).strftime('%d/%m/%Y %H:%M')
                escolha = Msg.question(self,'Recuperar rascunho',
                    f'Abrir como cópia o rascunho interrompido de {data}?\nCancelar mantém o rascunho para depois.',
                    Msg.StandardButton.Open|Msg.StandardButton.Discard|Msg.StandardButton.Cancel,
                    Msg.StandardButton.Open)
                if escolha == Msg.StandardButton.Discard:
                    caminho.unlink()
                elif escolha == Msg.StandardButton.Open:
                    if not self.confirmar():
                        return
                    self.carregar()
                    self.ed.anexos.pendentes.update(fotos)
                    self.ed.setPlainText(self.ed.anexos.extrair(texto))
                    self.ed.document().setModified(True)
                    self.memoria.registrar(texto,self.ed.anexos)
                    caminho.unlink()
                    return
            except (OSError,ValueError,zipfile.BadZipFile,KeyError) as erro:
                Msg.warning(self,'Falha na recuperação',str(erro))

    def historico(self):
        versoes = self.memoria.versoes(self.arquivo) if self.arquivo else []
        if not versoes:
            Msg.information(self,'Histórico','Nenhuma versão anterior desta nota.')
            return
        itens = [f'{i+1}  ·  '+datetime.fromtimestamp(p.stat().st_mtime).strftime('%d/%m/%Y %H:%M:%S')
                 for i,p in enumerate(versoes)]
        item,ok = QInputDialog.getItem(self,'Histórico local','Abrir versão como cópia',itens,0,False)
        if not ok:
            return
        try:
            texto = versoes[itens.index(item)].read_bytes().decode('utf-8-sig')
        except (OSError,ValueError) as erro:
            Msg.warning(self,'Histórico',str(erro))
            return
        if self.confirmar():
            base = self.arquivo.parent
            self.carregar()
            self.ed.anexos.base = base
            self.ed.setPlainText(self.ed.anexos.extrair(texto))
            self.ed.document().setModified(True)
            self.programar()

    def limpar_historico(self):
        if self.arquivo and Msg.question(self,'Histórico','Apagar todas as versões locais desta nota?',
                Msg.StandardButton.Yes|Msg.StandardButton.No,Msg.StandardButton.No)==Msg.StandardButton.Yes:
            try:
                for p in self.memoria.versoes(self.arquivo):
                    p.unlink()
            except OSError as erro:
                Msg.warning(self,'Histórico',str(erro))

    def verificar(self, silencioso=False):
        falhas = self.ed.anexos.verificar(self.texto())
        if falhas:
            Msg.warning(self,'Anexos','Imagens ausentes ou alteradas:\n'+'\n'.join(falhas))
        elif not silencioso:
            Msg.information(self,'Anexos','Nenhum problema nos anexos do Notas.')

    def texto(self):
        return self.ed.document().toRawText().replace('\u2029','\n')

    def confirmar(self):
        if not self.ed.document().isModified():
            return True
        escolha = Msg.question(self,'Alterações','Salvar antes de continuar?',
                               Msg.StandardButton.Save|Msg.StandardButton.Discard|Msg.StandardButton.Cancel,Msg.StandardButton.Save)
        return escolha==Msg.StandardButton.Discard or (escolha==Msg.StandardButton.Save and self.salvar())

    def carregar(self,caminho=None):
        try:
            arquivo = Path(caminho).resolve() if caminho else None
            dados = arquivo.read_bytes() if arquivo else b''
            texto = dados.decode('utf-8-sig')
            if '\0' in texto:
                raise ValueError('Escolha um arquivo de texto UTF-8.')
        except (OSError,ValueError) as erro:
            Msg.warning(self,'Falha ao abrir',str(erro))
            return
        self.esquecer()
        self.arquivo,self.original = arquivo,dados
        self.previa.setChecked(False)
        self.alternar()
        self.ed.anexos.abrir(arquivo)
        self.ed.setPlainText(self.ed.anexos.extrair(texto))
        self.status()
        self.verificar(True)

    def nova(self):
        if self.confirmar():
            self.carregar()

    def abrir(self):
        caminho = QFileDialog.getOpenFileName(self,'Abrir nota','','Texto (*.md *.markdown *.txt);;Todos (*)')[0]
        if caminho and self.confirmar():
            self.carregar(caminho)

    def salvar(self,como=False,auto=False):
        destino = self.arquivo
        if como or not destino:
            nome = QFileDialog.getSaveFileName(self,'Salvar nota',str(destino or 'Nota.md'),'Markdown (*.md);;Texto (*.txt);;Todos (*)')[0]
            if not nome:
                return False
            destino = Path(nome).resolve()
        try:
            anterior = destino.read_bytes() if destino.exists() else None
            if destino==self.arquivo and anterior!=self.original:
                if auto:
                    return False
                if Msg.question(self,'Arquivo alterado','O arquivo mudou fora do Notas. Sobrescrever?',
                                Msg.StandardButton.Yes|Msg.StandardButton.No,Msg.StandardButton.No)!=Msg.StandardButton.Yes:
                    return False
            dados = self.ed.anexos.incorporar(self.texto()).encode()
            if b'\r\n' in self.original:
                dados = dados.replace(b'\n',b'\r\n')
            if self.original.startswith(b'\xef\xbb\xbf'):
                dados = b'\xef\xbb\xbf'+dados
            if anterior is not None and anterior != dados:
                self.memoria.guardar(destino,anterior)
            if auto and (not destino.exists() or destino.read_bytes()!=anterior):
                return False
            f = QSaveFile(str(destino))
            if not f.open(QIODevice.OpenModeFlag.WriteOnly) or f.write(dados)!=len(dados) or not f.commit():
                raise OSError(f.errorString())
        except OSError as erro:
            if auto:
                return False
            Msg.warning(self,'Falha ao salvar',str(erro))
            return False
        self.esquecer()
        self.arquivo,self.original = destino,dados
        self.ed.anexos.base = destino.parent
        self.ed.document().setModified(False)
        self.status()
        return True

    def closeEvent(self,event):
        if self.worker.isRunning():
            Msg.information(self,'Atualização','Aguarde o fim da atualização.')
            event.ignore()
        elif not self.confirmar():
            event.ignore()
        else:
            self.esquecer()


if __name__=='__main__':
    os.umask(0o077)
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_DontUseNativeDialogs)
    app = QApplication(sys.argv)
    app.setApplicationName('Notas')
    app.setStyle('Fusion')
    tradutor = QTranslator()
    tradutor.load('qtbase_pt_BR',QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath))
    app.installTranslator(tradutor)
    app.setWindowIcon(QIcon(str(BASE/'notas.svg')))
    janela = Notas()
    janela.show()
    if len(sys.argv)>1:
        janela.carregar(sys.argv[1])
    QTimer.singleShot(0,lambda:janela.recuperar(True))
    sys.exit(app.exec())
