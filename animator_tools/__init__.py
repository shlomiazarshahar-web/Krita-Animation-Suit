from krita import DockWidgetFactory, DockWidgetFactoryBase, Krita

from .docker import AnimatorToolsDocker
from .extension import AnimatorToolsExtension

_app = Krita.instance()
_app.addExtension(AnimatorToolsExtension(_app))
try:
    _area = DockWidgetFactoryBase.DockPosition.DockRight
except AttributeError:
    _area = DockWidgetFactoryBase.DockRight
_app.addDockWidgetFactory(
    DockWidgetFactory("animator_tools_docker", _area, AnimatorToolsDocker))
