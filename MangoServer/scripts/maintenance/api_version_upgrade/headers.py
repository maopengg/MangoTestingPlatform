"""Preserve frozen request values through ordinary, non-default header assets."""
class FrozenHeaders:
    def __init__(self, apps, alias):
        self.rows = apps.get_model('auto_api', 'ApiHeaders').objects.using(alias)

    def resolve(self, product_id, ids):
        rows = self.rows.filter(pk__in=ids) if ids else self.rows.filter(project_product_id=product_id, status=1)
        return {row.key: row.value for row in rows.order_by('-pk')}

    def normalize(self, product_id, ids, expected):
        if expected is None:
            return list(ids)
        if not isinstance(expected, dict) or any(not isinstance(key, str) or not isinstance(value, str)
                                                 for key, value in expected.items()):
            raise RuntimeError('冻结请求头结构无效，不能猜测凭证或键值')
        if self.resolve(product_id, ids) == expected:
            return list(ids)
        if not expected:
            return []
        result = []
        for key, value in expected.items():
            # MySQL 的非二进制排序规则会忽略大小写或尾随空格；凭证和冻结键值必须逐字符相同。
            candidates = self.rows.filter(project_product_id=product_id, key=key, value=value, status=0).order_by('pk')
            asset = next((row for row in candidates if row.key == key and row.value == value), None)
            if asset is None:
                asset = self.rows.create(project_product_id=product_id, key=key, value=value, status=0)
            result.append(asset.pk)
        return result

    def verify(self, product_id, ids, expected):
        if expected is not None and self.resolve(product_id, ids) != expected:
            raise RuntimeError('迁移后的有效请求头与冻结值不一致')
