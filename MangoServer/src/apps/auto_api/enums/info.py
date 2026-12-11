from src.common.enums.base import BaseEnum


class ApiInfoVersionStatusEnum(BaseEnum):
    DRAFT = 'draft', '编辑态'
    FROZEN = 'frozen', '冻结配置'
    PUBLISHED = 'published', '已发布'
    DEPRECATED = 'deprecated', '历史正式版'
