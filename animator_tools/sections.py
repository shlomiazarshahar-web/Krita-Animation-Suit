"""The sections of the panel. A click on the title opens or closes a section, and a
button beside it takes the section out to a docker of its own."""
from .qt import *


class SectionDocker(QDockWidget):
    """Holds a section outside the panel, floating or docked anywhere in Krita."""
    closed = pyqtSignal()

    def closeEvent(self, event):
        super().closeEvent(event)
        self.closed.emit()


class Section(QWidget):
    # The user opened or closed it. The second value is True if all should follow.
    toggled = pyqtSignal(bool, bool)
    # The user took it out of the panel, or put it back.
    moved = pyqtSignal()

    def __init__(self, title, is_open):
        super().__init__()
        self.title = title
        self.docker = None
        self.krita_window = None
        self.header = QToolButton()
        self.header.setText(title)
        self.header.setToolTip("Click to open or close. Shift+click does it to all sections")
        self.header.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.header.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.header.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        font = self.header.font()
        font.setBold(True)
        self.header.setFont(font)
        self.header.clicked.connect(self._clicked)
        self.separate = QToolButton()
        self.separate.setIcon(self.style().standardIcon(
            QStyle.StandardPixmap.SP_TitleBarNormalButton))
        self.separate.setToolTip("Open in a window of its own, which can also be docked. "
                                 "Click again, or close the window, to bring it back")
        self.separate.setCheckable(True)
        self.separate.setAutoRaise(True)
        self.separate.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.separate.clicked.connect(self._separate_clicked)
        self.content = QWidget()
        self.inside = QVBoxLayout(self.content)
        self.inside.setContentsMargins(6, 3, 6, 6)
        row = QHBoxLayout()
        row.setSpacing(1)
        row.addWidget(self.header)
        row.addWidget(self.separate)
        self.column = QVBoxLayout(self)
        self.column.setContentsMargins(0, 0, 0, 0)
        self.column.setSpacing(0)
        self.column.addLayout(row)
        self.column.addWidget(self.content)
        self.set_open(is_open)

    def set_open(self, is_open):
        self.is_open = is_open
        self._update()

    def _update(self):
        shown_here = self.is_open and self.docker is None
        self.header.setArrowType(Qt.ArrowType.DownArrow if shown_here
                                 else Qt.ArrowType.RightArrow)
        self.content.setVisible(self.is_open or self.docker is not None)
        self.separate.setChecked(self.docker is not None)

    def _clicked(self):
        if self.docker is not None:
            self.docker.show()
            self.docker.raise_()
            return
        self.set_open(not self.is_open)
        shift = QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier
        self.toggled.emit(self.is_open, bool(shift))

    def _separate_clicked(self):
        if self.docker is None:
            if self.krita_window is not None:
                self.take_out()
                self.moved.emit()
            self._update()
        else:
            self.docker.close()

    def take_out(self):
        """Show the tools in a docker of their own, where it was last time."""
        window = self.krita_window
        docker = SectionDocker(self.title.replace("&&", "&"), window)
        docker.setObjectName("animator_tools_section_" + self.title)
        holder = QWidget()
        column = QVBoxLayout(holder)
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(self.content)
        column.addStretch()
        docker.setWidget(holder)
        self.docker = docker
        self._update()
        # Krita restores its window before this docker exists, and Qt keeps the place.
        if not window.restoreDockWidget(docker):
            window.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, docker)
            docker.setFloating(True)
            docker.adjustSize()
            # Beside the panel, on the side that has room.
            corner = self.mapToGlobal(QPoint(0, 0))
            screen = self.screen().availableGeometry()
            size = docker.sizeHint()
            left = corner.x() - size.width() - 12
            if left < screen.left():
                left = corner.x() + self.width() + 12
            docker.move(max(screen.left(), min(left, screen.right() - size.width())),
                        max(screen.top(), min(corner.y(), screen.bottom() - size.height() - 30)))
        docker.show()
        docker.closed.connect(self._put_back)

    def _put_back(self):
        docker, self.docker = self.docker, None
        self.column.addWidget(self.content)
        self._update()
        docker.deleteLater()
        self.moved.emit()
