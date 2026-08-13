# ui.py 兼容性层
# Python 3 中 ui/ 包（含 __init__.py）优先于 ui.py
# 本文件作为安全兜底，防止极端情况
import os as _os
import sys as _sys

_pkg_dir = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'ui')
if _os.path.isdir(_pkg_dir) and _os.path.isfile(_os.path.join(_pkg_dir, '__init__.py')):
    # 确保加载包而非本模块
    for _k in list(_sys.modules):
        if _k == 'ui' or _k.startswith('ui.'):
            del _sys.modules[_k]
    from ui import *  # noqa: F401,F403
    from ui import UIRenderer  # noqa: F401
