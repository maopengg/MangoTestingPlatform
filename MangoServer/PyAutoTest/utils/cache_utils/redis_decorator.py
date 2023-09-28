# -*- coding: utf-8 -*-
# @Project: MangoServer
# @Description: redis缓存装饰器
# @Time   : 2022-11-22 8:34
# @Author : 毛鹏
from functools import wraps

import requests
from django.core.cache import cache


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


# 装饰器
# def cache_set(key):
#     def _cache(func):
#         @wraps(func)
#         def wrapper(*args, **kwargs):
#             # value = cache.get(key)
#             # if value:  # 如果value存在
#             #     return json.loads(value)
#             res = func(*args, **kwargs)
#             cache.set(key, res)
#             return res
#
#         return wrapper
#
#     return _cache
class Te:
    id_ = ""

    def data(self):
        Te.id_ = 1

    @staticmethod
    @cache_set(key=id_)
    def che(url1, head1):
        print(Te.id_)
        return requests.get(url=url1, headers=head1)
