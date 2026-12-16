"""Miniaturas locais sob demanda, sem cache em disco."""
from pathlib import Path

from PyQt6.QtCore import QSize, Qt, QThreadPool, QRunnable, QObject, pyqtSignal
from PyQt6.QtGui import QIcon, QPixmap, QImageReader, QImage, QFileSystemModel
from PyQt6.QtWidgets import QFileDialog, QListView, QStyledItemDelegate


class Resultado(QObject):
    pronto = pyqtSignal(str,QImage)


class Carregar(QRunnable):
    def __init__(self, caminho):
        super().__init__()
        self.caminho = caminho
        self.resultado = Resultado()

    def run(self):
        leitor = QImageReader(self.caminho)
        leitor.setAutoTransform(True)
        tamanho = leitor.size()
        foto = QImage()
        if tamanho.isValid() and tamanho.width()*tamanho.height()<=40000000:
            tamanho.scale(128,104,Qt.AspectRatioMode.KeepAspectRatio)
            leitor.setScaledSize(tamanho)
            foto = leitor.read()
        self.resultado.pronto.emit(self.caminho,foto)


class Miniaturas(QStyledItemDelegate):
    def __init__(self, lista):
        super().__init__(lista)
        self.lista = lista
        self.icones = {}
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(2)

    def initStyleOption(self, opcao, indice):
        super().initStyleOption(opcao,indice)
        caminho = indice.data(QFileSystemModel.Roles.FilePathRole)
        if not caminho or Path(caminho).suffix.lower() not in ('.png','.jpg','.jpeg','.webp','.bmp','.gif'):
            return
        if caminho not in self.icones:
            self.icones[caminho] = None
            tarefa = Carregar(caminho)
            tarefa.resultado.pronto.connect(self.receber,Qt.ConnectionType.QueuedConnection)
            self.pool.start(tarefa)
        if self.icones[caminho]:
            opcao.icon = self.icones[caminho]
            opcao.decorationSize = QSize(128,104)

    def receber(self,caminho,foto):
        if not foto.isNull():
            self.icones[caminho] = QIcon(QPixmap.fromImage(foto))
            self.lista.viewport().update()


class Seletor(QFileDialog):
    def __init__(self, pai):
        super().__init__(pai,'Inserir imagens')
        self.setOption(QFileDialog.Option.DontUseNativeDialog)
        self.setNameFilter('Imagens (*.png *.jpg *.jpeg *.webp *.bmp *.gif)')
        self.setFileMode(QFileDialog.FileMode.ExistingFiles)
        self.setViewMode(QFileDialog.ViewMode.List)
        self.lista = self.findChild(QListView,'listView')
        self.lista.setViewMode(QListView.ViewMode.IconMode)
        self.lista.setMovement(QListView.Movement.Static)
        self.lista.setResizeMode(QListView.ResizeMode.Adjust)
        self.lista.setUniformItemSizes(True)
        self.lista.setIconSize(QSize(128,104))
        self.lista.setGridSize(QSize(160,148))
        self.miniaturas = Miniaturas(self.lista)
        self.lista.setItemDelegate(self.miniaturas)
        self.resize(850,580)
