"""Reads layer content from Krita as QImage."""
from .qt import QImage, QPainter, QPointF, QRect, Qt

MAX_SIZE = 1600


def _to_image(data, width, height, node):
    if node.colorModel() == "RGBA" and node.colorDepth() == "U8":
        image = QImage(data, width, height, width * 4, QImage.Format.Format_ARGB32)
        return image.copy()
    if node.colorModel() == "RGBA" and node.colorDepth() == "U16":
        image = QImage(data, width, height, width * 8, QImage.Format.Format_RGBA64)
        return image.rgbSwapped()
    return None


def _drawn_rect(image):
    """Bounds of the non-transparent pixels, found on a reduced copy."""
    small = image.scaled(256, 256, Qt.AspectRatioMode.IgnoreAspectRatio,
                         Qt.TransformationMode.SmoothTransformation)
    small = small.convertToFormat(QImage.Format.Format_Alpha8)
    bits = small.constBits()
    bits.setsize(small.bytesPerLine() * 256)
    raw, line = bytes(bits), small.bytesPerLine()
    rows = [y for y in range(256) if any(raw[y * line:y * line + 256])]
    if not rows:
        return QRect()
    columns = [x for x in range(256) if any(raw[x::line])]
    sx, sy = image.width() / 256, image.height() / 256
    rect = QRect(int((columns[0] - 1) * sx), int((rows[0] - 1) * sy),
                 int((columns[-1] - columns[0] + 3) * sx),
                 int((rows[-1] - rows[0] + 3) * sy))
    return rect.intersected(image.rect())


class Content:
    """An image, its position on the canvas, and how much it was reduced."""

    def __init__(self, image, x, y):
        self.image, self.x, self.y, self.scale = image, x, y, 1.0
        rect = _drawn_rect(image)
        if rect.isEmpty():
            self.image = None
            return
        self.x, self.y = x + rect.x(), y + rect.y()
        image = image.copy(rect)
        largest = max(image.width(), image.height())
        if largest > MAX_SIZE:
            self.scale = largest / MAX_SIZE
            image = image.scaled(int(image.width() / self.scale),
                                 int(image.height() / self.scale),
                                 Qt.AspectRatioMode.KeepAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation)
        self.image = image.convertToFormat(
            QImage.Format.Format_ARGB32_Premultiplied)

    def draw(self, painter):
        if self.image is not None:
            painter.save()
            painter.translate(self.x, self.y)
            painter.scale(self.scale, self.scale)
            painter.drawImage(QPointF(0, 0), self.image)
            painter.restore()

    def tinted(self, color, amount):
        if self.image is None:
            return self
        copy = Content.__new__(Content)
        copy.x, copy.y, copy.scale = self.x, self.y, self.scale
        copy.image = self.image.copy()
        painter = QPainter(copy.image)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceAtop)
        painter.setOpacity(amount)
        painter.fillRect(copy.image.rect(), color)
        painter.end()
        return copy


def active_key(layer, time):
    """The raster key shown at a frame, or None for a layer without raster keys."""
    if not layer.animated():
        return None
    while time >= 0:
        if layer.hasKeyframeAtTime(time):
            return time
        time -= 1
    return None


def _region(document):
    # Art that a mask moves on screen is often drawn partly outside the canvas.
    w, h = document.width(), document.height()
    return -w // 2, -h // 2, w * 2, h * 2


def read_layer(document, layer, key):
    """Layer content without its masks. Groups are rebuilt from their children."""
    if layer.type() == "paintlayer":
        x, y, w, h = _region(document)
        data = (layer.pixelDataAtTime(x, y, w, h, key) if key is not None
                else layer.pixelData(x, y, w, h))
        image = _to_image(data, w, h, layer) if len(data) else None
        return Content(image, x, y) if image is not None else None
    children = [layer]
    if layer.type() == "grouplayer":
        children = [c for c in layer.childNodes()
                    if c.visible() and not c.type().endswith("mask")]
    w, h = document.width(), document.height()
    result = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    result.fill(0)
    painter = QPainter(result)
    for child in children:
        data = child.projectionPixelData(0, 0, w, h)
        image = _to_image(data, w, h, child) if len(data) else None
        if image is not None:
            painter.setOpacity(child.opacity() / 255)
            painter.drawImage(0, 0, image)
    painter.end()
    return Content(result, 0, 0)
