import tempfile
import unittest
from unittest.mock import patch
from notas import *
from PyQt6.QtGui import QKeyEvent
from PyQt6.QtCore import QEvent

def tecla(campo, tecla, mods=Qt.KeyboardModifier.NoModifier):
    for tipo in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
        app.sendEvent(campo,QKeyEvent(tipo,tecla,mods))

from PyQt6.QtCore import QTimer

tmp = tempfile.TemporaryDirectory()
os.environ['XDG_DATA_HOME'] = tmp.name
os.environ['XDG_CONFIG_HOME'] = tmp.name
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
app = QApplication([])
app.setStyle('Fusion')


class TestNotas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = Notas()
        cls.w.show()
        app.processEvents()

    def test_edicao(self):
        w = self.w
        w.carregar()
        w.ed.insertPlainText('Olá')
        w.ed.selectAll()
        tecla(w.ed, Qt.Key.Key_B, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(w.ed.toPlainText(),'**Olá**')
        w.ed.copy()
        w.ed.moveCursor(QTextCursor.MoveOperation.End)
        w.ed.paste()
        self.assertEqual(w.ed.toPlainText(),'**Olá**Olá')
        w.previa.click()
        self.assertEqual(w.leitura.toPlainText(),'OláOlá')
        w.previa.click()
        self.assertTrue(w.ed.document().isModified())

    def test_arquivo(self):
        w = self.w
        caminho = Path(tmp.name)/'texto.md'
        caminho.write_bytes(b'\xef\xbb\xbf# Teste\r\n')
        w.carregar(caminho)
        w.ed.insertPlainText('🙂')
        self.assertTrue(w.salvar())
        self.assertEqual(caminho.read_bytes(),'\ufeff🙂# Teste\r\n'.encode())
        caminho.write_text('externo')
        with patch.object(Msg,'question',return_value=Msg.StandardButton.No):
            self.assertFalse(w.salvar())
        self.assertEqual(caminho.read_text(),'externo')

    def test_corretor(self):
        self.assertTrue(self.w.ed.dic.aceita('coração'))
        self.assertIn('texto',self.w.ed.dic.sugerir('texxto'))

    def test_imagens(self):
        from PyQt6.QtGui import QImage
        from PyQt6.QtCore import QMimeData, QUrl
        w = self.w
        w.carregar()
        foto = QImage(100,50,QImage.Format.Format_RGB32)
        foto.fill(Qt.GlobalColor.red)
        app.clipboard().setImage(foto)
        w.ed.paste()
        destino = Path(tmp.name)/'diário.md'
        with patch.object(QFileDialog,'getSaveFileName',return_value=(str(destino),'')):
            self.assertTrue(w.salvar())
        self.assertIn('data:image/png;base64,',destino.read_text())
        self.assertFalse((destino.parent/'imagens').exists())
        arquivo = destino.parent/'origem.png'
        foto.save(str(arquivo))
        pasta = destino.parent/'copia'
        pasta.mkdir()
        destino = destino.rename(pasta/destino.name)
        w.carregar(destino)
        w.ed.moveCursor(QTextCursor.MoveOperation.End)
        app.processEvents()
        bloco = w.ed.document().firstBlock()
        self.assertIsNotNone(bloco.userData())
        self.assertEqual(w.ed.anexos.miniatura(next(iter(w.ed.anexos.pendentes))).width(),100)
        w.ed.moveCursor(QTextCursor.MoveOperation.Start)
        self.assertIsNone(bloco.userData())
        dados = QMimeData()
        dados.setUrls([QUrl.fromLocalFile(str(arquivo))])
        w.ed.insertFromMimeData(dados)
        self.assertEqual(w.ed.toPlainText().count('![Imagem]'),2)
        w.previa.click()
        self.assertTrue(w.leitura.anexos.miniatura('https://example.com/test.png').isNull())
        w.previa.click()

    def test_dinamico(self):
        w = self.w
        w.carregar()
        w.ed.insertPlainText('# Título\n1. Primeiro')
        tecla(w.ed,Qt.Key.Key_Return)
        self.assertTrue(w.ed.toPlainText().endswith('2. '))
        tecla(w.ed,Qt.Key.Key_Return)
        self.assertTrue(w.ed.toPlainText().endswith('Primeiro\n'))
        bloco = w.ed.document().firstBlock()
        self.assertEqual(bloco.layout().formats()[0].format.foreground().color().alpha(),0)
        w.ed.moveCursor(QTextCursor.MoveOperation.Start)
        self.assertEqual(bloco.layout().formats()[0].format.foreground().color().alpha(),255)
        self.assertTrue(w.ed.toPlainText().startswith('# Título'))

    def test_auto(self):
        w = self.w
        arquivo = Path(tmp.name)/'a.md'
        arquivo.write_text('antigo')
        w.carregar(arquivo)
        w.ed.insertPlainText('novo ')
        self.assertTrue(w.timer.isActive())
        w.automatico()
        self.assertEqual(arquivo.read_text(),'novo antigo')
        self.assertEqual(w.memoria.versoes(arquivo)[0].read_text(),'antigo')
        w.ed.insertPlainText('mais ')
        arquivo.write_text('externo')
        w.automatico()
        self.assertEqual(arquivo.read_text(),'externo')
        self.assertEqual(w.memoria.ler(w.memoria.rascunho)[0],'novo mais antigo')
        self.assertEqual(w.memoria.rascunho.stat().st_mode & 0o777,0o600)

    def test_marca(self):
        w = self.w
        w.carregar()
        w.ed.insertPlainText('🙂 palavra')
        w.destacar()
        self.assertEqual(w.texto(),'🙂 ==palavra==')
        w.previa.click()
        self.assertEqual(w.leitura.toPlainText(),'🙂 palavra')
        w.previa.click()
        w.destacar()
        self.assertEqual(w.texto(),'🙂 palavra')

    def test_recuperar(self):
        from PyQt6.QtGui import QImage
        w = self.w
        w.carregar()
        w.ed.insertPlainText('estudo')
        foto = QImage(30,20,QImage.Format.Format_RGB32)
        foto.fill(Qt.GlobalColor.red)
        w.ed.inserir([foto])
        w.automatico()
        texto = w.texto()
        w.memoria.rascunho.rename(w.memoria.raiz/'99999999-teste.zip')
        w.carregar()
        with patch.object(Msg,'question',return_value=Msg.StandardButton.Open):
            w.recuperar()
        self.assertEqual(w.texto(),texto)
        self.assertTrue(w.ed.document().isModified())
        self.assertEqual(w.ed.anexos.verificar(texto),[])
        nome = next(iter(w.ed.anexos.pendentes))
        w.ed.anexos.pendentes[nome] = b'corrompida'
        self.assertEqual(w.ed.anexos.verificar(texto),[nome])

    def test_foco(self):
        w = self.w
        w.carregar()
        w.ed.insertPlainText('Leitura')
        tecla(w.ed,Qt.Key.Key_F11)
        app.processEvents()
        self.assertTrue(w.foco)
        self.assertFalse(w.topo.isVisible() or w.rodape.isVisible())
        self.assertGreaterEqual(w.pilha.y(),24)
        tecla(w.ed,Qt.Key.Key_Escape)
        self.assertTrue(w.topo.isVisible() and w.rodape.isVisible())
        self.assertEqual(w.texto(),'Leitura')

    def test_vidro_foco(self):
        w = self.w
        w.carregar()
        def opacidade():
            imagem = w.grab().toImage()
            return imagem.pixelColor(imagem.rect().center()).alpha()

        with patch.object(w, 'blur'):
            self.assertEqual(w.vidro_foco, 68)
            w.modo_foco()
            try:
                for _ in range(2):
                    self.assertLess(opacidade(), 100)
                    w.previa.click()
                w.vidro_foco = 0
                self.assertEqual(opacidade(), 255)
                w.vidro_foco = 68
                w.blur = None
                self.assertTrue(140 <= opacidade() < 155)
            finally:
                w.modo_foco()

    def test_legado(self):
        from imagens import Anexos, LINK
        anexos = Anexos()
        link = anexos.adicionar(str(BASE/'design/previa-cassete.png'))
        nome = LINK.fullmatch(link)[1]
        raiz = Path(tmp.name)/'legado'
        (raiz/'imagens').mkdir(parents=True)
        arquivo = raiz/'antiga.md'
        (raiz/nome).write_bytes(anexos.dados(nome))
        arquivo.write_text(link)
        self.w.carregar(arquivo)
        self.assertTrue(self.w.salvar())
        self.assertIn('data:image/',arquivo.read_text())
        self.assertTrue((raiz/nome).exists())

    def test_grade(self):
        from PyQt6.QtCore import QEventLoop
        d = Seletor(self.w)
        d.setDirectory(str(BASE/'design'))
        d.show()
        loop = QEventLoop()
        QTimer.singleShot(700,loop.quit)
        loop.exec()
        self.assertEqual(sum(bool(i) for i in d.miniaturas.icones.values()),2)
        d.close()
        d.deleteLater()

    def test_tema(self):
        w = self.w
        def testar():
            d = app.activeModalWidget()
            for b in d.findChildren(QPushButton):
                if b.toolTip() in CORES:
                    b.click()
            s = d.findChildren(QSlider)[0]
            for valor in [0,50,100,35]:
                s.setValue(valor)
            next(b for b in d.findChildren(QPushButton) if b.toolTip()=='Lavanda').click()
            d.accept()
        QTimer.singleShot(10,testar)
        w.aparencia()
        outra = Notas()
        self.assertEqual((outra.nome,outra.luz),('Lavanda',35))
        w.activateWindow()
        w.ed.setFocus()
        for largura in [440,1000]:
            w.resize(largura,500)
            app.processEvents()
            self.assertFalse(w.grab().isNull())
            self.assertLessEqual(w.width(),largura)
            self.assertTrue(w.salvar_btn.isVisible())
            self.assertEqual(w.previa.isVisible(), largura == 1000)
            self.assertEqual(w.foco_btn.isVisible(), largura == 1000)
            tecla(w.ed, Qt.Key.Key_R, Qt.KeyboardModifier.ControlModifier)
            self.assertIs(w.pilha.currentWidget(), w.leitura)
            tecla(w.leitura, Qt.Key.Key_R, Qt.KeyboardModifier.ControlModifier)
            self.assertIs(w.pilha.currentWidget(), w.ed)

if __name__=='__main__':
    unittest.main()
