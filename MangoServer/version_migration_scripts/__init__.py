# -*- coding: utf-8 -*-
# @Project: 芒果测试平台
# @Description: 数据清洗
# @Time   : 2025-01-24 11:36
# @Author : 毛鹏

def data_cleanup(v, **kwargs):
    if v == '4.7':
        from version_migration_scripts.v_4_7_2025_01_24 import main_4_7
        return main_4_7()
    elif v == '5.5':
        from version_migration_scripts.v_5_2_2025_04_13 import main_5_5
        return main_5_5()
    elif v == '5.8':
        from version_migration_scripts.v_5_8_2025_09_24 import main_5_8
        return main_5_8()
    elif v == '6.0':
        from version_migration_scripts.v_5_9_2026_03_07_timezone import main_timezone
        return main_timezone()
    elif v == '6.3.1':
        from version_migration_scripts.v_6_3_1_2026_06_16_api_body import main_6_3_1
        return main_6_3_1()
    elif v == '7.0.3':
        from version_migration_scripts.v_7_0_3_2026_07_17_product_module import main_7_0_3
        return main_7_0_3()
    elif v == '7.1.0':
        env = kwargs.get('env') or kwargs.get('stage_env') or 'test'
        return {
            'message': '旧 API JSON 版本迁移入口已退役，请停服后使用统一升级命令；接口不会执行数据库迁移。',
            'workdir': 'MangoServer',
            'status_command': f'python manage.py upgrade_api_versions --env={env}',
            'notes': [
                '默认只预览；执行需停写确认、准确数据库名及新的备份目录。',
                '使用 python manage.py upgrade_api_versions --help 查看升级选项。',
            ],
        }
    else:
        raise ValueError(f'不支持的数据清洗版本：{v}')
