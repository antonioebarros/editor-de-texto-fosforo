import ctypes as c
from PyQt6 import sip
from PyQt6.QtCore import Qt, QPointF, QRectF, QEvent
from PyQt6.QtGui import QColor, QPainter, QRadialGradient, QRegion, QPainterPath
from PyQt6.QtWidgets import QWidget, QApplication

CORES = dict(Menta='#96E6BC', Gelo='#99D5FF', Lavanda='#C6B4FF',
             Rosa='#FFADCA', Damasco='#FFBE93', Mel='#F1D581', Prata='#DEDDE0')


def estilo(cor):
    return """
QWidget { color:#F5F3ED; font-size:15px; selection-color:#111315; selection-background-color:ACC }
QDialog,QMenu,QAbstractItemView,QMessageBox { background:#1C1D20 }
QMenu::item {padding:7px 20px}
QMenu::item:selected {background:#393a3e}
QPushButton,QComboBox,QSpinBox,QLineEdit {background:#292a2e; border:2px solid transparent; border-radius:9px; padding:6px 8px}
QPushButton {font-size:14px;padding:3px 8px}
QPushButton#janela {background:transparent; padding:0; font-size:18px}
QPushButton:hover,QPushButton#janela:hover,QPushButton:checked {background:#393a3e}
QPushButton#salvar {background:ACC;color:#111315;font-weight:600;border-top-color:#ffffff55;border-bottom-color:#00000030}
QPushButton:pressed {padding-top:4px;padding-bottom:2px}
QPushButton:focus,QComboBox:focus,QSpinBox:focus,QLineEdit:focus,QSlider:focus {border:2px solid ACC}
QPushButton#salvar:focus {border:2px solid white}
QPushButton::menu-indicator {image:none}
QPlainTextEdit,QTextBrowser {background:#101113;border:1px solid #38393c;border-radius:12px;padding:16px}
QLabel#meta {font:12px monospace;color:#B3B3B6}
QLabel#nome {font-size:18px;font-weight:600}
QSlider::groove:horizontal {height:5px;background:#56575a;border-radius:2px}
QSlider::sub-page:horizontal {background:ACC}
QSlider::handle:horizontal {width:16px;margin:-6px 0;background:ACC;border-radius:8px}
""".replace('ACC', cor)


class Moldura(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.blur = None
        self.cor, self.luz, self.vidro = CORES['Prata'], 0, 0
        if QApplication.platformName() in ('xcb', 'wayland', 'wayland-egl'):
            self.winId()
            try:
                # KWindowEffects::BlurBehind = 7 (KF6, Qt6).
                self.kf = c.CDLL('libKF6WindowSystem.so.6')
                disponivel = getattr(self.kf, '_ZN14KWindowEffects17isEffectAvailableENS_6EffectE')
                disponivel.restype = c.c_bool
                if disponivel(7):
                    self.blur = getattr(self.kf, '_ZN14KWindowEffects16enableBlurBehindEP7QWindowbRK7QRegion')
                    self.blur.argtypes = [c.c_void_p, c.c_bool, c.c_void_p]
                    self.blur.restype = None
            except (OSError, AttributeError):
                pass

    def ajustar(self):
        m = 0 if self.isMaximized() or self.isFullScreen() else 12
        if getattr(self,"foco",False):
            self.layout().setContentsMargins(m+4,m+24,m+4,m+4)
        else:
            self.layout().setContentsMargins(m+12,m+6,m+12,m+8)
        if self.blur:
            path = QPainterPath()
            path.addRoundedRect(QRectF(self.rect().adjusted(m,m,-m,-m)),20 if m else 0,20 if m else 0)
            regiao = QRegion(path.toFillPolygon().toPolygon())
            self.blur(sip.unwrapinstance(self.windowHandle()), bool(self.vidro), sip.unwrapinstance(regiao))
        self.update()

    def resizeEvent(self, event):
        self.ajustar()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange and self.layout():
            self.ajustar()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        m = 0 if self.isMaximized() or self.isFullScreen() else 12
        r = QRectF(self.rect().adjusted(m,m,-m,-m))
        raio = 20 if m else 0
        if m:
            for i in range(1,10):
                p.setPen(QColor(0,0,0,54-i*5))
                p.drawRoundedRect(r.adjusted(-i,3-i,i,3+i),20+i,20+i)
        p.setPen(QColor(255,255,255,34))
        p.setBrush(QColor(27,28,31,255-round(2.55*self.vidro)) if self.blur and self.vidro else QColor('#1C1D20'))
        p.drawRoundedRect(r,raio,raio)
        if self.luz and not self.foco:
            grad = QRadialGradient(QPointF(m+46,m-56),155)
            cor = QColor(self.cor)
            cor.setAlphaF(.38*self.luz/50)
            grad.setColorAt(0,cor)
            cor.setAlpha(0)
            grad.setColorAt(1,cor)
            p.setBrush(grad)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(r,raio,raio)

    def ampliar(self):
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def bordas(self, pos):
        b = Qt.Edge(0)
        if not self.isMaximized():
            if pos.x()<16: b |= Qt.Edge.LeftEdge
            if pos.x()>self.width()-16: b |= Qt.Edge.RightEdge
            if pos.y()<16: b |= Qt.Edge.TopEdge
            if pos.y()>self.height()-16: b |= Qt.Edge.BottomEdge
        return b

    def mouseMoveEvent(self, event):
        b = self.bordas(event.pos())
        x, y = b & (Qt.Edge.LeftEdge|Qt.Edge.RightEdge), b & (Qt.Edge.TopEdge|Qt.Edge.BottomEdge)
        if x and y:
            self.setCursor(Qt.CursorShape.SizeFDiagCursor if b in (Qt.Edge.LeftEdge|Qt.Edge.TopEdge,Qt.Edge.RightEdge|Qt.Edge.BottomEdge) else Qt.CursorShape.SizeBDiagCursor)
        else:
            self.setCursor(Qt.CursorShape.SizeHorCursor if x else Qt.CursorShape.SizeVerCursor if y else Qt.CursorShape.ArrowCursor)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            b = self.bordas(event.pos())
            if b:
                self.windowHandle().startSystemResize(b)
            else:
                self.windowHandle().startSystemMove()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and event.position().y()<48:
            self.ampliar()
