import hashlib
import re
import time

from mangotools.enums import NotificationLevelEnum as Level
from src.apps.system.enums.web_feedback import WebFeedbackKind as Kind
from src.apps.system.schemas.web_feedback import WebFeedbackEvent
from src.apps.system.services.websocket.feedback_policy import WebFeedbackPolicy
from src.apps.system.enums.notification import NotificationTopicEnum
from src.apps.system.services.catalog.notification import NotificationCatalog
from src.common.logging import log


class WebFeedbackService:
    """附加展示事件，不修改旧包、执行结果、回调顺序或 ACK。"""

    LEGACY_RESULTS = frozenset({'u_test_case', 'u_test_suite_details', 'p_test_case', 'p_test_suite_details'})
    PROGRESS_EVENTS = frozenset({'u_page_steps', 'u_page_step_node_progress', 'u_live_workspace_status'})
    CONFIG_EVENTS = frozenset({'t_set_actuator_config_snapshot', 't_set_actuator_config_save_result',
                               't_set_operation_options', 't_set_userinfo'})

    @staticmethod
    def active_task(row, recipient_id):
        revision = int(row['update_time'].timestamp() * 1000)
        task_id = str(row['id'])
        name = row.get('display_name')
        task_label = WebFeedbackPolicy.task_label(row['task_type'])
        title = (WebFeedbackService.safe_text(name.strip(), 120) if isinstance(name, str) and name.strip()
                 else task_label)
        return WebFeedbackEvent(event_id=f'active:{task_id}:{revision}', recipient_id=str(recipient_id),
                                kind=Kind.TASK_PROGRESS, level=WebFeedbackPolicy.level_for(Kind.TASK_PROGRESS), resource_key=f'task:{task_id}',
                                revision=revision, title=title, summary='活动任务状态同步',
                                status=row['status'], task_id=task_id, task_type=row['task_type'],
                                task_name=WebFeedbackService.safe_text(row.get('task_name'), 128),
                                task_type_label=task_label,
                                business_type=row['business_type'],
                                business_id=str(row['business_id']) if row['business_id'] is not None else None)

    @staticmethod
    def safe_text(value, limit=500):
        text = str(value or '')
        if re.search(r'authorization|cookie|password|passwd|token|secret|api[-_]?key|credential|traceback', text, re.I):
            return '详细信息请在有权限的业务结果或日志页面查看'
        return re.sub(r'[\x00-\x1f]', ' ', text)[:limit]

    @classmethod
    def decorate(cls, payload: dict, recipient_id: int, *, actuator_origin=False, connection_state=None,
                 subscription_key=None) -> dict:
        result = dict(payload)
        result.pop('feedback', None)
        try:
            event = cls.build(payload, recipient_id, actuator_origin=actuator_origin,
                              connection_state=connection_state)
            if connection_state is not None:
                event.subscription_key = NotificationTopicEnum.REQUIRED.value
            elif actuator_origin:
                event.subscription_key = NotificationTopicEnum.EXECUTOR_DEFAULT.value
            elif event.kind == Kind.TASK_RESULT:
                event.subscription_key = NotificationTopicEnum.TASK_RESULT.value
            elif subscription_key in NotificationCatalog.configurable_keys():
                event.subscription_key = subscription_key
            else:
                event.subscription_key = NotificationTopicEnum.REQUIRED.value
            result['feedback'] = event.model_dump(mode='json')
            result['level'] = event.level.value
        except Exception:
            # 展示适配故障不能中断旧结果转发；Web 对缺失附加事件有独立兼容分支。
            log.system.exception('event=web_feedback_adapter_failed')
        return result

    @classmethod
    def build(cls, payload, recipient_id, *, actuator_origin=False, connection_state=None):
        data = payload.get('data') or {}
        data = data if isinstance(data, dict) else {}
        name = data.get('func_name') or ''
        args = data.get('func_args') or {}
        args = args if isinstance(args, dict) else {}
        revision = int(time.time() * 1000)
        event_id = str(payload.get('message_id') or hashlib.sha256(
            f'{recipient_id}:{name}:{payload.get("msg", "")}'.encode()).hexdigest())
        fields = dict(event_id=event_id[:160], recipient_id=str(recipient_id),
                      kind=Kind.NOTICE, resource_key=f'message:{event_id}'[:180],
                      revision=revision, title='消息', summary=cls.safe_text(payload.get('msg')))
        if connection_state is not None:
            fields.update(kind=Kind.EXECUTOR_STATE, resource_key='executor:connection', status=connection_state,
                          title='执行器状态', summary='执行器已就绪' if connection_state == 'online' else '执行器连接已断开')
        elif name == 'executor_task_result' and not actuator_origin:
            task_id = str(args.get('task_id') or '')
            # 最终事件身份取服务端任务终态，不受重新构造 Socket 包时的随机 message_id 影响。
            identity = f'{task_id}:{args.get("status")}:{args.get("finished_at", "")}'
            fields.update(kind=Kind.TASK_RESULT, event_id='task:' + hashlib.sha256(identity.encode()).hexdigest(),
                          resource_key=f'task:{task_id}', task_id=task_id,
                          task_type=str(args.get('task_type') or '')[:64],
                          business_type=str(args.get('business_type') or '')[:64],
                          business_id=str(args['business_id']) if args.get('business_id') is not None else None,
                          title=cls.safe_text(args.get('result_name') or '测试任务', 120),
                          status=str(args.get('status') or '')[:32],
                          duration_seconds=args.get('duration_seconds'))
        elif (name in cls.LEGACY_RESULTS or (name == 'executor_task_result' and actuator_origin)
              or (name == 'u_page_steps' and args.get('is_final') is True)):
            fields.update(kind=Kind.LEGACY_RESULT, title='执行结果已回传',
                          summary='旧执行器结果已回传，请在业务页面核对服务器最终结果', status='received')
        elif name in cls.PROGRESS_EVENTS:
            fields.update(kind=Kind.PROGRESS, title='执行状态更新', summary='执行进度已更新', status='updating',
                          resource_key=f'legacy:{name}:{args.get("id") or args.get("workspace_id") or event_id}'[:180])
        elif name in cls.CONFIG_EVENTS:
            failed = args.get('status') is False
            fields.update(kind=Kind.PROGRESS, title='执行器配置未完成' if failed else '执行器配置已更新',
                          summary='配置操作未成功，请在原面板查看' if failed else '配置状态已更新，请在原面板查看',
                          status='failed' if failed else 'updated')
        elif actuator_origin:
            # 无法关联到服务端任务的旧执行器提示不得被包装成已保存的测试成功/失败。
            fields.update(title='执行器反馈', summary='执行器有新的反馈，请在原操作页面或日志中查看')
        fields['level'] = WebFeedbackPolicy.level_for(fields['kind'], status=fields.get('status', ''),
                                                      failed=payload.get('code', 200) != 200,
                                                      reported_level=payload.get('level'))
        if fields['kind'] == Kind.TASK_RESULT:
            fields['summary'] = {
                Level.SUCCESS: '执行完成，结果已保存',
                Level.WARNING: '任务已取消，详情请查看任务结果',
                Level.ERROR: '执行未成功，详情请查看任务结果',
            }[fields['level']]
        return WebFeedbackEvent(**fields)
