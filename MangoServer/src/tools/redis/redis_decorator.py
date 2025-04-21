# -*- coding: utf-8 -*-
# @Project: 芒果测试平台
# @Description: redis缓存装饰器
# @Time   : 2022-11-22 8:34
# @Author : 毛鹏
from functools import wraps

from django.core.cache import cache

from mangokit.apidrive import requests


# 创建缓存
def cache_set(key, value=None):
    def _cache(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            if value is None:
                res = func(*args, **kwargs)
                cache.set(key, res)
                return res
            func(*args, **kwargs)
            cache.set(key, value)

        return wrapper

    return _cache


class Te:
    id_ = ""

    def data(self):
        Te.id_ = 1

    @staticmethod
    @cache_set(key=id_)
    def che(url1, head1):
        print(Te.id_)
        return requests.get(url=url1, headers=head1)
