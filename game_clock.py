# -*- coding: utf-8 -*-
"""核心逻辑使用的单调时钟（毫秒），不依赖 pygame，便于服务端/无头运行。"""
import time


def now_ms():
    return int(time.monotonic() * 1000)
