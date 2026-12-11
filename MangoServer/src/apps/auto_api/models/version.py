from django.db import models

from src.apps.auto_api.enums.case import ApiCaseReleaseStatusEnum
from src.apps.auto_api.enums.info import ApiInfoVersionStatusEnum
from src.apps.auto_api.enums import ApiProtocolTypeEnum
from src.apps.user.models import User


class ApiInfoRelease(models.Model):
    """接口版本直接保存配置；协议子表与本版本一对一绑定。"""

    api_info = models.ForeignKey('ApiInfo', related_name='versions', verbose_name='接口身份', on_delete=models.PROTECT)
    version_no = models.PositiveIntegerField(verbose_name='正式版本号', null=True, blank=True)
    status = models.CharField(verbose_name='版本状态', max_length=32, default=ApiInfoVersionStatusEnum.DRAFT.value)
    parent_version = models.ForeignKey('self', related_name='derived_versions', verbose_name='来源版本',
        null=True, blank=True, on_delete=models.SET_NULL)
    create_time = models.DateTimeField(verbose_name='创建时间', auto_now_add=True)
    created_by = models.ForeignKey(User, verbose_name='创建人', related_name='+',
        null=True, blank=True, on_delete=models.SET_NULL)
    updated_by = models.ForeignKey(User, verbose_name='编辑人', related_name='+',
        null=True, blank=True, on_delete=models.SET_NULL)
    published_by = models.ForeignKey(User, verbose_name='发布人', null=True, blank=True, on_delete=models.SET_NULL)
    published_at = models.DateTimeField(verbose_name='发布时间', null=True, blank=True)
    protocol_type = models.CharField(verbose_name='协议类型', max_length=32, default=ApiProtocolTypeEnum.HTTP.value)
    url = models.CharField(verbose_name='请求地址', max_length=1024)
    posterior_json_path = models.JSONField(verbose_name='后置JSONPath提取', default=list, blank=True)
    posterior_re = models.JSONField(verbose_name='后置正则提取', default=list, blank=True)
    posterior_func = models.TextField(verbose_name='后置自定义函数', null=True, blank=True)
    execution_status = models.SmallIntegerField(verbose_name='配置状态', default=2)

    class Meta:
        db_table = 'api_info_release'
        ordering = ['-id']
        constraints = [models.UniqueConstraint(fields=['api_info', 'version_no'], name='uniq_api_info_release_no')]
        indexes = [models.Index(fields=['api_info', 'status', 'id'], name='idx_info_version_status')]


class ApiCaseRelease(models.Model):
    """独立的用例版本配置；步骤和场景通过关系表归属本版本。"""

    api_case = models.ForeignKey(to='ApiCase', related_name='versions', verbose_name='主用例',
                                 on_delete=models.PROTECT)
    version_no = models.PositiveIntegerField(verbose_name='正式版本号', null=True, blank=True)
    status = models.CharField(verbose_name='版本状态', max_length=32, default=ApiCaseReleaseStatusEnum.DRAFT.value)
    parent_version = models.ForeignKey(to='self', verbose_name='来源版本', null=True, blank=True,
                                       on_delete=models.SET_NULL, related_name='derived_versions')
    create_time = models.DateTimeField(verbose_name='创建时间', auto_now_add=True)
    published_by = models.ForeignKey(to=User, verbose_name='发布人', null=True, blank=True,
                                     on_delete=models.SET_NULL)
    published_at = models.DateTimeField(verbose_name='发布时间', null=True, blank=True)
    case_flow = models.TextField(verbose_name='步骤顺序', null=True, blank=True)
    parametrize = models.JSONField(verbose_name='参数化', default=list, blank=True)
    front_custom = models.JSONField(verbose_name='前置方法', default=list, blank=True)
    front_sql = models.JSONField(verbose_name='前置数据库操作', default=list, blank=True)
    front_headers = models.JSONField(verbose_name='请求头配置', default=list, blank=True)
    front_public = models.JSONField(verbose_name='公共配置引用', default=list, blank=True)
    front_auth_config = models.JSONField(verbose_name='授权配置引用', default=list, blank=True)
    resource_cleanup = models.JSONField(verbose_name='资源清理规则', default=list, blank=True)
    callback_checks = models.JSONField(verbose_name='回调验证规则', default=list, blank=True)
    posterior_sql = models.JSONField(verbose_name='后置数据库操作', default=list, blank=True)

    class Meta:
        db_table = 'api_case_release'
        ordering = ['-id']
        constraints = [models.UniqueConstraint(fields=['api_case', 'version_no'],
                                                name='uniq_api_case_release_no')]
        indexes = [models.Index(fields=['api_case', 'status', 'id'], name='idx_case_version_status')]
